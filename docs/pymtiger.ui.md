# Campo de preço com ajuda em pymtiger.ui

Use Appearance para ajustar o campo ao formulário e Link para responder a dúvidas sem exigir que o usuário preencha o preço primeiro.

## Exemplo de utilização

```python
from pymtiger.ui import Appearance, App, Column, Field, Link, Page

def orientar(estado, valores):
    estado.update(valores)
    return "Digite o preço por quilo, por exemplo 12,50."

estilo = Appearance(
    x=8, y=4, width=350, height=55, padding=12, radius=15,
    font_size=20, align="right", color="#115E59", background="#F0FDFA",
    selection="#115E59", selection_text="#FFFFFF",
)
preco = Field(
    "preco", "Preço", required=True, remember=True,
    placeholder="0,00", prefix="R$", suffix="/ kg", appearance=estilo,
)
app = App("Catálogo", Page("Produto", layout=Column(
    preco, Link("Como preencher?", orientar),
)), initial={})

if __name__ == "__main__":
    app.run("desktop")
```

## Resultado esperado

Clique em Como preencher? com o campo vazio para ler a orientação. Digite 12,50 e selecione o texto. A seleção aparece em verde-escuro com letras brancas. Ao copiar, você obtém apenas 12,50. O prefixo e o sufixo ficam fora do valor.

## Demonstração completa

Na raiz do repositório, escolha desktop ou web. A demonstração inclui observações e um botão Salvar que mantém o último preço na sessão.

```powershell
python -m exemplos.interface.exemplo_personalizacao
```

```powershell
python -m exemplos.interface.exemplo_personalizacao web
```

## Ajustes e limites

Os deslocamentos x e y partem do canto superior esquerdo da célula. A largura disponível limita width. A altura height exclui o rótulo. Use show_label=False no campo para ocultá-lo. Reutilize o mesmo estilo em outros campos com appearance=estilo.

O texto 0,00 é uma dica visual. Para validar o preço, trate o valor recebido pela função. Controles especializados podem usar dimensões próprias. A equivalência visual no Android ainda está pendente.
