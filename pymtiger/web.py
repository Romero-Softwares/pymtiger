"""Small, local WSGI form renderer."""
from collections import OrderedDict
from contextlib import contextmanager
from importlib.resources import files
from html import escape
from http.cookies import SimpleCookie, CookieError
from secrets import token_urlsafe
from threading import RLock
from time import monotonic
from urllib.parse import parse_qs, quote
from .ui import (Grid, Label, Link, Field, TextArea, Slider, ProgressBar, DatePicker,
                 Switch, RadioButton, ColorPicker, Tabs, Tooltip)
from .drawing import Drawing
from .ui import DisplayText, ImageView, ProgressRing, SceneView, SlidesView
from .slide_web import EMBEDDED_JS
from . import webgl
from .svg import render as svg_fragment


def caption(item, label):
    if item.icon is None:
        return esc(label)
    drawing = Drawing(20, 20)
    drawing.icon(0, 0, item.icon, "currentColor")
    return ('<svg aria-hidden="true" width="20" height="20" viewBox="0 0 20 20" '
            'style="vertical-align:middle;margin-right:8px">'
            + svg_fragment(drawing) + '</svg>' + esc(label))


def esc(value):
    return escape(str(value))


def _app_path(env):
    # No WSGI, cada caractere de SCRIPT_NAME representa um byte do caminho.
    prefix = env.get("SCRIPT_NAME", "").strip("/")
    return "/" + quote(prefix, encoding="latin-1") + "/" if prefix else "/"


COMMAND_JS = """
const palette = document.querySelector('#mt-palette');
const query = palette.querySelector('input');
const results = palette.querySelector('div');
const resultCount = palette.querySelector('[role="status"]');
const actions = Array.from(document.querySelectorAll('main button[name="_cmd"][value^="a"]:enabled'));
const hint = document.querySelector('#mt-hint');
const toast = document.querySelector('.toast');
function filter() {
    results.replaceChildren();
    for (const action of actions) {
        if (!action.textContent.toLowerCase().includes(query.value.toLowerCase())) continue;
        const button = document.createElement('button');
        button.textContent = action.textContent + ' ' + (action.dataset.key || '');
        button.onclick = () => { palette.close(); action.click(); };
        results.append(button);
    }
    resultCount.textContent = resultCount.dataset.label + ' ' + results.childElementCount;
}
query.oninput = filter;
const hintStyle = hint.style.cssText;
function showHint(target) {
    hint.style.cssText = hintStyle;
    hint.textContent = target.dataset.tip || target.title || '';
    hint.hidden = !hint.textContent;
    if (!target.dataset.tip) return;
    const box = target.getBoundingClientRect();
    hint.style.cssText += ';bottom:auto;z-index:9999;pointer-events:none;white-space:pre-wrap;' +
        'overflow-wrap:anywhere;box-sizing:border-box;' + target.dataset.tipStyle;
    hint.style.left = Math.max(4, Math.min(box.left, innerWidth - hint.offsetWidth - 4)) + 'px';
    const below = box.bottom + 6;
    hint.style.top = (below + hint.offsetHeight <= innerHeight - 4 ? below :
        Math.max(4, box.top - hint.offsetHeight - 6)) + 'px';
}
document.addEventListener('focusin', e => showHint(e.target));
document.addEventListener('pointerover', e => {
    const target = e.target.closest('[data-tip]');
    if (target && !target.contains(e.relatedTarget)) showHint(target);
});
document.addEventListener('pointerout', e => {
    const target = e.target.closest('[data-tip]');
    if (target && !target.contains(e.relatedTarget)) hint.hidden = true;
});
window.addEventListener('scroll', () => hint.hidden = true, true);
window.addEventListener('resize', () => hint.hidden = true);
document.addEventListener('focusout', () => hint.hidden = true);
if (toast) toast.querySelector('button').onclick = () => toast.hidden = true;
function openPalette() {
    query.value = '';
    filter();
    palette.showModal();
    query.focus();
}
const launcher = document.querySelector('#mt-launch');
if (launcher) launcher.onclick = openPalette;
document.addEventListener('keydown', e => {
    if (e.isComposing || document.querySelector('main[inert]')) return;
    if (palette.open) {
        if (e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return;
        if (e.target !== query && !results.contains(e.target)) return;
        const buttons = Array.from(results.children);
        if (e.target !== query && buttons.length && ['Home','End'].includes(e.key)) {
            e.preventDefault();
            buttons[e.key === 'Home' ? 0 : buttons.length - 1].focus();
            return;
        }
        if (e.key === 'Enter' && e.target === query) {
            e.preventDefault();
            if (buttons.length) buttons[0].click();
        }
        if (['ArrowDown','ArrowUp'].includes(e.key) && buttons.length) {
            e.preventDefault();
            const i = buttons.indexOf(e.target);
            buttons[(buttons.length + (i < 0 ? (e.key === 'ArrowDown' ? 0 : -1) :
                i + (e.key === 'ArrowDown' ? 1 : -1))) % buttons.length].focus();
        }
        return;
    }
    if (e.key === 'Escape') {
        hint.hidden = true;
        if (toast) toast.hidden = true;
    }
    if (!e.ctrlKey || e.altKey || e.metaKey || e.shiftKey) return;
    const key = e.key.toLowerCase();
    if (key === 'k') {
        e.preventDefault();
        openPalette();
    } else {
        const action = actions.find(a => a.dataset.key === 'Ctrl+' + key);
        if (action) { e.preventDefault(); action.click(); }
    }
});
"""


