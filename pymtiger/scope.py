"""Visualizador offline de intervalos sincronizados do LivePlot."""
import json
from collections.abc import Mapping
from dataclasses import asdict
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


class ScopeTrigger:
    """Disparo único. Consulte após cada lote e rearme com reset()."""

    def __init__(self, level, *, before, after, edge="rising", hysteresis=0):
        if edge not in ("rising", "falling"):
            raise ValueError("Borda inválida")
        if any(type(n) is not int or n < 0 for n in (before, after)):
            raise ValueError("Informe quantidades inteiras não negativas")
        self.level, self.hysteresis = float(level), float(hysteresis)
        if not isfinite(self.level) or not isfinite(self.hysteresis) or self.hysteresis < 0:
            raise ValueError("Nível ou histerese inválida")
        self.before, self.after, self.edge = before, after, edge
        self.reset()

    def reset(self, plot=None):
        """Sem fonte, relê o histórico. Com fonte, espera novas amostras."""
        self.index = self._next = self._source = None
        self._armed = False
        if plot is not None:
            self._source = plot
            self._next = max(0, plot.count - 1)

    def poll(self, plot):
        """Retorna [início, fim) quando completo. Detecta perda do histórico."""
        if self.before + self.after + 1 > plot.capacity:
            raise ValueError("Captura maior que o buffer")
        if self._source is not None and self._source is not plot:
            raise ValueError("Rearme antes de trocar a fonte")
        self._source = plot
        stop = plot.count
        first = max(0, stop - plot.capacity)
        if self._next is None:
            self._next = first
        if self.index is None and self._next < first:
            raise BufferError("Amostras perdidas entre consultas")
        sign = 1 if self.edge == "rising" else -1
        while self.index is None and self._next < stop:
            i = self._next
            value = plot.sample(i)
            self._next += 1
            if value is None:
                self._armed = False
                continue
            delta = sign * (value - self.level)
            if delta < 0 and delta <= -self.hysteresis:
                self._armed = True
            elif self._armed and delta >= 0:
                self._armed = False
                if i >= self.before:
                    self.index = i
        if self.index is not None:
            start, end = self.index - self.before, self.index + self.after + 1
            if start < first:
                raise BufferError("Captura expirada")
            if end <= stop:
                return start, end


def _capture(*plots, rate=None, tooltip=None, markers=(), bounds=None, details=None):
    """Captura canais sincronizados. details mapeia índices absolutos a campos."""
    from .ui import Tooltip

    if tooltip is None:
        tooltip = Tooltip("Amostra", background="#102338", border="#51ebcc")
    if not isinstance(tooltip, Tooltip):
        raise TypeError("Use Tooltip")
    if rate is not None:
        rate = float(rate)
        if not isfinite(rate) or rate <= 0:
            raise ValueError("Taxa de amostragem inválida")
    if not plots:
        raise ValueError("Informe pelo menos um canal")
    intervals = [plot.interval() for plot in plots]
    start = max(a for a, _ in intervals)
    stop = min(b for _, b in intervals)
    if bounds is not None:
        start, stop = bounds
        if any(type(i) is not int for i in (start, stop)) or any(
            start < max(0, p.count - p.capacity) or stop > p.count for p in plots
        ):
            raise ValueError("Intervalo fora do histórico comum")
    if start >= stop:
        raise ValueError("Sem amostras em comum")
    channels = []
    for plot in plots:
        s = plot.signal
        channels.append(dict(name=s.name, unit=s.unit, low=s.low, high=s.high,
                             values=[plot.sample(i) for i in range(start, stop)]))
    notes = []
    for index, label in markers:
        if type(index) is not int or not start <= index < stop or not isinstance(label, str):
            raise ValueError("Marcador inválido")
        notes.append([index - start, label])
    records = []
    if details is not None:
        if not isinstance(details, Mapping):
            raise TypeError("details deve mapear índices a campos")
        for index, fields in details.items():
            if type(index) is not int or not start <= index < stop:
                raise ValueError("Detalhe fora da captura")
            if not isinstance(fields, Mapping):
                raise TypeError("Informe campos por amostra")
            for key, value in fields.items():
                if not isinstance(key, str) or not key.strip():
                    raise ValueError("Nome de campo inválido")
                if type(value) not in (str, int, float, bool, type(None)):
                    raise TypeError("Use valores escalares nos detalhes")
                if isinstance(value, float) and not isfinite(value):
                    raise ValueError("Detalhe não finito")
            if fields:
                records.append([index - start, list(fields.items())])
    config = dict(tip=asdict(tooltip), notes=notes, records=records)
    return start, channels, rate, config


