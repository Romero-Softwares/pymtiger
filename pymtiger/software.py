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


class SoftwareRenderer:
    def __init__(self, cfg):
        self.cfg = cfg
        rows = cfg["rows"]
        count = cfg["models"]
        offset = count + cfg["lights"]
        self.lights = rows[count:offset]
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
            for row in mesh:
                a = row[:3]
                e = advance(row[4:7], a, -1)
                f = advance(row[8:11], a, -1)
                triangles.append((a, e, f, unit(cross(e, f))))
            axes = ([v for row in mesh for v in row[i:12:4]] for i in RGB)
            bounds = [(min(axis)-EPS, max(axis)+EPS) for axis in axes]
            self.meshes.append((m, bounds, triangles))

    def hit(self, o, d, limit=1e15):
        nearest = None
        for mat, center, radius2 in self.spheres:
            q = advance(o, center, -1)
            b = dot(q, d)
            delta = b*b-dot(q, q)+radius2
            if delta < 0:
                continue
            root = sqrt(delta)
            t = -b-root
            if t < EPS:
                t = -b+root
            if EPS < t < limit:
                limit = t
                nearest = mat, t, unit(advance(q, d, t))
        for mat, bounds, triangles in self.meshes:
            if not intersects(bounds, o, d, limit):
                continue
            for a, e, f, normal in triangles:
                p = cross(d, f)
                det = dot(e, p)
                if abs(det) < 1e-8:
                    continue
                q = advance(o, a, -1)
                u = dot(q, p)/det
                if not 0 <= u <= 1:
                    continue
                r = cross(q, e)
                v = dot(d, r)/det
                if v < 0 or u+v > 1:
                    continue
                t = dot(f, r)/det
                if EPS < t < limit:
                    limit = t
                    nearest = mat, t, normal
        return nearest

    def trace(self, o, d, lights):
        result = [0., 0., 0.]
        weight = [1., 1., 1.]
        for _ in range(self.cfg["bounces"]+1):
            hit = self.hit(o, d)
            if not hit:
                break
            m, t, n = hit
            p = advance(o, d, t)
            entering = dot(n, d) < 0
            if not entering:
                n = tuple(-x for x in n)
            base = m[4:7]
            metal, rough, transmission, ior, mirror = m[7:12]
            rough = max(.045, rough)
            trans = transmission*(1-metal)
            nv = max(.0001, -dot(n, d))
            f = ((ior-1)/(ior+1))**2
            f0 = [f*(1-metal)+c*metal for c in base]
            diffuse = [c*(1-metal)*(1-transmission) for c in base]
            for i in RGB:
                result[i] += weight[i]*.055*diffuse[i]
            for light in lights:
                delta = advance(light, p, -1)
                dist = max(EPS, sqrt(dot(delta, delta)))
                l = tuple(x/dist for x in delta)
                nl = dot(n, l)
                if nl <= 0:
                    continue
                power = light[3]*nl/(dist*dist)
                if self.cfg["shadows"]:
                    blocker = self.hit(advance(p, n, EPS), l, dist-EPS)
                    if blocker:
                        power *= blocker[0][9]*(1-blocker[0][7])
                        if not power:
                            continue
                # GGX e geometria de Smith com os fatores nl e nv cancelados.
                h = unit(advance(l, d, -1))
                a2 = rough**4
                den = max(0, dot(n, h))**2*(a2-1)+1
                k = (rough+1)**2/8
                spec = m[14]*a2/(4*pi*den*den*(nl*(1-k)+k)*(nv*(1-k)+k))
                falloff = min(1, max(0, 1-dot(h, l)))**5
                for i in RGB:
                    fresnel = f0[i]+(1-f0[i])*falloff
                    brdf = (1-fresnel)*diffuse[i]/pi + spec*fresnel
                    result[i] += weight[i]*power*light[4+i]*brdf

            reflected = advance(d, n, -2*dot(d, n))
            eta = 1/ior if entering else ior
            cosine = -dot(n, d)
            discriminant = 1-eta*eta*(1-cosine*cosine)
            fresnel = [c+(1-c)*(1-nv)**5 for c in f0]
            if trans and discriminant >= 0:
                ambient = sky(reflected)
                for i in RGB:
                    result[i] += weight[i]*fresnel[i]*ambient[i]
                    weight[i] *= (1-fresnel[i])*trans*(base[i] if entering else 1)
                d = advance(tuple(x*eta for x in d), n, eta*cosine-sqrt(discriminant))
            else:
                if not trans:
                    mix = mirror*(1-metal)
                    for i in RGB:
                        weight[i] *= (fresnel[i]*(1-mix)+base[i]*mix)*(1-rough*rough)
                d = reflected
            if max(weight) < .002:
                return result
            d = unit(d)
            o = advance(p, d, 2*EPS)
        ambient = sky(d)
        return [result[i]+weight[i]*ambient[i] for i in RGB]

    def render(self, width, height, phase=0.):
        """RGBA de baixo para cima, igual a glReadPixels."""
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
        origin = rotate(0, 0, cfg["distance"])
        data = bytearray()
        for y in range(height):
            v = (2*y+1-height)/height
            for x in range(width):
                d = unit(rotate((2*x+1-width)/height, v, -2.25))
                color = self.trace(origin, d, lights)
                data.extend(round(255*(c/(1+c))**(1/2.2)) for c in color)
                data.append(255)
        return bytes(data)

