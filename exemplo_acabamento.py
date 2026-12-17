"""Acabamentos da galeria, compartilhados pelos exemplos."""
from pymtiger import Gloss, Gradient, Material3D


FUNDO = Gradient(("#081324", "#153450", "#312056"), 25)
PAINEL = (Gradient(("#214766", "#101e36", "#11192f"), 55), Gloss(opacity=.09))


def polir(scene):
    scene.transparent = True
    for model in scene.models:
        model.material = Material3D(gloss=.9, reflectivity=.32, shininess=24)