def scope_html(*plots, rate=None, tooltip=None, markers=(), bounds=None, details=None):
    """Gera a página autônoma de inspeção de sinais."""
    start, channels, rate, config = _capture(
        *plots, rate=rate, tooltip=tooltip, markers=markers, bounds=bounds, details=details
    )
    template = _PAGE.replace("__RATE__", json.dumps(rate))
    # Insere os dados uma única vez, inclusive quando um nome contém um token.
    head, tail = template.split("__DATA__")
    payload = json.dumps([start, channels], separators=(",", ":"), allow_nan=False)
    return (head.replace("__CONFIG__", json.dumps(config).replace("<", "\\u003c")) +
            payload.replace("<", "\\u003c") + tail)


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
#tip{position:fixed;z-index:5;pointer-events:none;white-space:pre-wrap;overflow-wrap:anywhere;box-sizing:border-box;max-height:80vh;overflow:hidden}
aside{position:absolute;inset:0;pointer-events:none;overflow:hidden}
aside span{position:absolute;height:100%;border-left:2px dashed currentColor;font:bold 13px monospace;white-space:nowrap}
aside b{background:#091222;padding:2px 5px}
article output{display:block;margin-top:6px}
#measure{color:#ffce78}button:hover{background:#305179}
#details{display:block;white-space:pre-wrap;overflow-wrap:anywhere;max-height:10em;overflow:auto}
</style>
<header><h1>Inspeção de sinais</h1><button id="undo">Desfazer</button>
<button id="redo">Refazer</button><button id="reset">Vista inicial</button></header>
<p>Arraste para ampliar um trecho. Clique para medir uma amostra em todos os canais.</p>
<nav><output id="range"></output><button id="csv">Exportar CSV</button></nav>
<p>Arraste para ampliar no tempo. Alt + arraste seleciona uma área. Alt + roda ajusta a escala vertical do canal. Roda ou + e − ampliam no tempo. Home restaura a vista.</p>
<nav><button id="pinA">Fixar A</button><button id="pinB">Fixar B</button>
<button id="clear">Limpar A/B</button><button id="note">Anotar</button>
<button id="save">Salvar sessão HTML</button><output id="measure"></output></nav>
<p>A e B fixam cursores. Arraste as linhas para movê-los. M anota. Shift + ← ou → percorre amostras. Shift + arraste desloca. Esc limpa a leitura.</p>
<section id="notes"></section>
<main></main><output id="details"></output><output id="tip" role="tooltip" hidden></output>
<script>
"use strict";
const config=__CONFIG__;
const [origin,channels]=__DATA__;
const rate=__RATE__;
const initialAxes=channels.map(()=>[-1,1]);
const length0=channels[0].values.length, historyViews=[[0,length0,initialAxes]];
let current=0, anchor=null, cursor=null, dragging=-1;
const byId=id=>document.getElementById(id);
const {tip,notes}=config, bubble=byId("tip"), source=document.currentScript;
const pins=config.pins??[null,null];
const records=new Map(config.records.map(([i,fields])=>[i,new Map(fields)]));
const fieldNames=[...new Set(config.records.flatMap(([,fields])=>fields.map(([key])=>key)))];
if(config.view) historyViews.push(config.view), current++;
const shell=source ? "<!doctype html><html lang='pt-BR'>"+document.head.outerHTML+
    "<body>"+Array.from(document.body.children).filter(el=>el!==source).map(el=>el.outerHTML).join("") : "";
Object.assign(bubble.style,{background:tip.background,color:tip.color,
    border:tip.border?"1px solid "+tip.border:"none",fontSize:tip.font_size+"px",
    padding:tip.padding+"px",borderRadius:tip.radius+"px",maxWidth:"min(94vw,"+tip.max_width+"px)"});
function saveSession(){
    const state=JSON.stringify({...config,pins,view:historyViews[current]}).replaceAll("<","\\u003c");
    const code=source.textContent.replace(/^const config=.*;$/m,()=>"const config="+state+";");
    const link=document.createElement("a");
    link.href=URL.createObjectURL(new Blob([shell,"\x3cscript>",code,"<\/script></body></html>"],
        {type:"text/html;charset=utf-8"}));
    link.download="inspecao.html"; link.click();
    setTimeout(()=>URL.revokeObjectURL(link.href),1000);
}
byId("save").onclick=saveSession;
const fmtValue=v=>v===null?"lacuna":String(Number(v.toPrecision(7)));
function hover(e,i){
    move(i);
    bubble.textContent=tip.text+" #"+(origin+i)+(rate?" · "+fmtValue((origin+i)/rate)+" s":"")+
        channels.map(c=>"\n"+c.name+"  "+fmtValue(c.values[i])+" "+c.unit).join("")+
        notes.filter(([j])=>j===i).map(([,s])=>"\n◆ "+s).join("")+detailText(i);
    bubble.hidden=false;
    const w=bubble.offsetWidth,h=bubble.offsetHeight;
    bubble.style.left=Math.max(0,e.clientX+w+16>window.innerWidth?e.clientX-w-12:e.clientX+12)+"px";
    bubble.style.top=Math.max(0,Math.min(e.clientY+14,window.innerHeight-h-4))+"px";
}
function pin(k){
    if(cursor===null) return;
    pins[k]=cursor; instruments();
}
byId("pinA").onclick=()=>pin(0);
byId("pinB").onclick=()=>pin(1);
byId("clear").onclick=()=>{pins.fill(null); instruments()};
byId("note").onclick=()=>{
    if(cursor===null) return;
    const label=window.prompt("Anotação em #"+(origin+cursor));
    if(label?.trim()){notes.push([cursor,label.trim()]); instruments()}
};
function instruments(){
    const [u,v]=pins;
    let text=pins.map((p,k)=>(k?"B":"A")+(p===null?" —":" #"+(origin+p))).join(" · ");
    if(u!==null && v!==null){
        text+=" · Δn "+(v-u);
        if(rate) text+=" · Δt "+fmtValue((v-u)/rate)+" s"+(u===v?"":" · 1/|Δt| "+fmtValue(rate/Math.abs(v-u))+" Hz");
    }
    byId("measure").textContent=text;
    const list=byId("notes");
    list.textContent="";
    notes.forEach(([i,label],k)=>{
        const jump=document.createElement("button"), del=document.createElement("button");
        jump.textContent="#"+(origin+i)+" · "+label;
        jump.onclick=()=>{const [a,b]=historyViews[current];navigate(i-(b-a-1)/2,b-a);move(i)};
        del.textContent="×"; del.title="Excluir "+label;
        del.onclick=()=>{notes.splice(k,1);instruments()};
        list.append(jump,del);
    });
    for(const p of panels) p.decorate(...historyViews[current]);
}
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
function detailText(i){
    const fields=records.get(i);
    return fields?Array.from(fields,([k,v])=>"\n"+k+": "+(v??"—")).join(""):"";
}
function csvText(label){
    if(/^\s*[=+@-]/.test(label)) label="'"+label;
    return '"'+label.replaceAll('"','""')+'"';
}
function csv(a,b){
    const headers=["amostra"];
    if(rate) headers.push("tempo_s");
    for(const c of channels){
        headers.push(csvText(c.name+" ("+c.unit+")"));
    }
    for(const key of fieldNames) headers.push(csvText("Detalhe · "+key));
    const rows=[headers.join(",")];
    for(let i=a;i<b;i++){
        const row=[origin+i];
        if(rate) row.push((origin+i)/rate);
        for(const c of channels) row.push(c.values[i]);
        const fields=records.get(i);
        for(const key of fieldNames){
            const v=fields?.get(key);
            row.push(typeof v==="string"?csvText(v):v);
        }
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
    shader(gl.VERTEX_SHADER,"attribute vec2 p; uniform vec2 view,axis; void main(){gl_Position=vec4((p.x-view.x)*view.y-1.,(p.y-axis.x)*axis.y,0.,1.);gl_PointSize=4.;}");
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
    const axis=gl.getUniformLocation(program,"axis");
    return (a,b,center,gain)=>{
        gl.uniform2f(axis,center,gain);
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
function panel({name,unit,low,high,values},channel){
    const card=document.createElement("article");
    card.innerHTML="<section><strong></strong><output></output><small></small></section><div><canvas></canvas><i hidden></i></div>";
    document.querySelector("main").append(card);
    card.querySelector("strong").textContent=name+" · "+low+" a "+high+" "+unit;
    const info=card.querySelector("output"), mark=card.querySelector("i");
    const stats=document.createElement("output");
    card.append(stats);
    let lastView=null, lastPins=null;
    let canvas=card.querySelector("canvas"), gpu;
    const y=v=>2*((v-low)/(high-low))-1;
    const limits=()=>historyViews[current][2][channel];
    function rescale(a,b,lo,hi){
        const axes=historyViews[current][2].slice();
        axes[channel]=[lo,hi];
        select(a,b,axes);
    }
    function fraction(e){
        const r=box.getBoundingClientRect();
        return Math.max(0,Math.min(1,(.98-(e.clientY-r.top)/r.height)/.96));
    }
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
    const layer=document.createElement("aside"), reading=document.createElement("output");
    box.append(layer);card.append(reading);
    let pan=false, pinnedClick=false, area=false, startY;
    box.addEventListener("wheel",e=>{
        if(e.ctrlKey || !e.deltaY || anchor!==null) return;
        e.preventDefault();
        if(e.altKey){
            const [lo,hi]=limits(), t=fraction(e);
            const size=Math.min(2,Math.max(.0001,(hi-lo)*(e.deltaY>0?2:.5)));
            if(size===hi-lo) return;
            const bottom=Math.max(-1,Math.min(1-size,lo+t*(hi-lo-size)));
            const [a,b]=historyViews[current];
            rescale(a,b,bottom,bottom+size);
            return;
        }
        zoom(e.deltaY>0?2:.5,index(e));
    },{passive:false});
    function index(e){
        const [a,b]=historyViews[current], r=box.getBoundingClientRect();
        return a+Math.round(Math.max(0,Math.min(1,(e.clientX-r.left)/r.width))*(b-a-1));
    }
    function hit(e){
        const [a,b]=historyViews[current], r=box.getBoundingClientRect();
        const distance=pins.map(i=>i===null || i<a || i>=b ? Infinity :
            Math.abs(e.clientX-r.left-r.width*(b-a===1?.5:(i-a)/(b-a-1))));
        if(Math.min(...distance)>7) return -1;
        if(distance[0]===distance[1]) return e.clientY-r.top<22?0:1;
        return distance[0]<distance[1]?0:1;
    }
    box.onpointerdown=e=>{
        if(!e.isPrimary || e.button!==0 || anchor!==null) return;
        bubble.hidden=true; pan=e.shiftKey; pinnedClick=false;
        area=e.altKey && !pan; startY=fraction(e);
        dragging=pan || area ? -1 : hit(e);
        box.setPointerCapture(e.pointerId); anchor=index(e); move(anchor);
    };
    box.onpointermove=e=>{
        if(!e.isPrimary) return;
        if(anchor!==null){
            move(index(e));
            if(area){
                const endY=fraction(e);
                mark.style.top=(98-96*Math.max(startY,endY))+"%";
                mark.style.bottom=(2+96*Math.min(startY,endY))+"%";
            }
        }else{
            canvas.style.cursor=!e.shiftKey && !e.altKey && hit(e)>=0?"ew-resize":"crosshair";
            if(!pinnedClick) hover(e,index(e));
        }
    };
    box.onpointerleave=()=>{bubble.hidden=true;pinnedClick=false};
    box.onpointercancel=e=>{if(e.isPrimary){anchor=null; dragging=-1; move(null)}};
    box.onpointerup=e=>{
        if(!e.isPrimary || anchor===null) return;
        const end=index(e), start=anchor; anchor=null;
        if(dragging>=0){
            move(end);pin(dragging);dragging=-1;pinnedClick=true;
        }else if(area && Math.abs(startY-fraction(e))*box.clientHeight>=5){
            const [lo,hi]=limits(), endY=fraction(e);
            const [a,b]=historyViews[current];
            const lower=lo+(hi-lo)*Math.min(startY,endY);
            const upper=lo+(hi-lo)*Math.max(startY,endY);
            const width=Math.max(.0001,upper-lower), bottom=Math.min(lower,1-width);
            rescale(start===end?a:Math.min(start,end),start===end?b:Math.max(start,end)+1,bottom,bottom+width);
        }else if(pan){
            const [a,b]=historyViews[current];navigate(a+start-end,b-a);move(null);
        }else if(start===end){pinnedClick=true;hover(e,end)}
        else select(Math.min(start,end),Math.max(start,end)+1);
    };
    function draw(a,b){
        const w=Math.max(1,Math.round(canvas.clientWidth*devicePixelRatio));
        const h=Math.max(1,Math.round(canvas.clientHeight*devicePixelRatio));
        if(canvas.width!==w) canvas.width=w;
        if(canvas.height!==h) canvas.height=h;
        const [lo,hi]=limits(), center=(lo+hi)/2, gain=1.92/(hi-lo);
        const label=x=>Number((low+(high-low)*((x+1)/2)).toPrecision(10));
        card.querySelector("strong").textContent=name+" · "+label(lo)+" a "+label(hi)+" "+unit;
        if(gpu) return gpu(a,b,center,gain);
        const ctx=canvas.getContext("2d");
        ctx.clearRect(0,0,w,h);
        ctx.strokeStyle=ctx.fillStyle="#51ebcc"; ctx.lineWidth=1.5*devicePixelRatio;
        ctx.beginPath();
        trace(ctx,values,a,b,w,h,v=>(y(v)-center)*gain);
        ctx.stroke();
    }
    return {
        decorate(a,b){
            if(cursor===null) pinnedClick=false;
            layer.textContent="";
            function line(i,label,color,row){
                if(i===null || i<a || i>=b) return;
                const el=document.createElement("span"), tag=document.createElement("b");
                const x=b-a===1?50:100*(i-a)/(b-a-1);
                el.style.left="min("+x+"%, calc(100% - 2px))";
                el.style.color=color;
                tag.style.position="absolute";tag.style.top=row*22+"px";
                if(x>50) tag.style.right="0";
                tag.textContent=label;el.append(tag);layer.append(el);
            }
            const [u,v]=pins;
            line(u,"A","#ffce78",0);line(v,"B","#cbb2ff",1);
            for(const [i,label] of notes) line(i,label,"#91cbff",2);
            if(lastPins && lastPins[0]===u && lastPins[1]===v) return;
            lastPins=[u,v];
            reading.textContent=pins.map((i,k)=>i===null?"":(k?"B ":"A ")+fmtValue(values[i])+" "+unit).filter(Boolean).join(" · ");
            if(u!==null && v!==null){
                const d=values[u]===null || values[v]===null?null:values[v]-values[u];
                reading.textContent+=" · Δ "+fmtValue(d)+" "+unit+" · "+summary(values,Math.min(u,v),Math.max(u,v)+1,unit);
            }
        },
        measure(a,b){
            mark.style.top=mark.style.bottom="0";
            mark.hidden=cursor===null;
            if(mark.hidden){info.textContent="";return}
            const v=values[cursor], other=dragging>=0?cursor:(anchor??cursor);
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
    byId("details").textContent=records.has(i)?"Amostra #"+(origin+i)+detailText(i):"";
    for(const id of ["pinA","pinB","note"]) byId(id).disabled=i===null;
    for(const p of panels) p.measure(...historyViews[current]);
}
function render(){
    const [a,b]=historyViews[current];
    byId("range").textContent="Amostras "+(origin+a)+" – "+(origin+b-1)+" · "+(b-a)+" pontos por canal";
    if(rate) byId("range").textContent+=" · Δt "+Number(((b-a-1)/rate).toPrecision(6))+" s";
    byId("undo").disabled=current===0;
    byId("redo").disabled=current===historyViews.length-1;
    for(const p of panels) p.draw(a,b);
    anchor=null; dragging=-1; bubble.hidden=true; move(null); instruments();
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
    if(e.key==="Escape"){bubble.hidden=true;move(null)}
    else if(e.key==="a" || e.key==="A") pin(0);
    else if(e.key==="b" || e.key==="B") pin(1);
    else if(e.key==="m" || e.key==="M") byId("note").onclick();
    else if(e.key==="Home") select(0,length0,initialAxes);
    else if(e.shiftKey && (e.key==="ArrowLeft" || e.key==="ArrowRight")){
        const delta=e.key==="ArrowLeft"?-1:1;
        const next=cursor===null?(delta>0?a:b-1):Math.max(0,Math.min(length0-1,cursor+delta));
        if(next<a || next>=b) navigate(a+delta,n);
        bubble.hidden=true;
        move(next);
    }
    else if(e.key==="ArrowLeft" || e.key==="ArrowRight")
        navigate(a+(e.key==="ArrowLeft"?-1:1)*Math.ceil(n/5),n);
    else if(["+","=","-"].includes(e.key)) zoom(e.key==="-"?2:.5,cursor??(a+b-1)/2);
    else return;
    e.preventDefault();
});
function select(a,b,axes=historyViews[current][2]){
    const [s,t,previous]=historyViews[current];
    if(a!==s || b!==t || axes!==previous) historyViews.splice(++current,Infinity,[a,b,axes]);
    render();
}
byId("undo").onclick=()=>{if(current>0){current--; render()}};
byId("redo").onclick=()=>{if(current+1<historyViews.length){current++; render()}};
byId("reset").onclick=()=>select(0,length0,initialAxes);
window.addEventListener("resize",render);
render();
</script></html>"""