COMMAND_JS += EMBEDDED_JS


def script_policy():
    from base64 import b64encode
    from hashlib import sha256
    digests = (b64encode(sha256(js.encode()).digest()).decode()
               for js in (COMMAND_JS, webgl.EMBEDDED_JS))
    return "script-src " + " ".join(f"'sha256-{digest}'" for digest in digests)


def appearance_css(item, *, position=True, body=True):
    a = item.appearance
    rules = []
    if position:
        if a.x or a.y:
            rules.append(f"margin-left:{a.x}px;margin-top:{a.y}px")
            if isinstance(item, Field):
                rules.append("display:block")
        if a.width or a.x:
            rules.append(f"max-width:calc(100% - {a.x}px)")
        if a.width:
            rules.append(f"width:{a.width}px;flex:0 1 {a.width}px")
            if isinstance(item, Field):
                rules.append("display:block")
    if body:
        if isinstance(item, Link):
            rules.append("background:transparent;border:0;color:var(--link,#1555ae);text-decoration:underline")
        for prop, value in (("font-size", a.font_size), ("padding", a.padding),
                            ("height", a.height), ("border-radius", a.radius)):
            if value is not None:
                rules.append(f"{prop}:{value}px")
        for prop, value in (("color", a.color), ("background", a.background),
                            ("text-align", a.align), ("--hint", a.hint_color),
                            ("--selection", a.selection), ("--selected", a.selection_text)):
            if value:
                rules.append(f"{prop}:{value}")
    return ";".join(rules)


def tooltip_attributes(session, value):
    if isinstance(value, Tooltip):
        border = f"1px solid {value.border}" if value.border else "none"
        rules = (f"background:{value.background};color:{value.color};border:{border};"
                 f"font-size:{value.font_size}px;padding:{value.padding}px;"
                 f"border-radius:{value.radius}px;max-width:min({value.max_width}px,100vw - 8px)")
        text = esc(session.translate(value.text))
        return f' data-tip="{text}" data-tip-style="{esc(rules)}" aria-description="{text}"' if text else ""
    return f' title="{esc(session.translate(value))}"' if value else ""


def attributes(session, item):
    from .effects import button_style
    disabled = "" if session.is_enabled(item) else " disabled"
    tip = tooltip_attributes(session, item.tooltip)
    if getattr(item, "shortcut", None):
        tip += f' data-key="{esc(item.shortcut)}" aria-keyshortcuts="Control+{esc(item.shortcut[-1])}"'
    style = button_style(getattr(item, "effects", None) if not disabled else None,
                         cursor=session.cursor_for(item))
    css = appearance_css(item, position=not isinstance(item, Field))
    if css:
        style = style[:-1] + ";" + css + '"' if style else f' style="{css}"'
    return disabled + tip + style


def control(field, value, session):
    html = _control(field, value, session)
    css = appearance_css(field, body=False)
    if field.appearance.label_color:
        css += f";color:{field.appearance.label_color}"
    if css:
        html = html.replace("<label>", f'<label style="{css}">', 1)
    invalid = session.invalid_field == field.key and session.is_enabled(field)
    if field.border or invalid:
        tag = ("div" if isinstance(field, SceneView) and field.interactive else
               "svg" if isinstance(field, (ImageView, ProgressRing)) else
               "progress" if isinstance(field, ProgressBar) else
               "fieldset" if isinstance(field, RadioButton) else
               "textarea" if isinstance(field, TextArea) else
               "select" if field.options else "input")
        attrs = f' data-field="{esc(field.key)}"'
        if invalid:
            attrs += ' aria-invalid="true" aria-describedby="mt-feedback"'
        html = html.replace("<"+tag, f'<{tag}{attrs}', 1)
    return html


def text_control(field, session, label, widget):
    if field.prefix or field.suffix:
        prefix, suffix = (esc(session.translate(v)) for v in (field.prefix, field.suffix))
        color = field.appearance.hint_color or session.theme.muted
        widget = (f'<span class="affixes" style="color:{color}">'
                  f'<span aria-hidden="true">{prefix}</span>{widget}'
                  f'<span aria-hidden="true">{suffix}</span></span>')
    title = label + (" *" if field.required else "") if field.show_label else ""
    return f'<label>{title}{widget}</label>'


