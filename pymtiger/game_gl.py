"""Rasterização de faces convexas estáticas na câmera de primeira pessoa."""
from array import array
from dataclasses import dataclass
from math import cos, isfinite, sin
import sys
from types import SimpleNamespace

from .native_gl import Renderer, I, U, P, F, S, c


VERTEX = """#version 330 core
layout(location=0) in vec3 localPosition;
#ifdef AFFINE
layout(location=3) in vec4 rowX;
layout(location=4) in vec4 rowY;
layout(location=5) in vec4 rowZ;
#else
layout(location=3) in vec3 translation;
#endif
layout(location=1) in vec3 color;
layout(location=2) in vec2 surface;
flat out vec2 material;
uniform vec4 rotation;
uniform vec2 eye, scale;
out vec3 rgb, world;
void main(){
#ifdef AFFINE
    vec4 point = vec4(localPosition, 1.);
    vec3 position = vec3(dot(rowX, point), dot(rowY, point), dot(rowZ, point));
#else
    vec3 position = localPosition + translation;
#endif
    vec2 delta = position.xy-eye;
    float forward = dot(delta, rotation.xy);
    float side = dot(delta, vec2(-rotation.y, rotation.x));
    vec2 plane = vec2(forward, position.z-.5);
    float depth = dot(plane, rotation.zw);
    float up = dot(plane, vec2(-rotation.w, rotation.z));
    gl_Position = vec4(scale*vec2(side,up), 1.001*depth-.06003, depth);
    rgb = color;
    material = surface;
    world = position;
}
"""

