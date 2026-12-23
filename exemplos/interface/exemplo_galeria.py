"""Galeria dos controles PyMTiger."""
import sys
from dataclasses import replace
from pymtiger.ui import DARK, Theme
from pymtiger.ui import (Action, App, ColorPicker, ContextMenu, DatePicker, Grid,
                         MenuBar, MessageBox, Page, ProgressBar, RadioButton,
                         Slider, Switch, Tabs, TextArea, Toast, TreeView)


def save(state, values):
    state.update(values)
    return Toast("Preferências salvas nesta sessão")


def about(state, values):
    return MessageBox("PyMTiger", "Galeria de componentes", "info")


def setup(session):
    def update(s, widget, value):
        base = DARK if s.state.get("modo") == "Escuro" else Theme()
        s.theme = replace(base, accent=s.state.get("cor") or base.accent)
    session.on(apply, "submit", update)
    update(session, None, None)


apply = Action("Aplicar", save, icon="check")
info = Action("Sobre", about, icon="info")
app = App("Preferências",
          Page("Aparência", icon="home",
               menus=MenuBar(Arquivo=(apply,), Ajuda=(info,)), context=ContextMenu(info),
               layout=Grid((
                   Tabs("modo", "Tema", ("Claro", "Escuro"), default="Claro", remember=True,
                        content={"Claro": "Fundo claro", "Escuro": "Fundo escuro"}),
                   ColorPicker("cor", "Destaque", default="#1c71d8", remember=True),
                   Slider("volume", "Volume", default="40", tooltip="Arraste para ajustar", remember=True),
                   ProgressBar("carga", "Bateria", default="78"),
                   Switch("alertas", "Notificações", default=True, remember=True),
                   RadioButton("sons", "Sons", ("Todos", "Importantes"), default="Todos", remember=True),
                   TextArea("notas", "Observações", remember=True),
                   TreeView("pasta", "Destino", ("Casa/Fotos", "Casa/Música", "Trabalho"), remember=True),
                   apply, info))),
          Page("Calendário", icon="calendar", fields=(DatePicker("data", "Data", remember=True),),
               actions=(apply,)), sidebar=True, setup=setup)


if __name__ == "__main__":
    app.pixel_font = "--pixel" in sys.argv
    target = next((mode for mode in ("web", "wayland-direct", "wayland")
                   if "--" + mode in sys.argv), "desktop")
    app.run(target)
