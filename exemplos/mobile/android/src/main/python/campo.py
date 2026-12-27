"""Configuração e regras do Tiger Campo, executáveis também no desktop."""
from pymtiger.mobile.checklist import Checklist
from pymtiger.mobile.motion import Accelerometer


titulo = "Nova inspeção"
equipamento = "Equipamento ou código"
checklist = Checklist((
    ("Estrutura íntegra", "Estrutura OK"),
    ("Conexões firmes", "Conexões OK"),
    ("Ruído normal", "Ruído OK"),
))


def validar(nome, nota, bits):
    if not nome.strip():
        return "Informe o equipamento"
    return ""


def resumo(bits):
    return f"{checklist.progress(bits)} em ordem"


def montar(ui):
    sinal = ui.cartao()
    ui.texto(sinal, "Aceleração  ·  com gravidade", 14, ui.SUB)
    ui.monitor(sinal, "Aguardando sensor", 90, 68, 20.0)
    acoes = ui.bloco(sinal, True)
    ui.acao(acoes, "Zerar pico", "zerar")
    ui.acao(acoes, "Zoom e câmera", "camera")

    form = ui.cartao()
    ui.texto(form, titulo, 21, ui.WHITE)
    ui.ativo = ui.entrada(form, equipamento, 80)
    ui.texto(form, "Marque os itens em ordem. Os demais ficam pendentes.", 14, ui.SUB)
    ui.lista(form)
    ui.nota = ui.entrada(form, "Observações", 400)
    ui.acao(ui.body, "Salvar inspeção", "salvar")


class Monitor(Accelerometer):
    def leitura(self, x, y, z):
        valor = self.sample(x, y, z)
        texto = f"{valor:.2f} m/s²  ·  pico {self.peak:.2f}".replace(".", ",")
        return valor, self.peak, texto
