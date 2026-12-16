"""Lotes de primitivas por blocos de 16 pixels. A CPU mantém a ordem de pintura."""
from array import array
from math import floor, hypot
import os

SOURCE = b"""
__kernel void frame_pixels(__global const float *ops, __global const int *offsets,
                           __global const int *indices, __global uchar4 *out,
                           int left, int top, float scale) {
    int x = get_global_id(0), y = get_global_id(1), width = get_global_size(0);
    int tile = (y/16)*((width+15)/16)+x/16;
    float2 p = (float2)(x+left+.5f,y+top+.5f)/scale;
    float3 color = (float3)(0.f);
    for(int i=offsets[tile];i<offsets[tile+1];i++){
        __global const float *a = ops+indices[i];
        float2 v = vload2(0,a+1), w = vload2(0,a+3);
        float r = a[5], d;
        if(a[0]==1.f || a[0]==5.f || a[0]==6.f){
            float2 q = fabs(p-v-w*.5f)-w*.5f+r;
            d = length(fmax(q,0.f))+fmin(fmax(q.x,q.y),0.f)-r;
        } else if(a[0]==2.f){
            d = (length((p-v)/w)-1.f)*fmin(w.x,w.y);
        } else if(a[0]==3.f){
            float2 delta = w-v;
            float t = clamp(dot(p-v,delta)/fmax(dot(delta,delta),1e-8f),0.f,1.f);
            if(a[10]>0.f && fmod(a[11]+t*length(delta),10.f)>=5.f) continue;
            d = length(p-v-t*delta)-r;
        } else {
            int inside=0;
            float2 prev=vload2((int)r-1,a+10);
            for(int j=0;j<(int)r;j++){
                float2 q=vload2(j,a+10);
                if((prev.y>p.y)!=(q.y>p.y) &&
                   p.x < q.x+(p.y-q.y)*(prev.x-q.x)/(prev.y-q.y)) inside=!inside;
                prev=q;
            }
            d=inside ? -1.f : 1.f;
        }
        float alpha = a[0]==5.f ? .5f*erfc(d/(1.41421356f*a[10])) :
                                  clamp(.5f-d*scale,0.f,1.f);
        float4 rgba=vload4(0,a+6);
        if(a[0]==6.f){
            float2 uv=(p-v-.5f)/fmax(w-1.f,1.f);
            float t=clamp(a[14]>0.f ? uv.x : uv.y,0.f,1.f);
            rgba=mix(rgba,vload4(0,a+10),t);
        }
        color=mix(color,rgba.xyz,alpha*rgba.w);
    }
    out[y*width+x]=convert_uchar4_sat_rte((float4)(color,255.f));
}
"""


def batch(frame, bounds, scale=1):
    left, top, right, bottom = bounds
    width, height = right-left, bottom-top
    cols, rows = (width+15)//16, (height+15)//16
    tiles = [[] for _ in range(cols*rows)]
    ops = array("f")

    def emit(kind, geometry, box, color, alpha=1, points=()):
        if not color or color == "none":
            return
        x, y, u, v = box
        x0 = max(0, floor((x*scale-left-1)/16))
        y0 = max(0, floor((y*scale-top-1)/16))
        x1 = min(cols, floor((u*scale-left+1)/16)+1)
        y1 = min(rows, floor((v*scale-top+1)/16)+1)
        if x0 >= x1 or y0 >= y1:
            return
        for j in range(y0, y1):
            for i in range(x0, x1):
                tiles[j*cols+i].append(len(ops))
        red, green, blue = bytes.fromhex(color[1:])
        ops.extend((kind, *geometry, blue, green, red, alpha))
        for point in points:
            ops.extend(point)

    def rectangle(x, y, w, h, radius, color, alpha=1):
        if w > 0 and h > 0:
            emit(1, (x, y, w, h, max(0, min(radius, w/2, h/2))),
                 (x, y, x+w, y+h), color, alpha)

    def commands(items, dx=0, dy=0):
        for cmd in items:
            op, args = cmd.operation, cmd.args
            if op == "group":
                x, y, children = args
                yield from commands(children, dx+x, dy+y)
                continue
            if dx or dy:
                if op in ("line", "polygon", "bezier"):
                    args = (tuple((x+dx, y+dy) for x,y in args[0]), *args[1:])
                elif op == "segment":
                    args = args[0]+dx, args[1]+dy, args[2]+dx, args[3]+dy, *args[4:]
                elif len(args) >= 2:
                    args = args[0]+dx, args[1]+dy, *args[2:]
            yield op, args

    for op, args in commands(frame.commands):
        if op == "rect":
            x, y, w, h, color, radius, border, t = args
            if border and border != "none":
                rectangle(x, y, w, h, radius, border)
                x, y, w, h, radius = x+t, y+t, w-2*t, h-2*t, radius-t
            rectangle(x, y, w, h, radius, color)
        elif op == "smooth_gradient":
            x, y, w, h, start, end, a, b, horizontal = args
            red, green, blue = bytes.fromhex(end[1:])
            emit(6, (x, y, w, h, 0), (x, y, x+w, y+h), start, a,
                 ((blue, green, red, b, horizontal),))
        elif op == "shadow":
            x, y, w, h, color, radius, alpha, blur = args
            if not blur:
                rectangle(x, y, w, h, radius, color, alpha)
            else:
                pad = blur*3
                emit(5, (x, y, w, h, min(radius, w/2, h/2)),
                     (x-pad, y-pad, x+w+pad, y+h+pad), color, alpha, ((blur,),))
        elif op == "overlay":
            x, y, w, h, color, radius, alpha = args
            rectangle(x, y, w, h, radius, color, alpha)
        elif op in ("circle", "ellipse"):
            x, y, rx = args[:3]
            color = args[-1]
            ry = rx if op == "circle" else args[3]
            emit(2, (x, y, rx, ry, 0), (x-rx, y-ry, x+rx, y+ry), color)
        elif op in ("line", "segment", "bezier", "polygon"):
            dashed = False
            if op == "polygon":
                points, fill, color, t = args
                xs, ys = zip(*points)
                emit(4, (0, 0, 0, 0, len(points)), (min(xs), min(ys), max(xs), max(ys)),
                     fill, points=points)
                points = (*points, points[0])
            else:
                dashed = args[-1]
                points = (args[:2], args[2:4]) if op == "segment" else args[0]
                color, t = args[-3:-1]
                if op == "bezier":
                    from .raster import curve_points
                    points = curve_points(points)
            phase = 0
            r = t/2
            for (x, y), (u, v) in zip(points, points[1:]):
                emit(3, (x, y, u, v, r), (min(x,u)-r, min(y,v)-r, max(x,u)+r, max(y,v)+r), color, points=((dashed, phase),))
                phase += hypot(u-x, v-y)
        else:
            return None
    offsets, indices = array("i", [0]), array("i")
    for tile in tiles:
        indices.extend(tile)
        offsets.append(len(indices))
    if indices:
        return ops.tobytes(), offsets.tobytes(), indices.tobytes()


def pixels(frame, bounds, scale=1):
    if os.getenv("PYMTIGER_GPU_FRAME") != "1" or not frame.pixel_font:
        return None
    from .opencl_shadow import render
    try:
        data = batch(frame, bounds, scale)
    except (ValueError, OverflowError):
        return None
    if data:
        return render(data, bounds, scale, frame=True)
