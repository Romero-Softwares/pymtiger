"""Acabamentos da galeria, compartilhados pelos exemplos."""
from pymtiger import LIGHT, Gloss, Gradient, Material3D, Metal


PRATA = Metal(("#acb5ba", "#ffffff", "#cbd2d6", "#eef1f2", "#aab4bb"), 68)
PAPEL = (Gradient(("#ffffff", "#f7f7f4", "#e3e6e4"), 85), Gloss(opacity=.25))


def acabamento(tela, fundo, destaque, texto):
    tela.theme = LIGHT.customize(accent=destaque, text=texto, muted=texto)
    tela.effects = fundo


def polir(scene):
    scene.transparent = True
    for model in scene.models:
        model.material = Material3D(gloss=.9, reflectivity=.32, shininess=24)
