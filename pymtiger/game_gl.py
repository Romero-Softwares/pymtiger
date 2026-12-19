"""Rasterização de faces convexas estáticas na câmera de primeira pessoa."""
from array import array
from math import cos, sin
import sys
from types import SimpleNamespace

from .native_gl import Renderer, I, U, P, F, S, c


VERTEX = """#version 330 core
layout(location=0) in vec3 position;
layout(location=1) in vec3 color;
uniform vec4 rotation;
uniform vec2 eye, scale;
out vec3 rgb, world;
void main(){
    vec2 delta = position.xy-eye;
    float forward = dot(delta, rotation.xy);
    float side = dot(delta, vec2(-rotation.y, rotation.x));
    vec2 plane = vec2(forward, position.z-.5);
    float depth = dot(plane, rotation.zw);
    float up = dot(plane, vec2(-rotation.w, rotation.z));
    gl_Position = vec4(scale*vec2(side,up), 1.001*depth-.06003, depth);
    rgb = color;
    world = position;
}
"""

FRAGMENT = """#version 330 core
in vec3 rgb, world;
uniform vec2 eye;
out vec4 pixel;
void main(){
    vec3 shade = rgb;
    if(world.z < .00015){
        vec2 mirror = world.xy + (world.xy-eye)*2.0;
        vec2 d = abs(fract(mirror)-.5);
        float lamp = 1.0-mod(dot(floor(mirror),vec2(1)),2.0);
        float glow = 1.0-smoothstep(.13,.46,max(d.x,d.y));
        shade += vec3(.13,.19,.21)*glow*lamp;
    }
    pixel = vec4(shade,1);
}
"""


class MeshRenderer(Renderer):
    def __init__(self, bind, faces, size):
        self.bind = bind
        self.size = size
        bits = I()
        bind("glGetIntegerv", None, U, P)(0x0D56, c.byref(bits))
        if bits.value < 24:
            raise RuntimeError("Buffer de profundidade insuficiente")
        program = self.compile_program(VERTEX, FRAGMENT)
        location = bind("glGetUniformLocation", I, U, S)
        self.eye, self.rotation, self.scale = (
            location(program, name) for name in (b"eye", b"rotation", b"scale"))
        data = array("f")
        for points, color in faces:
            rgb = tuple(v/255 for v in bytes.fromhex(color[1:]))
            for i in range(2, len(points)):
                for point in (points[0], points[i-1], points[i]):
                    data.extend((*point, *rgb))
        self.count = len(data)//6
        vao, buffer = U(), U()
        bind("glGenVertexArrays", None, I, P)(1, c.byref(vao))
        bind("glBindVertexArray", None, U)(vao)
        bind("glGenBuffers", None, I, P)(1, c.byref(buffer))
        bind("glBindBuffer", None, U, U)(0x8892, buffer)
        address, length = data.buffer_info()
        bind("glBufferData", None, U, c.c_ssize_t, P, U)(
            0x8892, length*data.itemsize, address, 0x88E4)
        for index in (0, 1):
            bind("glEnableVertexAttribArray", None, U)(index)
            bind("glVertexAttribPointer", None, U, I, U, c.c_ubyte, I, P)(
                index, 3, 0x1406, 0, 24, index*12)
        bind("glEnable", None, U)(0x0B71)
        bind("glDepthFunc", None, U)(0x0203)
        self.viewport = bind("glViewport", None, I, I, I, I)
        self.pair = bind("glUniform2f", None, I, F, F)
        self.quad = bind("glUniform4f", None, I, F, F, F, F)
        self.clear = bind("glClear", None, U)
        self.render = bind("glDrawArrays", None, U, I, I)
        self.error = bind("glGetError", U)

    def pixels(self, camera):
        w, h = self.size
        focal = 1.3*max(w, h)
        self.viewport(0, 0, w, h)
        self.clear(0x4100)
        self.pair(self.scale, focal/w, focal/h)
        self.pair(self.eye, camera.x, camera.y)
        self.quad(self.rotation, cos(camera.angle), sin(camera.angle),
                  cos(camera.pitch), sin(camera.pitch))
        self.render(4, 0, self.count)
        return self.read(w, h)


def mesh_session(faces, size, callback):
    """Mantém o contexto corrente durante callback(renderer) na thread da janela."""
    if sys.platform == "win32":
        from .wgl import run
    elif sys.platform.startswith("linux"):
        from .glx import run
    else:
        raise RuntimeError("OpenGL requer WGL ou GLX")
    view = SimpleNamespace(width=size[0], height=size[1])
    return run(view, "PyMTiger", lambda bind: MeshRenderer(bind, faces, size),
               True, session=callback)
