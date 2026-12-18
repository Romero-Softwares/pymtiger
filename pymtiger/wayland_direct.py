"""Cliente Wayland v1 e xdg-shell estável via socket local, sem SDL."""
import array
import ctypes as c
import mmap
import os
import socket
import struct
import subprocess
from contextlib import ExitStack
from select import select
from time import monotonic

from .x11 import library, render_bindings, paint, P, I, S, U
from .editing import Editor
from .ui import Slider, DatePicker, ProgressBar, TextArea


def text_field(view):
    key = view.focus
    if not key or key[0] != "f" or view.session.dialog or view.popup or not view.enabled(key):
        return None
    field = view.control(key)
    if not field.checkbox and not field.options and not isinstance(field, (Slider, DatePicker, ProgressBar)):
        return field


def shortcut(view, key, shift):
    field = text_field(view)
    if field is None:
        return
    selected = view.anchor is not None and view.anchor != view.cursor
    if key == "Ctrl+v":
        try:
            result = subprocess.run(["wl-paste", "--no-newline", "--type", "text"],
                                    capture_output=True, timeout=1, check=True)
        except FileNotFoundError:
            pass  # Sem wl-clipboard, mantém a área interna.
        except (OSError, subprocess.SubprocessError):
            return
        else:
            Editor.clipboard = result.stdout.decode("utf8", "replace")
        if not Editor.clipboard:
            return
    view.key(key, shift)
    if selected and key in ("Ctrl+c", "Ctrl+x"):
        try:
            subprocess.run(["wl-copy", "--type", "text/plain;charset=utf-8"],
                           input=Editor.clipboard.encode(), timeout=1, check=True)
        except (OSError, subprocess.SubprocessError):
            pass


class TextInput:
    """Aplica o lote de composição somente ao campo que o solicitou."""
    def __init__(self, wire, seat, manager):
        self.id = wire.allocate()
        self.send = wire.send
        self.send(manager, 1, self.id, seat)
        self.entered = False
        self.field = None
        self.serial = 0
        self.pending = self.preedit = ""

    def sync(self, view):
        field = text_field(view) if self.entered else None
        if field is self.field:
            return
        self.pending = self.preedit = view.preedit = ""
        if self.field is not None and self.entered:
            self.send(self.id, 2)
            self.commit()
        self.field = field
        if field is not None:
            self.send(self.id, 1)
            self.commit()
        view.refresh()

    def commit(self):
        self.send(self.id, 7)
        self.serial = (self.serial + 1) & 0xffffffff

    def event(self, view, op, body):
        if op in (0, 1):
            self.entered = op == 0
            self.sync(view)
        elif op in (2, 3):
            length, = struct.unpack_from("=I", body)
            text = body[4:4+max(0, length-1)].decode("utf8", "replace")
            if op == 2:
                self.preedit = text
            else:
                self.pending = text
        elif op == 5:
            serial, = struct.unpack("=I", body)
            if self.field is not None and self.field is text_field(view) and serial == self.serial:
                view.preedit = self.preedit
                if self.pending:
                    view.edit(self.field, "Drop", False, isinstance(self.field, TextArea), self.pending)
                view.refresh()
            self.pending = self.preedit = ""


def encode(value):
    if isinstance(value, str):
        raw = value.encode() + b"\0"
        return struct.pack("=I", len(raw)) + raw + bytes(-len(raw) % 4)
    return struct.pack("=I", value)


