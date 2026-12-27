from math import isfinite, radians
from re import fullmatch

from .effects import Material3D
from .scene import Light3D, _normal, _rotate, _scale, _vector


def _rgb(color):
    if not fullmatch("#[0-9a-fA-F]{6}", color):
        raise ValueError("Cor exige #RRGGBB")
    return [(c/255)**2.2 for c in bytes.fromhex(color[1:])]


def _triangulate(vertices, face):
    """Triangula uma face plana simples, preservando o sentido da normal."""
    if len(face) == 3:
        yield face
        return

    # Projete no plano de maior área antes das transformações do modelo.
    normal = _normal([vertices[i] for i in face])
    axis = max(range(3), key=lambda k: abs(normal[k]))
    u, v = (axis + 1) % 3, (axis + 2) % 3
    sign = 1 if normal[axis] >= 0 else -1

    def turn(a, b, c):
        p, q, r = vertices[a], vertices[b], vertices[c]
        return sign * ((q[u]-p[u]) * (r[v]-p[v]) - (q[v]-p[v]) * (r[u]-p[u]))

    # Mantenha a ordem original do leque para faces convexas.
    if all(turn(face[i-2], face[i-1], c) >= 0 for i, c in enumerate(face)):
        for i in range(2, len(face)):
            yield face[0], face[i-1], face[i]
        return

    ring = [k for i, k in enumerate(face) if vertices[k] != vertices[face[i-1]]]
    while len(ring) > 3:
        for i, b in enumerate(ring):
            a, c = ring[i-1], ring[(i+1) % len(ring)]
            if turn(a, b, c) <= 0:
                continue
            # Uma orelha não pode conter outro vértice, nem na diagonal.
            if any(turn(a, b, p) >= 0 and turn(b, c, p) >= 0 and turn(c, a, p) >= 0
                   for p in ring if p not in (a, b, c)):
                continue
            yield a, b, c
            del ring[i]
            break
        else:
            raise ValueError("Não foi possível triangular a face. Use um polígono plano simples.")
    yield tuple(ring)


def _topology(mesh):
    """Local indices and shared edge flags, independent of model transforms."""
    vertex_ids = {}
    ids = [vertex_ids.setdefault(point, index) for index, point in enumerate(mesh.vertices)]
    edges = {}
    triangles = []
    for face in mesh.faces:
        for i, j, k in _triangulate(mesh.vertices, face):
            triangle = [i, j, k, 0]
            triangles.append(triangle)
            # Bits correspond to zero u, v and 1-u-v, respectively.
            for x, y, bit in ((i, k, 1), (i, j, 2), (j, k, 4)):
                x, y = ids[x], ids[y]
                key = (x, y) if x < y else (y, x)
                if key in edges:
                    other, other_bit = edges[key]
                    other[3] |= other_bit
                    triangle[3] |= bit
                else:
                    edges[key] = triangle, bit
    return tuple(map(tuple, triangles))


_GROUP_SIZE = 6


def _store_box(row, points):
    for axis, values in enumerate(zip(*points)):
        row[axis*4+3] = min(values)
        row[12+axis] = max(values)


def _store_bvh(rows, start, stride):
    """Store a full binary tree in preorder without moving triangle vertices."""
    leaves = (len(rows) - start + stride - 1) // stride
    # For stride >= 2, the 2*leaves-1 nodes fit in the triangle rows.
    def build(index, begin, count):
        node = rows[index]
        # Low three bits still belong to the triangle's shared edges.
        node[15] |= count << 3
        if count == 1:
            group = rows[begin:begin + stride]
            _store_box(node, (tri[k:k+3] for tri in group for k in (0, 4, 8)))
        else:
            half = count // 2
            left = build(index + 1, begin, half)
            right = build(index + 2 * half, begin + half * stride, count - half)
            for axis in range(3):
                lo, hi = 4 * axis + 3, 12 + axis
                node[lo] = min(left[lo], right[lo])
                node[hi] = max(left[hi], right[hi])
        return node

    build(start, start, leaves)


def _geometry(scene):
    models, triangles = [], []
    for model in scene.models:
        scale = _scale(model.scale)
        rotate = _rotate(model.rotation)
        origin = _vector(model.position)
        mat = model.material or Material3D()
        radius = model.mesh.sphere_radius
        start = len(triangles)
        if radius and len(set(scale)) == 1:
            radius *= scale[0]
        else:
            radius = 0
            points = []
            for point in model.mesh.vertices:
                offset = rotate(tuple(a*b for a, b in zip(point, scale)))
                points.append([a+b for a, b in zip(origin, offset)])
            for i, j, k, edges in model.mesh._optical_triangles:
                triangles.append([*points[i], 0, *points[j], 0, *points[k], 0, 0, 0, 0, edges])
            if 0 < len(triangles) - start <= _GROUP_SIZE:
                _store_box(triangles[start], points)
        group_size = _GROUP_SIZE if len(triangles) - start > _GROUP_SIZE else 0
        if group_size:
            _store_bvh(triangles, start, group_size)
        models.append([*origin, radius, *_rgb(model.color), mat.metallic,
                       mat.roughness, mat.transmission, mat.ior, mat.reflectivity,
                       start, len(triangles), mat.gloss, group_size])
    lights = []
    for light in scene.lights:
        if not isinstance(light, Light3D):
            raise TypeError("Use Light3D")
        lights.append([*light.position, light.intensity, *_rgb(light.color), 0] + [0]*8)
    return models + lights + triangles


