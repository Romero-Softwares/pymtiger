"""Ponte experimental entre uma Session de pymtiger.ui e controles Android."""
from itertools import zip_longest
from pathlib import Path
from html import escape
import json

from ..drawing import Drawing
from ..effects import Glass, Gloss, Gradient, layers
from ..ui import (Action, Field, Grid, Label, RadioButton, Switch, TextArea,
                  Tabs, ImageView, VectorView, SceneView, SlidesView)


def start(module, files_dir):
    """Aceita app pronto ou fábrica com diretório privado por módulo."""
    if hasattr(module, "app"):
        return module.app.session()
    directory = Path(files_dir) / module.__name__
    directory.mkdir(parents=True, exist_ok=True)
    return module.create_app(directory).session()


def _table(session, view):
    table = session.page.table
    rows, _, more, description = session.table_page()
    view.text(description)
    columns = tuple(map(session.translate, table.columns))
    action = table.row_action
    for index, item in enumerate(rows, session.offset):
        row = tuple(item)
        lines = (f"{label}: {value}" if label else str(value)
                 for label, value in zip_longest(columns, row, fillvalue=""))
        view.record("\n".join(lines))
        if action:
            _action(session, view, action, table.row_command(index, row),
                    table.row_label(session, index))
    if session.offset:
        view.button(session.translate("Anterior"), "prev", True)
    if more:
        view.button(session.translate("Próxima"), "next", True)


def _layout(grid, width, view):
    for index, cells in enumerate(grid.iter_rows(width)):
        top = grid.gap if index else 0
        if len(cells) == 1 and cells[0][2] == width:
            if top:
                view.space(top)
            item = cells[0][0]
            if isinstance(item, Grid):
                yield from _layout(item, width, view)
            else:
                yield item
            continue
        view.beginRow(top)
        for item, left, right in cells:
            view.beginCell(right - left, grid.gap if left else 0)
            if isinstance(item, Grid):
                yield from _layout(item, right - left, view)
            else:
                yield item
            view.endGroup()
        view.endGroup()


def _decorate(control, border, invalid=False):
    if border:
        for state in ("disabled", "pressed", "focus", "hover", "normal"):
            variant = border if state == "normal" else getattr(border, state)
            if variant is not None:
                width = variant.width
                if isinstance(width, tuple):
                    width = max(width)
                control.border(state, variant.style, variant.color, variant.opacity,
                               width, list(variant.corners))
    control.apply(invalid)


def _effects(control, effects):
    for layer in layers(effects):
        if isinstance(layer, Glass):
            control.glass(layer.color, layer.opacity)
        elif isinstance(layer, (Gradient, Gloss)):
            stops = layer.stops()
            control.gradient([color for _, color, _ in stops],
                             [alpha for _, _, alpha in stops], layer.angle, layer.radial)


def _icon(control, icon, color):
    if icon is not None:
        drawing = Drawing(24, 24)
        drawing.icon(0, 0, icon, color, 24)
        control.icon(json.dumps([(cmd.operation, cmd.args) for cmd in drawing.flattened()]))


def _action(session, view, action, command, label=None):
    enabled = session.is_enabled(action)
    control = view.button(label or session.translate(action.label), command, enabled)
    ink = "#ffffff" if command == "a0" else session.theme.ink
    if action.style:
        style = action.style
        control.style(style.fill, style.hover, style.pressed, style.ink)
        ink = style.ink
    _icon(control, action.icon, ink if enabled else session.theme.muted)
    _effects(control, action.effects)
    if action.border or action.style or action.effects:
        _decorate(control, action.border)
    if enabled and action.depth:
        control.depth(action.depth)


