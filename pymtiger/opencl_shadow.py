"""Convolução opcional em GPU via OpenCL 1.2."""
import atexit
import ctypes as c
import logging
import sys
from contextlib import ExitStack
from threading import Lock

_SOURCE = b"""
__kernel void ramp(__global const uchar4 *palette, __global uchar4 *out,
                   float u, float v, float cx, float cy, float radial) {
    int x = get_global_id(0), y = get_global_id(1);
    int w = get_global_size(0), h = get_global_size(1);
    float2 p = (float2)(x+.5f, y+.5f), size = (float2)(w, h);
    float2 axis = (float2)(u, v);
    float t = radial > 0.f ? 2.f*length(p/size-(float2)(cx,cy))
                     : .5f+dot(p-size*.5f,axis)/dot(axis,axis);
    out[y*w+x] = palette[convert_int_rte(clamp(t,0.f,1.f)*512.f)];
}
__kernel void composite(__global const uchar4 *src, __global uchar4 *dst,
                        int sw, int sh, int width, int height,
                        int dx, int dy, int opacity, int radius) {
    int x = get_global_id(0) + dx, y = get_global_id(1) + dy;
    int i = get_global_id(1) * get_global_size(0) + get_global_id(0);
    long u = max(0, 2*(radius-min(x,width-1-x))-1);
    long v = max(0, 2*(radius-min(y,height-1-y))-1);
    if (u*u + v*v > 4L*radius*radius) return;
    size_t sx = (long)x*sw/width, sy = (long)y*sh/height;
    int4 p = (convert_int4(src[sy*sw+sx])*opacity + 127)/255;
    int4 bg = convert_int4(dst[i]);
    bg.w = 255;
    dst[i] = convert_uchar4(p + (bg*(255-p.w)+127)/255);
}
__kernel void gradient(__global uchar4 *out, int n,
                       int b0, int g0, int r0, int a0, int b1, int g1, int r1, int a1) {
    int i = get_global_id(0);
    int4 p = ((int4)(b0,g0,r0,a0)*(n-i) + (int4)(b1,g1,r1,a1)*i + n/2)/n;
    p.xyz = (p.xyz*p.w + 127)/255;
    out[i] = convert_uchar4(p);
}
__kernel void shadow(__global const float *weights, __global uchar4 *out,
                     int width, int height, int pad, int blue, int green, int red) {
    int stride = width + 2*pad, rows = height + 2*pad;
    int x = get_global_id(0), y = get_global_id(1);
    int n = 2*pad + 1;
    __global const float *cdf = weights + n;
    __global const float *insets = cdf + n + 1;
    float sum = 0;
    for (int i = max(0, y-2*pad); i <= min(height-1, y); ++i) {
        int inset = (int)insets[i];
        sum += weights[y-i] * (cdf[clamp(x-inset+1, 0, n)]
                               - cdf[clamp(x-width+inset+1, 0, n)]);
    }
    int a = clamp(convert_int_rte(sum*255), 0, 255);
    uchar4 pixel = convert_uchar4(((int4)(blue, green, red, 255)*a + 127)/255);
    int right = stride-1-x, bottom = rows-1-y;
    out[y*stride+x] = out[y*stride+right] = pixel;
    out[bottom*stride+x] = out[bottom*stride+right] = pixel;
}
"""

P, I, U, S, Flags = c.c_void_p, c.c_int, c.c_uint, c.c_size_t, c.c_uint64


def _check(status):
    if status:
        raise RuntimeError(f"OpenCL retornou {status}")


