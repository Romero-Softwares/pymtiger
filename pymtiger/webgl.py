"""Exportador WebGL 2. Cada linha da textura contém quatro vetores RGBA."""
from html import escape
from json import dumps
from .optics import FRAGMENT, VERTEX, _geometry, configuration


def render(scene, width, height, bounces, shadows, animate):
    config = configuration(scene, width, height, bounces, shadows, animate)
    title = escape(scene.title or "PyMTiger 3D")
    return (f'<!doctype html><html lang="pt-BR"><meta charset="utf-8"><title>{title}</title>'
            '<style>body{margin:0;background:#09101d;color:#ddeaff;font:16px system-ui;'
            'display:grid;place-content:center;min-height:100vh}canvas{max-width:100%;'
            'touch-action:none;cursor:grab;border-radius:18px}p{text-align:center}</style>'
            f'<canvas width="{width}" height="{height}" aria-label="{title}"></canvas>'
            f'<p>{title} · Arraste para girar · Roda para zoom · Espaço para animar a luz</p>'
            '<script>const cfg=' + dumps(config, allow_nan=False) + ';\n' + _SCRIPT +
            '\nmountScene(document.querySelector("canvas"),cfg);</script></html>')


def embedded(scene, label, fallback):
    """Canvas local com projeção SVG até o primeiro quadro WebGL válido."""
    config = configuration(scene, 360, 250, 0, False, False)
    data = escape(dumps(config, allow_nan=False, separators=(",", ":")))
    return (f'<div style="position:relative;width:100%;height:250px">'
            f'<canvas data-scene="{data}" width="360" height="250" tabindex="0" '
            f'aria-label="{escape(label)}" hidden style="width:100%;height:100%;'
            'object-fit:contain;touch-action:none;cursor:grab;border-radius:14px"></canvas>'
            f'{fallback}</div>')


_SCRIPT = r"""
function mountScene(canvas,cfg){
const fallback=canvas.nextElementSibling;
const embedded=canvas.hasAttribute('data-scene');
const initial={yaw:cfg.yaw,pitch:cfg.pitch,distance:cfg.distance};
function restore(){
    canvas.hidden=true;
    fallback.style.display='block';
}
function fail(message){
    if(embedded) restore();
    else fallback.textContent=message;
    throw Error(message);
}
if(embedded) canvas.addEventListener('webglcontextlost',restore);
const gl=canvas.getContext('webgl2',{antialias:false});
if(!gl) fail('WebGL 2 indisponível neste navegador.');
const program=gl.createProgram();
function shader(type,code){
    const s=gl.createShader(type);
    gl.shaderSource(s,'#version 300 es\n'+code);
    gl.compileShader(s);
    if(!gl.getShaderParameter(s,gl.COMPILE_STATUS)) fail(gl.getShaderInfoLog(s));
    gl.attachShader(program,s);
}
shader(gl.VERTEX_SHADER,`""" + VERTEX + r"""`);
shader(gl.FRAGMENT_SHADER,`""" + FRAGMENT + r"""`);
gl.linkProgram(program);
if(!gl.getProgramParameter(program,gl.LINK_STATUS)) fail(gl.getProgramInfoLog(program));
gl.useProgram(program);
gl.uniform1i(gl.getUniformLocation(program,'shadows'),Number(cfg.shadows));
if(cfg.rows.length>gl.getParameter(gl.MAX_TEXTURE_SIZE)) fail('Malha excede o limite de textura da GPU.');
gl.bindTexture(gl.TEXTURE_2D,gl.createTexture());
for(const param of [gl.TEXTURE_MIN_FILTER,gl.TEXTURE_MAG_FILTER])
    gl.texParameteri(gl.TEXTURE_2D,param,gl.NEAREST);
gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA32F,4,cfg.rows.length,0,gl.RGBA,gl.FLOAT,new Float32Array(cfg.rows.flat()));
const camera=gl.getUniformLocation(program,'camera'), angle=gl.getUniformLocation(program,'angle');
const preview=gl.getUniformLocation(program,'preview');
let phase=0, last=0, pending=false, settle=0;
function moving(){
    clearTimeout(settle);
    settle=setTimeout(()=>{settle=0; request();},140);
    request();
}
function request(){
    if(!pending) requestAnimationFrame(draw);
    pending=true;
}
function draw(time){
    pending=false;
    if(cfg.animate && last) phase+=(time-last)*.00065;
    last=time;
    gl.uniform1i(preview,Number(!!settle));
    gl.uniform1f(angle,phase);
    gl.uniform3f(camera,cfg.yaw,cfg.pitch,cfg.distance);
    gl.drawArrays(gl.TRIANGLES,0,3);
    if(gl.getError()) fail('Erro WebGL ao renderizar a cena.');
    if(embedded && canvas.hidden){
        fallback.style.display='none';
        canvas.hidden=false;
    }
    canvas.dataset.ready='true';
    if(cfg.animate) request();
}
let drag=null;
canvas.onpointerdown=e=>{
    if(!e.isPrimary) return;
    drag=[e.clientX,e.clientY];
    canvas.setPointerCapture(e.pointerId);
};
canvas.onpointermove=e=>{
    if(!drag || !canvas.hasPointerCapture(e.pointerId)) return;
    cfg.yaw+=(e.clientX-drag[0])*.009;
    cfg.pitch=Math.max(-1.56,Math.min(1.56,cfg.pitch+(e.clientY-drag[1])*.009));
    drag=[e.clientX,e.clientY];
    moving();
};
canvas.onlostpointercapture=()=>{drag=null;};
canvas.onwheel=e=>{
    e.preventDefault();
    cfg.distance=Math.max(.05,Math.min(10000,cfg.distance*Math.exp(.001*e.deltaY)));
    moving();
};
(embedded?canvas:window).addEventListener('keydown',e=>{
    if(embedded){
        const step=Math.PI/18;
        if(e.key==='Home') Object.assign(cfg,initial);
        else if(e.key==='ArrowLeft') cfg.yaw-=step;
        else if(e.key==='ArrowRight') cfg.yaw+=step;
        else if(e.key==='ArrowUp') cfg.pitch=Math.max(-1.56,cfg.pitch-step);
        else if(e.key==='ArrowDown') cfg.pitch=Math.min(1.56,cfg.pitch+step);
        else return;
        e.preventDefault();
        moving();
        return;
    }
    if(e.code==='Space' && !e.repeat){
        e.preventDefault();
        cfg.animate=!cfg.animate;
        last=0;
        request();
    }
});
request();
}
"""

EMBEDDED_JS = _SCRIPT + """
document.querySelectorAll('canvas[data-scene]').forEach(canvas=>{
    try { mountScene(canvas,JSON.parse(canvas.dataset.scene)); }
    catch(error) { console.warn(error.message); }
});
"""
