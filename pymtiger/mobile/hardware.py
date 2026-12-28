"""Capacidades e consultas de hardware pela ponte Android."""
import json
import re
import sys
from uuid import UUID

__all__ = (
    "android_features", "android_sensor", "android_usb_devices", "android_last_gps",
    "android_paired_devices", "android_result", "android_gps_fix", "android_bluetooth",
    "android_ble", "android_usb_bulk",
)


def _bridge_member(name):
    # O host Android inicializa a ponte antes de executar o aplicativo.
    return getattr(sys.modules.get("tiger_bridge"), name, None)


def android_features() -> dict[str, bool] | None:
    """Retorna uma cópia das capacidades ou None sem uma ponte compatível.

    A presença do recurso não indica permissão, conexão ou serviço ativo.
    """
    snapshot = _bridge_member("android_features")
    return json.loads(snapshot) if snapshot is not None else None


def _query(name):
    query = _bridge_member("android_query")
    return query(name) if query is not None else None


def android_sensor(name: str) -> dict | None:
    """Inicia ou consulta um sensor sem bloquear. Para após 5 s sem consultas."""
    if name not in ("accelerometer", "gyroscope", "compass", "light", "proximity", "barometer"):
        raise ValueError(f"Sensor desconhecido: {name}")
    return _query(name)


def android_usb_devices() -> dict | None:
    """Lista periféricos USB conectados e a permissão de acesso a cada um."""
    return _query("usb")


def android_last_gps() -> dict | None:
    """Consulta a última posição GPS conhecida, sem solicitar uma nova fixação."""
    return _query("gps")


def android_paired_devices() -> dict | None:
    """Lista dispositivos Bluetooth pareados, incluindo BLE, sem iniciar busca."""
    return _query("paired")


def _transfer(action, param):
    transfer = _bridge_member("android_transfer")
    return transfer(action, [param]) if transfer is not None else None


def _start(kind, timeout_ms, **params):
    if type(timeout_ms) is not int or not 1 <= timeout_ms <= 60000:
        raise ValueError("timeout_ms deve estar entre 1 e 60000")
    return _transfer("start", dict(kind=kind, timeout=timeout_ms, **params))


def android_result(ticket: str) -> dict | None:
    """Consulta uma operação. O primeiro resultado final consome o ticket."""
    return _transfer("poll", str(UUID(ticket)))


def android_gps_fix(timeout_ms=30000) -> dict | None:
    """Solicita uma nova posição GPS em primeiro plano."""
    return _start("gps", timeout_ms)


def _address(value):
    if not re.fullmatch(r"(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}", value):
        raise ValueError("Endereço Bluetooth inválido")
    return value.upper()


def _payload(data, read, limit=16384):
    if not isinstance(data, bytes) or len(data) > limit or not (data or read):
        raise ValueError(f"Use bytes (até {limit}) ou solicite leitura")
    return data.hex()


def android_bluetooth(address, read=0, *, data=b"", timeout_ms=10000,
                      service="00001101-0000-1000-8000-00805f9b34fb") -> dict | None:
    """Envia bytes via RFCOMM e opcionalmente lê um bloco de até read bytes."""
    if type(read) is not int or not 0 <= read <= 16384:
        raise ValueError("Tamanho de leitura inválido")
    return _start("rfcomm", timeout_ms, address=_address(address), service=str(UUID(service)),
                  data=_payload(data, read), read=read)


def android_ble(address, service, characteristic, data=None, *, timeout_ms=10000) -> dict | None:
    """Lê uma característica GATT ou escreve até 20 bytes com confirmação."""
    return _start("ble", timeout_ms, address=_address(address), service=str(UUID(service)),
                  characteristic=str(UUID(characteristic)),
                  data="" if data is None else _payload(data, False, 20))


def android_usb_bulk(device_id, interface, endpoint, read=0, *, data=b"",
                     timeout_ms=5000) -> dict | None:
    """Transfere um bloco USB bulk pelo índice de interface e endereço de endpoint."""
    if any(type(v) is not int or v < 0 for v in (device_id, interface, endpoint, read)):
        raise ValueError("Parâmetros USB inválidos")
    if endpoint > 255 or endpoint & 0x70 or not endpoint & 15 or read > 16384:
        raise ValueError("Endpoint ou tamanho inválido")
    if bool(endpoint & 128) != bool(read) or (read and data):
        raise ValueError("Use read para IN ou data para OUT")
    return _start("usb", timeout_ms, device=device_id, interface=interface, endpoint=endpoint,
                  data=_payload(data, read), read=read)
