"""Bancada virtual com telemetria de 1 Hz e animação independente."""
from functools import lru_cache
from math import cos, radians, sin
from time import monotonic

from pymtiger.borders import Border
from pymtiger.colors import mix
from pymtiger.core import Theme
from pymtiger.effects import Glow, Metal, Shimmer
from pymtiger.dashboard import Dashboard
from pymtiger.drawing import Drawing
from pymtiger.scene import Mesh, Scene3D
from pymtiger.telemetry import Telemetry


TEMA = Theme(background="#080f1c", panel="#111f33", line="#273c55",
             accent="#49efd0", secondary="#75baff", muted="#a0b6cf")
CARGAS = {"Cruzeiro": 72, "Máxima": 100, "Eco": 42}
LUZES = {"Carga": "#46fcd2", "Simular falha": "#ff5169",
         "Refrigerar": "#48cdff", "Pausar / seguir": "#ffc151",
         "Vista 3D": "#bb93ff"}


class Rotor(Scene3D):
    @staticmethod
    @lru_cache(maxsize=9)
    def faces_fixas(pitch, cor):
        cena = Scene3D(yaw=0, pitch=pitch, transparent=True)
        for raio, tubo, altura, tinta in (
            (1.06, .115, -.15, "#739bd1"), (1.09, .032, -.01, cor),
            (.97, .023, -.04, "#d2edff"), (.26, .035, .17, cor)
        ):
            cena.add(Mesh.torus(raio, tubo, 40, 6), position=(0, altura, 0), color=tinta)
        cena.add(Mesh.cylinder(.29, .35), color="#6084ac")
        cena.add(Mesh.sphere(.205, 16, 8), position=(0, .16, 0), color="#e3f6ff")
        return tuple(cena._faces())

    def _faces(self):
        # O PyMTiger ordena as faces fixas junto com as pás por profundidade.
        yield from self.fixas
        yield from super()._faces()


def painel(d, x, y, largura, altura, raio=15):
    d.background_layer().gradient_panel(x, y, largura, altura, "#264561", "#0c192b", raio)


