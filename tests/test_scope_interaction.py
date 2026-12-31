import shutil
import subprocess
import unittest

from pymtiger import LivePlot
from pymtiger.scope import scope_html


class ScopeInteraction(unittest.TestCase):
    def test_details(self):
        plot = LivePlot("A", "V", -5, 5)
        plot.extend([1, 2])
        page = scope_html(plot, bounds=(1, 2), details={1: {"ID": "</script>"}})
        self.assertIn(r'[[0, [["ID", "\u003c/script>"]]]]', page)
        for details in ({0: {"x": 1}}, {1: {" ": 2}}, {1: {"x": float("nan")}}):
            with self.assertRaises(ValueError):
                scope_html(plot, bounds=(1, 2), details=details)
        with self.assertRaises(TypeError):
            scope_html(plot, details={1: {"x": []}})

    def test_rate(self):
        plot = LivePlot("A", "V", -5, 5)
        plot.push(1)
        for rate in (0, -1, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                scope_html(plot, rate=rate)
        self.assertIn("const rate=null;", scope_html(plot))

    @unittest.skipUnless(shutil.which("node"), "Node opcional para testar o HTML")
    def test_offline(self):
        plot = LivePlot('=A"B', "V", -5, 5, capacity=4)
        plot.extend([0, 0, 3, None, -3, 0])
        page = scope_html(plot, rate=2, details={3: {"Sensor": '=A"B', "Erro": 0}})
        script = page.split("<script>")[1].split("</script>")[0]
        dom = """
const assert=require("node:assert/strict"), events={}, elements={}, devicePixelRatio=1;
const window={addEventListener:(k,f)=>events[k]=f};
const noop=()=>{};
class Element {
    constructor(){this.style={};this.parentNode=this;this.clientWidth=this.clientHeight=10}
    querySelector(key){const el=new Element();if(key==="i")events.box=el;return el}
    setPointerCapture(){}
    click(){}
    getContext(k){return k==="webgl"?null:{clearRect:noop,beginPath:noop,moveTo:noop,lineTo:noop,stroke:noop,fillRect:noop}}
    cloneNode(){return new Element()}
    replaceWith(){}
    append(...items){this.children=(this.children||[]).concat(items)}
    addEventListener(k,f){events[k]=f}
    getBoundingClientRect(){return {left:0,width:10,top:0,height:10}}
}
const document={currentScript:{textContent:"const config={};"},head:{outerHTML:""},body:{children:[]},
    getElementById:k=>elements[k]??=new Element(),
    createElement:()=>new Element(),querySelector:()=>new Element()};
"""
        checks = r"""
assert.match(summary(channels[0].values,0,3,"V"),/2\/3.*Mín -3.*Máx 3.*Média 0.*RMS 3 V/);
assert.match(summary([null],0,1,"V"),/Sem dados/);
events.wheel({deltaY:-1,clientX:0,preventDefault:noop});
assert.deepEqual(historyViews[current],[0,2,[[-1,1]]]);
assert.equal(csv(0,2),"amostra,tempo_s,\"'=A\"\"B (V)\",\"Detalhe · Sensor\",\"Detalhe · Erro\"\r\n2,1,3,,\r\n3,1.5,,\"'=A\"\"B\",0\r\n");
const step=()=>events.keydown({key:"ArrowRight",shiftKey:true,preventDefault:noop});
step();step();
assert.equal(cursor,1);
assert.match(byId("details").textContent,/#3.*Sensor: =A"B.*Erro: 0/s);
step();
assert.equal(cursor,2);
assert.deepEqual(historyViews[current],[1,3,initialAxes]);
assert.equal(byId("details").textContent,"");
byId("undo").onclick();
events.keydown({key:"ArrowRight",preventDefault:noop});
assert.deepEqual(historyViews[current],[1,3,initialAxes]);
byId("undo").onclick();
assert.deepEqual(historyViews[current],[0,2,initialAxes]);
byId("redo").onclick();
assert.deepEqual(historyViews[current],[1,3,initialAxes]);
events.wheel({altKey:true,deltaY:-1,clientY:5,preventDefault:noop});
assert.deepEqual(historyViews[current],[1,3,[[-.5,.5]]]);
events.wheel({altKey:true,deltaY:1,clientY:5,preventDefault:noop});
assert.deepEqual(historyViews[current],[1,3,initialAxes]);
byId("undo").onclick();
assert.deepEqual(historyViews[current],[1,3,[[-.5,.5]]]);
byId("redo").onclick();
const values=Array(100000).fill(0), points=[];
values[12]=1; values[13]=-1; values[15]=null;
trace({moveTo:()=>points.push("M"),lineTo:(x,y)=>points.push(y)},values,0,values.length,100,10,x=>x);
assert.deepEqual(points.slice(0,5),["M",0,10,5,"M"]);
assert.ok(points.length<=405);
const draws=[];
let uploads=0, resets=0, clears=0;
const gl=new Proxy({
    POINTS:1,LINE_STRIP:2,getShaderParameter:()=>true,getProgramParameter:()=>true,
    bufferData:()=>uploads++,drawArrays:(...args)=>draws.push(args)
},{get:(obj,key)=>obj[key]??noop});
const original=Element.prototype.getContext;
Element.prototype.getContext=function(k){
    if(k==="webgl") return gl;
    return {...original(k),clearRect:()=>clears++};
};
Object.defineProperty(Element.prototype,"width",{
    get(){return this.w},set(w){this.w=w;resets++}
});
const chart=panel(channels[0],0);
chart.draw(0,4);
assert.deepEqual(draws,[[1,0,1],[2,2,2]]);
chart.draw(1,3);
assert.deepEqual(draws.at(-1),[1,2,1]);
assert.equal(uploads,1);
assert.equal(resets,1);
cursor=2;
events.webglcontextlost({preventDefault:noop});
assert.equal(clears,1);
events.webglcontextrestored();
assert.equal(uploads,2);
assert.equal(draws.length,4);
assert.deepEqual(draws.at(-1),[1,2,1]);
assert.equal(cursor,2);
hover({clientX:5,clientY:6},1);
assert.match(bubble.textContent,/#3.*1.5 s/);
assert.ok(bubble.textContent.includes("lacuna"));
assert.ok(bubble.textContent.includes("Erro: 0"));
move(0);pin(0);move(2);pin(1);
assert.match(byId("measure").textContent,/Δt 1 s.*1 Hz/);
window.prompt=()=>"</script> $&";
byId("note").onclick();
assert.deepEqual(notes,[[2,"</script> $&"]]);
select(1,3);
assert.deepEqual(pins,[0,2]);
assert.equal(bubble.hidden,true);
byId("clear").onclick();
assert.deepEqual(pins,[null,null]);
byId("reset").onclick();
const box=events.box;
const at=(clientX,clientY,altKey=false)=>({clientX,clientY,altKey,isPrimary:true,button:0});
box.onpointerdown(at(10,8,true));
box.onpointermove(at(3,2,true));
box.onpointerup(at(3,2,true));
assert.deepEqual(historyViews[current].slice(0,2),[1,4]);
const [lo,hi]=historyViews[current][2][0];
assert.ok(Math.abs(lo+.625)<1e-9 && Math.abs(hi-.625)<1e-9);
move(1);pin(0);move(3);pin(1);
box.onpointerdown(at(0,5));
box.onpointermove(at(5,5));
box.onpointerup(at(5,5));
assert.deepEqual(pins,[2,3]);
assert.deepEqual(historyViews[current].slice(0,2),[1,4]);
let saved;
URL.createObjectURL=blob=>{saved=blob;return "blob:test"};
saveSession();
saved.text().then(text=>{
    const state=JSON.parse(text.match(/const config=(.*);<\/script>/)[1]);
    assert.deepEqual(state.view,[1,4,[[lo,hi]]]);
    assert.deepEqual(state.pins,[2,3]);
});
events.keydown({key:"Home",preventDefault:noop});
assert.deepEqual(historyViews[current],[0,4,[[-1,1]]]);
"""
        subprocess.run(["node"], input=dom + script + checks, encoding="utf-8",
                       check=True, timeout=10)