class _GPU:
    def __init__(self):
        if sys.platform == "win32":
            lib = c.WinDLL("OpenCL.dll", winmode=0x800)  # System32
        else:
            lib = c.CDLL("libOpenCL.so.1")
        self.lib = lib
        signatures = {
            "GetPlatformIDs": (I, U, P, P),
            "GetDeviceIDs": (I, P, Flags, U, P, P),
            "CreateContext": (P, P, U, P, P, P, P),
            "CreateCommandQueue": (P, P, P, Flags, P),
            "CreateProgramWithSource": (P, P, U, P, P, P),
            "BuildProgram": (I, P, U, P, P, P, P),
            "CreateKernel": (P, P, c.c_char_p, P),
            "CreateBuffer": (P, P, Flags, S, P, P),
            "SetKernelArg": (I, P, U, S, P),
            "EnqueueNDRangeKernel": (I, P, P, U, P, P, P, U, P, P),
            "EnqueueReadBuffer": (I, P, P, U, S, S, P, U, P, P),
        }
        for name, (result, *args) in signatures.items():
            fn = getattr(lib, "cl" + name)
            fn.restype, fn.argtypes = result, args
        platforms = (P * 16)()
        _check(lib.clGetPlatformIDs(len(platforms), platforms, None))
        device = P()
        for platform in platforms:
            if platform and lib.clGetDeviceIDs(platform, 4, 1, c.byref(device), None) == 0:
                break
        else:
            raise RuntimeError("GPU OpenCL indisponível")

        with ExitStack() as resources:
            self.context = self._create(resources, "Context", None, 1, c.byref(device), None, None)
            self.queue = self._create(resources, "CommandQueue", self.context, device, 0)
            source = c.c_char_p(_SOURCE)
            program = self._create(resources, "ProgramWithSource", self.context, 1,
                                   c.byref(source), None)
            status = lib.clBuildProgram(program, 0, None, None, None, None)
            if status:
                log = c.create_string_buffer(16384)
                info = lib.clGetProgramBuildInfo
                info.argtypes = (P, P, U, S, P, P)
                info(program, device, 0x1183, len(log), log, None)
                raise RuntimeError(f"OpenCL {status}: {log.value.decode(errors='replace')}")
            self.kernel = self._create(resources, "Kernel", program, b"shadow")
            self.gradient_kernel = self._create(resources, "Kernel", program, b"gradient")
            self.ramp_kernel = self._create(resources, "Kernel", program, b"ramp")
            self.composite_kernel = self._create(resources, "Kernel", program, b"composite")
            self.resources = resources.pop_all()

    def _create(self, stack, kind, *args):
        release = getattr(self.lib, "clRelease" + {"ProgramWithSource": "Program",
                          "Buffer": "MemObject"}.get(kind, kind))
        release.argtypes = [P]
        status = I()
        handle = getattr(self.lib, "clCreate" + kind)(*args, c.byref(status))
        _check(status.value)
        stack.callback(release, handle)
        return P(handle)

    def draw(self, width, height, pad, weights, cdf, insets, colors):
        stride, rows = width + 2 * pad, height + 2 * pad
        values = weights + cdf + insets
        table = (c.c_float * len(values))(*values)
        data = c.create_string_buffer(stride * rows * 4)
        with ExitStack() as buffers:
            # READ_ONLY | COPY_HOST_PTR e WRITE_ONLY
            src = self._create(buffers, "Buffer", self.context, 36, c.sizeof(table), table)
            dst = self._create(buffers, "Buffer", self.context, 2, len(data), None)
            size = ((stride + 1) // 2, (rows + 1) // 2)
            args = [src, dst, I(width), I(height), I(pad), *map(I, colors)]
            return self._run(self.kernel, size, args, dst, data)

    def gradient(self, extent, first, last):
        data = c.create_string_buffer(extent * 4)
        with ExitStack() as buffers:
            dst = self._create(buffers, "Buffer", self.context, 2, len(data), None)
            args = [dst, I(max(1, extent - 1)), *map(I, first + last)]
            return self._run(self.gradient_kernel, (extent,), args, dst, data)

    def ramp(self, palette, shape, params):
        data = c.create_string_buffer(shape[0]*shape[1]*4)
        with ExitStack() as buffers:
            src = self._create(buffers, "Buffer", self.context, 36, len(palette), palette)
            dst = self._create(buffers, "Buffer", self.context, 2, len(data), None)
            args = [src, dst, *map(c.c_float, params)]
            return self._run(self.ramp_kernel, shape, args, dst, data)

    def composite(self, background, source, shape, params):
        data = c.create_string_buffer(background, len(background))
        with ExitStack() as buffers:
            src = self._create(buffers, "Buffer", self.context, 36, len(source), source)
            # READ_WRITE | COPY_HOST_PTR
            dst = self._create(buffers, "Buffer", self.context, 33, len(data), data)
            args = [src, dst, *map(I, params)]
            return self._run(self.composite_kernel, shape, args, dst, data)

    def frame(self, tables, bounds, scale):
        if not hasattr(self, "frame_kernel"):
            from .gpu_frame import SOURCE
            source = c.c_char_p(SOURCE)
            program = self._create(self.resources, "ProgramWithSource", self.context, 1,
                                   c.byref(source), None)
            _check(self.lib.clBuildProgram(program, 0, None, None, None, None))
            self.frame_kernel = self._create(self.resources, "Kernel", program, b"frame_pixels")
        left, top, right, bottom = bounds
        shape = right-left, bottom-top
        data = c.create_string_buffer(shape[0]*shape[1]*4)
        with ExitStack() as buffers:
            args = [self._create(buffers, "Buffer", self.context, 36, len(raw), raw)
                    for raw in tables]
            dst = self._create(buffers, "Buffer", self.context, 2, len(data), None)
            args.extend((dst, I(left), I(top), c.c_float(scale)))
            return self._run(self.frame_kernel, shape, args, dst, data)

    def _run(self, kernel, shape, args, dst, data):
        for index, arg in enumerate(args):
            _check(self.lib.clSetKernelArg(kernel, index, c.sizeof(arg), c.byref(arg)))
        size = (S * len(shape))(*shape)
        _check(self.lib.clEnqueueNDRangeKernel(self.queue, kernel, len(shape), None,
                                               size, None, 0, None, None))
        _check(self.lib.clEnqueueReadBuffer(self.queue, dst, 1, 0, len(data),
                                            data, 0, None, None))
        return data.raw


_lock = Lock()
_gpu = None
_failed = False


def render(*args, gradient=False, composite=False, frame=False, ramp=False):
    global _gpu, _failed
    with _lock:
        if _failed:
            return None
        try:
            if _gpu is None:
                _gpu = _GPU()
                atexit.register(_gpu.resources.close)
            if frame:
                return _gpu.frame(*args)
            if ramp:
                return _gpu.ramp(*args)
            if composite:
                return _gpu.composite(*args)
            return _gpu.gradient(*args) if gradient else _gpu.draw(*args)
        except (AttributeError, OSError, RuntimeError, c.ArgumentError) as error:
            _failed = True
            if _gpu is not None:
                _gpu.resources.close()
            logging.getLogger(__name__).warning("Efeitos em CPU. %s", error)
            return None
