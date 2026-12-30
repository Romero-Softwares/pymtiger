"""Fila de arquivos e pastas, com aceite configurável e confirmação de gravação."""
from collections import deque
import stat
import hashlib
import os
import shutil
from pathlib import Path, PureWindowsPath
import tempfile
import threading

BLOCK = 128 * 1024
MAX_SIZE = (1 << 63) - 1


def valid_offer(name, size):
    return (type(name) is str and name.isprintable() and 0 < len(name) <= 180
            and name == name.strip() and not name.endswith(".")
            and not any(ch in name for ch in '<>:"/\\|?*')
            and not (os.path.isreserved(name) if hasattr(os.path, "isreserved")
                     else PureWindowsPath(name).is_reserved())
            and type(size) is int and 0 <= size <= MAX_SIZE)


def inspect_path(path):
    info = path.lstat()
    if (getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
            or not (stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode))
            or not valid_offer(path.name, info.st_size)):
        raise ValueError("Nome inválido, link ou arquivo especial")
    return info


def prepare(path):
    info = inspect_path(path)
    if stat.S_ISREG(info.st_mode):
        return path, info, info.st_size, None
    entries, folders, total = deque(), [path], 0
    while folders:
        folder = folders.pop()
        for child in folder.iterdir():
            item = inspect_path(child)
            parts = child.relative_to(path).parts
            if len(entries) >= 100_000 or len(parts) > 128 or len(str(child).encode()) > 4000:
                raise ValueError("Pasta muito grande ou caminho muito longo")
            if stat.S_ISDIR(item.st_mode):
                folders.append(child)
            else:
                total += item.st_size
            entries.append((child, item, parts))
    return path, info, total, entries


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
        self.queue = deque()
        self.staging = self.entries = None

    def _finish(self, status, reply=None):
        try:
            if self.handle:
                self.handle.close()
        except OSError:
            pass
        try:
            if self.staging:
                self.staging.cleanup()
            if self.partial:
                self.partial.unlink(missing_ok=True)
        except OSError:
            status += " • verifique o temporário"
        self.handle = self.partial = None
        self.phase = ""
        self.queue.clear()
        self.entries = self.staging = None
        self.status = status
        self.response = reply

    def activate(self, epoch):
        with self.lock:
            if epoch != self.epoch:
                self._finish("Transferência interrompida" if self.phase else "")
                self.epoch = epoch

    def drop_files(self, paths, *, drop=None):
        """Escolhe o destino de uma oferta pendente ou envia os itens soltos."""
        with self.lock:
            if self.phase == "pending":
                if len(paths) != 1:
                    raise ValueError("Escolha uma pasta de destino")
                return self.destination(paths[0])
        self.send_many(paths, drop=drop)

    def send(self, path, *, confirm=False, drop=None):
        self.send_many([path], confirm=confirm, drop=drop)

    def send_many(self, paths, *, confirm=False, drop=None):
        with self.lock:
            if not self.epoch or self.phase or self.response:
                raise BufferError("Transferência indisponível ou ocupada")
            epoch = self.epoch
        queue = deque(prepare(Path(path)) for path in paths)
        with self.lock:
            if epoch != self.epoch or self.phase or self.response:
                raise BufferError("Sessão alterada ou transferência ocupada")
            if not queue:
                raise ValueError("Selecione arquivos ou pastas")
            self.queue, self.drop, self.confirm = queue, drop, confirm
            self._next()

    def _next(self):
        self.path, self.source, self.size, self.entries = self.queue.popleft()
        self.tree = self.entries is not None
        self.name = self.path.name
        self.phase = "confirm" if self.confirm else "offer"
        self.status = (f"Enviar {self.size:,} bytes? " if self.confirm else "Aguardando destino • ") + self.name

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
                    if self.tree:
                        self.staging = tempfile.TemporaryDirectory(dir=folder)
                        self.entry_count = 0
                    else:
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

    def _send_tree(self):
        if not self.handle:
            if not self.entries:
                self.phase = "ack"
                return ["end", self.digest.hexdigest()], b""
            path, self.item, parts = self.entries.popleft()
            if stat.S_ISDIR(self.item.st_mode):
                return ["entry", list(parts), None], b""
            self.handle = path.open("rb")
            if not os.path.samestat(self.item, os.fstat(self.handle.fileno())):
                raise OSError()
            self.remaining = self.item.st_size
            packet = ["entry", list(parts), self.remaining]
        else:
            packet = ["chunk"]
        size = min(BLOCK, self.remaining)
        data = self.handle.read(size)
        if len(data) != size:
            raise OSError()
        self.remaining -= size
        self.count += size
        self.digest.update(data)
        if not self.remaining:
            if os.fstat(self.handle.fileno()).st_mtime_ns != self.item.st_mtime_ns:
                raise OSError()
            self.handle.close()
            self.handle = None
        self.status = f"Enviando {100*self.count//max(1,self.size)}% • {self.name}"
        return packet, data

    def _receive_tree(self, packet, data):
        root = Path(self.staging.name)
        if not self.handle:
            if packet == ["end", self.digest.hexdigest()] and not data and self.count == self.size:
                if self.target.exists() or self.target.is_symlink():
                    raise ValueError()
                root.rename(self.target)
                self._finish(f"Pasta salva • {self.name}", ["done"])
                return
            if len(packet) != 3 or packet[0] != "entry":
                raise ValueError()
            _, parts, size = packet
            self.entry_count += 1
            if (self.entry_count > 100_000 or type(parts) is not list or not 1 <= len(parts) <= 128
                    or not all(valid_offer(part, 0) for part in parts)):
                raise ValueError()
            path = root.joinpath(*parts)
            if not path.resolve().is_relative_to(root.resolve()):
                raise ValueError()
            if size is None and not data:
                path.mkdir()
                return
            if type(size) is not int or not 0 <= size <= self.size - self.count:
                raise ValueError()
            self.remaining = size
            self.handle = path.open("xb")
        elif packet != ["chunk"]:
            raise ValueError()
        if len(data) != min(BLOCK, self.remaining):
            raise ValueError()
        self.handle.write(data)
        self.digest.update(data)
        self.count += len(data)
        self.remaining -= len(data)
        if not self.remaining:
            self.handle.close()
            self.handle = None
        self.status = f"Recebendo {100*self.count//max(1,self.size)}% • {self.name}"

    def outgoing(self):
        with self.lock:
            if self.response:
                reply, self.response = self.response, None
                return reply, b""
            if self.phase == "offer":
                self.phase = "wait"
                offer = ["folder" if self.tree else "offer", self.name, self.size]
                if self.drop is not None:
                    offer.extend(self.drop)
                return offer, b""
            if self.phase == "send":
                try:
                    if self.tree:
                        return self._send_tree()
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
                  and packet[0] in ("offer", "folder") and valid_offer(*packet[1:3]) and not data):
                self.tree = packet[0] == "folder"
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
                self.digest = hashlib.sha256()
            elif self.phase == "ack" and packet == ["done"] and not data:
                if self.queue:
                    if self.handle:
                        self.handle.close()
                        self.handle = None
                    self._next()
                else:
                    self._finish("Enviado • " + self.name)
            elif self.phase == "receive" and not self.response and self.tree:
                try:
                    self._receive_tree(packet, data)
                except (OSError, ValueError, OverflowError):
                    self._finish("Pasta inválida ou falha de gravação", ["cancel"])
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
