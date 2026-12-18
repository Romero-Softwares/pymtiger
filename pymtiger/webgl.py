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
            '<script>const cfg=' + dumps(config, allow_nan=False) + ';\n' + _SCRIPT + '</script></html>')


_SCRIPT = r"""
const canvas=document.querySelector('canvas');
function fail(message){
    document.querySelector('p').textContent=message;
    throw Error(message);
}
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
    canvas.dataset.ready='true';
    if(cfg.animate) request();
}
canvas.onpointerdown=e=>canvas.setPointerCapture(e.pointerId);
canvas.onpointermove=e=>{
    if(!canvas.hasPointerCapture(e.pointerId)) return;
    cfg.yaw+=e.movementX*.009;
    cfg.pitch=Math.max(-1.56,Math.min(1.56,cfg.pitch+e.movementY*.009));
    moving();
};
canvas.onwheel=e=>{
    e.preventDefault();
    cfg.distance=Math.max(.05,Math.min(10000,cfg.distance*Math.exp(.001*e.deltaY)));
    moving();
};
window.onkeydown=e=>{
    if(e.code==='Space' && !e.repeat){
        e.preventDefault();
        cfg.animate=!cfg.animate;
        last=0;
        request();
    }
};
request();
"""
