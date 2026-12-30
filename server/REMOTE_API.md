# PyMTiger Remote em merotec.online

O Remote usa o processo FastAPI atual, com HTTPS e WebSocket na porta 443.
O cliente atualizado aceita `https://merotec.online` em Minha conta.
O modo com endereço TCP e porta usa a ponte independente anterior.

Atualize os dois clientes e o servidor juntos. O prefixo exclusivo
`/api/pymtiger/remote/` mantém `/api/remote/` reservado ao sistema antigo.
Preserve as regras de proxy da Central, do controle antigo e do portal.

## Instalação

1. Pare o servi?o e fa?a backup. Instale o wheel da PyMTiger 3.5.2 no
   ambiente do servidor e copie `server/pymtiger_remote_api.py` ao lado de
   `routes.py`. O adaptador usa o FastAPI e o Uvicorn com WebSocket j?
   presentes no servidor. A ponte vem de `pymtiger.remote.bridge` quando
   n?o h? uma c?pia separada de `pymtiger_remote_bridge.py`.
   Confirme que o prefixo /api/pymtiger/remote/ est? livre no servidor e no proxy.

2. Mantenha as rotas existentes. Acrescente as linhas abaixo uma ?nica vez,
   junto ?s chamadas equivalentes do controle remoto antigo.

   No bloco `try` após o import de `.remote_control_endpoint`:

   ```python
    from .pymtiger_remote_api import install_pymtiger_remote_api
   ```

   No bloco `except ImportError` após o import de `remote_control_endpoint`:

   ```python
    from pymtiger_remote_api import install_pymtiger_remote_api
   ```

   Logo após `install_remote_control_api(app)`, com as APIs antigas já registradas:

   ```python
   install_pymtiger_remote_api(app)
   ```

3. Defina no ambiente do serviço ou no .env ao lado de pymtiger_remote_api.py e reinicie
   o processo existente. O banco data/pymtiger_remote.sqlite3 fica fora de assets.
   Restrinja o acesso ao banco e aos backups à conta do serviço.

   ```ini
   PYMTIGER_REMOTE_ENABLED=1
   PYMTIGER_REMOTE_REGISTER=0
   ```

4. Encaminhe /api/pymtiger/remote/ sem remover o prefixo para o mesmo aplicativo.
   Use **um processo** para todas as conexões do Remote, pois as ofertas
   ficam na memória. Se houver vários workers, direcione esse prefixo
   a uma instância única. Exemplo para Nginx no bloco HTTPS existente,
   se o processo local escutar na porta 8550 e o Nginx for o proxy de borda.

   ```nginx
   location /api/pymtiger/remote/ {
       proxy_pass http://127.0.0.1:8550;
       proxy_http_version 1.1;
       proxy_set_header Host $host;
       proxy_set_header Upgrade $http_upgrade;
       proxy_set_header Connection "upgrade";
       proxy_set_header X-Forwarded-Proto https;
       proxy_set_header X-Forwarded-For $remote_addr;
       proxy_read_timeout 960s;
       proxy_send_timeout 960s;
   }
   ```

   Restrinja a porta interna ao proxy. No Uvicorn aceite cabeçalhos
   encaminhados somente do proxy confiável. A aplicação exige o esquema wss
   e um cliente nativo sem Origin. Não abra a porta 48632 para esta modalidade.
5. Consulte `https://merotec.online/api/pymtiger/remote/health`. Com a API ativada
   espere HTTP 200 e `{"ok":true,"registration":false}`. HTTP 503 indica
   Remote desativado. Confira também /api/sync/health e as APIs em uso.
6. Para a primeira conta restrinja o acesso no proxy aos IPs autorizados,
   defina PYMTIGER_REMOTE_REGISTER=1 e reinicie. Crie a conta no aplicativo,
   volte para 0 e reinicie antes de ampliar o acesso. A reinicialização
   desconecta as sessões. Mantenha o serviço em rede restrita durante a
   homologação. Não há confirmação de e-mail, MFA nem recuperação de senha.

## WebSocket recusado com 403

Procure a linha `PyMTiger Remote WebSocket recusado` no log do servidor.
Essa recusa ocorre antes do login. Mantenha o cadastro fechado durante o diagnóstico.

- **Desativado** — confira o health local na porta 8550. Para HTTP 503,
  revise PYMTIGER_REMOTE_ENABLED=1 e reinicie. O ambiente do serviço prevalece sobre o arquivo.
- **WSS ausente** — confira o TLS público e a configuração do proxy acima.
  O proxy deve sobrescrever X-Forwarded-Proto com https para tráfego HTTPS.
  Configure a confiança do Uvicorn somente para o IP do proxy imediato.
- **Origin presente** — use o cliente nativo e confira se o proxy injeta Origin.
  Preserve a proteção contra conexões de navegador.
- **Limite de conexões** — confira sessões abertas e reconexões repetidas.

Se faltar a linha de diagnóstico, confira o processo que atende a porta,
a versão do adaptador, o prefixo e os filtros anteriores à rota.

## Validação e reversão

Em dois PCs com o novo cliente, faça login na mesma conta. Disponibilize
um PC com supervisão ativa, atualize a lista no outro e conecte. Compare
os códigos e aprove a imagem localmente. Encerre e confirme a retirada da oferta.
O WebSocket binário /api/pymtiger/remote/ws transporta cadastro, login, lista,
oferta e conexão. O mTLS entre os PCs começa após o pareamento.
O limite é de 128 conexões e 12 tentativas de autenticação por IP por minuto.

Para desativar defina PYMTIGER_REMOTE_ENABLED=0 e reinicie. Para remover
a integração retire apenas os dois imports, a chamada do Remote e o adaptador copiado.
Preserve o banco de contas.