def _control(field, value, session):
    name = f'name="{esc(field.key)}"' + attributes(session, field)
    label = esc(session.translate(field.label))
    if not field.show_label:
        name += f' aria-label="{label}"'
    if field.placeholder and not field.options and not field.checkbox:
        name += f' placeholder="{esc(session.translate(field.placeholder))}"'
    if isinstance(field, ProgressRing):
        size = field.size
        ring = Drawing(size, size)
        field.draw(ring, size/2, size/2, size, session.theme, value)
        state = ('class="spinning"' if field.indeterminate else
                 f'aria-valuenow="{field.percent(value)}"')
        return (f'<div>{label}<svg role="progressbar" aria-label="{label}" {state} '
                f'width="{size}" height="{size}" viewBox="0 0 {size} {size}" '
                f'style="display:block;margin:8px auto;max-width:100%;height:auto">'
                f'{svg_fragment(ring)}</svg></div>')
    if isinstance(field, SlidesView):
        from .slide_web import export
        return export(field.slides, embedded=True, label=session.translate(field.label),
                      prefix=field.key + "_")
    if isinstance(field, SceneView):
        frame = Drawing(360, 250)
        field.draw(frame, 0, 0, 360, 250)
        fallback = (f'<svg role="img" aria-label="{label}" viewBox="0 0 360 250" '
                    f'style="display:block;width:100%;height:250px">{svg_fragment(frame)}</svg>')
        if field.interactive:
            return webgl.embedded(field.scene, session.translate(field.label), fallback)
        return fallback
    if isinstance(field, ImageView):
        image = Drawing(160, 160)
        field.draw(image, 0, 0, 160, 160)
        return f'<svg role="img" aria-label="{label}" width="160" height="160">{svg_fragment(image)}</svg>'
    if isinstance(field, TextArea):
        return text_control(field, session, label, f'<textarea rows="5" {name}>{esc(value)}</textarea>')
    if isinstance(field, ProgressBar):
        return (f'<label>{label} · {field.percent(value)}%<progress max="{field.maximum-field.minimum}" '
                f'value="{int(value)-field.minimum}"></progress></label>')
    if isinstance(field, Slider):
        return (f'<label>{label}<input type="range" {name} value="{esc(value)}" '
                f'min="{field.minimum}" max="{field.maximum}" step="{field.step}"></label>')
    if isinstance(field, DatePicker):
        return f'<label>{label}<input type="date" {name} value="{esc(value)}"></label>'
    if isinstance(field, RadioButton):
        parts = [f"<fieldset><legend>{label}</legend>"]
        for option in field.options:
            checked = " checked" if option == value else ""
            chip = f'<span style="color:{option}">●</span>' if isinstance(field, ColorPicker) else ""
            parts.append(f'<label><input type="radio" {name} value="{esc(option)}"{checked}>'
                         f'{chip}{esc(option)}</label>')
            if isinstance(field, Tabs) and option in field.content:
                body = esc(field.content[option]) + "".join(
                    control(child, session.values[child.key], session)
                    for child in field.children.get(option, ()))
                parts.append(f'<div class="tab-content">{body}</div>')
        if isinstance(field, Tabs) and field.content:
            parts.append("<style>.tab-content{display:none;white-space:pre-wrap}"
                         "label:has(input:checked)+.tab-content{display:block}</style>")
        return "".join(parts)+"</fieldset>"
    if isinstance(field, Switch):
        name += ' role="switch"'
    if field.checkbox:
        checked = " checked" if value else ""
        return f'<label><input type="checkbox" {name}{checked}> {label}</label>'
    if field.options:
        options = "".join(f'<option{" selected" if item == value else ""}>{esc(item)}</option>'
                          for item in field.options)
        widget = f'<select {name}><option value="">{esc(session.translate(field.placeholder or "Selecione"))}</option>{options}</select>'
    else:
        widget = f'<input {name} value="{esc(value)}">'
    return text_control(field, session, label, widget)


STYLE = """
@keyframes ringTurn{to{transform:rotate(360deg)}}
@media(prefers-reduced-motion:no-preference){svg.spinning{animation:ringTurn 1s linear infinite}}
textarea,progress{display:block;width:100%;font:inherit;color:inherit;background:inherit;border-radius:8px}
fieldset,details{border:1px solid #8886;border-radius:12px;padding:10px}
fieldset label,summary{display:block;padding:6px;cursor:pointer}
@keyframes hideToast{to{opacity:0;visibility:hidden}}
#mt-palette{box-sizing:border-box;width:min(90vw,460px);max-height:90vh;max-height:90dvh;
overflow:auto;overflow-wrap:anywhere;border:1px solid #bacbd9;border-radius:14px;padding:clamp(10px,4vw,20px)}
#mt-palette input{box-sizing:border-box;width:100%;min-width:0}
#mt-palette [role=status]{display:block;margin-top:8px}
#mt-palette::backdrop{background:#17294366}
#mt-palette div{display:grid;grid-template-columns:minmax(0,1fr);gap:6px;margin:12px 0}
#mt-palette button{text-align:left;white-space:normal;scroll-margin:6px}
#mt-palette :focus-visible{outline:2px solid currentColor;outline-offset:2px}
.toast{position:fixed;bottom:54px;left:50%;transform:translateX(-50%);background:#242429;
color:white;border-radius:20px;padding:12px 20px;animation:hideToast .3s 3s forwards}
@media(prefers-reduced-motion:no-preference){section{animation:enter .18s ease-out}
@keyframes enter{from{opacity:.2;transform:translateY(6px)}}}
*{box-sizing:border-box}body{background:#eff4f8;color:#18324a;font:16px system-ui;margin:0}
main{max-width:960px;margin:auto;padding:4vw}section{background:white;padding:clamp(16px,4vw,40px);
border-radius:18px;box-shadow:0 8px 30px #18324a0d}h2{margin-top:0}
nav,.actions,.fields{display:flex;flex-wrap:wrap;gap:12px;margin:20px 0;align-items:center}
label{flex:1 1 200px;min-width:0}button,input,select{font:inherit;border-radius:8px;padding:11px;
border:1px solid #bacbd9;background:white;color:inherit}button{cursor:pointer}
.affixes{display:flex;align-items:center;gap:6px}.affixes :is(input,textarea,select){min-width:0;flex:1}
:is(input,textarea)::placeholder{color:var(--hint,GrayText)}
:is(input,textarea)::selection{background:var(--selection,Highlight);color:var(--selected,HighlightText)}
input:not([type=checkbox]):not([type=radio]),select{display:block;width:100%;margin-top:6px}
button[aria-current],.actions button:first-child{background:#006861;color:white;border-color:#006861}
:enabled:hover{box-shadow:0 0 0 2px #55bcb3}
button:enabled:active{filter:brightness(.8)}:disabled{opacity:.55}
div{overflow:auto}table{width:100%;border-collapse:collapse}
th,td{text-align:left;padding:14px;border-bottom:1px solid #dde6ed;overflow-wrap:anywhere}
th{background:#eff4f8}p{color:#006861;overflow-wrap:anywhere}p[role=alert]{color:#ae2636}
"""