class Bancada(Dashboard):
    def __init__(self):
        super().__init__("Merotec   /   Bancada de turbina", theme=TEMA)
        self.tempo = -60
        self.fase = 0
        self.carga = self.selector("Carga", tuple(CARGAS), initial="Cruzeiro")
        self.button("Simular falha", self.falhar)
        self.button("Refrigerar", self.refrigerar)
        self.button("Pausar / seguir", self.pausar)
        self.button("Vista 3D", self.girar)
        self.pausada = self.falha = False
        self.vista = 0
        self.acabamento()
        config = dict(capacity=60, clock=lambda: self.tempo)
        self.rpm = Telemetry("Rotação", "rpm", 0, 6000, **config)
        self.temp = Telemetry("Temperatura", "°C", 0, 130, warning=85,
                              alarm=100, hysteresis=3, **config)
        self.kw = Telemetry("Potência", "kW", 0, 500, **config)
        self.temperatura = 65
        for _ in range(60):
            self.tick()
        self._ultimo_quadro = monotonic()

    def acabamento(self):
        ativos = {"Simular falha" if self.falha else "Refrigerar"}
        if self.pausada:
            ativos.add("Pausar / seguir")
        for i, (nome, luz) in enumerate(LUZES.items()):
            ativo = nome in ativos
            aro = mix("#687f98", luz, .78 if ativo else .25)
            metal = Metal(tuple(mix(c, luz, .18 if ativo else .055) for c in
                                ("#7890ab", "#40536b", "#2c4058", "#101a2a",
                                 "#18273a", "#354861")), angle=90)
            self.button_effects[nome] = (
                Glow(luz, .68 if ativo else .27, 4), metal,
                Shimmer(luz, .28, phase=(1-i*.18) % 1, period=3.6))
            self.button_borders[nome] = Border(
                "outset", aro, 3, 10,
                hover=Border("outset", luz, 3, 10),
                focus=Border("ridge", luz, 4, 10),
                pressed=Border("inset", luz, 4, 10))

    def falhar(self):
        self.falha = True
        self.acabamento()

    def refrigerar(self):
        self.falha = False
        self.acabamento()

    def pausar(self):
        self.animar()
        self.pausada = not self.pausada
        self.acabamento()

    def girar(self):
        self.vista = (self.vista + 1) % 3

    def tick(self):
        if self.pausada:
            return
        self.tempo += 1
        s = self.tempo
        carga = CARGAS[self.carga.value]
        alvo = 119 if self.falha else 30 + .48 * carga
        self.temperatura += .23 * (alvo - self.temperatura)
        self.temp.push(self.temperatura + 1.6 * sin(s * .39))
        limite = .54 if self.temp.state == "Alarme" else 1
        rpm = 55 * carga * limite + 125 * sin(s * .47) + 57 * cos(s * 1.38)
        self.rpm.push(rpm)
        self.kw.push(455 * (rpm / 5500) ** 2 + 9 * sin(s * .87))

    def animar(self):
        agora = monotonic()
        dt = agora - self._ultimo_quadro
        self._ultimo_quadro = agora
        if not self.pausada:
            # Escala visual 1:120 para distinguir as 16 pás em alta rotação.
            self.fase = (self.fase + self.rpm.value * 6 * dt / 120) % 360

    def rotor(self, cor):
        cena = Rotor(yaw=0, pitch=(64, 28, 90)[self.vista], transparent=True)
        cena.fixas = cena.faces_fixas(cena.pitch, cor)
        pa = Mesh.box(.76, .055, .19)
        for i in range(16):
            a = self.fase + i * 22.5
            cena.add(pa, rotation=(32, a, 0),
                     position=(.57*cos(radians(a)), 0, -.57*sin(radians(a))),
                     color=cor if i % 4 == 0 else "#bedcff")
        return cena

    def grafico(self, d, y, sinal, cor, amplitude):
        t = self.theme
        painel(d, 488, y, 492, 92)
        d.text(510, y+22, sinal.name, t.muted, 16)
        valor = f"{sinal.value:.0f}" if sinal is self.rpm else f"{sinal.value:.1f}"
        d.text(510, y+58, valor.replace(".", ","), t.text, 36, weight=700)
        d.text(511, y+81, sinal.unit, cor, 16)
        serie = sinal.history
        topo = max(serie) + amplitude * .15
        base = min(serie) - amplitude * .15
        meio = (topo + base) / 2
        escala = max(amplitude, topo - base)
        pontos = [(715 + i*4.2, y+46 - (v-meio)*64/escala) for i, v in enumerate(serie)]
        for h in (14, 46, 78):
            d.segment(715, y+h, 963, y+h, t.line)
        for x, h in pontos:
            d.segment(x, h, x, y+78, "#23374e", 3)
        d.line(pontos, cor, 2.5)
        d.circle(*pontos[-1], 4, cor)
        d.text(700, y+20, f"{meio+escala/2:.1f}", t.muted, 12, "end")
        d.text(700, y+82, f"{meio-escala/2:.1f}", t.muted, 12, "end")

    def drawing(self):
        self.animar()
        t = self.theme
        d = Drawing(992, 408)
        d.background_layer().rect(0, 0, 992, 408, t.background)
        cor = {"Alarme": t.danger, "Atenção": t.warning}.get(self.temp.state, t.accent)
        for i, h in enumerate((15, 29, 21)):
            d.background_layer().rect(20+i*9, 31-h/2, 6, h, t.accent, 3)
        d.background_layer().text(60, 38, "MEROTEC", t.text, 22, weight=800)
        d.background_layer().text(202, 37, "Bancada de turbina    /    TX-01", t.muted, 18)
        d.text(801, 36, f"SIMULAÇÃO   /   60 amostras   /   +{self.tempo:04d} s", t.muted, 14, "end")
        painel(d, 816, 13, 160, 36, 12)
        d.circle(839, 31, 5, t.warning if self.pausada else cor)
        d.text(856, 36, "Em pausa" if self.pausada else self.temp.state, t.text, 15)
        painel(d, 16, 62, 456, 292)
        d.background_layer().text(38, 94, "Rotor axial", t.text, 19)
        d.text(450, 93, ("Perspectiva", "Perfil", "Frontal")[self.vista], t.secondary, 14, "end")
        for raio in range(110, 49, -20):
            d.background_layer().overlay(244-raio, 201-raio, 2*raio, 2*raio, t.secondary, .035, raio)
        self.rotor(cor).paint(d, t, 35, 87, 418, 220, None)
        d.background_layer().text(38, 315, "Carga solicitada", t.muted, 15)
        carga = CARGAS[self.carga.value]
        d.text(450, 315, f"{self.carga.value}   {carga}%", t.text, 16, "end")
        for i in range(50):
            d.background_layer().rect(38+i*8.3, 328, 6, 11, t.accent if i*2 < carga else t.line, 2)
        self.grafico(d, 62, self.rpm, t.secondary, 480)
        self.grafico(d, 162, self.temp, cor, 7)
        self.grafico(d, 262, self.kw, "#c49aff", 56)
        painel(d, 16, 362, 960, 36, 10)
        d.rect(30, 369, 4, 22, t.danger if self.falha else cor, 2)
        aviso = "Falha • Acione Refrigerar" if self.falha else "Refrigeração ativa"
        if self.temp.state == "Alarme":
            aviso += "   /   Rotação limitada"
        d.text(44, 385, aviso, t.text, 14)
        d.background_layer().text(960, 385, "Atenção 85 °C   /   Alarme 100 °C   /   Libera abaixo de 97 °C", t.muted, 13, "end")
        return d
