"""Small, local WSGI form renderer."""
from collections import OrderedDict
from html import escape
from http.cookies import SimpleCookie, CookieError
from secrets import token_urlsafe
from threading import RLock
from time import monotonic
from urllib.parse import parse_qs, quote
from itertools import islice
from .ui import (Grid, Label, Field, TextArea, Slider, ProgressBar, DatePicker,
                 Switch, RadioButton, ColorPicker, Tabs)
from .drawing import Drawing
from .ui import ImageView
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


def attributes(session, item):
    disabled = "" if session.is_enabled(item) else " disabled"
    tip = f' title="{esc(item.tooltip)}"' if item.tooltip else ""
    return f'{disabled}{tip} style="cursor:{session.cursor_for(item)}"'


def control(field, value, session):
    html = _control(field, value, session)
    if field.border:
        tag = ("svg" if isinstance(field, ImageView) else
               "progress" if isinstance(field, ProgressBar) else
               "fieldset" if isinstance(field, RadioButton) else
               "textarea" if isinstance(field, TextArea) else
               "select" if field.options else "input")
        html = html.replace("<"+tag, f'<{tag} data-field="{esc(field.key)}"', 1)
    return html


def _control(field, value, session):
    name = f'name="{esc(field.key)}"' + attributes(session, field)
    label = esc(field.label)
    if isinstance(field, ImageView):
        image = Drawing(160, 160)
        field.draw(image, 0, 0, 160, 160)
        return f'<svg role="img" aria-label="{label}" width="160" height="160">{svg_fragment(image)}</svg>'
    if isinstance(field, TextArea):
        return f'<label>{label}<textarea rows="5" {name}>{esc(value)}</textarea></label>'
    if isinstance(field, ProgressBar):
        return (f'<label>{label}<progress max="{field.maximum-field.minimum}" '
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
        return f'<label><input type="checkbox" {name}{checked}> {esc(field.label)}</label>'
    if field.options:
        options = "".join(f'<option{" selected" if item == value else ""}>{esc(item)}</option>'
                          for item in field.options)
        widget = f'<select {name}><option value="">Selecione</option>{options}</select>'
    else:
        widget = f'<input {name} value="{esc(value)}">'
    return f'<label>{esc(field.label)}{" *" if field.required else ""}{widget}</label>'


STYLE = """
textarea,progress{display:block;width:100%;font:inherit;color:inherit;background:inherit;border-radius:8px}
fieldset,details{border:1px solid #8886;border-radius:12px;padding:10px}
fieldset label,summary{display:block;padding:6px;cursor:pointer}
@keyframes hideToast{to{opacity:0;visibility:hidden}}
.toast{position:fixed;bottom:16px;left:50%;transform:translateX(-50%);background:#242429;
color:white;border-radius:20px;padding:12px 20px;animation:hideToast .3s 3s forwards}
@media(prefers-reduced-motion:no-preference){section{animation:enter .18s ease-out}
@keyframes enter{from{opacity:.2;transform:translateY(6px)}}}
*{box-sizing:border-box}body{background:#eff4f8;color:#18324a;font:16px system-ui;margin:0}
main{max-width:960px;margin:auto;padding:4vw}section{background:white;padding:clamp(16px,4vw,40px);
border-radius:18px;box-shadow:0 8px 30px #18324a0d}h2{margin-top:0}
nav,.actions,.fields{display:flex;flex-wrap:wrap;gap:12px;margin:20px 0;align-items:center}
label{flex:1 1 200px;min-width:0}button,input,select{font:inherit;border-radius:8px;padding:11px;
border:1px solid #bacbd9;background:white;color:inherit}button{cursor:pointer}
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
            minimum = f"max({item.min_width}px, calc((100% - {(item.columns-1)*item.gap}px) / {item.columns}))"
            tracks = f"repeat(auto-fill,minmax(min(100%,{minimum}),1fr))"
            return (f'<div class="grid" style="display:grid;gap:{item.gap}px;grid-template-columns:{tracks}">'
                    + ''.join(map(visit, item.children)) + '</div>')
        if isinstance(item, Label):
            text = item.text(session.state) if callable(item.text) else item.text
            return f'<span>{esc(text)}</span>'
        if isinstance(item, Field):
            return control(item, fields[item.key], session)
        i = indices[id(item)]
        from .effects import button_style
        return f'<button name="_cmd" value="a{i}"{attributes(session, item)}{button_style(item.effects)}>{caption(item, item.label)}</button>'

    return visit(session.page.layout)


def theme_css(t, hover_ms=120, hover_curve="ease-out"):
    return f"""
.veil{{position:fixed;inset:0;display:grid;place-items:center;background:#10101870;z-index:5}}
.veil section{{width:min(420px,92vw);max-height:92vh;overflow:auto;overflow-wrap:anywhere;
border-radius:16px;padding:20px;box-sizing:border-box;box-shadow:0 8px 24px #0003}}
.veil form{{display:flex;gap:10px;margin-top:20px}}
.veil button{{flex:1}}.veil button:last-child{{background:{t.accent};color:white}}
body,th{{background:{t.background};color:{t.ink}}}
section,input,select,button{{background:{t.surface};border-color:{t.line}}}
button[aria-current],button[value=a0]{{background:{t.accent};color:white;border-color:{t.accent}}}
:enabled:hover,:focus-visible{{box-shadow:0 0 0 2px {t.accent}}}
button[value^="a"]:enabled{{box-shadow:0 2px 2px #0000001a}}
button[value^="a"]:enabled:hover{{box-shadow:0 4px 4px #0000002e}}
button[value^="a"]:enabled:active{{box-shadow:0 2px 2px #0000001a}}
button[value^="a"]:focus-visible{{outline:2px solid {t.accent};outline-offset:2px}}
@media (prefers-reduced-motion:no-preference){{
button,input,select{{transition:box-shadow {hover_ms}ms {hover_curve}}}
}}
p{{color:{t.success}}}p[role=alert]{{color:{t.error}}}
.grid>*{{min-width:0}}.grid{{align-items:end;overflow:visible;overflow-wrap:anywhere}}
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
        f'<button name="_cmd" value="d{i}"{" autofocus" if not i else ""}>{esc(label)}</button>'
        for i, label in enumerate(dialog.buttons))
    return (f'<div class="veil"><section role="dialog" aria-modal="true" aria-labelledby="subject">'
            f'<h2 id="subject" style="color:{color}">{caption(dialog, dialog.title)}</h2>'
            f'<div style="white-space:pre-wrap">{esc(dialog.message)}</div>'
            f'<form method="post"><input type="hidden" name="_token" value="{token}">'
            f'{buttons}</form></section></div>')


def render(session, token):
    from .effects import button_style
    page = session.page
    title = esc(session.app.title)
    sidebar = session.app.sidebar and len(session.app.pages) > 1
    container = '<main class="sidebar">' if sidebar else '<main>'
    if session.dialog:
        container = container.replace("<main", "<main inert")
    borders = [f.border.css(f'[data-field="{f.key}"]') for f in page.fields if f.border]
    groups = [("a", page.actions), ("c", page.context)]
    groups.extend((f"m{i}_", entries) for i, (_, entries) in enumerate(page.menus))
    for prefix, actions in groups:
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
    parts = [f'<!doctype html><html lang="pt-BR"><meta charset="utf-8">'
             f'<meta name="viewport" content="width=device-width,initial-scale=1">'
             f'<link rel="icon" href="data:image/svg+xml,{quote(icon)}">'
             f'<title>{title}</title><style>{STYLE}{theme_css(session.theme, session.app.hover_ms, session.app.hover_curve)}{border_css}</style>'
             f'<body{button_style(session.app.effects)}>{container}<h1>{icon} {title}</h1>',
             f'<form method="post"><input type="hidden" name="_token" value="{token}">']
    if len(session.app.pages) > 1:
        navigation = ['<nav aria-label="Páginas">']
        for i, item in enumerate(session.app.pages):
            current = ' aria-current="page"' if i == session.index else ''
            navigation.append(f'<button name="_cmd" value="p{i}"{current}{attributes(session, item)}>{caption(item, item.title)}</button>')
        nav = ''.join(navigation) + '</nav>'
        parts.append(nav)
        if sidebar:
            parts.append('<button type="button" popovertarget="pages">Menu</button>'
                         f'<div id="pages" popover>{nav}</div>')
        parts.append(f'</form><form method="post"><input type="hidden" name="_token" value="{token}">')
    groups = [(f"m{i}_", title, entries) for i, (title, entries) in enumerate(page.menus)]
    if page.context:
        groups.append(("c", "Mais opções", page.context))
    for prefix, title, entries in groups:
        parts.append(f'<details><summary>{esc(title)}</summary>')
        for i, action in enumerate(entries):
            parts.append(f'<button name="_cmd" value="{prefix}{i}"{attributes(session, action)}{button_style(action.effects)}>'
                         f'{caption(action, action.label)}</button>')
        parts.append('</details>')
    if session.toast:
        parts.append(f'<aside class="toast" role="status">{esc(session.toast)}</aside>')
    parts.append(f'<section><h2>{esc(page.title)}</h2>')
    if page.summary:
        parts.append(f'<strong>{esc(page.summary(session.state))}</strong>')
    if page.layout:
        parts.append(layout_html(session))
    else:
        parts.append('<div class="fields">')
        parts.extend(control(f, session.values[f.key], session) for f in page.fields if f.key not in page.parents)
        parts.append('</div><div class="actions">')
        for i, action in enumerate(page.actions):
            parts.append(f'<button name="_cmd" value="a{i}"{attributes(session, action)}'
                         f'{button_style(action.effects)}>{caption(action, action.label)}</button>')
        parts.append('</div>')
    role = "alert" if session.error else "status"
    parts.append(f'<p role="{role}" aria-live="polite">{esc(session.message)}</p>')
    if page.table:
        parts.append('<div><table><thead><tr>')
        parts.extend(f'<th>{esc(c)}</th>' for c in page.table.columns)
        parts.append('</tr></thead><tbody>')
        rows = page.table.rows(session.state)
        start, size = session.offset, page.table.page_size
        if hasattr(rows, "__len__") and hasattr(rows, "__getitem__"):
            batch = [rows[i] for i in range(start, min(len(rows), start + size + 1))]
        else:
            batch = list(islice(rows, start, start + size + 1))
        for row in batch[:size]:
            parts.append('<tr>' + ''.join(f'<td>{esc(v)}</td>' for v in row) + '</tr>')
        parts.append('</tbody></table></div>')
        if start:
            parts.append('<button name="_cmd" value="prev">Anterior</button>')
        if len(batch) > size:
            parts.append('<button name="_cmd" value="next">Próxima</button>')
    return ''.join(parts) + '</section></form></main>' + dialog_html(session, token) + '</html>'


class Web:
    def __init__(self, app):
        self.app = app
        self.sessions = OrderedDict()
        self.lock = RLock()
        self.cookie = "mt_" + token_urlsafe(8)

    def __call__(self, env, start):
        def reply(status, body="", headers=()):
            start(status, [("Content-Type", "text/html; charset=utf-8"),
                           ("Cache-Control", "no-store"),
                           ("Content-Security-Policy", "default-src 'none'; img-src data:; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'"),
                           *headers])
            return [body.encode("utf-8")]

        if env["PATH_INFO"] != "/":
            return reply("404 Not Found")
        method = env["REQUEST_METHOD"]
        if method not in ("GET", "POST"):
            return reply("405 Method Not Allowed", headers=[("Allow", "GET, POST")])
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

        with self.lock:
            now = monotonic()
            while self.sessions and next(iter(self.sessions.values()))[0] < now - 3600:
                self.sessions.popitem(last=False)
            if sid not in self.sessions:
                if method == "POST":
                    return reply("403 Forbidden", "Sessão expirada. Reabra a página.")
                if len(self.sessions) >= 256:
                    self.sessions.popitem(last=False)
                sid = token_urlsafe()
                self.sessions[sid] = now, self.app.session(), token_urlsafe()
            _, session, token = self.sessions[sid]
            self.sessions.move_to_end(sid)
            if method == "POST":
                if data.get("_token") != [token]:
                    return reply("403 Forbidden", "Formulário antigo. Reabra a página.")
                values = {f.key: (f.key in data if f.checkbox else data.get(f.key, [""])[0])
                          for f in session.page.fields}
                try:
                    session.submit(data.get("_cmd", [""])[0], values)
                except ValueError:
                    return reply("400 Bad Request")
                self.sessions[sid] = now, session, token_urlsafe()
                return reply("303 See Other", headers=[("Location", "/")])
            self.sessions[sid] = now, session, token
            return reply("200 OK", render(session, token),
                         [("Set-Cookie", f"{self.cookie}={sid}; Path=/; HttpOnly; SameSite=Strict")])
