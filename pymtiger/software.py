"""Traçado de raios em CPU com a mesma geometria e convenções do shader."""
from math import cos, sin, sqrt, pi

EPS = .0003
RGB = range(3)


def dot(a, b):
    return a[0]*b[0] + a[1]*b[1] + a[2]*b[2]


def cross(a, b):
    x, y, z = a
    i, j, k = b
    return y*k-z*j, z*i-x*k, x*j-y*i


def advance(a, b, t):
    return a[0]+t*b[0], a[1]+t*b[1], a[2]+t*b[2]


def unit(v):
    length = sqrt(dot(v, v)) or 1
    return v[0]/length, v[1]/length, v[2]/length


def sky(d):
    t = (.5*d[1]+.5)**2
    return .018+.482*t, .028+.692*t, .056+.944*t


def intersects(bounds, o, d, limit):
    """Descarta a malha inteira se o raio não atravessa a caixa delimitadora."""
    near = EPS
    for i, (low, high) in enumerate(bounds):
        if not d[i]:
            if not low <= o[i] <= high:
                return False
            continue
        a, b = (low-o[i])/d[i], (high-o[i])/d[i]
        if a > b:
            a, b = b, a
        if a > near:
            near = a
        if b < limit:
            limit = b
        if near > limit:
            return False
    return True


def _mesh_tree(meshes):
    """Flat BVH. A miss skips all descendants without recursion per ray."""
    nodes = []

    def build(items):
        if len(items) == 1:
            mat, bounds, triangles = items[0]
            nodes.append((bounds, len(nodes)+1, mat, triangles))
            return
        bounds = [(min(b[i][0] for _, b, _ in items),
                   max(b[i][1] for _, b, _ in items)) for i in RGB]
        axis = max(RGB, key=lambda i: bounds[i][1]-bounds[i][0])
        # Separate broad surfaces (floor, walls) from clusters of small props.
        span = bounds[axis][1]-bounds[axis][0]
        broad = [item for item in items
                 if item[1][axis][1]-item[1][axis][0] > .7*span]
        if 0 < len(broad) < len(items)//2:
            items.sort(key=lambda item: item[1][axis][0]-item[1][axis][1])
            middle = len(broad)
        else:
            items.sort(key=lambda item: sum(item[1][axis]))
            middle = len(items)//2
        index = len(nodes)
        nodes.append(None)
        build(items[:middle])
        build(items[middle:])
        nodes[index] = (bounds, len(nodes), None, None)

    if meshes:
        build(meshes[:])
    return nodes


def _surface(m):
    """Coeficientes independentes do raio e da posição das luzes."""
    base = m[4:7]
    metal, rough, transmission, ior, mirror = m[7:12]
    rough = max(.045, rough)
    f = ((ior-1)/(ior+1))**2
    f0 = tuple(f*(1-metal)+c*metal for c in base)
    diffuse = tuple(c*(1-metal)*(1-transmission) for c in base)
    a2 = rough**4
    return (base, f0, diffuse, transmission*(1-metal), ior, mirror*(1-metal),
            1-rough*rough, a2-1, m[14]*a2, (rough+1)**2/8)