def layout_html(session):
    fields = session.values
    indices = {id(a): i for i, a in enumerate(session.page.actions)}

    def visit(item):
        if isinstance(item, Grid):
            if item.weights:
                cells = ''.join(
                    f'<div style="flex:{weight} 1 {item.min_width}px">{visit(child)}</div>'
                    for child, weight in zip(item.children, item.weights))
                return (f'<div class="grid weighted" style="display:flex;flex-wrap:wrap;gap:{item.gap}px">'
                        + cells + '</div>')
            minimum = f"max({item.min_width}px, calc((100% - {(item.columns-1)*item.gap}px) / {item.columns}))"
            tracks = f"repeat(auto-fill,minmax(min(100%,{minimum}),1fr))"
            return (f'<div class="grid" style="display:grid;gap:{item.gap}px;grid-template-columns:{tracks}">'
                    + ''.join(map(visit, item.children)) + '</div>')
        if isinstance(item, Label):
            tip = tooltip_attributes(session, item.tooltip)
            if tip:
                tip += ' tabindex="0"'
            text = item.text(session.state) if callable(item.text) else session.translate(item.text)
            if isinstance(item, DisplayText):
                family, fallback, weight = item.font
                layers = list(item.layers(session.theme))
                _, face = layers.pop()
                shadows = ",".join(f"{n}px {n}px 0 {color}" for n, color in reversed(layers))
                style = (f"display:block;min-width:0;overflow-wrap:anywhere;text-align:{item.align};"
                         f"font:{weight} {item.size}px/1.5 '{family}',{fallback};color:{face};"
                         f"padding:2px {item.depth+2}px {item.depth+2}px 2px;"
                         f"text-shadow:{shadows or 'none'}")
                return f'<span style="{style}"{tip}>{esc(text)}</span>'
            css = appearance_css(item)
            attrs = f' style="display:block;{css}"' if css else ""
            return f'<span{attrs}{tip}>{esc(text)}</span>'
        if isinstance(item, Field):
            return control(item, fields[item.key], session)
        i = indices[id(item)]
        return f'<button name="_cmd" value="a{i}"{attributes(session, item)}>{caption(item, session.translate(item.label))}</button>'

    return visit(session.page.layout)


