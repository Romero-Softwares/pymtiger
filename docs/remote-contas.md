# PyMTiger Remote por conta

## Servidor Merotec

Nos dois PCs use o cliente atualizado e informe `https://merotec.online`
em **Minha conta**. Se houver um endereço antigo salvo, substitua-o.
O cliente abre `wss://merotec.online/api/pymtiger/remote/ws` pela porta 443.
A API precisa estar instalada e habilitada conforme `server/REMOTE_API.md`.
O cadastro depende de liberação temporária no servidor. Mantenha a
supervisão ativa e compare os códigos antes de compartilhar.

## Instalação opcional da ponte TCP direta

Use Python 3.10 ou superior com ssl e SQLite. Copie o wheel para o servidor.
Execute em uma pasta privada, com uma conta de serviço sem privilégios.
O exemplo usa um certificado TLS com cadeia completa para o nome DNS do
servidor e sua chave privada em PEM. Disponibilize esses arquivos antes de iniciar.

```console
python -m pip install --no-deps --force-reinstall pymtiger-3.4.0-py3-none-any.whl
python -m pymtiger.remote.bridge --bind 0.0.0.0 --port 48632 --database contas.sqlite3 --cert fullchain.pem --key privkey.pem
```

O comando fica em primeiro plano. Configure o gerenciador de serviços do
servidor para iniciá-lo na pasta escolhida. Mantenha uma instância por banco.
Restrinja TCP 48632 às redes autorizadas. Os clientes iniciam as duas conexões
de saída. Use encaminhamento TCP transparente se houver um balanceador.
O protocolo é JSON sobre TLS seguido de mTLS do Remote, sem HTTP.

Proteja a chave e o banco com permissões do sistema. A ponte é confiável
para autenticação e distribuição dos certificados públicos de cada sessão.
As chaves privadas dos PCs ficam locais. As senhas usam PBKDF2-HMAC-SHA256
com sal aleatório e 600 mil iterações. Há limite de 12 tentativas por IP por
minuto e 128 conexões simultâneas. O cadastro está aberto a quem alcança a
porta. Ainda não há verificação de e-mail, recuperação de senha nem MFA.
Use em ambiente restrito. A ponte não foi avaliada para exposição pública.

## Teste local

Na raiz do projeto em Windows, com Python e OpenSSL 3 compartilhado, crie
uma pasta nova para credenciais temporárias de laboratório.

```console
python -S -c "from pathlib import Path; from pymtiger.remote.credentials import issue; issue(Path('build/ponte-local'), '127.0.0.1')"
python -S -m pymtiger.remote.bridge --database build/contas-local.sqlite3 --cert build/ponte-local/host.pem --key build/ponte-local/host.key
```

Em outro terminal abra duas instâncias do cliente com o comando abaixo.
Para uma CA privada configure PYMTIGER_REMOTE_CA com o arquivo público
da CA no cliente. Para certificados de confiança do sistema basta executar
`python assistencia_remota.py`.

```console
python -S -c "import os; os.environ['PYMTIGER_REMOTE_CA']='build/ponte-local/ca.pem'; from exemplos.remote.rede import abrir; abrir()"
```

## Uso nos PCs

1. Em **Minha conta**, use a mesma URL HTTPS nos dois PCs ou, para a
   ponte TCP direta, o mesmo endereço no formato `host:porta`.
   Crie a conta em um deles e entre no outro. Use uma senha exclusiva de
   12 a 256 caracteres. No Windows, o Remote guarda a senha e as opções
   protegidas por DPAPI no perfil local. Clique em **Sair** para apagá-las.
2. No destino, abra **Configurações**, marque **Permitir acesso pela mesma
   conta**. Marque **Conexão direta** para liberar a imagem sem confirmação
   e **Permitir controle total** para aceitar também pedidos de mouse e
   teclado. Clique em **Aplicar**. Qualquer PC autenticado na mesma conta
   poderá usar essas permissões enquanto a oferta estiver aberta.
3. Escolha o limite de resolução, qualidade de cor (4, 6 ou 8 bits por canal)
   e FPS. A captura usa o primeiro monitor do Windows e preserva a proporção.
4. Volte a **Minha conta** e clique em **Disponibilizar este PC**.
   No outro PC, escolha o destino com **Próximo PC** e use **Conectar**.
   O supervisor guarda os três últimos nomes conectados no perfil local
   protegido. **Sair** apaga o histórico junto com o login.
   **Sem confirmação** indica que a consulta não confirmou o estado do PC.
   **Online** indica uma oferta de conexão na conta. **Offline** significa
   que não há oferta, mesmo que o PC esteja ligado. Use nomes diferentes
   para distinguir os PCs, pois o código muda a cada oferta.
   No modo supervisionado confira o código nos dois PCs antes de compartilhar.
5. Com **Conexão direta** e login salvo, quando o supervisor desconecta,
   o destino volta a aguardar com um novo código. O supervisor consulta a
   lista ao entrar na conta e ao retornar da sessão com login salvo.
   Os indicadores refletem a última consulta. Use **Atualizar** para buscar
   novos códigos e conferir o estado atual. No destino, use **Cancelar espera**
   ou **Encerrar** durante a sessão para parar. Uma pausa em vigor ou
   revogação impede o retorno automático. No modo supervisionado a oferta
   continua valendo para uma conexão. No modo direto, o Remote salva a escolha
   de disponibilizar junto ao login e retoma a espera quando o app é aberto.
   Após uma queda de rede, tenta novamente em 2, 4, 8, 16, 32 e depois a cada
   60 segundos. Se o servidor rejeitar o login, confira as credenciais.
   Fechar pelo X mantém o Remote na bandeja. Encerrar pela bandeja deixa
   o PC offline até abrir o app novamente. Não há inicialização automática
   do Windows. Perfis antigos exigem um clique em **Disponibilizar este PC**.
   Na sessão autorizada, arquivos e pastas são recebidos automaticamente
   nos dois sentidos. O destino padrão é `~/Downloads/PyMTiger`.
   Atualize os dois PCs para dispensar o aceite em ambas as direções.

A aba **Rede local** mantém o pareamento direto sem conta. O painel
de laboratório anterior permanece acessível com
`python -c "from exemplos.remote.painel import abrir; abrir()"`.
