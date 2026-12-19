"""Editor offline, componentes e extensões explicitamente habilitadas."""
from base64 import b64encode
from html import escape
from importlib.metadata import entry_points
import json
import logging
from pathlib import Path

from . import Dashboard, Gauge, Metric, Tank, Trend


def configure(level="INFO", filename=None):
    """Configura apenas o logger pymtiger."""
    logger = logging.getLogger("pymtiger")
    logger.setLevel(level)
    handler = logging.FileHandler(filename, encoding="utf8") if filename else logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    for old in logger.handlers[:]:
        if getattr(old, "_pymtiger", False):
            logger.removeHandler(old)
            old.close()
    handler._pymtiger = True
    logger.addHandler(handler)
    logger.propagate = False
    return logger


class TigerError(Exception):
    """Erro de execução de uma operação supervisionada."""


def run(action, *args, **kwargs):
    """Registra e encadeia uma falha sem capturar interrupções."""
    try:
        return action(*args, **kwargs)
    except Exception as error:
        logging.getLogger("pymtiger").error("Falha em %s (%s)", getattr(action, "__name__", "ação"),
                                           type(error).__name__)
        raise TigerError("Falha na operação") from error


class Studio:
    """Catálogo local de instrumentos e layouts salvos em JSON."""
    def __init__(self):
        self.components = {cls.__name__: cls for cls in (Metric, Gauge, Tank, Trend)}
        self.enabled = {}

    def register(self, name, factory):
        if not name or name in self.components or not callable(factory):
            raise ValueError("Componente duplicado ou inválido")
        self.components[name] = factory

    def plugins(self):
        return sorted(ep.name for ep in entry_points(group="pymtiger.components"))

    def enable(self, name):
        ep, = entry_points(group="pymtiger.components", name=name)
        self.register(name, run(ep.load))
        self.enabled[name] = ep

    def disable(self, name):
        del self.enabled[name]
        del self.components[name]

    def dashboard(self, path, signals):
        layout = json.loads(Path(path).read_text("utf8"))
        columns = layout["columns"]
        if type(columns) is not int or not 1 <= columns <= 6:
            raise ValueError("Use de uma a seis colunas")
        widgets = [self.components[kind](signals[key]) for kind, key in layout["items"]]
        return Dashboard(layout["title"], *widgets, columns=columns)

    def editor(self, path, signals):
        options = []
        for kind, factory in self.components.items():
            for key, signal in signals.items():
                svg = Dashboard(key, factory(signal), columns=1).svg()
                image = b64encode(svg.encode()).decode()
                value = escape(json.dumps([kind, key]))
                options.append(f'<option data-img="{image}" value="{value}">{escape(kind)} · {escape(key)}</option>')
        Path(path).write_text(_EDITOR.replace("OPTIONS", "".join(options)), "utf8")


