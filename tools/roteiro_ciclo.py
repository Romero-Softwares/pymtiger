"""Fila persistente da seção de execução contínua. roteiro_local mantém run.lock."""
import json
from datetime import datetime, timedelta
from pathlib import Path
import re
import subprocess
import sys
from threading import Timer
import time

LIMITE = 3
TEMPO_POR_CHAMADA = 15 * 60
SECAO = "## Execução contínua 1.7 a 3.0"
CAIXA = re.compile(r"^- \[([ xX])\] (.+(?:\n  .+)*)", re.MULTILINE)
MARCA = re.compile(r"<!-- roteiro:([\w.-]+)( adiar)? -->")
COTA = re.compile(r"^ERROR: .*(?:usage limit|insufficient_quota|rate limit|quota exceeded)", re.I | re.M)


def ler_questoes(arquivo):
    texto = arquivo.read_text(encoding="utf-8-sig")
    _, inicio, resto = texto.partition(SECAO + "\n")
    if not inicio:
        raise ValueError("Seção de execução contínua ausente")
    questoes = {}
    for caixa, corpo in CAIXA.findall(resto.partition("\n## ")[0]):
        marca = MARCA.search(corpo)
        if not marca and caixa != " ":
            continue  # Registros históricos sem identificador.
        titulo = " ".join(MARCA.sub("", corpo).split())
        chave = marca[1] if marca else titulo
        if chave in questoes:
            raise ValueError(f"Questão repetida no roteiro: {chave}")
        estado = "aberta" if caixa == " " else "concluida"
        if marca and marca[2] and estado == "aberta":
            estado = "adiada"
        questoes[chave] = (titulo, estado)
    return questoes