def theme_css(t, hover_ms=120, hover_curve="ease-out"):
    def shadow(depth):
        return f"0 {depth}px {3*depth}px #0000001f" if depth else "none"

    return f"""
.veil{{position:fixed;inset:0;display:grid;place-items:center;background:#10101870;z-index:5}}
.veil section{{width:min(420px,92vw);max-height:92vh;overflow:auto;overflow-wrap:anywhere;
padding:20px;box-sizing:border-box}}
section{{border-radius:{t.card_radius}px;box-shadow:{shadow(t.card_elevation)}}}
.veil form{{display:flex;gap:10px;margin-top:20px}}
.veil button{{flex:1}}.veil button:last-child{{background:{t.accent};color:white}}
body,th{{background:{t.background};color:{t.ink}}}
html{{scrollbar-color:{t.muted} {t.background};scroll-padding:80px 0 48px}}
progress{{display:block;width:100%;accent-color:{t.accent}}}
textarea,input,select,button{{color:{t.ink};accent-color:{t.accent}}}
textarea{{background:{t.surface};border:1px solid {t.line};padding:11px}}
input:where(:not([type]),[type=date]),textarea,select,fieldset{{border-radius:{t.field_radius}px;
box-shadow:{shadow(t.field_elevation)};border-color:{t.line}}}
input:disabled,textarea:disabled,select:disabled{{box-shadow:none}}
form [aria-invalid=true]{{outline:2px solid {t.error};outline-offset:-2px;box-shadow:none}}
button:disabled,input:disabled,select:disabled,textarea:disabled{{background:{t.disabled};color:{t.muted}}}
.segments{{display:flex;align-items:center;background:{t.surface};gap:8px}}
.segments span{{flex:1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;text-align:center}}
.segments span+span{{border-left:1px solid var(--divider);box-shadow:inset 1px 0 var(--shine,transparent)}}
footer.segments{{position:fixed;bottom:0;left:0;right:0;padding:8px;border-top:1px solid {t.line}}}
body:has(footer.segments){{padding-bottom:48px}}
h1.segments{{position:sticky;top:0;z-index:1;padding:12px;border-bottom:1px solid {t.line}}}
.grid>div>button{{width:100%}}
main:has(.weighted){{max-width:none}}
section,input,select,button{{background:{t.surface};border-color:{t.line}}}
button[aria-current],button[value=a0]{{background:{t.accent};color:white;border-color:{t.accent}}}
button[value]:disabled{{background:{t.disabled};color:{t.muted};border-color:{t.line}}}
:enabled:hover,:focus-visible{{box-shadow:0 0 0 2px {t.accent}}}
#mt-range:focus{{outline:2px solid {t.accent};outline-offset:2px;box-shadow:none}}
button[value^="a"]:enabled{{box-shadow:0 2px 2px #0000001a}}
button[value^="a"]:enabled:hover{{box-shadow:0 4px 4px #0000002e}}
button[value^="a"]:enabled:active{{box-shadow:0 2px 2px #0000001a}}
button[value^="a"]:focus-visible{{outline:2px solid {t.accent};outline-offset:2px}}
@media (prefers-reduced-motion:no-preference){{
button,input,select{{transition:box-shadow {hover_ms}ms {hover_curve}}}
}}
p{{color:{t.success}}}p[role=alert]{{color:{t.error}}}
.grid>*{{min-width:0}}.grid{{align-items:end;overflow:visible;overflow-wrap:anywhere}}
.bottom-nav{{padding-bottom:calc(84px + env(safe-area-inset-bottom))}}
.bottom-nav nav{{position:fixed;inset:auto 0 0;z-index:2;display:flex;flex-wrap:nowrap;
background:{t.surface};border-top:1px solid {t.line};overflow-x:auto;margin:0;
padding:8px 8px calc(8px + env(safe-area-inset-bottom));gap:6px}}
.bottom-nav nav button{{flex:1 0 auto;min-height:46px;white-space:nowrap}}
body:has(footer.segments) .bottom-nav nav{{bottom:40px}}
.sidebar{{display:grid;grid-template-columns:204px minmax(0,1fr);max-width:1160px;padding:0}}
.sidebar h1{{grid-column:1/-1;position:sticky;top:0;z-index:1;margin:0;padding:16px 72px;
text-align:center;font-size:18px;background:{t.surface};border-bottom:1px solid {t.line};
white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.sidebar form:first-of-type{{background:{t.surface};min-height:calc(100vh - 56px)}}
.sidebar form:last-of-type{{padding:20px;min-width:0}}
.sidebar nav{{display:grid;gap:6px;padding:12px;margin:0;position:sticky;top:56px;
max-height:calc(100vh - 56px);overflow:auto}}
.sidebar nav button{{text-align:left;overflow-wrap:anywhere}}
.sidebar nav button[aria-current]{{background:{t.highlight};color:{t.ink};border-color:transparent}}
.sidebar [popovertarget]{{display:none;position:fixed;top:7px;left:10px;z-index:2}}
#pages{{inset:60px auto auto 8px;margin:0;padding:0;width:min(268px,94vw);
color:{t.ink};background:{t.surface};border:1px solid {t.line};border-radius:14px;box-shadow:0 6px 20px #0002}}
#pages nav{{position:static;max-height:calc(100vh - 76px)}}
#pages{{display:none}}
@media(max-width:719px){{
.sidebar{{display:block}}.sidebar form:first-of-type{{min-height:0}}
@supports selector(:popover-open){{
#pages:popover-open{{display:block}}
.sidebar form>nav{{display:none}}.sidebar [popovertarget]{{display:block}}
}}
}}
"""


def dialog_html(session, token):
    dialog = session.dialog
    if not dialog:
        return ""
    color = dialog.color(session.theme)
    buttons = "".join(
        f'<button name="_cmd" value="d{i}"{" autofocus" if not i else ""}>{esc(session.translate(label))}</button>'
        for i, label in enumerate(dialog.buttons))
    return (f'<div class="veil"><section role="dialog" aria-modal="true" aria-labelledby="subject">'
            f'<h2 id="subject" style="color:{color}">{caption(dialog, session.translate(dialog.title))}</h2>'
            f'<div style="white-space:pre-wrap">{esc(dialog.message)}</div>'
            f'<form method="post"><input type="hidden" name="_token" value="{token}">'
            f'{buttons}</form></section></div>')


def bar_style(bar, theme):
    style = f"color:{bar.ink or theme.ink};--divider:{bar.line or theme.line};"
    if not bar.depth:
        return style + f"background:{bar.fill or theme.surface}"
    light, start, end, shade = bar.relief(theme)
    return (style + f"--shine:{light};background:linear-gradient({start},{end});"
            f"border:0;box-shadow:inset 0 1px {light},inset 0 -1px {shade}")