_EDITOR = """<!doctype html><html lang="pt-BR"><meta charset=utf-8>
<title>PyMTiger | Editor</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
body{background:#10151e;color:#edf4ff;font:14px system-ui;margin:clamp(8px,2vw,20px)}
header,article{display:flex;align-items:center;flex-wrap:wrap;gap:10px}
button,input,select{font:inherit;background:#233244;color:inherit;border:1px solid #567;
border-radius:7px;padding:7px}button{cursor:pointer}button:hover,:focus-visible{outline:3px solid #51dfc3}
#save{color:#10151e;background:#51dfc3;font-weight:bold}
main{display:grid;gap:12px;margin:12px 0;grid-template-columns:repeat(auto-fill,minmax(min(100%,280px),1fr))}
article{background:#192431;padding:8px;border-radius:12px;gap:6px;min-width:0;max-width:304px}
article button{font-size:13px;padding:6px}
img{width:100%;min-width:0;height:auto}h1{font-size:22px;font-weight:500;margin:0 0 12px}output{display:block;margin-top:16px}
button:disabled{opacity:.5;cursor:default}input,select{max-width:100%;box-sizing:border-box}
article.active{box-shadow:inset 0 0 0 2px #51dfc3}
body.preview header,body.preview article button,body.preview output{display:none}
body.preview article{box-shadow:none}
</style><h1>PyMTiger · Editor de painéis</h1>
<header><input id="title" aria-label="Título" value="Operação">
<label>Colunas <input type=number required min=1 max=6 value=2 id="cols"></label>
<select aria-label="Instrumento e sinal" id="pick">OPTIONS</select>
<button id="add">Adicionar</button><button id="save">Salvar JSON</button>
<label>Abrir JSON <input id="load" type=file accept=".json"></label></header>
<header>
<button id="undo">Desfazer</button><button id="redo">Refazer</button>
<button id="replace">Aplicar ao selecionado</button><button id="copy">Duplicar</button>
</header>
<button id="preview" aria-pressed="false">Prévia</button>
<output role=status aria-atomic="true"></output><main aria-label="Instrumentos do painel"></main>
<script>
const $=id=>document.getElementById(id), grid=document.querySelector('main'),
statusLine=document.querySelector('output'), choices=Array.from($('pick').options)
let items=[],drag,selected=-1
const past=[],future=[]
function snapshot(){
 return {title:$('title').value,columns:+$('cols').value,items:items.slice(),selected}
}
let current=snapshot()
function commit(index,message){
 past.push(current)
 if(past.length>100)past.shift()
 future.length=0
 selected=index
 current=snapshot()
 draw(document.activeElement?.matches('input')?null:index,message)
}
function restore(from,to){
 if(!from.length)return
 to.push(current)
 current=from.pop()
 items=current.items.slice()
 $('title').value=current.title
 $('cols').value=current.columns
 selected=current.selected
 draw(selected)
}
$('undo').onclick=()=>restore(past,future)
$('redo').onclick=()=>restore(future,past)
document.addEventListener('keydown',e=>{
 if(!(e.ctrlKey||e.metaKey)||e.target.matches('input,select')||document.body.classList.contains('preview'))return
 const key=e.key.toLowerCase()
 if(key==='z'||key==='y'){
  e.preventDefault()
  $(key==='y'||e.shiftKey?'redo':'undo').click()
 }
})
$('preview').onclick=()=>{
 const on=document.body.classList.toggle('preview')
 $('preview').setAttribute('aria-pressed',String(on))
 $('preview').textContent=on?'Voltar à edição':'Prévia'
 document.querySelector('h1').textContent=on?current.title:'PyMTiger · Editor de painéis'
 draw()
}
function draw(focus,message=''){
 $('undo').disabled=!past.length
 $('redo').disabled=!future.length
 $('copy').disabled=$('replace').disabled=selected<0
 const preview=document.body.classList.contains('preview')
 grid.replaceChildren()
 const columns=Math.min(6,Math.max(1,+$('cols').value||1))
 grid.style.maxWidth=(columns*320+(columns-1)*12)+'px'
 items.forEach((option,i)=>{
  const card=document.createElement('article'),img=new Image()
  img.src='data:image/svg+xml;base64,'+option.dataset.img
  img.alt=option.text
  const label=option.text+', posição '+(i+1)+' de '+items.length
  card.setAttribute('aria-label',label)
  card.append(img)
  if(preview){grid.append(card);return}
  card.classList.toggle('active',i===selected)
  const select=document.createElement('button')
  select.textContent=i===selected?'Selecionado':'Selecionar'
  select.setAttribute('aria-pressed',String(i===selected))
  select.onclick=img.onclick=()=>{
   current.selected=selected=i
   $('pick').selectedIndex=choices.indexOf(option)
   draw(i)
  }
  card.append(select)
  card.draggable=true
  card.ondragstart=e=>{drag=i;e.dataTransfer.setData('text/plain',String(i))}
  card.ondragend=()=>drag=undefined
  card.ondragover=e=>e.preventDefault()
  card.ondrop=e=>{e.preventDefault();if(drag!=null){move(drag,i);drag=undefined}}
  for(const [text,j] of [['Anterior',i-1],['Próximo',i+1],['Remover',null]]){
   const button=document.createElement('button')
   button.textContent=text
   button.setAttribute('aria-label',text+' · '+label)
   button.disabled=j!==null&&(j<0||j>=items.length)
   button.onclick=()=>move(i,j)
   card.append(button)
  }
  grid.append(card)
 })
 statusLine.textContent=message+(items.length===0 ? 'Nenhum instrumento. Escolha um instrumento e clique em Adicionar.'
  : items.length===1 ? '1 instrumento'
  : items.length+' instrumentos · Arraste ou use os botões para reordenar.')
 if(focus!=null)(grid.children[focus]?.querySelector('button:enabled')||$('add')).focus()
}
function move(i,j){
 if(i===j)return
 const [item]=items.splice(i,1)
 if(j!==null)items.splice(j,0,item)
 commit(j??Math.min(i,items.length-1),item.text+(j===null?' removido. ':' movido para a posição '+(j+1)+'. '))
}
$('add').onclick=()=>{
 if($('pick').selectedIndex<0)return
 items.push(choices[$('pick').selectedIndex])
 commit(items.length-1)
}
$('copy').onclick=()=>{
 items.splice(selected+1,0,items[selected])
 commit(selected+1,'Instrumento duplicado. ')
}
$('replace').onclick=()=>{
 const option=choices[$('pick').selectedIndex]
 if(!option||items[selected]===option)return
 items[selected]=option
 commit(selected,'Instrumento atualizado. ')
}
$('title').onchange=()=>{if(current.title!==$('title').value)commit(selected)}
$('cols').onchange=()=>{
 if(!$('cols').checkValidity())$('cols').value=current.columns
 else if(current.columns!==+$('cols').value)commit(selected)
}
$('save').onclick=()=>{
 if(!$('cols').reportValidity()||!+$('cols').value)return
 const a=document.createElement('a')
 a.href=URL.createObjectURL(new Blob([JSON.stringify({title:$('title').value,columns:+$('cols').value,
 items:items.map(o=>JSON.parse(o.value))})],{type:'application/json'}))
 a.download='painel.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)
}
$('load').onchange=async e=>{
 try{
 const data=JSON.parse(await e.target.files[0].text())
 if(typeof data.title!=='string'||!Array.isArray(data.items))throw Error()
 const lookup=new Map(choices.map(o=>[JSON.stringify(JSON.parse(o.value)),o]))
 const next=data.items.map(pair=>lookup.get(JSON.stringify(pair)))
 if(next.includes(undefined)||!Number.isInteger(data.columns)||data.columns<1||data.columns>6)throw Error()
 items=next;$('title').value=data.title;$('cols').value=data.columns;commit(next.length?0:-1)
 }catch{statusLine.textContent='Arquivo inválido ou instrumento indisponível.'}
 finally{e.target.value=''}
}
draw()
</script></html>"""