def configuration(scene, width, height, bounces, shadows, animate):
    if any(type(v) is not int or not 1 <= v <= 4096 for v in (width, height)):
        raise ValueError("Dimensão entre 1 e 4096")
    if type(bounces) is not int or not 0 <= bounces <= 8:
        raise ValueError("Use de 0 a 8 raios secundários por caminho")
    distance = 5 if scene.distance is None else scene.distance
    if not isfinite(distance) or distance <= 0:
        raise ValueError("Distância inválida")
    rows = _geometry(scene)
    config = dict(rows=rows or [[0]*16], models=len(scene.models), lights=len(scene.lights),
                  yaw=radians(scene.yaw), pitch=radians(scene.pitch), distance=distance,
                  bounces=bounces, shadows=bool(shadows), animate=bool(animate))
    return config


VERTEX = r"""
void main(){
    vec2 p=vec2(gl_VertexID==1?3.0:-1.0,gl_VertexID==2?3.0:-1.0);
    gl_Position=vec4(p,0.,1.);
}"""
FRAGMENT = r"""
precision highp float;
precision highp int;
uniform highp sampler2D scene;
uniform vec3 camera;
uniform vec4 eyeFocal;
uniform float angle;
uniform bool shadows;
uniform bool preview;
out vec4 pixel;
const int objects=${cfg.models}, lights=${cfg.lights};
const float eps=.0003;
// Uma unidade de precisão de float32 em 1 para as coordenadas baricêntricas.
// Na aresta comum, o arredondamento pode excluir o raio dos dois triângulos.
const float edgeEps=1.1920929e-7;
vec4 row(int i,int j){return texelFetch(scene,ivec2(j,i),0);}
mat2 rot(float a){return mat2(cos(a),sin(a),-sin(a),cos(a));}

bool intersectsBox(int index,vec3 o,vec3 inv,float limit){
    vec3 lo=vec3(row(index,0).w,row(index,1).w,row(index,2).w);
    vec3 hi=row(index,3).xyz;
    vec3 aBox=(lo-eps-o)*inv, bBox=(hi+eps-o)*inv;
    vec3 nearBox=min(aBox,bBox), farBox=max(aBox,bBox);
    return max(max(nearBox.x,nearBox.y),max(nearBox.z,eps))<=
           min(min(farBox.x,farBox.y),min(farBox.z,limit));
}

// Distância mais curta, com limite até a fonte nos raios de sombra.
int hit(vec3 o,vec3 d,inout float limit,out vec3 normal){
    int id=-1;
    vec3 inv=1./mix(d,vec3(1e-30),equal(d,vec3(0.)));
    normal=vec3(0);
    for(int i=0;i<objects;i++){
        vec4 ball=row(i,0);
        if(ball.w>0.){
            vec3 q=o-ball.xyz;
            float b=dot(q,d), delta=b*b-dot(q,q)+ball.w*ball.w;
            if(delta<0.) continue;
            float t=-b-sqrt(delta);
            if(t<eps) t=-b+sqrt(delta);
            if(t>eps && t<limit){
                limit=t;
                normal=normalize(q+t*d);
                id=i;
            }
        }else{
            ivec2 bounds=ivec2(row(i,3).xy)+objects+lights;
            if(bounds.x>=bounds.y) continue;
            if(!intersectsBox(bounds.x,o,inv,limit)) continue;
            int stride=int(row(i,3).w);
            int node=bounds.x+1;
            int base=bounds.x;
            while(base<bounds.y){
                if(stride>0){
                    int leaves=int(row(node,3).w)>>3;
                    if(!intersectsBox(node,o,inv,limit)){
                        // Skip the entire subtree, including its triangle range.
                        node+=2*leaves-1;
                        base+=leaves*stride;
                        continue;
                    }
                    node++;
                    if(leaves>1) continue;
                }
                int endGroup=stride>0 ? min(base+stride,bounds.y) : bounds.y;
                for(int j=base;j<endGroup;j++){
                    vec3 a=row(j,0).xyz, e=row(j,1).xyz-a, f=row(j,2).xyz-a;
                    vec3 p=cross(d,f), q=o-a, r=cross(q,e);
                    float det=dot(e,p);
                    if(abs(det)<1e-8) continue;
                    float u=dot(q,p)/det,v=dot(d,r)/det,t=dot(f,r)/det;
                    if(!(u>=-edgeEps && v>=-edgeEps && u+v<=1.+edgeEps && t>eps && t<limit)) continue;
                    // Na borda livre, preserve frestas menores que a tolerância.
                    if(u<0. || v<0. || u+v>1.){
                        int edges=int(row(j,3).w);
                        if((u<0. && (edges & 1)==0) || (v<0. && (edges & 2)==0) ||
                           (u+v>1. && (edges & 4)==0)) continue;
                    }
                    limit=t;
                    normal=normalize(cross(e,f));
                    id=i;
                }
                base=endGroup;
            }
        }
    }
    return id;
}
vec3 sky(vec3 d){
    return mix(vec3(.018,.028,.056),vec3(.5,.72,1.),pow(max(0.,d.y*.5+.5),2.));
}
vec3 fresnel(vec3 f0,float c){
    return f0+(1.-f0)*pow(clamp(1.-c,0.,1.),5.);
}
float smith(float c,float k){return c/(c*(1.-k)+k);}
vec3 trace(vec3 o,vec3 d){
    vec3 result=vec3(0), weight=vec3(1);
    for(int bounce=0;bounce<=${cfg.bounces};bounce++){
        if(preview && bounce>1) break;
        float t=1e15;
        vec3 n;
        int id=hit(o,d,t,n);
        if(id<0) return result+weight*sky(d);
        bool entering=dot(n,d)<0.;
        if(!entering) n=-n;
        vec3 p=o+t*d;
        vec4 base=row(id,1), mat=row(id,2);
        float rough=max(.045,mat.x), metal=base.w, trans=mat.y*(1.-metal);
        float nv=max(.0001,-dot(n,d)), f=(mat.z-1.)/(mat.z+1.);
        vec3 f0=mix(vec3(f*f),base.rgb,metal);
        vec3 diffuse=base.rgb*(1.-metal)*(1.-mat.y);
        vec3 radiance=.055*diffuse;
        for(int i=objects;i<objects+lights;i++){
            vec4 light=row(i,0);
            if(i==objects) light.xz=rot(angle)*light.xz;
            vec3 delta=light.xyz-p;
            float dist=max(eps,length(delta));
            vec3 l=delta/dist;
            float nl=dot(n,l);
            if(nl<=0.) continue;
            float visibility=1.;
            if(shadows){
                vec3 unused;
                float end=dist-eps;
                int blocker=hit(p+n*eps,l,end,unused);
                if(blocker>=0) visibility=row(blocker,2).y*(1.-row(blocker,1).w);
            }
            // Cook-Torrance com GGX, Smith e Fresnel de Schlick.
            vec3 h=normalize(l-d);
            float nh=max(0.,dot(n,h)), a2=rough*rough*rough*rough;
            float den=nh*nh*(a2-1.)+1.;
            float D=a2/(3.141593*den*den), k=(rough+1.)*(rough+1.)/8.;
            vec3 F=fresnel(f0,dot(h,l));
            vec3 spec=D*smith(nl,k)*smith(nv,k)*F/(4.*nl*nv);
            vec3 incoming=row(i,1).rgb*light.w/(dist*dist);
            radiance+=visibility*incoming*nl*((1.-F)*diffuse/3.141593+spec*row(id,3).z);
        }
        result+=weight*radiance;
        vec3 reflected=reflect(d,n);
        vec3 F=fresnel(f0,nv);
        vec3 through=refract(d,n,entering?1./mat.z:mat.z);
        if(trans>0. && dot(through,through)>.01){
            result+=weight*F*sky(reflected);
            weight*=(1.-F)*trans*(entering?base.rgb:vec3(1));
            d=through;
        }else{
            weight*=trans>0.?vec3(1):mix(F,base.rgb,mat.w*(1.-metal))*(1.-rough*rough);
            d=reflected;
        }
        if(max(weight.r,max(weight.g,weight.b))<.002) return result;
        o=p+d*(eps*2.);
    }
    return result+weight*sky(d);
}
void main(){
    vec2 size=vec2(${canvas.width}.0,${canvas.height}.0);
    vec2 uv=(2.*gl_FragCoord.xy-size)/size.y;
    float focal=eyeFocal.w>0. ? eyeFocal.w : 2.25;
    vec3 o=vec3(0,0,camera.z), d=normalize(vec3(uv,-focal));
    o.yz=rot(-camera.y)*o.yz;
    d.yz=rot(-camera.y)*d.yz;
    o.xz=rot(camera.x)*o.xz;
    d.xz=rot(camera.x)*d.xz;
    vec3 c=trace(o+eyeFocal.xyz,d);
    pixel=vec4(pow(c/(1.+c),vec3(1./2.2)),1.);
}"""