class Wire:
    def __init__(self, sock):
        self.sock = sock
        self.pending = bytearray()
        self.fds = []
        self.free = []
        self.next_id = 4

    def allocate(self):
        if self.free:
            return self.free.pop()
        self.next_id += 1
        return self.next_id - 1

    def send(self, target, opcode, *args, fd=None):
        body = b"".join(map(encode, args))
        packet = struct.pack("=II", target, ((8+len(body)) << 16) | opcode) + body
        if fd is not None:
            sent = self.sock.sendmsg([packet], [(socket.SOL_SOCKET, socket.SCM_RIGHTS,
                                                 array.array("i", [fd]))])
            packet = packet[sent:]
        self.sock.sendall(packet)

    def events(self):
        chunk, ancillary, flags, _ = self.sock.recvmsg(65536, socket.CMSG_SPACE(256))
        for level, kind, raw in ancillary:
            if level == socket.SOL_SOCKET and kind == socket.SCM_RIGHTS:
                self.fds.extend(array.array("i", raw))
        if not chunk or flags & socket.MSG_CTRUNC:
            raise ConnectionError("Conexão Wayland interrompida")
        self.pending.extend(chunk)
        while len(self.pending) >= 8:
            target, word = struct.unpack_from("=II", self.pending)
            size, opcode = word >> 16, word & 65535
            if size < 8 or size % 4:
                raise ValueError("Mensagem Wayland inválida")
            if len(self.pending) < size:
                break
            body = bytes(self.pending[8:size])
            del self.pending[:size]
            if target == 1:
                if opcode == 0:
                    raise RuntimeError(body[12:].rstrip(b"\0").decode(errors="replace"))
                released, = struct.unpack("=I", body)
                if released >= 4:
                    self.free.append(released)
            else:
                yield target, opcode, body

    def close(self):
        for fd in self.fds:
            os.close(fd)


class Keyboard:
    def __init__(self):
        self.api = library("libxkbcommon.so.0", {
            "xkb_context_new": (P, I), "xkb_context_unref": (None, P),
            "xkb_keymap_new_from_string": (P, P, S, I, I), "xkb_keymap_unref": (None, P),
            "xkb_state_new": (P, P), "xkb_state_unref": (None, P),
            "xkb_state_update_mask": (U, P, U, U, U, U, U, U),
            "xkb_state_key_get_one_sym": (U, P, U), "xkb_keysym_to_utf32": (U, U),
            "xkb_state_mod_name_is_active": (I, P, S, I),
        })
        self.resources = ExitStack()
        self.state = None
        self.rate = 0
        self.held = None

    def load(self, fd, fmt, size):
        with os.fdopen(fd, "rb") as file:
            if fmt != 1 or not 0 < size <= 16777216:
                raise ValueError("Mapa de teclado incompatível")
            data = file.read(size)
        self.resources.close()
        api = self.api
        ctx = api.xkb_context_new(0)
        if not ctx:
            raise RuntimeError("Falha no contexto XKB")
        self.resources.callback(api.xkb_context_unref, ctx)
        mapping = api.xkb_keymap_new_from_string(ctx, data, 1, 0)
        if not mapping:
            raise ValueError("Mapa XKB inválido")
        self.resources.callback(api.xkb_keymap_unref, mapping)
        self.state = api.xkb_state_new(mapping)
        if not self.state:
            raise RuntimeError("Falha no estado XKB")
        self.resources.callback(api.xkb_state_unref, self.state)

    def repeat(self, view, timeout):
        if self.held is None:
            return timeout
        now = monotonic()
        if now >= self.deadline:
            view.key(*self.held[1:])
            self.deadline = now + 1 / self.rate
        return min(timeout, self.deadline - now)

    def event(self, view, opcode, args):
        if opcode == 5:
            self.rate, self.delay = min(args[0], 100), args[1] / 1000
            self.held = None
            return
        if opcode in (2, 4) or (opcode == 3 and (args[3] or
                (self.held and self.held[0] == args[2]))):
            self.held = None
        if not self.state:
            return
        api = self.api
        if opcode == 4:
            api.xkb_state_update_mask(self.state, *args[1:4], 0, 0, args[4])
        elif opcode == 3 and args[3]:
            symbol = api.xkb_state_key_get_one_sym(self.state, args[2]+8)
            keys = {0xff08: "BackSpace", 0xffff: "Delete", 0xff09: "Tab", 0xfe20: "Tab",
                    0xff0d: "Return", 0xff1b: "Escape", 0xff50: "Home", 0xff57: "End",
                    0xff51: "Left", 0xff52: "Up", 0xff53: "Right", 0xff54: "Down",
                    0xff55: "Prior", 0xff56: "Next"}
            key = keys.get(symbol) or chr(api.xkb_keysym_to_utf32(symbol))
            if api.xkb_state_mod_name_is_active(self.state, b"Control", 8):
                key = "Ctrl+" + key.lower()
            if key.isprintable():
                shift = bool(api.xkb_state_mod_name_is_active(self.state, b"Shift", 8))
                if key in ("Ctrl+c", "Ctrl+x", "Ctrl+v"):
                    return shortcut(view, key, shift)
                view.key(key, shift)
                if self.rate and (len(key) == 1 or key in ("BackSpace", "Delete", "Left", "Right", "Up", "Down")):
                    self.held = args[2], key, shift
                    self.deadline = monotonic() + self.delay