class SoftwareRenderer:
    def __init__(self, cfg):
        self.cfg = cfg
        rows = cfg["rows"]
        count = cfg["models"]
        offset = count + cfg["lights"]
        self.lights = rows[count:offset]
        self._surfaces = {id(m): _surface(m) for m in rows[:count]}
        self._opaque = all(not m[9] or m[7] == 1 for m in rows[:count])
        self.spheres = []
        self.meshes = []
        for m in rows[:count]:
            if m[3] > 0:
                self.spheres.append((m, m[:3], m[3]**2))
                continue
            mesh = rows[offset+m[12]:offset+m[13]]
            if not mesh:
                continue
            triangles = []
            for rank, row in enumerate(mesh, m[12]):
                a = row[:3]
                e = advance(row[4:7], a, -1)
                f = advance(row[8:11], a, -1)
                triangles.append((a, e, f, unit(cross(e, f)), rank))
            self._partition(m, mesh, triangles)
        self.nodes = _mesh_tree(self.meshes)

    def _partition(self, material, mesh, triangles):
        axes = ([v for row in mesh for v in row[i:12:4]] for i in RGB)
        bounds = [(min(axis)-EPS, max(axis)+EPS) for axis in axes]
        if len(mesh) <= 4:
            self.meshes.append((material, bounds, triangles))
            return
        axis = max(RGB, key=lambda i: bounds[i][1]-bounds[i][0])
        order = sorted(range(len(mesh)), key=lambda j: sum(mesh[j][axis:12:4]))
        mid = len(order)//2
        for group in (order[:mid], order[mid:]):
            self._partition(material, [mesh[j] for j in group], [triangles[j] for j in group])

    def hit(self, o, d, limit=1e15, *, shadow=False):
        nearest = None
        # Com vidro, a transmissão depende do bloqueador mais próximo.
        any_hit = shadow and self._opaque
        ox, oy, oz = o
        dx, dy, dz = d
        for mat, center, radius2 in self.spheres:
            x, y, z = ox-center[0], oy-center[1], oz-center[2]
            b = x*dx + y*dy + z*dz
            delta = b*b-(x*x + y*y + z*z)+radius2
            if delta < 0:
                continue
            root = sqrt(delta)
            t = -b-root
            if t < EPS:
                t = -b+root
            if EPS < t < limit:
                if any_hit:
                    return mat, t, None
                limit = t
                nearest = mat, t, None if shadow else unit((x+t*dx, y+t*dy, z+t*dz))
        if not self.nodes:
            return nearest
        if dx and dy and dz:
            ix, iy, iz = 1/dx, 1/dy, 1/dz
            sx, sy, sz = dx < 0, dy < 0, dz < 0
        else:
            ix = None
        best_rank = -1
        index = 0
        nodes = self.nodes
        node_count = len(nodes)
        while index < node_count:
            bounds, skip, mat, triangles = nodes[index]
            if ix is None:
                if not intersects(bounds, o, d, limit):
                    index = skip
                    continue
            else:
                # Slab test with one reciprocal per axis per ray.
                x, y, z = bounds
                near, far = (x[sx]-ox)*ix, (x[1-sx]-ox)*ix
                if far < EPS or near > limit:
                    index = skip
                    continue
                a, b = (y[sy]-oy)*iy, (y[1-sy]-oy)*iy
                if a > near:
                    near = a
                if b < far:
                    far = b
                if far < EPS or near > limit or near > far:
                    index = skip
                    continue
                a, b = (z[sz]-oz)*iz, (z[1-sz]-oz)*iz
                if b < EPS or a > limit or a > far or b < near:
                    index = skip
                    continue
            index += 1
            if mat is None:
                continue
            # Möller-Trumbore em escalares para evitar vetores temporários por teste.
            for (ax, ay, az), (ex, ey, ez), (fx, fy, fz), normal, rank in triangles:
                px, py, pz = dy*fz-dz*fy, dz*fx-dx*fz, dx*fy-dy*fx
                det = ex*px + ey*py + ez*pz
                if abs(det) < 1e-8:
                    continue
                qx, qy, qz = ox-ax, oy-ay, oz-az
                u = (qx*px + qy*py + qz*pz)/det
                if not 0 <= u <= 1:
                    continue
                rx, ry, rz = qy*ez-qz*ey, qz*ex-qx*ez, qx*ey-qy*ex
                v = (dx*rx + dy*ry + dz*rz)/det
                if v < 0 or u+v > 1:
                    continue
                t = (fx*rx + fy*ry + fz*rz)/det
                # Preserve the original face order for coincident surfaces.
                if t > EPS and (t < limit or (t == limit and rank < best_rank)):
                    if any_hit:
                        return mat, t, None
                    best_rank = rank
                    limit = t
                    nearest = mat, t, normal
        return nearest

    def trace(self, o, d, lights, preview=False):
        result = [0., 0., 0.]
        weight = [1., 1., 1.]
        bounces = self.cfg["bounces"]
        if preview:
            bounces = min(1, bounces)
        for _ in range(bounces + 1):
            hit = self.hit(o, d)
            if not hit:
                break
            m, t, n = hit
            p = advance(o, d, t)
            cosine = -dot(n, d)
            entering = cosine > 0
            if not entering:
                n = -n[0], -n[1], -n[2]
                cosine = -cosine
            (base, f0, diffuse, trans, ior, mix, gloss,
             a2_minus_one, numerator, k) = self._surfaces[id(m)]
            nv = max(.0001, cosine)
            geometry_v = nv*(1-k)+k
            shadow_origin = advance(p, n, EPS) if self.cfg["shadows"] else None
            for i in RGB:
                result[i] += weight[i]*.055*diffuse[i]
            for light in lights:
                x, y, z = light[0]-p[0], light[1]-p[1], light[2]-p[2]
                dist = max(EPS, sqrt(x*x+y*y+z*z))
                l = x/dist, y/dist, z/dist
                nl = dot(n, l)
                if nl <= 0:
                    continue
                power = light[3]*nl/(dist*dist)
                if shadow_origin is not None:
                    blocker = self.hit(shadow_origin, l, dist-EPS, shadow=True)
                    if blocker:
                        power *= blocker[0][9]*(1-blocker[0][7])
                        if not power:
                            continue
                # GGX e geometria de Smith com os fatores nl e nv cancelados.
                h = unit(advance(l, d, -1))
                den = max(0, dot(n, h))**2*a2_minus_one+1
                spec = numerator/(4*pi*den*den*(nl*(1-k)+k)*geometry_v)
                falloff = min(1, max(0, 1-dot(h, l)))**5
                for i in RGB:
                    fresnel = f0[i]+(1-f0[i])*falloff
                    brdf = (1-fresnel)*diffuse[i]/pi + spec*fresnel
                    result[i] += weight[i]*power*light[4+i]*brdf

            reflected = advance(d, n, 2*cosine)
            falloff = (1-nv)**5
            if trans:
                eta = 1/ior if entering else ior
                discriminant = 1-eta*eta*(1-cosine*cosine)
            if trans and discriminant >= 0:
                ambient = sky(reflected)
                for i in RGB:
                    fresnel = f0[i]+(1-f0[i])*falloff
                    result[i] += weight[i]*fresnel*ambient[i]
                    weight[i] *= (1-fresnel)*trans*(base[i] if entering else 1)
                d = advance((d[0]*eta, d[1]*eta, d[2]*eta), n, eta*cosine-sqrt(discriminant))
            else:
                if not trans:
                    for i in RGB:
                        fresnel = f0[i]+(1-f0[i])*falloff
                        weight[i] *= (fresnel*(1-mix)+base[i]*mix)*gloss
                d = reflected
            if max(weight) < .002:
                return result
            d = unit(d)
            o = advance(p, d, 2*EPS)
        ambient = sky(d)
        return [result[i]+weight[i]*ambient[i] for i in RGB]

    def render(self, width, height, phase=0.):
        """RGBA de baixo para cima, igual a glReadPixels."""
        return b"".join(self.scanlines(width, height, phase))

    def scanlines(self, width, height, phase=0., *, preview=False):
        cfg = self.cfg
        cy, sy = cos(cfg["yaw"]), sin(cfg["yaw"])
        cp, sp = cos(cfg["pitch"]), sin(cfg["pitch"])

        def rotate(x, y, z):
            y, z = cp*y+sp*z, cp*z-sp*y
            return cy*x-sy*z, y, sy*x+cy*z

        lights = self.lights.copy()
        if lights:
            x, y, z, *rest = lights[0]
            lights[0] = [cos(phase)*x-sin(phase)*z, y, sin(phase)*x+cos(phase)*z, *rest]
        origin = cfg.get("eye") or rotate(0, 0, cfg["distance"])
        focal = cfg.get("focal", 2.25)
        for y in range(height):
            data = bytearray()
            v = (2*y+1-height)/height
            for x in range(width):
                d = unit(rotate((2*x+1-width)/height, v, -focal))
                color = self.trace(origin, d, lights, preview)
                data.extend(round(255*(c/(1+c))**(1/2.2)) for c in color)
                data.append(255)
            yield bytes(data)