def _visual(view, item, label):
    script = None
    if isinstance(item, SlidesView):
        from ..slide_web import export, EMBEDDED_JS
        content = export(item.slides, embedded=True, label=label)
        script = EMBEDDED_JS
    elif isinstance(item, VectorView):
        from ..svg import render as svg
        w, h = (360, 250) if isinstance(item, SceneView) else (160, 160)
        frame = Drawing(w, h)
        item.draw(frame, 0, 0, w, h)
        content = (f'<svg viewBox="0 0 {w} {h}" width="100%" height="100%" '
                   f'aria-label="{escape(label)}">{svg(frame)}</svg>')
        if isinstance(item, SceneView) and item.interactive:
            from .. import webgl
            content = webgl.embedded(item.scene, label, content)
            script = webgl.EMBEDDED_JS
    else:
        pic = item.picture
        size = min(1, 1024 / max(pic.width, pic.height))
        w, h = max(1, round(pic.width * size)), max(1, round(pic.height * size))
        pixels = pic._data
        if (w, h) != (pic.width, pic.height):
            pixels = b"".join(b"".join(row) for row in pic._rows(w, h, pic.width, pic.height))
        return view.picture(label, w, h, pixels, pic.fit)
    policy = "script-src 'none'"
    if script:
        from base64 import b64encode
        from hashlib import sha256
        digest = b64encode(sha256(script.encode()).digest()).decode()
        policy = f"script-src 'sha256-{digest}'"
        content += f"<script>{script}</script>"
    document = ('<meta name="viewport" content="width=device-width,initial-scale=1">'
                '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
                f'img-src data:; style-src \'unsafe-inline\'; {policy}">'
                '<style>body{margin:0}body>svg{display:block;height:100vh!important}'
                'svg:focus:not(:focus-visible){outline:none}</style>' + content)
    exclusive = isinstance(item, SceneView) and item.interactive or (
        isinstance(item, SlidesView) and item.slides.vertical)
    return view.vector(item.key, label, item.height - 28, document, bool(script), exclusive)


def _tabs(session, view, item, index):
    value = session.values[item.key]
    view.text(session.translate(item.label))
    view.beginTabs()
    for n, option in enumerate(item.options):
        view.tab(session.translate(option), f"tab{index}_{n}", option == value,
                 session.is_enabled(item))
    view.endGroup()
    if text := item.content.get(value):
        view.text(session.translate(text))


def _items(session, view):
    page = session.page
    if page.layout:
        items = _layout(page.layout, view.contentWidth(), view)
    else:
        items = (*[f for f in page.fields if f.key not in page.parents],
                 *(page.actions[i] for i in session.toolbar))
    for item in items:
        yield item
        if isinstance(item, Tabs):
            yield from item.children.get(session.values[item.key], ())


def start_refresh(session):
    from threading import Thread
    if session.dialog or not session.page.refresh or getattr(session, "_refresh_job", None):
        return False
    callback = session.page.refresh.on_refresh
    result = []

    def load():
        try:
            data = callback()
            if data is not None and not isinstance(data, dict):
                raise TypeError("Retorne um dicionário ou None")
            result.append(data or {})
        except Exception as error:
            result.append(error)

    worker = Thread(target=load, daemon=True)
    worker.start()
    session._refresh_job = worker, session.page, result
    return True


def finish_refresh(session, view):
    """Consulta sem bloquear e aplica o resultado na thread da interface."""
    worker, page, result = session._refresh_job
    if worker.is_alive():
        return False
    session._refresh_job = None
    if session.page is not page or session.dialog:
        return True
    capture(session, view)
    if not result or isinstance(result[0], Exception):
        session.error = True
        session.message = session.translate("Falha ao atualizar. Tente novamente.")
    else:
        draft = session.values.copy()
        session._accept({**session.state, **result[0]}, "")
        session.values.update(draft)
    return True


