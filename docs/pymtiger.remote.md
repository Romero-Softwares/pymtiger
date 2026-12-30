# Quadros de teste em pymtiger.remote

Use Synthetic para gerar uma imagem de teste e MemorySink para conferir o último quadro recebido em memória. Este exemplo funciona sem abrir uma conexão ou capturar a área de trabalho.

## Exemplo de utilização

```python
from pymtiger.remote import MemorySink, Synthetic

fonte = Synthetic(width=320, height=180)
destino = MemorySink()
for numero in (1, 2):
    destino.show(numero, fonte.capture())

quadro = destino.frame
print(destino.sequence, quadro.width, quadro.height, len(quadro.rgb))
```

## Resultado esperado

A saída é 2 320 180 172800. O primeiro número identifica o segundo quadro. Os dois seguintes indicam largura e altura em pixels. Cada pixel usa três bytes RGB. MemorySink rejeita sequências repetidas ou anteriores com ValueError.

## Transferências sem abrir a janela

Com uma sessão ativa, use a mesma API em `RemoteHost` e `RemoteViewer`.

```python
def enviar(conexao):
    conexao.send_files(["relatorio.pdf", "dados.csv", "fotos"])

def ao_colar(conexao):
    return conexao.paste_clipboard()
```

O envio preserva subpastas vazias. Acompanhe `conexao.files.status` e use
`conexao.files.cancel()` para cancelar. A fila é uma instância de
`pymtiger.remote.FileTransfer`. Uma fila ocupada gera `BufferError`.

No Windows, chame `paste_clipboard()` em resposta a uma ação do usuário.
Arquivos e pastas têm prioridade. Com recebimento manual pendente, colar uma
pasta seleciona o destino antes de `conexao.files.accept()`. Somente o
`RemoteViewer` com controle autorizado envia texto. Use `allow_text=False`
para aceitar apenas arquivos e pastas. O retorno é `False` se a colagem
não for tratada. Em outros sistemas, use `send_files()` ou `viewer.paste(texto)`.

## Demonstração completa

Na raiz do repositório, abra o painel de assistência.

```powershell
python -m exemplos.remote.assistencia
```

Na aba Supervisionado, escolha a imagem sintética e clique em Abrir os dois perfis neste computador. Use o convite para conectar a Supervisão e autorize o compartilhamento localmente.

## Requisitos e limites

O painel usa OpenSSL 3 para emitir credenciais de teste. A imagem sintética permite conferir a transmissão sem expor janelas pessoais. A captura real e o controle do Windows exigem cuidados adicionais e autorização do supervisionado.
