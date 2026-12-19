"""Visualizador offline de intervalos sincronizados do LivePlot."""
import json
from base64 import b64encode
from html import escape
from math import isfinite, log10


def spectrogram_html(plot, rate, *, size=256, hop=None):
    """Mapa offline em dB relativos à amplitude de uma unidade do canal."""
    pixels = bytearray()
    for start, values in plot.spectrogram(rate, size=size, hop=hop):
        if not pixels:
            origin = start
        if values is None:
            pixels.extend(bytes(size // 2 + 1))
        else:
            for value in values:
                db = 20 * log10(value) if value else -120
                pixels.append(1 + round((max(-120, min(60, db)) + 120) * 254 / 180))
    if not pixels:
        raise ValueError("Sem janela completa na seleção")
    height = size // 2 + 1
    width = len(pixels) // height
    step = size // 2 if hop is None else hop
    name = escape(plot.signal.name)
    unit = escape(plot.signal.unit)
    return f"""<!doctype html><html lang="pt-BR"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Espectrograma · {name}</title>
<style>
body{{background:#0c1422;color:#edf5ff;font:16px system-ui;margin:5vw;max-width:1100px}}
canvas{{width:100%;height:48vh;image-rendering:pixelated;cursor:crosshair}}
div{{display:flex;justify-content:space-between}}
output{{color:#70e7d0}}p{{color:#b5c9df}}
</style>
<h1>{name} · Espectrograma</h1>
<p>Hann · {size} amostras · passo {step} · {rate:g} Hz · média removida</p>
<div>{rate/2:g} Hz</div>
<canvas width="{width}" height="{height}" aria-label="Frequência por tempo"></canvas>
<div><span>0 Hz</span><span>Tempo →</span></div>
<p>Azul escuro ≤ −120 dB · turquesa −30 dB · amarelo ≥ +60 dB · cinza indica lacunas.
Referência de 1 {unit}.</p>
<output>Passe o cursor para medir o início da janela, a frequência e a amplitude.</output>
<script>
const data=atob("{b64encode(pixels).decode('ascii')}");
const rate={float(rate)}, origin={origin}, step={step}, size={size};
""" + """
const canvas=document.querySelector('canvas'), ctx=canvas.getContext('2d');
const w=canvas.width, h=canvas.height, img=ctx.createImageData(w,h);
const palette=Array.from({length:256},(_,v)=>{
    const t=(v-1)/127;
    if(!v) return [105,105,105,255];
    return t<=1 ? [10,20+180*t,50+130*t,255] : [10+245*(t-1),200+40*(t-1),180-110*(t-1),255];
});
for(let x=0;x<w;x++) for(let k=0;k<h;k++)
    img.data.set(palette[data.charCodeAt(x*h+k)],4*((h-1-k)*w+x));
ctx.putImageData(img,0,0);
canvas.onpointermove=e=>{
    const r=canvas.getBoundingClientRect();
    const x=Math.max(0,Math.min(w-1,Math.floor((e.clientX-r.left)*w/r.width)));
    const k=h-1-Math.max(0,Math.min(h-1,Math.floor((e.clientY-r.top)*h/r.height)));
    const v=data.charCodeAt(x*h+k);
    const level=!v?'lacuna':v===1?'≤ −120 dB':v===255?'≥ +60 dB':((v-1)*180/254-120).toFixed(1)+' dB';
    document.querySelector('output').textContent=((origin+x*step)/rate).toFixed(6)+' s · '+
        (k*rate/size).toFixed(3)+' Hz · '+level;
};
</script></html>"""


def scope_html(*plots, rate=None):
    """Captura a interseção visível dos canais sem alterar a aquisição."""
    if rate is not None:
        rate = float(rate)
        if not isfinite(rate) or rate <= 0:
            raise ValueError("Taxa de amostragem inválida")
    if not plots:
        raise ValueError("Informe pelo menos um canal")
    intervals = [plot.interval() for plot in plots]
    start = max(a for a, _ in intervals)
    stop = min(b for _, b in intervals)
    if start >= stop:
        raise ValueError("Sem amostras em comum")
    channels = []
    for plot in plots:
        s = plot.signal
        channels.append(dict(name=s.name, unit=s.unit, low=s.low, high=s.high,
                             values=[plot.sample(i) for i in range(start, stop)]))
    payload = json.dumps([start, channels], separators=(",", ":"), allow_nan=False)
    return _PAGE.replace("__RATE__", json.dumps(rate)).replace("__DATA__", payload.replace("<", "\\u003c"))


_PAGE = r"""<!doctype html><html lang="pt-BR"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>PyMTiger · Inspeção de sinais</title>
<style>
body{margin:4vw auto;width:min(92%,1200px);background:#091222;color:#edf5ff;font:16px system-ui}
header,section,nav{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
h1{font-size:24px;margin-right:auto}button{font:inherit;background:#203653;color:inherit;
border:1px solid #425977;border-radius:7px;padding:7px 12px;cursor:pointer}
button:disabled{opacity:.45}article{padding:16px;margin:16px 0;background:#101f35;border-radius:12px}
strong{color:#51ebcc;margin-right:auto}output{font:14px monospace;color:#cee0fa}
div{position:relative;margin-top:12px;background:linear-gradient(#253955 1px,transparent 1px),
linear-gradient(90deg,#253955 1px,transparent 1px);background-size:10% 25%}
canvas{display:block;width:100%;height:clamp(140px,24vh,340px);cursor:crosshair;touch-action:none}
i{position:absolute;inset:0 auto 0 0;background:#56efce33;border-left:1px solid #56efce;pointer-events:none}
</style>
<header><h1>Inspeção de sinais</h1><button id="undo">Desfazer</button>
<button id="redo">Refazer</button><button id="reset">Vista inicial</button></header>
<p>Arraste para ampliar um trecho. Clique para medir uma amostra em todos os canais.</p>
<nav><output id="range"></output><button id="csv">Exportar CSV</button></nav>
<p>Roda ou teclas + e − para zoom. Setas ← e → deslocam a janela. Home restaura a vista.</p>
<main></main>
<script>
"use strict";
const [origin,channels]=__DATA__;
const rate=__RATE__;
const length0=channels[0].values.length, historyViews=[[0,length0]];
let current=0, anchor=null, cursor=null;
const byId=id=>document.getElementById(id);
function summary(values,a,b,unit){
    let n=0, lo=Infinity, hi=-Infinity, mean=0, power=0, scale=0;
    for(let i=a;i<b;i++){
        const v=values[i];
        if(v===null) continue;
        lo=Math.min(lo,v); hi=Math.max(hi,v);
        const x=Math.abs(v);
        if(x>scale){
            const ratio=scale/x;
            mean*=ratio; power*=ratio*ratio; scale=x;
        }
        const normalized=scale?v/scale:0;
        mean+=normalized; power+=normalized*normalized; n++;
    }
    if(!n) return "Sem dados · "+(b-a)+" lacunas";
    const fmt=x=>Number(x.toPrecision(6));
    return n+"/"+(b-a)+" válidas · Mín "+fmt(lo)+" · Máx "+fmt(hi)+
        " · Média "+fmt(scale*(mean/n))+" · RMS "+fmt(scale*Math.sqrt(power/n))+" "+unit;
}
function csv(a,b){
    const headers=["amostra"];
    if(rate) headers.push("tempo_s");
    for(const c of channels){
        let label=c.name+" ("+c.unit+")";
        if(/^\s*[=+@-]/.test(label)) label="'"+label;
        headers.push('"'+label.replaceAll('"','""')+'"');
    }
    const rows=[headers.join(",")];
    for(let i=a;i<b;i++){
        const row=[origin+i];
        if(rate) row.push((origin+i)/rate);
        for(const c of channels) row.push(c.values[i]);
        rows.push(row.join(","));
    }
    return rows.join("\r\n")+"\r\n";
}
byId("csv").onclick=()=>{
    const link=document.createElement("a");
    link.href=URL.createObjectURL(new Blob(["\uFEFF",csv(...historyViews[current])],{type:"text/csv;charset=utf-8"}));
    link.download="sinais.csv"; link.click();
    setTimeout(()=>URL.revokeObjectURL(link.href),1000);
};
// Em cada coluna contínua, conserva extremos em ordem temporal e ambas as bordas.
function trace(ctx,values,a,b,w,h,y){
    const step=(b-a-1)/w;
    let previous=-2;
    function point(i){
        const x=b-a===1?w/2:(i-a)/step, py=h*(1-y(values[i]))/2;
        if(i===a || values[i-1]===null){
            ctx.moveTo(x,py);
            if(i+1===b || values[i+1]===null) ctx.fillRect(x-2,py-2,4,4);
        }else if(i!==previous) ctx.lineTo(x,py);
        previous=i;
    }
    for(let i=a;i<b;){
        if(values[i]===null){i++;continue}
        point(i);
        if(step<=4){i++;continue}
        const end=Math.min(b,a+Math.ceil((Math.floor((i-a)/step)+1)*step));
        let lo=i, hi=i;
        for(i++;i<end && values[i]!==null;i++){
            if(values[i]<values[lo]) lo=i;
            if(values[i]>values[hi]) hi=i;
        }
        for(const k of [Math.min(lo,hi),Math.max(lo,hi),i-1]) if(k!==previous) point(k);
    }
}
function renderer(canvas, data, y) {
    const gl=canvas.getContext("webgl",{antialias:true});
    if(!gl) return null;
    const program=gl.createProgram();
    function shader(kind,src){
        const s=gl.createShader(kind);
        gl.shaderSource(s,src); gl.compileShader(s);
        if(!gl.getShaderParameter(s,gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(s));
        gl.attachShader(program,s);
        gl.deleteShader(s);
    }
    shader(gl.VERTEX_SHADER,"attribute vec2 p; uniform vec2 view; void main(){gl_Position=vec4((p.x-view.x)*view.y-1.,p.y,0.,1.);gl_PointSize=4.;}");
    shader(gl.FRAGMENT_SHADER,"precision mediump float; void main(){gl_FragColor=vec4(.32,.93,.8,1.);}");
    gl.linkProgram(program);
    if(!gl.getProgramParameter(program,gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(program));
    gl.useProgram(program);
    const pos=gl.getAttribLocation(program,"p"), view=gl.getUniformLocation(program,"view");
    const vertices=new Float32Array(data.length*2), runs=[];
    let first=0;
    for(let j=0;j<=data.length;j++){
        if(j===data.length || data[j]===null){
            if(first<j) runs.push([first,j]);
            first=j+1;
        }else{
            vertices[2*j]=j; vertices[2*j+1]=y(data[j]);
        }
    }
    gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer());
    gl.bufferData(gl.ARRAY_BUFFER,vertices,gl.STATIC_DRAW);
    gl.enableVertexAttribArray(pos); gl.vertexAttribPointer(pos,2,gl.FLOAT,false,0,0);
    return (a,b)=>{
        gl.viewport(0,0,canvas.width,canvas.height);
        gl.clear(gl.COLOR_BUFFER_BIT);
        gl.uniform2f(view,b-a===1?a-.5:a,2/Math.max(1,b-a-1));
        // Localiza o primeiro trecho que termina depois da borda esquerda.
        let left=0, right=runs.length;
        while(left<right){
            const mid=Math.floor((left+right)/2);
            if(runs[mid][1]<=a) left=mid+1;
            else right=mid;
        }
        for(let k=left;k<runs.length;k++){
            const [s,t]=runs[k];
            if(s>=b) break;
            const i=Math.max(a,s), n=Math.min(b,t)-i;
            if(n>0) gl.drawArrays(n===1?gl.POINTS:gl.LINE_STRIP,i,n);
        }
    };
}
function panel({name,unit,low,high,values}){
    const card=document.createElement("article");
    card.innerHTML="<section><strong></strong><output></output><small></small></section><div><canvas></canvas><i hidden></i></div>";
    document.querySelector("main").append(card);
    card.querySelector("strong").textContent=name+" · "+low+" a "+high+" "+unit;
    const info=card.querySelector("output"), mark=card.querySelector("i");
    const stats=document.createElement("output");
    card.append(stats);
    let lastView=null;
    let canvas=card.querySelector("canvas"), gpu;
    const y=v=>.96*Math.max(-1,Math.min(1,2*(v-low)/(high-low)-1));
    function fallback(){
        const next=canvas.cloneNode();
        canvas.replaceWith(next); canvas=next; gpu=null;
        card.querySelector("small").textContent="Canvas 2D";
    }
    const surface=canvas;
    function connect(){
        try{return renderer(surface,values,y)}
        catch(error){console.warn(error); return null}
    }
    gpu=connect();
    if(gpu){
        card.querySelector("small").textContent="WebGL";
        surface.addEventListener("webglcontextlost",e=>{
            e.preventDefault();
            if(canvas===surface){fallback(); draw(...historyViews[current])}
        });
        surface.addEventListener("webglcontextrestored",()=>{
            const restored=connect();
            if(!restored) return;
            canvas.replaceWith(surface); canvas=surface; gpu=restored;
            card.querySelector("small").textContent="WebGL";
            draw(...historyViews[current]);
        });
    }else fallback();
    const box=mark.parentNode;
    box.addEventListener("wheel",e=>{
        if(e.ctrlKey || !e.deltaY || anchor!==null) return;
        e.preventDefault();
        zoom(e.deltaY>0?2:.5,index(e));
    },{passive:false});
    function index(e){
        const [a,b]=historyViews[current], r=box.getBoundingClientRect();
        return a+Math.round(Math.max(0,Math.min(1,(e.clientX-r.left)/r.width))*(b-a-1));
    }
    box.onpointerdown=e=>{
        if(!e.isPrimary || e.button!==0) return;
        box.setPointerCapture(e.pointerId); anchor=index(e); move(anchor);
    };
    box.onpointermove=e=>{if(e.isPrimary && anchor!==null) move(index(e))};
    box.onpointercancel=()=>{anchor=null; move(null)};
    box.onpointerup=e=>{
        if(!e.isPrimary || anchor===null) return;
        const end=index(e), start=anchor; anchor=null;
        if(start===end) move(end);
        else select(Math.min(start,end),Math.max(start,end)+1);
    };
    function draw(a,b){
        const w=Math.max(1,Math.round(canvas.clientWidth*devicePixelRatio));
        const h=Math.max(1,Math.round(canvas.clientHeight*devicePixelRatio));
        if(canvas.width!==w) canvas.width=w;
        if(canvas.height!==h) canvas.height=h;
        if(gpu) return gpu(a,b);
        const ctx=canvas.getContext("2d");
        ctx.clearRect(0,0,w,h);
        ctx.strokeStyle=ctx.fillStyle="#51ebcc"; ctx.lineWidth=1.5*devicePixelRatio;
        ctx.beginPath();
        trace(ctx,values,a,b,w,h,y);
        ctx.stroke();
    }
    return {
        measure(a,b){
            mark.hidden=cursor===null;
            if(mark.hidden){info.textContent="";return}
            const v=values[cursor], other=anchor??cursor;
            mark.style.left=(b-a===1?50:100*(Math.min(cursor,other)-a)/(b-a-1))+"%";
            mark.style.width=100*Math.abs(cursor-other)/Math.max(1,b-a-1)+"%";
            info.textContent="#"+(origin+cursor)+" · "+(v===null?"lacuna":v.toPrecision(6)+" "+unit);
        },
        draw(a,b){
            if(lastView!==historyViews[current]){
                stats.textContent=summary(values,a,b,unit);
                lastView=historyViews[current];
            }
            draw(a,b);
        }
    };
}
const panels=channels.map(panel);
function move(i){
    cursor=i;
    for(const p of panels) p.measure(...historyViews[current]);
}
function render(){
    const [a,b]=historyViews[current];
    byId("range").textContent="Amostras "+(origin+a)+" – "+(origin+b-1)+" · "+(b-a)+" pontos por canal";
    if(rate) byId("range").textContent+=" · Δt "+Number(((b-a-1)/rate).toPrecision(6))+" s";
    byId("undo").disabled=current===0;
    byId("redo").disabled=current===historyViews.length-1;
    for(const p of panels) p.draw(a,b);
    anchor=null; move(null);
}
function navigate(start,size){
    const a=Math.max(0,Math.min(length0-size,Math.round(start)));
    if(a!==historyViews[current][0] || size!==historyViews[current][1]-a) select(a,a+size);
}
function zoom(factor,center){
    const [a,b]=historyViews[current], n=b-a;
    const size=Math.min(length0,Math.max(1,Math.round(n*factor)));
    const ratio=n===1 ? 0.5 : (center-a)/(n-1);
    navigate(center-ratio*(size-1),size);
}
window.addEventListener("keydown",e=>{
    if(anchor!==null || e.ctrlKey || e.altKey || e.metaKey) return;
    const [a,b]=historyViews[current], n=b-a;
    if(e.key==="Home") select(0,length0);
    else if(e.key==="ArrowLeft" || e.key==="ArrowRight")
        navigate(a+(e.key==="ArrowLeft"?-1:1)*Math.ceil(n/5),n);
    else if(["+","=","-"].includes(e.key)) zoom(e.key==="-"?2:.5,cursor??(a+b-1)/2);
    else return;
    e.preventDefault();
});
function select(a,b){
    const [s,t]=historyViews[current];
    if(a!==s || b!==t) historyViews.splice(++current,Infinity,[a,b]);
    render();
}
byId("undo").onclick=()=>{if(current>0){current--; render()}};
byId("redo").onclick=()=>{if(current+1<historyViews.length){current++; render()}};
byId("reset").onclick=()=>select(0,length0);
window.addEventListener("resize",render);
render();
</script></html>"""