FRAGMENT = """#version 330 core
in vec3 rgb, world;
flat in vec2 material;
uniform vec2 eye;
uniform vec4 light;
uniform vec2 effects;
uniform uint walls[32];
uniform uint windows[2];
uniform vec2 windowSlope;
uniform vec2 gridSize;
uniform int boxCount;
uniform vec3 bounds[16];
out vec4 pixel;
// Interseção do segmento com caixas alinhadas aos eixos.
bool boxBlocked(vec3 origin, vec3 source){
    if(boxCount == 0) return false;
    vec3 ray = source-origin;
    bvec3 parallel = lessThan(abs(ray),vec3(1e-7));
    vec3 inv = 1./mix(ray,vec3(1.),parallel);
    for(int i=0;i<boxCount;i++){
        // Descarte caixas fora dos limites do segmento antes de testar as faces.
        if(any(lessThan(max(origin,source), bounds[2*i])) ||
           any(greaterThan(min(origin,source), bounds[2*i+1]))) continue;
        vec3 lo = bounds[2*i]-origin;
        vec3 hi = bounds[2*i+1]-origin;
        vec3 a = lo*inv, b = hi*inv;
        // Em eixo paralelo, o segmento inteiro está dentro ou fora da faixa.
        if(any(greaterThan(mix(vec3(0.),lo,parallel),vec3(0.)))) continue;
        if(any(lessThan(mix(vec3(0.),hi,parallel),vec3(0.)))) continue;
        vec3 nearT = mix(min(a,b),vec3(0.),parallel);
        vec3 farT = mix(max(a,b),vec3(1.),parallel);
        float enter = max(max(nearT.x,nearT.y),max(nearT.z,0.));
        float leave = min(min(farT.x,farT.y),min(farT.z,1.));
        if(enter < leave) return true;
    }
    return false;
}
// Percorre as células cruzadas pelo segmento, inclusive a da fonte.
bool blocked(vec2 start, vec2 endPoint){
    if(gridSize.x == 0.) return false;
    vec2 ray = endPoint-start;
    ivec2 cell = ivec2(floor(start));
    ivec2 target = ivec2(floor(endPoint));
    ivec2 advance = ivec2(sign(ray));
    vec2 stride = 1./max(abs(ray),vec2(1e-8));
    vec2 edge = mix(fract(start),1.-fract(start),greaterThan(ray,vec2(0.)));
    vec2 crossing = edge*stride;
    for(int i=0;i<64;i++){
        if(any(lessThan(cell,ivec2(0))) ||
           any(greaterThanEqual(cell,ivec2(gridSize)))) return true;
        if((walls[cell.y] & (1u << cell.x)) != 0u) return true;
        if(all(equal(cell,target))) return false;
        if(cell.y==target.y || (cell.x!=target.x && crossing.x<crossing.y)){
            cell.x += advance.x;
            crossing.x += stride.x;
        }else{
            cell.y += advance.y;
            crossing.y += stride.y;
        }
    }
    return true;
}
// Interseção do raio de luz com a fachada mais próxima.
float windowLight(vec3 origin, vec3 N){
    if(world.z >= .815 || gridSize.y < 3.) return 0.;
    int side = world.y < gridSize.y*.5 ? 0 : 1;
    float depth = (side == 0 ? world.y : gridSize.y-world.y)-1.;
    float z = world.z + windowSlope.y*depth;
    if(depth <= .0001 || z < .25 || z > .815 || (z >= .63 && z <= .647)) return 0.;
    float x = world.x-windowSlope.x*depth;
    float u = fract(x);
    if(x < 0. || x >= gridSize.x || u < .12 || u > .88 ||
       (u >= .32 && u <= .342) || (u >= .65 && u <= .672)) return 0.;
    if((windows[side] & (1u << int(x))) == 0u) return 0.;
    vec3 pane = vec3(x,side==0 ? 1. : gridSize.y-1.,z);
    float incidence = dot(N,normalize(pane-world));
    // Termina dentro do corredor, antes da célula da fachada.
    vec2 inside = pane.xy + vec2(0.,side==0 ? .0001 : -.0001);
    if(incidence <= 0. || blocked(origin.xy,inside)
       || boxBlocked(origin,pane)) return 0.;
    return incidence;
}
vec3 illuminate(){
    vec3 V = normalize(vec3(eye,.5)-world);
    vec3 N = normalize(cross(dFdx(world), dFdy(world)));
    if(dot(N,V)<0.) N = -N;
    vec3 delta = light.xyz-world;
    float distance2 = max(dot(delta,delta),.0001);
    vec3 L = delta*inversesqrt(distance2);
    float nl = max(dot(N,L),0.);
    // Afasta o início da face para evitar sombra da própria parede.
    vec3 origin = world+.0001*N;
    if(nl>0. && (blocked(origin.xy,light.xy) || boxBlocked(origin,light.xyz))) nl = 0.;
    vec3 base = pow(rgb,vec3(2.2));
    vec3 response = base/3.141593;
    if(effects.x>0. && nl>0.){
        // Cook-Torrance, distribuição GGX e Fresnel de Schlick.
        vec3 H = normalize(V+L);
        float nv = max(dot(N,V),.001);
        float nh = clamp(dot(N,H),0.,1.);
        float r = clamp(material.x,.12,1.);
        float m = clamp(material.y,0.,1.);
        float a2 = r*r*r*r;
        float d = nh*nh*(a2-1.)+1.;
        float D = a2/(3.141593*d*d);
        float k = (r+1.)*(r+1.)*.125;
        float visibility = .25/(mix(nv,1.,k)*mix(nl,1.,k));
        vec3 F0 = mix(vec3(.04),base,m);
        vec3 F = F0+(1.-F0)*pow(1.-clamp(dot(V,H),0.,1.),5.);
        response = (1.-F)*(1.-m)*response + D*visibility*F;
    }
    vec3 linearRGB = .62*base + response*nl*light.w/(.35+distance2);
    linearRGB += windowLight(origin,N)*base*vec3(2.34,1.34,.68);
    return pow(linearRGB/(1.+linearRGB),vec3(1./2.2));
}
void main(){
    vec3 shade = rgb;
    if(light.w>0. && material.x>=0.) shade = illuminate();
    if(effects.y>0. && world.z < .00015){
        vec2 mirror = world.xy + (world.xy-eye)*2.0;
        vec2 d = abs(fract(mirror)-.5);
        float lamp = 1.0-mod(dot(floor(mirror),vec2(1)),2.0);
        float glow = 1.0-smoothstep(.13,.46,max(d.x,d.y));
        if(glow*lamp>0. && !blocked(world.xy,mirror))
            shade += vec3(.13,.19,.21)*glow*lamp;
    }
    pixel = vec4(shade,1);
}
"""


