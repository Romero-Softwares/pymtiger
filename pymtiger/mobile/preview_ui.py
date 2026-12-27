"""Interface exclusiva do servidor local de desenvolvimento."""
from base64 import b64encode
from hashlib import sha256


SCRIPT = """
(() => {
    const host = document.currentScript;
    const revision = host.dataset.revision;
    const dock = document.createElement('div');
    dock.style.cssText = 'position:fixed;top:6px;right:6px;z-index:2147483647';
    document.body.append(dock);
    const panel = dock.attachShadow({mode:'open'});
    panel.innerHTML = `
        <style>
        :host {font:13px/1.4 system-ui;color:white}
        button,output {background:#102039;color:white;border:1px solid #537493;
            padding:8px 12px;border-radius:10px;box-shadow:0 2px 8px #0003}
        button {cursor:pointer;float:right}
        button[aria-pressed=true] {background:#00685e}
        output {display:block;clear:both;max-width:min(75vw,320px);overflow-wrap:anywhere}
        output:empty {display:none}
        [role=alert] {background:#87263b}
        div {position:fixed;pointer-events:none;outline:2px solid #00bfa5;background:#00bfa51a}
        </style>
        <button aria-pressed="false">Inspecionar</button>
        <output role="alert"></output><output></output><div hidden></div>`;
    const toggle = panel.querySelector('button');
    const [error, info] = panel.querySelectorAll('output');
    const box = panel.querySelector('div');
    let selected = null;
    function measure() {
        if (!selected) return;
        const r = selected.getBoundingClientRect();
        Object.assign(box.style, {left:r.left+'px',top:r.top+'px',width:r.width+'px',height:r.height+'px'});
        box.hidden = false;
        const key = selected.name === '_cmd' ? selected.value : selected.name;
        info.textContent = [selected.localName, key, Math.round(r.width)+' × '+Math.round(r.height)+' px']
            .filter(Boolean).join(' · ');
    }
    toggle.onclick = () => {
        const active = toggle.getAttribute('aria-pressed') !== 'true';
        toggle.setAttribute('aria-pressed', String(active));
        toggle.textContent = active ? 'Sair da inspeção' : 'Inspecionar';
        selected = null;
        box.hidden = true;
        info.textContent = active ? 'Toque em um componente' : '';
    };
    window.addEventListener('click', e => {
        if (toggle.getAttribute('aria-pressed') !== 'true' || e.target === dock) return;
        e.preventDefault();
        e.stopImmediatePropagation();
        selected = e.target.closest('button,input,textarea,select,label,table,canvas,svg,img,summary,h2,section') || e.target;
        measure();
    }, true);
    window.addEventListener('scroll', measure, true);
    window.addEventListener('resize', measure);
    async function check() {
        try {
            const response = await fetch('./__pymtiger_status', {cache:'no-store'});
            if (!response.ok) throw Error();
            const status = await response.json();
            if (status.revision !== revision) return location.reload();
            error.textContent = status.error;
        } catch {
            error.textContent = 'Prévia desconectada';
        }
        setTimeout(check, 1000);
    }
    check();
})();
"""

HASH = b64encode(sha256(SCRIPT.encode()).digest()).decode()


def decorate(handler, env, start, revision):
    def headers(status, fields):
        if status == "200 OK":
            fields = [(key, value + f" 'sha256-{HASH}'; connect-src 'self'"
                       if key.lower() == "content-security-policy" else value)
                      for key, value in fields if key.lower() != "content-length"]
        return start(status, fields)

    body = handler(env, headers)
    if body and body[0].lower().startswith(b"<!doctype html"):
        script = f'<script data-revision="{revision}">{SCRIPT}</script>'.encode()
        body = [body[0].removesuffix(b"</html>") + script + b"</html>"]
    return body
