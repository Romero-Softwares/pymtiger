"""Audita o ciclo 1.7 a 3.0 sem disparar a fila do Codex."""
import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import sys
import unittest

from tools.roteiro_ciclo import CAIXA, MARCA, SECAO, ler_questoes, salvar


CRITERIOS = {
    "1.7-wayland": "Teclado, foco AT-SPI e recorte/colagem Unicode do sistema em Wayland",
    "1.8-layout": "Foco e anúncio da paginação pelo Narrador em janela real",
    "2.2-automacao": "Bloqueio e rearme da saída lógica da B01 em bancada virtual",
}


class ResultadoRegressao(unittest.TextTestResult):
    """Exige a execução efetiva dos cenários usados no aceite da B01."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.cenarios_b01 = {
            "test_b01_virtual.VirtualB01.test_closed_loop",
            "test_b01_virtual.VirtualB01.test_event_sequences",
            "test_b01_virtual.VirtualB01.test_expiry_on_recovery",
        }

    def addSuccess(self, test):
        super().addSuccess(test)
        self.cenarios_b01.discard(test.id())


def pendencias(questoes, aceites):
    faltas = []
    for chave in CRITERIOS.keys() - questoes.keys():
        faltas.append(f"Identificador ausente: {chave}")
    for chave, (_, estado) in questoes.items():
        if estado == "concluida":
            continue
        if chave not in CRITERIOS:
            faltas.append(f"Outra questão aberta: {chave}")
            continue
        item = aceites.get(chave)
        if (not isinstance(item, dict) or item.get("aprovado") is not True
                or item.get("criterio") != CRITERIOS[chave]):
            faltas.append(f"{chave} — {CRITERIOS[chave]}")
            continue
        referencia = item.get("registro")
        if (not isinstance(referencia, str) or not referencia.strip()
                or len(referencia.splitlines()) != 1 or "<" in referencia):
            faltas.append(f"{chave} — informe o registro em uma linha")
    return faltas


def fechar(arquivo, original, aceites, resumo):
    quebra = "\r\n" if b"\r\n" in original else "\n"
    texto = original.decode("utf-8").replace("\r\n", "\n")
    antes, inicio, resto = texto.partition(SECAO + "\n")
    secao, fim, depois = resto.partition("\n## ")

    def marcar(caixa):
        marca = MARCA.search(caixa[2])
        if caixa[1] != " " or not marca or marca[1] not in CRITERIOS:
            return caixa[0]
        chave = marca[1]
        corpo = MARCA.sub(f"<!-- roteiro:{chave} -->", caixa[2], count=1)
        registro = aceites[chave]["registro"].strip()
        return f"- [x] {corpo}\n  - Aceite ({resumo}) — {registro}"

    novo = antes + inicio + CAIXA.sub(marcar, secao) + fim + depois
    if novo == texto:
        return
    tmp = arquivo.with_suffix(".validacao.tmp")
    with tmp.open("xb") as saida:
        saida.write(novo.replace("\n", quebra).encode("utf-8"))
    try:
        if pendencias(ler_questoes(tmp), {}):
            raise ValueError("Restam questões abertas após a edição.")
        if arquivo.read_bytes() != original:
            raise ValueError("Roteiro alterado durante a validação.")
        tmp.replace(arquivo)
    finally:
        tmp.unlink(missing_ok=True)


def validar(raiz, concluir):
    arquivo = raiz / "ROTEIRO.md"
    original = arquivo.read_bytes()
    questoes = ler_questoes(arquivo)
    pasta = raiz / ".test-env" / "roteiro"
    pasta.mkdir(parents=True, exist_ok=True)
    ficha = pasta / "aceites.json"
    if not ficha.exists():
        salvar(ficha, {k: dict(criterio=v, aprovado=False, registro="") for k, v in CRITERIOS.items()})
    aceites = json.loads(ficha.read_text(encoding="utf-8-sig"))
    if not isinstance(aceites, dict):
        raise ValueError("aceites.json deve conter um objeto.")
    faltas = pendencias(questoes, aceites)
    suite = unittest.defaultTestLoader.discover("tests")
    resultado = unittest.TextTestRunner(verbosity=1, resultclass=ResultadoRegressao).run(suite)
    if resultado.cenarios_b01:
        faltas.append("Cenários da B01 sem aprovação: " + ", ".join(sorted(resultado.cenarios_b01)))
    aprovados = (resultado.testsRun - len(resultado.skipped) - len(resultado.errors)
                 - len(resultado.failures) - len(resultado.expectedFailures)
                 - len(resultado.unexpectedSuccesses))
    if not resultado.wasSuccessful() or aprovados < 550:
        faltas.append("Regressão exige 550 aprovações ou mais e nenhuma falha.")
    data = datetime.now().astimezone().isoformat(timespec="seconds")
    resumo = f"{data}, {aprovados} aprovados, {len(resultado.skipped)} ignorados"
    print(resumo)
    if concluir and not faltas:
        fechar(arquivo, original, aceites, resumo)
    abertas = [k for k, (_, estado) in ler_questoes(arquivo).items() if estado != "concluida"]
    salvar(pasta / "validacao.json", dict(data=data, executados=resultado.testsRun,
           aprovados=aprovados, ignorados=[(str(t), motivo) for t, motivo in resultado.skipped],
           pendencias=faltas, abertas=abertas))
    for falta in faltas:
        print("PENDENTE", falta)
    if not faltas:
        print("Pronto para --concluir." if abertas else "Ciclo concluído.")
    return int(bool(faltas))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--concluir", action="store_true", help="Marcar as caixas após aprovação")
    args = parser.parse_args()
    raiz = Path(__file__).resolve().parents[1]
    os.chdir(raiz)
    try:
        sys.exit(validar(raiz, args.concluir))
    except (OSError, ValueError) as erro:
        sys.exit(f"Validação interrompida: {erro}")