def mesh_buffers(faces, materials=None):
    """Agrupa vértices por material sem reordenar os triângulos."""
    materials = materials or {}
    vertices = array("f")
    indices = array("I")
    palette = {}
    groups = {}
    count = 0
    for points, color in faces:
        if len(points) < 3:
            continue
        group = palette.get(color)
        if group is None:
            rgb = bytes.fromhex(color[1:])
            surface = materials.get(color, (.65, 0.))
            attributes = (*(v/255 for v in rgb), *surface)
            # Compare exatamente os atributos float32 enviados ao shader.
            signature = array("f", attributes).tobytes()
            group = groups.setdefault(signature, (attributes, {}))
            palette[color] = group
        attributes, lookup = group
        face = []
        for point in points:
            key = tuple(point)
            index = lookup.get(key)
            if index is None:
                index = count
                count += 1
                lookup[key] = index
                vertices.extend((*key, *attributes))
            face.append(index)
        for i in range(2, len(face)):
            indices.extend((face[0], face[i-1], face[i]))
    if count == len(indices):
        return vertices, None
    if count <= 65536:
        indices = array("H", indices)
    if len(indices)*indices.itemsize >= (len(indices)-count)*32:
        expanded = array("f")
        for index in indices:
            expanded.extend(vertices[index*8:index*8+8])
        return expanded, None
    return vertices, indices


