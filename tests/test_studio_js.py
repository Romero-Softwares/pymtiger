"""Executa o JavaScript exportado com um DOM mínimo, sem instalar pacotes."""
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

from pymtiger import Signal
from pymtiger.studio import Studio


DOM = """
class Element {
 constructor(){this.children=[];this.style={};this.selectedIndex=0;this.classList=new Set()
 this.classList.toggle=(k,on=!this.classList.has(k))=>{
  if(on)this.classList.add(k);else this.classList.delete(k)
  return on
 }
 this.classList.contains=k=>this.classList.has(k)}
 append(...nodes){this.children.push(...nodes)}
 replaceChildren(){this.children=[]}
 setAttribute(){}
 focus(){}
 click(){if(!this.disabled)this.onclick()}
 querySelector(k){return this.children.find(e=>e.tag===k)}
}
const nodes={}, Image=Element, get=k=>nodes[k]??=new Element()
const document={body:get('body'),getElementById:get,querySelector:get,
 createElement:tag=>Object.assign(new Element(),{tag}),addEventListener(){}}
get('pick').options=['Metric','Gauge'].map(text=>({text,dataset:{},value:JSON.stringify([text,'sensor'])}))
get('title').value='Painel'
get('cols').value='2'
"""


class EditorLogic(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "Node opcional para testar JavaScript")
    def test_layout_history(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            page = root / "studio.html"
            Studio().editor(page, {"sensor": Signal("Nível", "%", 0, 100)})
            check = """
function check(ok,step){if(!ok)throw Error(step)}
$('add').click()
check(grid.style.maxWidth==='652px','two compact columns')
$('cols').value='1'
draw()
check(grid.style.maxWidth==='320px','one compact column')
$('cols').value='2'
$('copy').click()
check(grid.children.length===2,'copy')
$('pick').selectedIndex=1
$('replace').click()
check(items[1]===choices[1],'replace')
$('undo').click()
check(items[1]===choices[0],'undo')
$('redo').click()
check(items[1]===choices[1],'redo')
$('preview').click()
check(!grid.querySelector('button'),'preview')
$('preview').click()
move(1,0)
check(items[0]===choices[1],'move')
$('undo').click()
move(0,null)
check(items.length===1&&$('redo').disabled,'branch')
"""
            script = page.read_text("utf8").split("<script>")[1].split("</script>")[0]
            subprocess.run(["node", "-"], input=(DOM + script + check).encode(),
                           check=True, timeout=10)