def table_html(session):
    page, tr = session.page, session.translate
    table = page.table
    batch, total, more, description = session.table_page()
    start = session.offset

    # ARIA inclui o cabeçalho na contagem e na numeração das linhas.
    count = -1 if total is None else total + 1
    parts = [f'<div id="mt-range" role="heading" aria-level="3" tabindex="-1">{esc(description)}</div>',
             f'<div><table id="mt-table" aria-label="{esc(tr(page.title))}" '
             f'aria-describedby="mt-range" aria-rowcount="{count}">',
             '<thead><tr aria-rowindex="1">']
    parts.extend(f'<th>{esc(tr(c))}</th>' for c in table.columns)
    action = table.row_action
    if action:
        parts.append(f'<th scope="col">{esc(tr("Ação"))}</th>')
    parts.append('</tr></thead><tbody>')
    for index, row in enumerate(batch, start + 2):
        if action:
            row = tuple(row)
        cells = ''.join(f'<td>{esc(v)}</td>' for v in row)
        if action:
            number = index - 2
            cells += (f'<td><button name="_cmd" value="{table.row_command(number, row)}"'
                      f' aria-label="{esc(table.row_label(session, number))}"'
                      f'{attributes(session, action)}>{caption(action, tr(action.label))}</button></td>')
        parts.append(f'<tr aria-rowindex="{index}">{cells}</tr>')
    parts.append('</tbody></table></div>')
    for visible, command, label in ((start, "prev", "Anterior"), (more, "next", "Próxima")):
        if visible:
            parts.append(f'<button aria-controls="mt-table" aria-describedby="mt-range" '
                         f'name="_cmd" value="{command}">{esc(tr(label))}</button>')
    return ''.join(parts)


def render(session, token):
    from .effects import button_style
    page = session.page
    title = esc(session.app.title)
    sidebar = session.app.sidebar and len(session.app.pages) > 1
    container = '<main class="sidebar">' if sidebar else '<main>'
    if session.app.bottom_nav:
        container = '<main class="bottom-nav">'
    if session.dialog:
        container = container.replace("<main", "<main inert")
    borders = [f.border.css(f'[data-field="{f.key}"]') for f in page.fields if f.border]
    groups = [("a", page.actions), ("c", page.context)]
    groups.extend((f"m{i}_", entries) for i, (_, entries) in enumerate(page.menus))
    for prefix, actions in groups:
        for i, action in enumerate(actions):
            style = action.style
            selector = f'button[value="{prefix}{i}"]:enabled'
            if action.depth:
                borders.append(f'{selector}{{box-shadow:0 {action.depth}px 0 #0006;margin-bottom:{action.depth}px}}'
                               f'{selector}:active{{transform:translateY({action.depth}px);box-shadow:none}}')
            if style:
                for suffix, color in (("", style.fill), (":hover", style.hover), (":active", style.pressed)):
                    borders.append(f'{selector}{suffix}{{background:{color};color:{style.ink}}}')
        borders.extend(a.border.css(f'button[value="{prefix}{i}"]')
                       for i, a in enumerate(actions) if a.border)
    if session.dialog and session.dialog.border:
        borders.append(session.dialog.border.css('section[role="dialog"]'))
    border_css = "".join(borders)
    badge = Drawing(32, 32)
    badge.rect(0, 0, 32, 32, session.theme.accent, 8)
    badge.icon(4, 4, session.app.icon, "#ffffff", 24)
    icon = ('<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" '
            'style="vertical-align:middle">' + svg_fragment(badge) + '</svg>')
    favicon = icon
    if session.app.icon == "pymtiger":
        favicon = files("pymtiger").joinpath("assets", "pymtiger.svg").read_text("utf-8")
    header = f'<h1>{icon} {title}</h1>'
    footer = ""
    if session.app.titlebar:
        sections = ''.join(f'<span>{esc(v)}</span>' for v in session.app.titlebar.texts(session.state))
        style = bar_style(session.app.titlebar, session.theme)
        header = f'<h1 class="segments" style="{style}">{icon}<span>{title}</span>{sections}</h1>'
    if session.app.statusbar:
        sections = ''.join(f'<span>{esc(v)}</span>' for v in session.app.statusbar.texts(session.state))
        style = bar_style(session.app.statusbar, session.theme)
        footer = f'<footer class="segments" role="status" style="{style}">{sections}</footer>'
    tr = session.translate
    # O próximo envio não deve herdar o fragmento de foco da paginação.
    target = ' action="./"' if page.table else ""
    form = f'<form method="post"{target}><input type="hidden" name="_token" value="{token}">'
    parts = [f'<!doctype html><html lang="{esc(session.language)}"><meta charset="utf-8">'
             f'<link rel="icon" href="data:image/svg+xml,{quote(favicon)}">'
             f'<meta name="viewport" content="width=device-width,initial-scale=1">'
             f'<link rel="icon" href="data:image/svg+xml,{quote(icon)}">'
             f'<title>{title}</title><style>{STYLE}{theme_css(session.theme, session.app.hover_ms, session.app.hover_curve)}{border_css}</style>'
             f'<body{button_style(session.app.effects)}>{container}{header}',
             form]
    if len(session.app.pages) > 1:
        navigation = [f'<nav aria-label="{esc(tr("Páginas"))}">']
        for i, item in enumerate(session.app.pages):
            current = ' aria-current="page"' if i == session.index else ''
            navigation.append(f'<button name="_cmd" value="p{i}"{current}{attributes(session, item)}>{caption(item, tr(item.title))}</button>')
        nav = ''.join(navigation) + '</nav>'
        parts.append(nav)
        if sidebar:
            parts.append(f'<button type="button" popovertarget="pages">{esc(tr("Menu"))}</button>'
                         f'<div id="pages" popover>{nav}</div>')
        parts.append('</form>' + form)
    groups = [(f"m{i}_", title, entries) for i, (title, entries) in enumerate(page.menus)]
    if page.context:
        groups.append(("c", "Mais opções", page.context))
    for prefix, title, entries in groups:
        parts.append(f'<details><summary>{esc(tr(title))}</summary>')
        for i, action in enumerate(entries):
            parts.append(f'<button name="_cmd" value="{prefix}{i}"{attributes(session, action)}>'
                         f'{caption(action, tr(action.label))}</button>')
        parts.append('</details>')
    if any(a.shortcut for a in page.actions) or session.notifications:
        parts.append(f'<button type="button" id="mt-launch">{esc(tr("Comandos e avisos"))} · Ctrl+K</button>')
    if session.toast:
        parts.append(f'<aside class="toast" role="status" style="animation-delay:{session.toast_seconds}s">{esc(session.toast)} <button type="button" aria-label="Dispensar">×</button></aside>')
    parts.append(f'<section><h2>{esc(tr(page.title))}</h2>')
    if page.summary:
        parts.append(f'<strong>{esc(page.summary(session.state))}</strong>')
    if page.layout:
        parts.append(layout_html(session))
    else:
        parts.append('<div class="fields">')
        parts.extend(control(f, session.values[f.key], session) for f in page.fields if f.key not in page.parents)
        parts.append('</div><div class="actions">')
        for i in session.toolbar:
            action = page.actions[i]
            parts.append(f'<button name="_cmd" value="a{i}"{attributes(session, action)}'
                         f'>{caption(action, tr(action.label))}</button>')
        parts.append('</div>')
    role = "alert" if session.error else "status"
    parts.append(f'<p role="{role}" aria-live="polite" id="mt-feedback">{esc(session.message)}</p>')
    if page.table:
        parts.append(table_html(session))
    history = ''.join(f'<li>{esc(text)}</li>' for text in reversed(session.notifications))
    search = esc(tr("Buscar comando"))
    extras = ('<aside id="mt-hint" hidden role="tooltip" style="position:fixed;bottom:8px;left:8px;'
              'background:#242429;color:white;padding:10px"></aside>'
              f'<dialog id="mt-palette" aria-label="{esc(tr("Comandos"))}"><input aria-label="{search}" '
              f'placeholder="{search}" aria-controls="mt-results">'
              f'<span role="status" aria-atomic="true" data-label="{esc(tr("Comandos"))}"></span>'
              f'<div id="mt-results"></div><details><summary>{esc(tr("Avisos"))}</summary>'
              f'<ol>{history}</ol></details></dialog><script>{COMMAND_JS}</script>')
    if any(isinstance(f, SceneView) and f.interactive for f in page.fields):
        extras += f'<script>{webgl.EMBEDDED_JS}</script>'
    return ''.join(parts) + '</section></form></main>' + footer + dialog_html(session, token) + extras + '</html>'