def render(session, view):
    app, page = session.app, session.page
    tr = session.translate
    t = session.theme
    view.theme(t.background, t.surface, t.ink, t.muted, t.accent, t.line, t.disabled,
               t.success, t.error, t.field_radius, t.field_elevation, t.card_radius,
               t.card_elevation)
    if app.effects:
        backdrop = view.backdrop()
        _effects(backdrop, app.effects)
        backdrop.apply(False)
    view.appTitle(tr(app.title))
    view.pageTransition(session.index, app.page_ms)
    if session.dialog:
        dialog = session.dialog
        view.heading(tr(dialog.title))
        view.text(tr(dialog.message))
        for i, label in enumerate(dialog.buttons):
            view.button(tr(label), f"d{i}", True)
        return
    if page.refresh:
        config = page.refresh
        view.pullToRefresh(config.color, config.threshold, config.animation_ms,
                           bool(getattr(session, "_refresh_job", None)))
    if len(app.pages) > 1:
        if app.sidebar or app.bottom_nav:
            view.beginNavigation(app.sidebar, tr("Páginas"))
        for i, target in enumerate(app.pages):
            selected = i == session.index
            enabled = session.is_enabled(target)
            control = view.button(tr(target.title), f"p{i}", not selected and enabled)
            if app.bottom_nav or app.sidebar:
                control.navigation(selected, enabled, app.bottom_nav)
            _icon(control, target.icon, "#ffffff" if selected and (app.bottom_nav or app.sidebar)
                  else t.ink if enabled else t.muted)
        if app.sidebar or app.bottom_nav:
            view.endNavigation()
    groups = [(title, f"m{i}_", entries) for i, (title, entries) in enumerate(page.menus)]
    if page.context:
        groups.append(("Mais opções", "c", page.context))
    for title, prefix, entries in groups:
        view.beginMenu(tr(title))
        for j, entry in enumerate(entries):
            _action(session, view, entry, f"{prefix}{j}")
        view.endMenu()
    view.heading(tr(page.title))
    if page.summary:
        view.text(str(page.summary(session.state)))
    if session.message or session.toast:
        view.feedback(session.message or session.toast, session.error)
    actions = {id(a): f"a{i}" for i, a in enumerate(page.actions)}
    indices = {f.key: i for i, f in enumerate(page.fields)}
    for item in _items(session, view):
        if isinstance(item, Label):
            view.text(str(item.text(session.state)) if callable(item.text) else tr(item.text))
        elif isinstance(item, Action):
            _action(session, view, item, actions[id(item)])
        elif isinstance(item, Tabs):
            _tabs(session, view, item, indices[item.key])
        elif isinstance(item, ImageView):
            control = _visual(view, item, tr(item.label))
            if item.border:
                _decorate(control, item.border)
        elif type(item) in (Field, RadioButton) and item.options:
            control = view.choice(item.key, tr(item.label), list(item.options), session.values[item.key],
                                  session.is_enabled(item), type(item) is RadioButton, tr("Selecione"))
            _decorate(control, item.border, session.invalid_field == item.key)
        elif type(item) in (Field, Switch, TextArea) and not item.options:
            value = session.values[item.key]
            enabled = session.is_enabled(item)
            if item.checkbox:
                control = view.check(item.key, tr(item.label), value, enabled)
            else:
                control = view.input(item.key, tr(item.label), value, enabled, isinstance(item, TextArea))
            _decorate(control, item.border, session.invalid_field == item.key)
        else:
            raise NotImplementedError(f"Controle Android indisponível: {type(item).__name__}")
    if page.table:
        _table(session, view)


def capture(session, view):
    """Preserva o rascunho sem executar ações ou gravar o estado do aplicativo."""
    if not session.dialog:
        for field in session.page.fields:
            parent = session.page.parents.get(field.key)
            if parent and session.values[parent[0].key] != parent[1]:
                continue
            if not isinstance(field, (Tabs, ImageView)) and session.is_enabled(field):
                value = view.checked(field.key) if field.checkbox else view.value(field.key)
                session.values[field.key] = value


def submit(session, view, command):
    data = {}
    if not session.dialog and command.startswith("tab"):
        for i, field in enumerate(session.page.fields):
            if isinstance(field, Tabs) and session.is_enabled(field):
                for j, option in enumerate(field.options):
                    if command == f"tab{i}_{j}":
                        capture(session, view)
                        session.values[field.key] = option
                        session.emit(field, "change", option)
                        return
        raise ValueError("Aba inválida ou desabilitada")
    if not session.dialog and (command.startswith(("a", "row", "m", "c")) or command in ("prev", "next")):
        capture(session, view)
        data = session.values.copy()
    session.submit(command, data)