def _mesh_blocks(data, indices, block_size=3*96):
    """Limites em coordenadas de mundo, na ordem original dos triângulos."""
    order = range(len(data)//8) if indices is None else indices
    if len(order) <= block_size:
        return
    for start in range(0, len(order), block_size):
        block = order[start:start+block_size]
        axes = list(zip(*(data[i*8:i*8+3] for i in block)))
        yield (start, len(block), *(min(axis) for axis in axes),
               *(max(axis) for axis in axes))


def _visible_ranges(blocks, eye, rotation, scale):
    """Testa o extremo de cada caixa contra os planos do shader VERTEX."""
    ex, ey = eye
    ca, sa, cp, sp = rotation
    sx, sy = scale
    dx, dy = ca*cp, sa*cp
    ux, uy = -ca*sp*sy, -sa*sp*sy
    # Margem para o arredondamento float32, inclusive no plano distante.
    planes = (
        (dx, dy, sp, -.02999),
        (-dx, -dy, -sp, 60.05),
        (dx-sa*sx, dy+ca*sx, sp, 0),
        (dx+sa*sx, dy-ca*sx, sp, 0),
        (dx+ux, dy+uy, sp+cp*sy, 0),
        (dx-ux, dy-uy, sp-cp*sy, 0),
    )
    first = count = 0
    for start, length, x0, y0, z0, x1, y1, z1 in blocks:
        x0, x1 = x0-ex, x1-ex
        y0, y1 = y0-ey, y1-ey
        z0, z1 = z0-.5, z1-.5
        eps = 2e-6*(1+max(sx, sy))*max(1, abs(x0), abs(x1), abs(y0),
                                        abs(y1), abs(z0), abs(z1))
        for a, b, d, offset in planes:
            if (a*(x1 if a >= 0 else x0) + b*(y1 if b >= 0 else y0)
                    + d*(z1 if d >= 0 else z0) + offset < -eps):
                if count:
                    yield first, count
                    count = 0
                break
        else:
            if not count:
                first = start
            count += length
    if count:
        yield first, count


@dataclass(frozen=True)
class MeshInstance:
    """Escala local, rotações X, Y e Z em radianos e translação mundial."""
    translation: tuple = (0, 0, 0)
    rotation: tuple = (0, 0, 0)
    scale: tuple = (1, 1, 1)

    def rows(self):
        x, y, z = self.translation
        a, b, d = self.rotation
        sx, sy, sz = self.scale
        if not all(map(isfinite, (x, y, z, a, b, d, sx, sy, sz))):
            raise ValueError("Transformação não finita")
        ca, cb, cd = cos(a), cos(b), cos(d)
        sa, sb, sd = sin(a), sin(b), sin(d)
        return (
            cd*cb*sx, (cd*sb*sa-sd*ca)*sy, (cd*sb*ca+sd*sa)*sz, x,
            sd*cb*sx, (sd*sb*sa+cd*ca)*sy, (sd*sb*ca-cd*sa)*sz, y,
            -sb*sx, cb*sa*sy, cb*ca*sz, z,
        )


def _mesh_bounds(vertices):
    if not vertices:
        return ()
    axes = [vertices[i::8] for i in range(3)]
    return tuple((min(axis), max(axis)) for axis in axes)


def _affine_data(instances, vertices=None, *, bounds=None):
    values = array("f")
    for item in instances:
        transform = item if isinstance(item, MeshInstance) else MeshInstance(item)
        values.extend(transform.rows())
    if not all(map(isfinite, values)):
        raise ValueError("Transformação fora do intervalo float32")
    if bounds is None:
        bounds = _mesh_bounds(vertices)
    if not bounds or not values:
        return values, ()
    boxes = []
    for start in range(0, len(values), 12):
        lower, upper = [], []
        for row in range(start, start+12, 4):
            lo = hi = values[row+3]
            magnitude = abs(lo)
            for k, (left, right) in enumerate(bounds):
                factor = values[row+k]
                a, b = left*factor, right*factor
                lo += min(a, b)
                hi += max(a, b)
                magnitude += max(abs(a), abs(b))
            # Inclui o erro do produto escalar float32 mesmo com cancelamento.
            lower.append(lo - 5e-7*magnitude)
            upper.append(hi + 5e-7*magnitude)
        boxes.append((start, 12, *lower, *upper))
    return values, tuple(boxes)


def _instance_data(instances, vertices=None, *, bounds=None):
    offsets = array("f")
    for item in instances:
        if isinstance(item, MeshInstance):
            raise ValueError("Inicie a sessão com MeshInstance para usar matrizes")
        x, y, z = item
        offsets.extend((x, y, z))
    if not all(map(isfinite, offsets)):
        raise ValueError("Translações devem ser finitas em float32")
    if bounds is None:
        bounds = _mesh_bounds(vertices)
    if not bounds or not offsets:
        return offsets, ()
    bounds = tuple(v for side in zip(*bounds) for v in side)
    boxes = tuple((i, 3, *(F(v + offsets[i+j%3]).value for j, v in enumerate(bounds)))
                  for i in range(0, len(offsets), 3))
    return offsets, boxes


class MeshRenderer(Renderer):
    def __init__(self, bind, faces, size, materials=None, *, instances=None):
        self.bind = bind
        self.size = size
        bits = I()
        bind("glGetIntegerv", None, U, P)(0x0D56, c.byref(bits))
        if bits.value < 24:
            raise RuntimeError("Buffer de profundidade insuficiente")
        self.instanced = instances is not None
        if self.instanced:
            instances = tuple(instances)
        affine = self.instanced and any(isinstance(i, MeshInstance) for i in instances)
        self.instance_stride = 12 if affine else 3
        vertex = VERTEX.replace("\n", "\n#define AFFINE\n", 1) if affine else VERTEX
        program = self.compile_program(vertex, FRAGMENT)
        location = bind("glGetUniformLocation", I, U, S)
        self.light = location(program, b"light")
        self.grid_size = location(program, b"gridSize")
        self.walls = location(program, b"walls[0]")
        self.windows = location(program, b"windows[0]")
        self.window_slope = location(program, b"windowSlope")
        self.box_count = location(program, b"boxCount")
        self.bounds = location(program, b"bounds[0]")
        self.upload_bounds = bind("glUniform3fv", None, I, I, P)
        self.set_count = bind("glUniform1i", None, I, I)
        self._boxes = ()
        self._windows = (0, 0)
        self.upload_rows = bind("glUniform1uiv", None, I, I, P)
        self._grid = None
        self.effects = location(program, b"effects")
        self.eye, self.rotation, self.scale = (
            location(program, name) for name in (b"eye", b"rotation", b"scale"))
        data, indices = mesh_buffers(faces, materials)
        if self.instanced:
            self._bounds = _mesh_bounds(data)
            self._pack = _affine_data if affine else _instance_data
            self.set_instances(instances)
        else:
            self.blocks = tuple(_mesh_blocks(data, indices))
        self._last_view = None
        self.index_bytes = indices.itemsize if indices is not None else 0
        vao = U()
        bind("glGenVertexArrays", None, I, P)(1, c.byref(vao))
        bind("glBindVertexArray", None, U)(vao)
        def upload(target, values):
            buffer = U()
            bind("glGenBuffers", None, I, P)(1, c.byref(buffer))
            bind("glBindBuffer", None, U, U)(target, buffer)
            address, length = values.buffer_info()
            bind("glBufferData", None, U, c.c_ssize_t, P, U)(
                target, length*values.itemsize, address, 0x88E4)

        upload(0x8892, data)
        if indices is None:
            self.count = len(data)//8
            self.render = bind("glDrawArrays", None, U, I, I)
            self.draw_args = (4, 0, self.count)
        else:
            upload(0x8893, indices)
            self.count = len(indices)
            self.render = bind("glDrawElements", None, U, I, U, P)
            self.draw_args = (4, self.count, 0x1403 if indices.itemsize == 2 else 0x1405, None)
        for index in (0, 1, 2):
            bind("glEnableVertexAttribArray", None, U)(index)
            bind("glVertexAttribPointer", None, U, I, U, c.c_ubyte, I, P)(
                index, 2 if index == 2 else 3, 0x1406, 0, 32, index*12)
        if self.instanced:
            if self.index_bytes:
                self.render = bind("glDrawElementsInstanced", None, U, I, U, P, I)
            else:
                self.render = bind("glDrawArraysInstanced", None, U, I, I, I)
            self.offset_buffer = U()
            bind("glGenBuffers", None, I, P)(1, c.byref(self.offset_buffer))
            self.bind_buffer = bind("glBindBuffer", None, U, U)
            self.buffer_data = bind("glBufferData", None, U, c.c_ssize_t, P, U)
            self.buffer_sub_data = bind("glBufferSubData", None, U, c.c_ssize_t, c.c_ssize_t, P)
            self._upload_instances(self.offsets)
            for row in range(3 if affine else 1):
                bind("glEnableVertexAttribArray", None, U)(3+row)
                bind("glVertexAttribPointer", None, U, I, U, c.c_ubyte, I, P)(
                    3+row, 4 if affine else 3, 0x1406, 0, self.instance_stride*4, row*16)
                bind("glVertexAttribDivisor", None, U, U)(3+row, 1)
        else:
            bind("glVertexAttrib3f", None, U, F, F, F)(3, 0, 0, 0)
        bind("glEnable", None, U)(0x0B71)
        bind("glDepthFunc", None, U)(0x0203)
        self.color_mask = bind("glColorMask", None, *([c.c_ubyte] * 4))
        self.viewport = bind("glViewport", None, I, I, I, I)
        self.pair = bind("glUniform2f", None, I, F, F)
        self.quad = bind("glUniform4f", None, I, F, F, F, F)
        self.clear = bind("glClear", None, U)
        self.error = bind("glGetError", U)
        self._multi_draw = self._bind_multi_draw()
        self._command_ranges = None

    def _bind_multi_draw(self):
        get = self.bind("glGetIntegerv", None, U, P)
        major, minor = I(), I()
        get(0x821B, c.byref(major))
        get(0x821C, c.byref(minor))
        if (major.value, minor.value) < (4, 3):
            return None
        try:
            if self.index_bytes:
                draw = self.bind("glMultiDrawElementsIndirect", None, U, U, P, I, I)
            else:
                draw = self.bind("glMultiDrawArraysIndirect", None, U, P, I, I)
        except RuntimeError:
            return None
        self._commands = U()
        self.bind("glGenBuffers", None, I, P)(1, c.byref(self._commands))
        self.bind_buffer = self.bind("glBindBuffer", None, U, U)
        self.buffer_data = self.bind("glBufferData", None, U, c.c_ssize_t, P, U)
        return draw

    def _draw_ranges(self):
        target = 0x8F3F  # GL_DRAW_INDIRECT_BUFFER
        self.bind_buffer(target, self._commands)
        if self._ranges != self._command_ranges:
            commands = array("I")
            total = 0
            for start, length in self._ranges:
                if self.instanced:
                    first, count = 0, self.count
                    base, copies = start//self.instance_stride, length//self.instance_stride
                else:
                    first, count = start, length
                    base, copies = 0, 1
                # firstIndex é medido em índices. Apenas Elements inclui baseVertex.
                commands.extend((count, copies, first))
                if self.index_bytes:
                    commands.append(0)
                commands.append(base)
                total += count*copies
            address, length = commands.buffer_info()
            self.buffer_data(target, length*commands.itemsize, address, 0x88E8)
            self._command_ranges = self._ranges
            self._command_total = total
        error = self.error()
        if error:
            raise RuntimeError(f"OpenGL antes do desenho indireto: erro {error:#x}")
        self.submitted = self._command_total
        if self.index_bytes:
            self._multi_draw(4, self.draw_args[2], None, len(self._ranges), 20)
        else:
            self._multi_draw(4, None, len(self._ranges), 16)
        error = self.error()
        if error == 0x0502:
            # O driver recusou o desenho indireto. Reutilize as faixas na CPU.
            self._multi_draw = None
            if self.instanced:
                self._visible = self._compact_instances()
            return False
        if error:
            raise RuntimeError(f"OpenGL indireto: erro {error:#x}")
        return True

    def _compact_instances(self):
        visible = array("f")
        for start, count in self._ranges:
            visible.extend(self.offsets[start:start+count])
        return visible

    def _ensure_instances(self, offsets):
        if offsets is not self._uploaded:
            if offsets == self._uploaded:
                self._uploaded = offsets
            else:
                self._upload_instances(offsets)

    def set_instances(self, instances):
        """Substitui o lote inteiro, mantendo o formato definido na criação."""
        if not self.instanced:
            raise ValueError("Sessão sem instâncias")
        values, boxes = self._pack(instances, bounds=self._bounds)
        self.offsets = values
        self.blocks = list(boxes)
        self._last_view = None
        self._visible = None

    def update_instances(self, start, instances):
        """Atualiza cópias consecutivas a partir do índice start, sem redimensionar."""
        if not self.instanced:
            raise ValueError("Sessão sem instâncias")
        first = start * self.instance_stride
        if start < 0 or first > len(self.offsets):
            raise IndexError("Índice de instância inválido")
        values, boxes = self._pack(instances, bounds=self._bounds)
        end = first + len(values)
        if end > len(self.offsets):
            raise IndexError("Atualização excede o lote")
        if self.offsets[first:end] == values:
            return
        self.blocks[start:start+len(boxes)] = [
            (first + offset, *box) for offset, *box in boxes
        ]
        self.offsets[first:end] = values
        self._last_view = None
        if self._uploaded is self.offsets:
            self.bind_buffer(0x8892, self.offset_buffer)
            address, length = values.buffer_info()
            self.buffer_sub_data(0x8892, first*values.itemsize, length*values.itemsize, address)

    def _upload_instances(self, offsets):
        self.bind_buffer(0x8892, self.offset_buffer)
        address, length = offsets.buffer_info()
        self.buffer_data(0x8892, length*offsets.itemsize, address, 0x88E8)
        self._uploaded = offsets

    def pixels(self, camera, *, light=None, pbr=False, reflections=True, bgra=False,
               culling=False, wall_grid=None, window_masks=(0, 0), shadow_boxes=(),
               window_slope=(.13, 1.), depth_prepass=False):
        """Grade até 32 × 32. Cada bit das máscaras norte/sul indica uma janela por coluna."""
        if shadow_boxes != self._boxes:
            boxes = tuple(tuple(box) for box in shadow_boxes)
            if len(boxes) > 8 or any(
                len(box) != 6 or not all(map(isfinite, box))
                or any(box[i] >= box[i+3] for i in range(3)) for box in boxes
            ):
                raise ValueError("Use até 8 caixas com limites mínimos e máximos válidos")
            if boxes:
                data = (F * (6*len(boxes)))(*(v for box in boxes for v in box))
                self.upload_bounds(self.bounds, 2*len(boxes), data)
            self.set_count(self.box_count, len(boxes))
            self._boxes = boxes
        if window_masks != self._windows:
            north, south = window_masks
            self.upload_rows(self.windows, 2, (U * 2)(north, south))
            self._windows = (north, south)
        if wall_grid is not self._grid:
            rows = tuple(wall_grid or ())
            width = len(rows[0]) if rows else 0
            if len(rows)>32 or width>32 or any(not row or len(row)!=width for row in rows):
                raise ValueError("Grade de paredes inválida (máximo 32 × 32)")
            if rows:
                masks = (sum(1 << x for x, tile in enumerate(row) if tile != ".")
                         for row in rows)
                self.upload_rows(self.walls, len(rows), (U * len(rows))(*masks))
            self.pair(self.grid_size, width, len(rows))
            self._grid = rows if rows else None
        w, h = self.size
        focal = 1.3*max(w, h)
        self.viewport(0, 0, w, h)
        self.clear(0x4100)
        scale = (focal/w, focal/h)
        eye = (camera.x, camera.y)
        self.pair(self.scale, *scale)
        self.pair(self.eye, *eye)
        self.pair(self.effects, pbr, reflections)
        self.pair(self.window_slope, *window_slope)
        self.quad(self.light, *(light if light is not None else (0, 0, 0, 0)))
        rotation = (cos(camera.angle), sin(camera.angle), cos(camera.pitch), sin(camera.pitch))
        self.quad(self.rotation, *rotation)
        if culling and self.blocks:
            view = (eye, rotation, scale)
            if view != self._last_view:
                gpu_eye = tuple(F(value).value for value in eye)
                self._ranges = tuple(_visible_ranges(self.blocks, gpu_eye, rotation, scale))
                self._last_view = view
                if self.instanced:
                    if self._multi_draw or self._ranges == ((0, len(self.offsets)),):
                        self._visible = self.offsets
                    else:
                        self._visible = self._compact_instances()
        filtered = culling and self.blocks
        if filtered and self._ranges and self._multi_draw:
            indirect = len(self._ranges) > 1
            if self.instanced:
                self._ensure_instances(self.offsets)
                indirect = self._ranges != ((0, len(self.offsets)),)
            if indirect and self._draw_ranges():
                return self.read(w, h, bgra=bgra)
        if filtered and not self._ranges:
            self.submitted = 0
        elif self.instanced:
            offsets = self._visible if filtered else self.offsets
            copies = len(offsets)//self.instance_stride
            self.submitted = copies*self.count
            if self.submitted:
                self._ensure_instances(offsets)
                self.render(*self.draw_args, copies)
        elif culling and self.blocks:
            self.submitted = 0
            for start, count in self._ranges:
                if self.index_bytes:
                    self.render(4, count, self.draw_args[2], start*self.index_bytes)
                else:
                    self.render(4, start, count)
                self.submitted += count
        else:
            # Com LEQUAL, a segunda passagem preserva a ordem das faces coplanares.
            if depth_prepass:
                self.color_mask(0, 0, 0, 0)
                try:
                    self.render(*self.draw_args)
                finally:
                    self.color_mask(1, 1, 1, 1)
            self.render(*self.draw_args)
            self.submitted = self.count * (2 if depth_prepass else 1)
        return self.read(w, h, bgra=bgra)


def mesh_session(faces, size, callback, *, materials=None, instances=None):
    """Executa callback(renderer) com contexto corrente.

    instances aceita translações XYZ e MeshInstance. Inclua (0, 0, 0) para desenhar
    a original. Com instâncias, culling=True descarta cópias inteiras.
    """
    if sys.platform == "win32":
        from .wgl import run
    elif sys.platform.startswith("linux"):
        from .glx import run
    else:
        raise RuntimeError("OpenGL requer WGL ou GLX")
    view = SimpleNamespace(width=size[0], height=size[1])
    return run(view, "PyMTiger", lambda bind: MeshRenderer(
                   bind, faces, size, materials, instances=instances),
               True, session=callback)
