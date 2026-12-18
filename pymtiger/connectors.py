"""Adaptadores de leitura. O aplicativo controla conexões, TLS e autenticação."""
from email.message import EmailMessage
import json
import logging
import os
from smtplib import SMTP_SSL
import ssl
from time import time
from urllib.request import Request, urlopen

from .telemetry import Sample


def decode(payload):
    """Decodifica JSON com os campos de Sample."""
    return Sample(**json.loads(payload))


def rest(url, sample=None, *, headers=None, timeout=10):
    """GET de uma amostra ou POST de Sample com retorno JSON opcional."""
    if not url.startswith(("https://", "http://")):
        raise ValueError("URL HTTP(S) obrigatória")
    data = None if sample is None else json.dumps(sample if isinstance(sample, dict) else vars(sample), allow_nan=False).encode()
    request = Request(url, data, {"Content-Type": "application/json", **(headers or {})})
    with urlopen(request, timeout=timeout) as response:
        body = response.read(1048577)
    if len(body) > 1048576:
        raise ValueError("Resposta acima de 1 MiB")
    if sample is None:
        return decode(body)
    return json.loads(body) if body else None


async def websocket(connection, inbox):
    """Consome quadros JSON até o fechamento do WebSocket."""
    async for message in connection:
        inbox.put(decode(message))


def mqtt(client, topic, inbox, *, qos=1):
    """Registra filtro Paho e assina novamente em cada conexão. Use cliente dedicado."""
    def receive(client, userdata, message):
        try:
            inbox.put(decode(message.payload))
        except (ValueError, TypeError, OverflowError):
            logging.getLogger("pymtiger").warning("Amostra MQTT inválida")

    def connected(client, userdata, flags, reason_code, properties=None):
        if reason_code == 0:
            result, _ = client.subscribe(topic, qos)
            if result:
                raise ConnectionError(result)

    client.message_callback_add(topic, receive)
    client.on_connect = connected
    if client.is_connected():
        connected(client, None, None, 0)


def modbus(client, source, address, *, device_id=1, scale=1.0):
    """Lê um registrador holding de 16 bits sem sinal via PyModbus."""
    response = client.read_holding_registers(address, count=1, device_id=device_id)
    if response.isError():
        raise OSError(str(response))
    return Sample(time(), response.registers[0] * scale, source)


async def opcua(client, source, node):
    """Lê um nó escalar pelo cliente asyncua."""
    return Sample(time(), float(await client.get_node(node).read_value()), source)


def email(subject, text, recipient):
    """Envia por SMTP com TLS implícito e credenciais no ambiente."""
    message = EmailMessage()
    user = os.environ["SMTP_USER"]
    message["From"], message["To"], message["Subject"] = user, recipient, subject
    message.set_content(text)
    with SMTP_SSL(os.environ["SMTP_HOST"], int(os.getenv("SMTP_PORT", "465")),
                  timeout=10, context=ssl.create_default_context()) as smtp:
        smtp.login(user, os.environ["SMTP_PASSWORD"])
        smtp.send_message(message)


def telegram(text):
    """Envia aviso para o chat configurado sem registrar o token."""
    token = os.environ["TELEGRAM_TOKEN"]
    payload = {"chat_id": os.environ["TELEGRAM_CHAT_ID"], "text": text}
    try:
        result = rest("https://api.telegram.org/bot" + token + "/sendMessage",
                      payload)
        if result and result.get("ok"):
            return
    except (OSError, ValueError):
        pass
    raise ConnectionError("Falha ao enviar aviso ao Telegram")
