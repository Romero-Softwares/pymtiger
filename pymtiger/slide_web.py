"""Apresentação autônoma para SVG e HTML."""
from html import escape
import json
import re

from .svg import render


def export(deck, *, embedded=False, label="", height=250, prefix=""):
    if not deck._pages:
        raise ValueError("Adicione pelo menos um slide")
    w, h = deck.width, deck.height
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
             f'viewBox="0 0 {w} {h}" width="{w}" height="{h}" tabindex="0" role="group">',
             f'<rect width="100%" height="100%" fill="{escape(deck.background)}"/>']
    for i, page in enumerate(deck._pages):
        visible = "inline" if i == deck.index else "none"
        parts.append(f'<g data-slide="{i}" display="{visible}">')
        for j, (source, depth) in enumerate(page):
            layer = deck._resolve(source)
            body = render(layer, "Arial")
            # Isola os filtros e gradientes de cada camada.
            layer_id = f"{prefix}s{i}l{j}_"
            body = re.sub(r'( id="|url\(#|href="#)', lambda m: m[0]+layer_id, body)
            x, y = (w-layer.width)//2, (h-layer.height)//2
            parts.append(f'<g data-depth="{depth}"><g transform="translate({x} {y})">'
                         f'{body}</g></g>')
        parts.append('</g>')
    settings = dict(index=deck.index, vertical=deck.vertical, delay=deck.interval*1000,
                    duration=deck.duration*1000, paused=deck.paused, reduced=deck.reduced_motion)
    if embedded:
        attrs = (f'data-deck="{escape(json.dumps(settings))}" aria-label="{escape(label)}" '
                 f'style="display:block;width:100%;height:{height}px;overflow:hidden;'
                 f'touch-action:{"pan-x" if deck.vertical else "pan-y"};cursor:pointer"')
        parts[0] = parts[0].replace("<svg ", "<svg " + attrs + " ", 1)
        return "".join(parts) + "</svg>"
    parts.append('<script><![CDATA[\n' + SCRIPT.replace('SETTINGS', json.dumps(settings)) +
                 '\n]]></script></svg>')
    return "".join(parts)


SCRIPT = """
(() => {
    const svg = document.currentScript.ownerSVGElement;
    const pages = [...svg.querySelectorAll('[data-slide]')];
    const {width:w,height:h} = svg.viewBox.baseVal;
    let {index,vertical,delay,duration,paused,reduced} = SETTINGS;
    const pref = matchMedia('(prefers-reduced-motion: reduce)');
    const stop = () => reduced || pref.matches;
    let timer, down=null, transition=null;
    svg.slides = {
        get index() { return index; },
        next: () => step(1),
        previous: () => step(-1),
        pause(value=true) { paused=Boolean(value); schedule(); },
        replace(i, drawing) {
            if (!Number.isInteger(i) || !pages[i] || !(drawing instanceof SVGSVGElement))
                throw new TypeError('Informe o índice e um elemento SVG');
            const layer=document.createElementNS(svg.namespaceURI,'g');
            layer.dataset.depth='0';
            layer.append(drawing.cloneNode(true));
            pages[i].replaceChildren(layer);
        }
    };
    function schedule(wait=0) {
        clearTimeout(timer);
        if (!stop() && !paused && delay && pages.length>1)
            timer=setTimeout(()=>step(1),delay+wait);
    }
    function step(d) {
        if (pages.length<2) return;
        const old=pages[index];
        index=(index+d+pages.length)%pages.length;
        const next=pages[index];
        const span=d*(vertical?h:w);
        const move=n=>vertical?'translateY('+n+'px)':'translateX('+n+'px)';
        let start=0;
        if (transition) {
            const {from,direction,outgoing,incoming}=transition;
            // O ease-in-out é simétrico. Inverta o tempo antes de cancelar.
            if (from===next && direction===-d && incoming.currentTime!=null)
                start=Math.max(0,duration-incoming.currentTime);
            outgoing.onfinish=null;
            outgoing.cancel();
            incoming.cancel();
            from.setAttribute('display','none');
            transition=null;
        }
        next.setAttribute('display','inline');
        if (!stop() && start<duration) {
            const options={duration,easing:'ease-in-out',fill:'forwards'};
            const outgoing=old.animate({transform:[move(0),move(-span)]},options);
            const incoming=next.animate({transform:[move(span),move(0)]},options);
            outgoing.currentTime=incoming.currentTime=start;
            transition={from:old,direction:d,outgoing,incoming};
            outgoing.onfinish=()=>{
                if (transition?.outgoing!==outgoing) return;
                old.setAttribute('display','none');
                outgoing.cancel();
                incoming.cancel();
                transition=null;
            };
        } else {
            old.setAttribute('display','none');
        }
        schedule(duration-start);
    }
    svg.addEventListener('keydown',e=>{
        if (['ArrowLeft','ArrowUp','PageUp'].includes(e.key)) step(-1);
        else if (['ArrowRight','ArrowDown','PageDown'].includes(e.key)) step(1);
        else if (e.key===' ') {paused=!paused; schedule();}
        else return;
        e.preventDefault();
    });
    function tilt(x,y) {
        for (const layer of svg.querySelectorAll('[data-depth]')) {
            const depth=Number(layer.dataset.depth);
            if (!depth) continue;
            layer.style.transition=stop()?'none':'transform 160ms ease-out';
            layer.style.transform='translate('+x*depth+'px,'+y*depth+'px)';
        }
    }
    svg.addEventListener('pointermove',e=>{
        if (stop()) return;
        const p=new DOMPoint(e.clientX,e.clientY).matrixTransform(svg.getScreenCTM().inverse());
        const clamp=x=>Math.max(-1,Math.min(1,x));
        tilt(clamp(2*p.x/w-1),clamp(2*p.y/h-1));
    });
    svg.addEventListener('pointerleave',()=>tilt(0,0));
    svg.addEventListener('pointerdown',e=>{
        svg.focus({preventScroll:true});
        down=vertical?e.clientY:e.clientX;
        svg.setPointerCapture(e.pointerId);
    });
    svg.addEventListener('pointercancel',()=>{down=null;});
    svg.addEventListener('pointerup', e=>{
        if (down===null) return;
        const delta=(vertical?e.clientY:e.clientX)-down;
        const box=svg.getBoundingClientRect();
        step(Math.abs(delta)>24 ? -Math.sign(delta) : e.clientX<box.left+box.width/2?-1:1);
        down=null;
    });
    pref.addEventListener('change',()=>{tilt(0,0);schedule();});
    schedule();
})();
"""

# Um único script estático coberto pelo hash CSP, inclusive com vários decks.
EMBEDDED_JS = ("document.querySelectorAll('svg[data-deck]').forEach(svg => {\n" +
               SCRIPT.replace("const svg = document.currentScript.ownerSVGElement;", "")
               .replace("SETTINGS", "JSON.parse(svg.dataset.deck)") + "\n});")
