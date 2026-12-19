import shutil
import subprocess
import unittest

from pymtiger import LivePlot
from pymtiger.scope import scope_html


class ScopeInteraction(unittest.TestCase):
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
        script = scope_html(plot, rate=2).split("<script>")[1].split("</script>")[0]
        dom = """
const assert=require("node:assert/strict"), events={}, elements={}, devicePixelRatio=1;
const window={addEventListener:(k,f)=>events[k]=f};
const noop=()=>{};
class Element {
    constructor(){this.style={};this.parentNode=this;this.clientWidth=this.clientHeight=10}
    querySelector(){return new Element()}
    getContext(k){return k==="webgl"?null:{clearRect:noop,beginPath:noop,moveTo:noop,lineTo:noop,stroke:noop,fillRect:noop}}
    cloneNode(){return new Element()}
    replaceWith(){}
    append(){}
    addEventListener(k,f){events[k]=f}
    getBoundingClientRect(){return {left:0,width:10}}
}
const document={getElementById:k=>elements[k]??=new Element(),
    createElement:()=>new Element(),querySelector:()=>new Element()};
"""
        checks = r"""
assert.match(summary(channels[0].values,0,3,"V"),/2\/3.*Mín -3.*Máx 3.*Média 0.*RMS 3 V/);
assert.match(summary([null],0,1,"V"),/Sem dados/);
events.wheel({deltaY:-1,clientX:0,preventDefault:noop});
assert.deepEqual(historyViews[current],[0,2]);
assert.equal(csv(0,2),"amostra,tempo_s,\"'=A\"\"B (V)\"\r\n2,1,3\r\n3,1.5,\r\n");
events.keydown({key:"ArrowRight",preventDefault:noop});
assert.deepEqual(historyViews[current],[1,3]);
byId("undo").onclick();
assert.deepEqual(historyViews[current],[0,2]);
byId("redo").onclick();
assert.deepEqual(historyViews[current],[1,3]);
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
const chart=panel(channels[0]);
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
"""
        subprocess.run(["node"], input=dom + script + checks, encoding="utf-8",
                       check=True, timeout=10)