class Web:
    def __init__(self, app, *, max_sessions=256, idle_timeout=3600, require_user=False,
                 user_db=None, accounts=None, rotate_after=900, session_db=None):
        self.accounts = accounts
        if accounts is not None:
            if require_user:
                raise ValueError("Escolha login local ou REMOTE_USER")
            require_user = True
        self.user_state = None
        if user_db is not None and not require_user:
            raise ValueError("user_db exige require_user=True.")
        self.rotate_after = rotate_after
        for value in (max_sessions, idle_timeout, rotate_after):
            if type(value) is not int or value < 1:
                raise ValueError("Os limites de sessão devem ser inteiros positivos.")
        if require_user and app.storage:
            raise ValueError("O arquivo storage é compartilhado entre usuários.")
        self.max_sessions = max_sessions
        if user_db is not None:
            from .user_state import UserState
            self.user_state = UserState(user_db)
        self.idle_timeout = idle_timeout
        self.require_user = require_user
        self.app = app
        self.sessions = OrderedDict()
        self.lock = RLock()
        self.cookie = ("__Host-mt_" if accounts is not None else "mt_") + token_urlsafe(8)
        self.store = None
        if session_db is not None:
            from .web_sessions import SessionStore
            self.store = SessionStore(session_db, self)
            self.cookie = self.store.cookie

    @contextmanager
    def _sessions(self, sid):
        if self.store is not None:
            with self.store.transaction(sid) as current:
                yield current
        else:
            with self.lock:
                now = monotonic()
                while self.sessions and next(iter(self.sessions.values()))[0] <= now - self.idle_timeout:
                    self.sessions.popitem(last=False)
                yield self.sessions, now

    def __call__(self, env, start):
        def reply(status, body="", headers=()):
            start(status, [("Content-Type", "text/html; charset=utf-8"),
                           ("Cache-Control", "no-store"),
                           ("Content-Security-Policy", "default-src 'none'; img-src data:; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; " + script_policy()),
                           *headers])
            return [body.encode("utf-8")]

        path = env.get("PATH_INFO", "")
        if not path and env.get("SCRIPT_NAME") and env["REQUEST_METHOD"] == "GET":
            # action="./" precisa da barra final para manter o prefixo.
            return reply("302 Found", headers=[("Location", _app_path(env))])
        if path != "/":
            return reply("404 Not Found")
        user = env.get("REMOTE_USER") if self.require_user else None
        if self.accounts is not None:
            if env.get("wsgi.url_scheme") != "https":
                return reply("403 Forbidden", "HTTPS obrigatório")
            user = None
        elif self.require_user and (not isinstance(user, str) or not user.strip()):
            return reply("403 Forbidden")
        method = env["REQUEST_METHOD"]
        if method not in ("GET", "POST"):
            return reply("405 Method Not Allowed", headers=[("Allow", "GET, POST")])
        data = {}
        try:
            cookie = SimpleCookie(env.get("HTTP_COOKIE", ""))
            sid = cookie[self.cookie].value if self.cookie in cookie else ""
            if method == "POST":
                size = int(env.get("CONTENT_LENGTH") or 0)
                if not 0 < size <= 65536:
                    return reply("413 Payload Too Large")
                data = parse_qs(env["wsgi.input"].read(size).decode(), max_num_fields=256)
        except (ValueError, CookieError):
            return reply("400 Bad Request")

        login = self.accounts is not None and method == "POST" and "_login" in data
        if login:
            if not sid.startswith("login-") or data["_login"] != [sid]:
                return reply("403 Forbidden")
            user = self.accounts.login(data.get("_name", [""])[0], data.get("_password", [""])[0])
            if not user:
                return reply("403 Forbidden", 'Acesso negado. <a href="./">Voltar</a>')

        # Publicar os cabeçalhos somente após o commit da sessão.
        with self._sessions(sid) as (sessions, now):
            response = self._dispatch(sessions, now, sid, user, login, method, data, env)
        return reply(*response)

    def _dispatch(self, sessions, now, sid, user, login, method, data, env):
        def reply(status, body="", headers=()):
            return status, body, headers

        def redirect(*headers, fragment=""):
            return reply("303 See Other", headers=[("Location", _app_path(env) + fragment), *headers])

        if self.accounts is not None and not login:
            if sid in sessions:
                user = sessions[sid][3]
                if not self.accounts.valid(user):
                    del sessions[sid]
            if sid not in sessions:
                if method == "POST":
                    return reply("403 Forbidden")
                challenge = "login-" + token_urlsafe()
                return reply("200 OK", '<!doctype html><html lang="pt-BR"><title>Entrar</title>'
                             '<form method="post"><label>Conta <input name="_name" required '
                             'autocomplete="username"></label><label>Senha <input type="password" '
                             'name="_password" autocomplete="current-password" required></label>'
                             f'<button name="_login" value="{challenge}">Entrar</button></form></html>',
                             [("Set-Cookie", f"{self.cookie}={challenge}; Path=/; Secure; HttpOnly; SameSite=Strict")])
        if sid not in sessions or sessions[sid][3] != user:
            if method == "POST" and not login:
                return reply("403 Forbidden", "Sessão expirada. Reabra a página.")
            if len(sessions) >= self.max_sessions:
                sessions.popitem(last=False)
            sid = ("session-" if login else "") + token_urlsafe()
            name = user[0] if self.accounts is not None else user
            session = (self.app.session(user_state=self.user_state, user=name)
                       if self.user_state else self.app.session())
            sessions[sid] = now, session, token_urlsafe(), user, now
            if login:
                return redirect(("Set-Cookie", f"{self.cookie}={sid}; Path=/; Secure; HttpOnly; SameSite=Strict"))
        _, session, token, _, issued = sessions[sid]
        if method == "POST" and data.get("_token") != [token]:
            return reply("403 Forbidden", "Formulário antigo. Reabra a página.")
        if isinstance(session, str):
            from .web_sessions import decode
            session = decode(self, user, session)
        if method == "POST":
            if self.accounts is not None and data.get("_logout") == ["1"]:
                del sessions[sid]
                return redirect(("Set-Cookie", f"{self.cookie}=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Strict"))
            values = {f.key: (f.key in data if f.checkbox else data.get(f.key, [""])[0])
                      for f in session.page.fields}
            command = data.get("_cmd", [""])[0]
            language = session.language
            try:
                session.submit(command, values)
            except ValueError:
                return reply("400 Bad Request")
            if self.user_state and session.save_error:
                del sessions[sid]
                return reply("409 Conflict", "Não foi possível salvar. Reabra a página.")
            sessions[sid] = now, session, token_urlsafe(), user, issued
            sessions.move_to_end(sid)
            # A recarga cria outro documento. Direcione o foco ao novo intervalo.
            show_range = (session.page.table and not session.dialog and not session.error
                          and (command in ("prev", "next") or language != session.language))
            return redirect(fragment="#mt-range" if show_range else "")
        if now - issued >= self.rotate_after:
            del sessions[sid]
            sid = ("session-" if self.accounts is not None else "") + token_urlsafe()
            token, issued = token_urlsafe(), now
        sessions[sid] = now, session, token, user, issued
        sessions.move_to_end(sid)
        secure = "; Secure" if env.get("wsgi.url_scheme") == "https" else ""
        html = render(session, token)
        if self.accounts is not None:
            html = html.removesuffix("</html>") + (
                f'<form method="post"><input type="hidden" name="_token" value="{token}">'
                '<button name="_logout" value="1">Sair</button></form></html>')
        return reply("200 OK", html,
                     [("Set-Cookie", f"{self.cookie}={sid}; Path=/; HttpOnly; SameSite=Strict{secure}")])
