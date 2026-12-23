"""Renderiza os quatro estados em uma página local para inspeção no navegador."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from exemplos.automacao.exemplo_motor import criar_painel


def main():
    destino = Path(".test-env").resolve()
    destino.mkdir(exist_ok=True)
    painel = criar_painel()
    quadros = []
    for nome in ("Atenção", "Alarme", "Perder sinal", "Carga normal"):
        painel.actions[nome]()
        quadros.append(painel.svg())
    pagina = destino / "estados.html"
    pagina.write_text(
        '<!doctype html><html lang="pt-BR"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        '<title>Motor M01 | Comparação de estados</title>'
        '<style>body{margin:0;background:#10151e;display:grid;align-content:start;'
        'grid-template-columns:repeat(2,minmax(0,1fr))}'
        'svg{display:block;width:100%;height:auto}'
        '@media(max-width:1250px){body{grid-template-columns:1fr}}</style><body>'
        + "".join(quadros) + "</body></html>", encoding="utf-8"
    )
    print(pagina.relative_to(Path.cwd()))


if __name__ == '__main__':
    main()