def pixel_size(view, scale):
    return tuple(max(1, (n * scale + 60) // 120) for n in (view.width, view.height))


def present(wire, view, libs, shm, surface_id, viewport=None, scale=120):
    width, height = pixel_size(view, scale)
    stride = width*4
    size = stride*height
    if not 0 < size <= 256*1024**2:
        raise ValueError("Dimensões inválidas para wl_shm")
    pool, buffer = wire.allocate(), wire.allocate()
    cairo = libs[1]
    fd = os.memfd_create("pymtiger")
    try:
        os.ftruncate(fd, size)
        with mmap.mmap(fd, size) as pixels:
            from .gpu_frame import pixels as gpu_pixels
            accelerated = gpu_pixels(view.frame, (0, 0, width, height)) if scale == 120 else None
            if accelerated:
                pixels[:] = accelerated
            else:
                address = c.addressof(c.c_char.from_buffer(pixels))
                surface = cairo.cairo_image_surface_create_for_data(address, 0, width, height, stride)
                try:
                    paint(view, (width, height), surface, libs)
                finally:
                    cairo.cairo_surface_destroy(surface)
        wire.send(shm, 0, pool, size, fd=fd)
    finally:
        os.close(fd)
    wire.send(pool, 0, buffer, 0, width, height, stride, 0)
    wire.send(pool, 1)
    wire.send(surface_id, 1, buffer, 0, 0)
    if viewport:
        wire.send(viewport, 2, view.width, view.height)
    wire.send(surface_id, 2, 0, 0, view.width, view.height)
    wire.send(surface_id, 6)
    return buffer


def show(view, *, once=False):
    display = os.environ.get("WAYLAND_DISPLAY", "wayland-0")
    path = os.path.join(os.environ.get("XDG_RUNTIME_DIR", ""), display)
    if not os.path.isabs(path):
        raise RuntimeError("Defina XDG_RUNTIME_DIR ou o caminho do socket Wayland")
    libs = (None, *render_bindings())
    with ExitStack() as resources:
        from .atspi import attach
        accessibility = attach(view, resources)
        sock = resources.enter_context(socket.socket(socket.AF_UNIX))
        sock.connect(path)
        wire = Wire(sock)
        resources.callback(wire.close)
        keyboard = Keyboard()
        resources.callback(keyboard.resources.close)
        send = wire.send
        send(1, 1, 2)  # registry
        send(1, 0, 3)  # sync
        interfaces = ("wl_compositor", "xdg_wm_base", "wl_shm", "wl_seat",
                      "wp_viewporter", "wp_fractional_scale_manager_v1", "zwp_text_input_manager_v3")
        viewport = fractional = ime = None
        scale = 120
        bound = {}
        wm = seat = pointer = keys = surface_id = shell = top = synced = None
        buffers = set()
        configured = False
        previous = None
        x = y = 0
        view.titlebar = True
        view.refresh()
        while True:
            if accessibility:
                accessibility()
            if ime:
                ime.sync(view)
            if configured and previous is not view.frame and len(buffers) < 2:
                buffers.add(present(wire, view, libs, shm, surface_id, viewport, scale))
                previous = view.frame
                if once:
                    synced = wire.allocate()
                    send(1, 0, synced)
                    configured = False
            timeout = 0.016 if view.page_start is not None or getattr(view, "shimmer", False) else (0.04 if accessibility else 0.2)
            if not select([sock], [], [], keyboard.repeat(view, timeout))[0]:
                view.expire()
                continue
            for target, op, body in wire.events():
                args = struct.unpack(f"={len(body)//4}I", body)
                if target == 2 and op == 0:
                    interface = body[8:8+args[1]-1].decode()
                    if interface in interfaces and interface not in bound:
                        bound[interface] = wire.allocate()
                        version = min(4, args[-1]) if interface == "wl_seat" else 1
                        send(2, 0, args[0], interface, version, bound[interface])
                        seat = bound.get("wl_seat")
                        wm = bound.get("xdg_wm_base")
                elif target == 3:
                    if not all(name in bound for name in interfaces[:3]):
                        raise RuntimeError("Compositor sem xdg-shell ou wl_shm")
                    shm = bound["wl_shm"]
                    surface_id, shell, top = (wire.allocate() for _ in range(3))
                    send(bound["wl_compositor"], 0, surface_id)
                    if "wp_viewporter" in bound and "wp_fractional_scale_manager_v1" in bound:
                        viewport, fractional = wire.allocate(), wire.allocate()
                        send(bound["wp_viewporter"], 1, viewport, surface_id)
                        send(bound["wp_fractional_scale_manager_v1"], 1, fractional, surface_id)
                    if seat and "zwp_text_input_manager_v3" in bound:
                        ime = TextInput(wire, seat, bound["zwp_text_input_manager_v3"])
                    send(wm, 2, shell, surface_id)
                    send(shell, 1, top)
                    send(top, 2, view.session.app.title)
                    send(top, 3, "pymtiger")
                    send(surface_id, 6)
                elif target == fractional and args[0]:
                    scale = args[0]
                    previous = None
                elif ime and target == ime.id:
                    ime.event(view, op, body)
                elif target == wm:
                    send(wm, 3, args[0])
                elif target == shell:
                    send(shell, 4, args[0])
                    configured = True
                    previous = None
                elif target == top:
                    if op == 1:
                        return
                    view.maximized = 1 in args[3:]
                    view.resize(args[0] or view.width, args[1] or view.height)
                elif target == seat and op == 0:
                    if not args[0] & 2:
                        keyboard.held = None
                    if args[0] & 1 and pointer is None:
                        pointer = wire.allocate()
                        send(seat, 0, pointer)
                    if args[0] & 2 and keys is None:
                        keys = wire.allocate()
                        send(seat, 1, keys)
                elif target == pointer:
                    if op in (0, 2):
                        x, y = (v//256 for v in struct.unpack("=ii", body[-8:]))
                        view.mouse_move(x, y)
                    elif op == 1:
                        view.mouse_leave()
                    elif op == 3:
                        serial, _, button, down = args
                        if button == 272:
                            if down and y < view.header and not view.hit_test(x, y):
                                send(top, 5, seat, serial)
                            else:
                                view.pointer(x, y, (view.width, view.height), bool(down))
                        elif button == 273 and down:
                            view.context_menu(x, y)
                    elif op == 4 and args[1] == 0:
                        view.wheel(struct.unpack_from("=i", body, 8)[0]//64)
                elif target == keys:
                    if op == 0:
                        keyboard.load(wire.fds.pop(0), *args)
                    else:
                        keyboard.event(view, op, args)
                elif target == synced:
                    return "shm"
                elif target in buffers:
                    send(target, 0)
                    buffers.remove(target)
                command, view.window_command = view.window_command, None
                if command == "close":
                    return
                if command:
                    send(top, {"maximize": 9, "restore": 10, "minimize": 13}[command])
            view.expire()
