"""Transferência de um arquivo por vez, com aceite configurável e confirmação de gravação."""
import hashlib
import os
import shutil
from pathlib import Path, PureWindowsPath
import tempfile
import threading

BLOCK = 128 * 1024
MAX_SIZE = 1024 ** 3


def valid_offer(name, size):
    return (type(name) is str and name.isprintable() and 0 < len(name) <= 180
            and name == name.strip() and not name.endswith(".")
            and not any(ch in name for ch in '<>:"/\\|?*')
            and not (os.path.isreserved(name) if hasattr(os.path, "isreserved")
                     else PureWindowsPath(name).is_reserved())
            and type(size) is int and 0 <= size <= MAX_SIZE)


class FileTransfer:
    def __init__(self, *, auto_receive=False):
        if type(auto_receive) is not bool:
            raise TypeError("auto_receive deve ser booleano")
        self.auto_receive = auto_receive
        self.lock = threading.RLock()
        self.folder = Path.home() / "Downloads" / "PyMTiger"
        self.epoch = None
        self.phase = ""
        self.status = ""
        self.handle = self.partial = None
        self.response = None

    def _finish(self, status, reply=None):
        try:
            if self.handle:
                self.handle.close()
        except OSError:
            pass
        try:
            if self.partial:
                self.partial.unlink(missing_ok=True)
        except OSError:
            status += " • verifique o temporário"
        self.handle = self.partial = None
        self.phase = ""
        self.status = status
        self.response = reply

    def activate(self, epoch):
        with self.lock:
            if epoch != self.epoch:
                self._finish("Transferência interrompida" if self.phase else "")
                self.epoch = epoch

    def send(self, path, *, confirm=False, drop=None):
        with self.lock:
            if not self.epoch or self.phase or self.response:
                raise BufferError("Transferência indisponível ou ocupada")
            path = Path(path)
            if path.is_symlink() or not path.is_file():
                raise ValueError("Solte um arquivo regular")
            self.source = path.stat()
            size = self.source.st_size
            if not valid_offer(path.name, size):
                raise ValueError("Nome inválido ou arquivo acima de 1 GiB")
            self.drop = drop
            self.name, self.size, self.path = path.name, size, path
            self.phase = "confirm" if confirm else "offer"
            self.status = (f"Enviar {size:,} bytes? " if confirm else "Aguardando destino • ") + self.name

    def destination(self, path):
        with self.lock:
            if self.phase != "pending":
                raise ValueError("Sem pedido de arquivo")
            path = Path(path)
            if not path.is_dir() or path.is_symlink():
                raise ValueError("Solte uma pasta de destino")
            self.directory = path
            self.status = f"Receber {self.size:,} bytes? {self.name} → {path.name}"

    def accept(self):
        with self.lock:
            if self.phase == "confirm":
                self.phase = "offer"
                self.status = "Aguardando destino • " + self.name
            elif self.phase == "pending":
                try:
                    folder = self.directory
                    if self.drop is None:
                        folder.mkdir(parents=True, exist_ok=True)
                    if folder.is_symlink() or shutil.disk_usage(folder).free < self.size:
                        self._finish("Pasta inválida ou espaço insuficiente", ["cancel"])
                        return
                    self.target = folder / self.name
                    if self.target.exists():
                        self._finish("Arquivo já existe no destino", ["cancel"])
                        return
                    self.handle = tempfile.NamedTemporaryFile(dir=folder, suffix=".part", delete=False)
                    self.partial = Path(self.handle.name)
                except OSError:
                    self._finish("Falha ao criar arquivo", ["cancel"])
                    return
                self.phase, self.response = "receive", ["accept"]
                self.status = "Recebendo • " + self.name
                self.count = 0
                self.digest = hashlib.sha256()

    def cancel(self):
        with self.lock:
            if self.phase:
                self._finish("Transferência cancelada",
                             None if self.phase in ("confirm", "offer") else ["cancel"])

    def outgoing(self):
        with self.lock:
            if self.response:
                reply, self.response = self.response, None
                return reply, b""
            if self.phase == "offer":
                self.phase = "wait"
                offer = ["offer", self.name, self.size]
                if self.drop is not None:
                    offer.extend(self.drop)
                return offer, b""
            if self.phase == "send":
                try:
                    if not self.handle:
                        self.handle = self.path.open("rb")
                        if not os.path.samestat(self.source, os.fstat(self.handle.fileno())):
                            raise OSError()
                        self.digest = hashlib.sha256()
                    data = self.handle.read(min(BLOCK, self.size - self.count))
                    if not data and self.count < self.size:
                        raise OSError()
                    self.count += len(data)
                    self.digest.update(data)
                    self.status = f"Enviando {100*self.count//max(1,self.size)}% • {self.name}"
                    if self.count == self.size:
                        if os.fstat(self.handle.fileno()).st_mtime_ns != self.source.st_mtime_ns:
                            raise OSError()
                        self.phase = "ack"
                        return ["last", self.digest.hexdigest()], data
                    return ["data"], data
                except OSError:
                    self._finish("Falha na leitura")
                    return ["cancel"], b""
            return [], b""

    def incoming(self, packet, data, *, resolve_drop=None):
        with self.lock:
            if not self.epoch or not (packet or data):
                return
            if packet == ["cancel"]:
                self._finish("Transferência recusada ou cancelada")
            elif packet == ["invalid_drop"] and self.phase == "wait":
                self._finish("Destino indisponível • solte na Área de Trabalho ou em uma pasta aberta")
            elif (not self.phase and not self.response and len(packet) in (3, 5)
                  and packet[0] == "offer" and valid_offer(*packet[1:3]) and not data):
                _, self.name, self.size = packet[:3]
                self.drop = packet[3:] or None
                self.directory = self.folder
                if self.drop:
                    try:
                        if not resolve_drop or any(type(n) is not int for n in self.drop):
                            raise ValueError()
                        self.directory = resolve_drop(*self.drop)
                        if not self.directory.is_dir() or self.directory.is_symlink():
                            raise ValueError()
                    except (ValueError, OSError, RuntimeError):
                        self._finish("Destino da soltura indisponível", ["invalid_drop"])
                        return
                self.phase = "pending"
                if self.auto_receive:
                    self.accept()
                else:
                    self.status = f"Receber {self.size:,} bytes? {self.name}"
            elif self.phase == "wait" and packet == ["accept"] and not data:
                self.phase, self.count = "send", 0
            elif self.phase == "ack" and packet == ["done"] and not data:
                self._finish("Enviado • " + self.name)
            elif (self.phase == "receive" and not self.response
                  and len(data) == min(BLOCK, self.size - self.count)):
                try:
                    self.digest.update(data)
                    final = self.count + len(data) == self.size
                    if packet != (["last", self.digest.hexdigest()] if final else ["data"]):
                        self._finish("Falha de integridade", ["cancel"])
                        return
                    self.handle.write(data)
                    self.count += len(data)
                    self.status = f"Recebendo {100*self.count//max(1,self.size)}% • {self.name}"
                    if self.count == self.size:
                        self.handle.close()
                        # Publicação atômica sem substituir arquivos existentes.
                        if os.name == "nt":
                            self.partial.rename(self.target)
                            self.partial = None
                        else:
                            os.link(self.partial, self.target)
                        self._finish(f"Salvo em {self.directory.name} • {self.name}", ["done"])
                except OSError:
                    self._finish("Falha ao salvar arquivo", ["cancel"])
            else:
                self._finish("Transferência inválida ou simultânea", ["cancel"])