def salvar(arquivo, fila):
    novo = arquivo.with_suffix(".tmp")
    novo.write_text(json.dumps(fila, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    novo.replace(arquivo)


def caminho_log(local):
    agora = datetime.now()
    while True:
        nome = agora.strftime("%Y%m%d-%H%M%S-%f")[:-3]
        caminho = local / f"{nome}.log"
        if not caminho.exists():
            return caminho
        agora += timedelta(milliseconds=1)


def instrucao(chave, titulo, tentativa, adiadas, foco=None):
    limite = 1 if foco else LIMITE
    if foco:
        titulo = titulo.splitlines()[0].split("  - ")[0][:180] + "\nPrioridade local: " + foco
        titulo += "\nAgrupe correções relacionadas. Separe pendências de hardware, janelas e permissões sem tentar executá-las."
    testes = "apenas nos módulos unittest afetados, -q" if foco else "-m unittest discover -s tests -q"
    return f"""PyMTiger, uma única tentativa ({tentativa}/{limite}) da questão {chave}.
Objetivo exclusivo: {titulo}
Questões adiadas: {', '.join(adiadas) or 'nenhuma'}.
Não retome medições, otimizações ou investigações das questões adiadas neste ciclo.
Consulte só o item indicado em ROTEIRO.md (UTF-8) e evidências relevantes.
Ignore próximas ações históricas. Não procure outra questão nem repita a tentativa.
Revise o diff pertinente e preserve o trabalho existente. Faça uma entrega verificável
dentro do objetivo, teste e registre evidências breves nesta seção de ROTEIRO.md.
Preserve os identificadores. Só marque a caixa indicada com [x] se validada por inteiro.
Se houver bloqueio ou dependência de janela, hardware ou permissão indisponível,
mantenha a caixa aberta, explique o que falta e termine com BLOQUEADA em linha própria.
Se houver trabalho viável restante, indique o próximo passo somente desta questão e encerre.
Não transforme uma tentativa em várias rodadas. Limite de 15 minutos incluindo testes.
Use o executor isolado project_test_runner.py da Merotec_IDE no Desktop com a venv
da IDE, --workspace no projeto --timeout 120 -- e o python da .venv do projeto
{testes}. Isole AppData apenas nos testes. Não repita async170.json.
Trabalhe somente neste projeto. Não altere executor, fila, pausa, logs, credenciais
ou agendamentos. Não publique, envie ou faça push. Resuma em português e encerre."""


def chamar_cli(cli, raiz, prompt, resposta, log):
    args = [cli, "exec", "--ephemeral", "--sandbox", "workspace-write",
            "-C", raiz, "-o", resposta, prompt]
    # O monitor da IDE já em execução lê os logs em UTF-16.
    with subprocess.Popen(args, cwd=raiz, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, encoding="utf-8", errors="replace") as processo:
        limite = Timer(TEMPO_POR_CHAMADA, processo.kill)
        limite.start()
        try:
            for linha in processo.stdout:
                log.write(linha)
            codigo = processo.wait()
            if not limite.is_alive():
                log.write("Tempo limite da tentativa atingido.\n")
                return 124
            return codigo
        finally:
            limite.cancel()


def executar_tentativa(raiz, cli, chave, titulo, fila, estado):
    local = estado.parent
    item = fila[chave]
    tentativa = item["tentativas"] + 1
    adiadas = [k for k, v in fila.items() if v["estado"] == "adiada"]
    foco = item.get("foco")
    limite = 1 if foco else LIMITE
    prompt = instrucao(chave, titulo, tentativa, adiadas, foco)
    caminho = caminho_log(local)
    resposta = caminho.with_suffix(".txt")
    inicio = f"Questão {chave} | tentativa {tentativa}/{limite} | {foco or titulo}"
    (local / "acesso.txt").write_text(
        f"data={datetime.now().isoformat()}\ncwd={raiz}\n{inicio}\n", encoding="utf-8-sig")
    with caminho.open("x", encoding="utf-16", buffering=1) as log:
        log.write(f"Início {caminho.stem} em {raiz}\n{inicio}\n")
        # Reservar antes de iniciar. Uma interrupção não devolve a tentativa.
        item.update(tentativas=tentativa, log=caminho.name)
        salvar(estado, fila)
        codigo = chamar_cli(cli, raiz, prompt, resposta, log)
        log.write(f"\nFim {datetime.now():%Y-%m-%dT%H:%M:%S} exit={codigo}\n")
        _, situacao = ler_questoes(raiz / "ROTEIRO.md").get(chave, ("", "ausente"))
        if situacao == "aberta" and codigo == 0 and resposta.is_file():
            final = resposta.read_text(encoding="utf-8-sig").strip().splitlines()
            if final and final[-1].strip() == "BLOQUEADA":
                situacao = "bloqueada"
        if situacao == "aberta" and tentativa == limite:
            situacao = "revisar" if foco else "esgotada"
        item["estado"] = situacao
        salvar(estado, fila)
        log.write(f"Questão {chave}: {situacao} ({tentativa}/{limite}).\n")
        sem_cota = bool(codigo and COTA.search(caminho.read_text(encoding="utf-16")))
        if codigo and foco:
            motivo = "Cota indisponível" if sem_cota else f"Erro CLI {codigo}"
            aviso = f"{motivo} em {chave}. Ciclo pausado para revisão.\n"
            (local / "pausa").write_text(aviso, encoding="utf-8-sig")
            log.write(aviso)
        elif sem_cota:
            log.write("Cota indisponível. Fila salva para o próximo disparo horário.\n")
        return codigo, sem_cota


def executar_ciclo(raiz, cli):
    local = raiz / ".test-env" / "roteiro"
    roteiro = raiz / "ROTEIRO.md"
    pausa = local / "pausa"
    estado = local / "ciclo.json"
    if pausa.exists():
        return
    # A ordem fica congelada até o fim do ciclo, mesmo com novas evidências no Markdown.
    if estado.exists():
        fila = json.loads(estado.read_text(encoding="utf-8"))
    else:
        fila = {chave: {"tentativas": 0, "estado": situacao}
                for chave, (_, situacao) in ler_questoes(roteiro).items()
                if situacao != "concluida"}
        salvar(estado, fila)

    for chave, item in fila.items():
        while item["estado"] == "aberta":
            if pausa.exists():
                return
            titulo, situacao = ler_questoes(roteiro).get(chave, ("", "ausente"))
            foco = item.get("foco")
            if situacao != "aberta" or item["tentativas"] >= (1 if foco else LIMITE):
                item["estado"] = situacao if situacao != "aberta" else ("revisar" if foco else "esgotada")
                salvar(estado, fila)
                break

            codigo, sem_cota = executar_tentativa(raiz, cli, chave, titulo, fila, estado)
            if codigo and foco:
                return
            if sem_cota and any(v["estado"] == "aberta" for v in fila.values()):
                return
            if codigo and item["estado"] == "aberta":
                for _ in range(6 * item["tentativas"]):
                    if pausa.exists():
                        return
                    time.sleep(5)

    pendentes = [k for k, v in fila.items() if v["estado"] != "concluida"]
    resumo = "Fim do ciclo até 3.0. Pendências: " + (", ".join(pendentes) or "nenhuma")
    if not pausa.exists():
        pausa.write_text(resumo + "\n", encoding="utf-8-sig")
    caminho_log(local).write_text(resumo + "\n", encoding="utf-16")


if __name__ == "__main__":
    executar_ciclo(Path(__file__).resolve().parents[1], sys.argv[1])
