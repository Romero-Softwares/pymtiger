const $ = s => document.querySelector(s)
const base = 'https://github.com/Romero-Softwares/pymtiger/'
let modules = [], version
const hints = {
  title:'Título exibido na interface.', fields:'Tupla de campos do formulário.', actions:'Tupla de ações disponíveis na página.',
  required:'Exige preenchimento antes do envio.', label:'Texto exibido no controle.', callback:'Função chamada ao executar a ação.',
  pages:'Páginas da aplicação, em ordem.', port:'Porta TCP usada pelo servidor local.',
  window:'Quantidade de amostras na janela.', width:'Largura.', height:'Altura.', radius:'Raio.',
  thickness:'Espessura do traço.', dashed:'Ativa o traço pontilhado.', points:'Sequência de pares de coordenadas.',
  application_id:'Identificador do aplicativo Android.', gap:'Espaço entre elementos.', key:'Chave de identificação.',
  'App.run.target':'Destino da interface, por exemplo desktop ou web.',
  'MovingAverage.add.value':'Nova leitura numérica que entra no cálculo.',
  'App.initial':'Estado inicial da aplicação.', 'App.sidebar':'Exibe a navegação lateral. Incompatível com bottom_nav.',
  'Field.options':'Opções disponíveis para seleção.', 'Action.callback':'Recebe o estado e os valores do formulário.'
}
function element(tag, text, parent) {
  const e = document.createElement(tag)
  e.textContent = text
  parent.append(e)
  return e
}
function copyable(pre) {
  const wrapper = document.createElement('div')
  wrapper.className = 'code'
  pre.replaceWith(wrapper)
  wrapper.append(pre)
  const button = element('button','Copiar',wrapper)
  button.onclick = async () => {
    try {
      await navigator.clipboard.writeText(pre.textContent)
      button.textContent = 'Copiado'
    } catch {
      const r = document.createRange()
      r.selectNodeContents(pre)
      getSelection().removeAllRanges()
      getSelection().addRange(r)
      button.textContent = 'Ctrl+C'
    }
    setTimeout(()=>button.textContent='Copiar',1800)
  }
}
function entry(parent, item, owner='') {
  const d = element('details','',parent)
  d.dataset.symbol = item.name
  const name = owner + item.name
  element('summary',name,d)
  copyable(element('pre', name + item.signature,d))
  if (item.doc) element('p',item.doc,d)
  if(item.examples?.length) {
    const examples=element('p','Exemplos no repositório',d)
    for(const file of item.examples) {
      element('br','',examples)
      element('a',file.split('/').pop()+' ↗',examples).href=base+'blob/v'+version+'/'+file
    }
  }
  for (const p of item.params) {
    const row = element('div','',d)
    row.className = 'param'
    element('code',p.name,row)
    const kind = {VAR_POSITIONAL:'argumentos posicionais',VAR_KEYWORD:'argumentos nomeados',KEYWORD_ONLY:'somente por nome',POSITIONAL_ONLY:'somente por posição'}[p.kind]
    const status = p.kind.startsWith('VAR') ? '' : p.default===null?'obrigatório':'padrão = '+p.default
    element('span',[p.type,kind,status,hints[name+'.'+p.name] || hints[p.name]].filter(Boolean).join(' · '),row)
  }
  for (const m of item.methods || []) entry(d,m,item.name+'.')
  return d
}
function showGuide(root, guide) {
  for (const [index, block] of guide.split(/^```\w*\r?$/m).entries()) {
    if (index % 2) {
      copyable(element('pre',block.trim(),root))
      continue
    }
    for (const paragraph of block.trim().split(/\r?\n\s*\r?\n/)) {
      if (!paragraph) continue
      const heading = /^#{1,2} /.test(paragraph)
      element(heading ? 'h3' : 'p',paragraph.replace(/^#{1,2} /,''),root)
    }
  }
}
function showModule(mod, symbol, method) {
  const root = $('#detail')
  root.replaceChildren()
  if (!mod) return element('p','Nenhum resultado. Tente outro termo.',root)
  element('h2',mod.name,root)
  element('p',mod.doc,root)
  if (mod.guide) {
    showGuide(root,mod.guide)
    element('h3','Referência da API',root)
  }
  if(mod.symbols.length) copyable(element('pre','from '+mod.name+' import '+(symbol || mod.symbols[0].name),root))
  const link = element('a','Código-fonte ↗',root)
  link.href=base+'blob/v'+version+'/'+mod.source
  for (const s of mod.symbols) {
    const d=entry(root,s)
    if(s.name===symbol) {
      d.open=true
      const child=[...d.querySelectorAll('details')].find(x=>x.dataset.symbol===method)
      if(child) child.open=true
      if (!$('#search').value) (child || d).scrollIntoView({block:'start'})
    }
  }
}
function filter() {
  const q=$('#search').value.toLowerCase().trim()
  const list=$('#list')
  list.replaceChildren()
  const [,selected,symbol,method]=location.hash.split('/')
  let first, count=0
  for (const m of modules) {
    const all=!q || m.name.toLowerCase().includes(q)
    const matches=[]
    if(!all) for(const s of m.symbols) {
      for(const t of [s,...s.methods]) {
        const path=s===t?s.name:s.name+'.'+t.name
        if((path+' '+t.params.map(p=>p.name).join(' ')).toLowerCase().includes(q)) matches.push(path)
      }
    }
    if(!all && !matches.length && !m.guide?.toLowerCase().includes(q)) continue
    count++
    const link=element('a',m.name,list)
    link.href='#modulos/'+m.name
    if(selected===m.name) link.className='active'
    first ||= [m,...(matches[0]||'').split('.')]
    for(const path of matches) element('a','↳ '+path,list).href=link.href+'/'+path.replace('.','/')
  }
  $('#count').textContent=count+' módulo(s)'
  const mod=modules.find(m=>m.name===selected)
  if(!q && mod) showModule(mod,symbol,method)
  else showModule(...(first || []))
}
function route() {
  let tab=location.hash.slice(1).split('/')[0]
  if(!['modulos','exemplos','build'].includes(tab)) tab='inicio'
  document.querySelectorAll('section').forEach(e=>e.hidden=e.id!==tab)
  document.querySelectorAll('nav a').forEach(a=>a.classList.toggle('active',a.hash==='#'+tab))
  window.scrollTo(0,0)
  if(location.hash==='#instalar') $('#instalar').scrollIntoView()
  if(tab==='modulos') {
    $('#search').value=''
    filter()
  }
}
$('#window').onchange=e=>$('#chart').src='media'+e.target.value+'.svg'
$('#search').oninput=filter
window.onhashchange=route

function trackRelease(catalogVersion) {
  const badge = $('#version')
  const install = $('#instalar pre')
  const template = install.textContent
  const note = element('p','',$('#instalar'))
  install.after(note)
  let latest = catalogVersion
  function display(release) {
    latest = release
    badge.textContent = 'v'+release
    install.textContent = template.replace('VERSION',release)
    note.hidden = release === catalogVersion
    note.textContent = 'Versão no PyPI: '+release+'. Referência da API e exemplos: '+catalogVersion+'.'
  }
  async function refresh() {
    if (document.hidden) return
    try {
      const response = await fetch('https://pypi.org/pypi/pymtiger/json', {
        cache:'no-store', signal:AbortSignal.timeout(6000)
      })
      if (!response.ok) return
      const release = (await response.json()).info?.version
      if (typeof release !== 'string' || !/^\d+\.\d+\.\d+$/.test(release)) return
      const current = latest.split('.').map(Number)
      const difference = release.split('.').map((n,i)=>Number(n)-current[i]).find(n=>n!==0)
      if (difference > 0) display(release)
    } catch {
      // Mantém a última versão disponível se o PyPI estiver inacessível.
    }
  }
  display(catalogVersion)
  refresh()
  setInterval(refresh, 300000)
  document.addEventListener('visibilitychange', refresh)
}

fetch('modulos.json',{cache:'no-store'}).then(r=>r.json()).then(data=>{
  modules=data.modules
  version=data.version
  trackRelease(version)
  document.querySelectorAll('[data-src]').forEach(a=>a.href=base+a.dataset.src+'/v'+version+'/'+a.getAttribute('href'))
  document.querySelectorAll('pre').forEach(pre=>{
    copyable(pre)
  })
  route()
}).catch(()=>$('#version').textContent='Erro ao carregar a documentação')
