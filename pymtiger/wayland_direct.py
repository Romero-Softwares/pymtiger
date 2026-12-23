"""Cliente Wayland v1 e xdg-shell estável via socket local, sem SDL."""
import array
import ctypes as c
import mmap
import os
import socket
import struct
import subprocess
from contextlib import ExitStack
from dataclasses import dataclass
from math import dist
from select import select
from time import monotonic

from .x11 import library, render_bindings, paint, P, I, S, U
from .editing import Editor, boundaries, clipboard_key
from .ui import Slider, DatePicker, ProgressBar, TextArea


def text_field(view):
    # A paleta mantém o foco anterior para restaurá-lo ao fechar.
    if getattr(view, "palette", None) is not None:
        return None
    panel = getattr(view, "search", None)
    if panel:
        return panel.fields[panel.index] if panel.index < 2 else None
    key = view.focus
    if not key or key[0] != "f" or view.session.dialog or view.popup or not view.enabled(key):
        return None
    field = view.control(key)
    if not field.checkbox and not field.options and not isinstance(field, (Slider, DatePicker, ProgressBar)):
        return field


def shortcut(view, key, shift):
    if text_field(view) is None:
        return

    def copy(text):
        try:
            subprocess.run(["wl-copy", "--type", "text/plain;charset=utf-8"],
                           input=text.encode(), timeout=1, check=True)
        except FileNotFoundError:
            return True  # Sem wl-clipboard, o Editor usa a área interna.
        except (OSError, subprocess.SubprocessError):
            if key == "Ctrl+c":
                Editor.clipboard = text
            return False
        return True

    def paste():
        try:
            result = subprocess.run(["wl-paste", "--no-newline", "--type", "text"],
                                    capture_output=True, timeout=1, check=True)
        except FileNotFoundError:
            return Editor.clipboard
        except (OSError, subprocess.SubprocessError):
            return None
        Editor.clipboard = result.stdout.decode("utf8", "replace")
        return Editor.clipboard

    return clipboard_key(view, key, shift, copy, paste)


def surrounding(value, cursor, anchor):
    """Janela de até 4000 bytes, com índices relativos em UTF-8."""
    if anchor is None:
        anchor = cursor
    a, b = sorted((cursor, anchor))
    if a < 0 or b > len(value) or b-a > 4000 or "\0" in value:
        return "", 0, 0
    selected = value[a:b].encode()
    room = 4000 - len(selected)
    if room < 0:
        return "", 0, 0
    left = value[max(0, a-room):a].encode()
    right = value[b:b+room].encode()
    start = max(0, len(left) - max(room//2, room-len(right)))
    prefix = left[start:].decode(errors="ignore")
    lo = len(prefix.encode())
    hi = lo + len(selected)
    text = prefix + value[a:b] + right[:4000-hi].decode(errors="ignore")
    return (text, lo, hi) if cursor <= anchor else (text, hi, lo)


class TextInput:
    """Aplica o lote de composição somente ao campo que o solicitou."""
    def __init__(self, wire, seat, manager):
        self.id = wire.allocate()
        self.send = wire.send
        self.send(manager, 1, self.id, seat)
        self.entered = False
        self.field = None
        self.serial = 0
        self.context = None
        self.deferred = False
        self.reset()

    def reset(self):
        self.pending = None
        self.preedit = ""
        self.delete = (0, 0)

    def update(self, view, external):
        view = getattr(view, "search", None) or view
        value = view.session.values[self.field.key]
        state = value, view.cursor, view.anchor
        if state == self.context:
            return
        if external:
            self.send(self.id, 4, 1)
        self.context = state
        self.send(self.id, 3, *surrounding(*state))
        self.commit()

    def sync(self, view):
        field = text_field(view) if self.entered else None
        if field is self.field:
            if field is not None and not self.deferred:
                self.update(view, True)
            return
        self.reset()
        self.context = None
        self.deferred = False
        view.preedit = ""
        if getattr(view, "search", None):
            view.search.preedit = ""
        if self.field is not None and self.entered:
            self.send(self.id, 2)
            self.commit()
        self.field = field
        if field is not None:
            self.send(self.id, 1)
            self.send(self.id, 5, 512 if isinstance(field, TextArea) else 0, 0)
            self.update(view, False)
            self.first_serial = self.serial
        view.refresh()

    def commit(self):
        self.send(self.id, 7)
        self.serial = (self.serial + 1) & 0xffffffff

    def apply(self, view):
        value = view.session.values[self.field.key]
        before, after = self.delete
        cursor, anchor = view.cursor, view.anchor
        a, b = sorted((cursor, cursor if anchor is None else anchor))
        start, end = a, b
        if before or after:
            if (value, cursor, anchor) != self.context:
                return
            text, p, q = surrounding(*self.context)
            raw = text.encode()
            lo, hi = sorted((p, q))
            if before > lo or hi + after > len(raw):
                return
            try:
                start = a - len(raw[lo-before:lo].decode())
                end = b + len(raw[hi:hi+after].decode())
            except UnicodeDecodeError:
                return
            stops = boundaries(value)
            if start not in stops or end not in stops:
                return
        elif self.pending is None:
            return
        insert = value[a:b] if self.pending is None else self.pending
        view.edit(self.field, "Drop", False, isinstance(self.field, TextArea), insert,
                  replace_range=(start, end))
        if self.pending is None and a != b:
            view.anchor, view.cursor = (start, start+b-a) if cursor == b else (start+b-a, start)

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
        elif op == 4:
            self.delete = struct.unpack("=II", body)
        elif op == 5:
            serial, = struct.unpack("=I", body)
            if (self.field is not None and self.field is text_field(view)
                    and (self.serial-serial) % 2**32 <= (self.serial-self.first_serial) % 2**32):
                editor = getattr(view, "search", None) or view
                editor.preedit = self.preedit
                self.apply(editor)
                self.deferred = serial != self.serial
                if not self.deferred and self.field is text_field(view):
                    self.update(view, False)
                view.refresh()
            self.reset()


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
        self._available = set()
        self.next_id = 4

    def allocate(self):
        if self.free:
            target = self.free.pop()
            self._available.remove(target)
            return target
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
                if opcode != 1 or len(body) != 4:
                    raise ValueError("Evento wl_display inválido")
                released, = struct.unpack("=I", body)
                if released >= self.next_id or released in self._available:
                    raise ValueError("Identificador Wayland inválido ou já liberado")
                if released >= 4:
                    self._available.add(released)
                    self.free.append(released)
            else:
                yield target, opcode, body

    def close(self):
        while self.fds:
            os.close(self.fds.pop())
        self.pending.clear()


class Keyboard:
    def __init__(self):
        self.api = library("libxkbcommon.so.0", {
            "xkb_context_new": (P, I), "xkb_context_unref": (None, P),
            "xkb_keymap_new_from_string": (P, P, S, I, I), "xkb_keymap_unref": (None, P),
            "xkb_state_new": (P, P), "xkb_state_unref": (None, P),
            "xkb_state_update_mask": (U, P, U, U, U, U, U, U),
            "xkb_state_key_get_one_sym": (U, P, U), "xkb_keysym_to_utf32": (U, U),
            "xkb_state_mod_name_is_active": (I, P, S, I),
            "xkb_compose_table_new_from_locale": (P, P, S, I),
            "xkb_compose_table_unref": (None, P),
            "xkb_compose_state_new": (P, P, I),
            "xkb_compose_state_unref": (None, P),
            "xkb_compose_state_feed": (I, P, U),
            "xkb_compose_state_get_status": (I, P),
            "xkb_compose_state_get_utf8": (I, P, P, c.c_size_t),
            "xkb_compose_state_reset": (None, P),
        })
        self.resources = ExitStack()
        self.state = None
        self.compose = None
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
        self.load_compose(ctx)

    def load_compose(self, ctx):
        api = self.api
        self.held = self.compose = None
        locale = os.getenv("LC_ALL") or os.getenv("LC_CTYPE") or os.getenv("LANG") or "C"
        table = api.xkb_compose_table_new_from_locale(ctx, locale.encode(), 0)
        if table:
            self.resources.callback(api.xkb_compose_table_unref, table)
            self.compose = api.xkb_compose_state_new(table, 0)
            if self.compose:
                self.resources.callback(api.xkb_compose_state_unref, self.compose)

    def compose_key(self, symbol):
        api = self.api
        if not self.compose or not api.xkb_compose_state_feed(self.compose, symbol):
            return None
        status = api.xkb_compose_state_get_status(self.compose)
        if status == 1:
            return ""
        if status == 2:
            size = api.xkb_compose_state_get_utf8(self.compose, None, 0)
            buf = c.create_string_buffer(size+1)
            api.xkb_compose_state_get_utf8(self.compose, buf, len(buf))
            api.xkb_compose_state_reset(self.compose)
            return buf.value.decode()
        if status == 3:
            api.xkb_compose_state_reset(self.compose)
        return None

    def repeat(self, view, timeout):
        if self.held is None:
            return timeout
        now = monotonic()
        if now >= self.deadline:
            view.key(*self.held[1:])
            self.deadline = now + 1 / self.rate
        return min(timeout, self.deadline - now)

    def event(self, view, opcode, args):
        if opcode == 1:  # wl_keyboard.enter
            view.keyboard_focused = True
            return
        if opcode == 2:
            view.keyboard_focused = False
            self.held = None
            if self.compose:
                self.api.xkb_compose_state_reset(self.compose)
            if hasattr(view, "release_controls"):
                view.release_controls()
            return
        if opcode == 5:
            self.rate, self.delay = max(0, min(args[0], 100)), args[1] / 1000
            self.held = None
            return
        if opcode == 4 or (opcode == 3 and (args[3] or
                (self.held and self.held[0] == args[2]))):
            self.held = None
        if not self.state:
            return
        api = self.api
        if opcode == 4:
            api.xkb_state_update_mask(self.state, *args[1:4], 0, 0, args[4])
        elif opcode == 3 and args[3] and getattr(view, "keyboard_focused", True):
            symbol = api.xkb_state_key_get_one_sym(self.state, args[2]+8)
            keys = {0xff08: "BackSpace", 0xffff: "Delete", 0xff09: "Tab", 0xfe20: "Tab",
                    0xff0d: "Return", 0xff1b: "Escape", 0xff50: "Home", 0xff57: "End",
                    0xff51: "Left", 0xff52: "Up", 0xff53: "Right", 0xff54: "Down",
                    0xff55: "Prior", 0xff56: "Next"}
            key = keys.get(symbol) or chr(api.xkb_keysym_to_utf32(symbol))
            if api.xkb_state_mod_name_is_active(self.state, b"Control", 8):
                key = "Ctrl+" + key.lower()
            elif self.compose:
                composed = self.compose_key(symbol)
                if composed is not None:
                    field = text_field(view)
                    if composed and (getattr(view, "palette", None) is not None or
                                     (field is not None and getattr(view, "search", None))):
                        for char in composed:
                            view.key(char)
                    elif composed and field is not None:
                        view.edit(field, "Drop", False, isinstance(field, TextArea), composed)
                        view.refresh()
                    return
            if key.isprintable():
                shift = bool(api.xkb_state_mod_name_is_active(self.state, b"Shift", 8))
                if key in ("Ctrl+c", "Ctrl+x", "Ctrl+v"):
                    return shortcut(view, key, shift)
                view.key(key, shift)
                if self.rate and (len(key) == 1 or key in ("BackSpace", "Delete", "Left", "Right", "Up", "Down")):
                    self.held = args[2], key, shift
                    self.deadline = monotonic() + self.delay


class Outputs:
    def __init__(self):
        self.names = {}
        self.scales = {}
        self.active = set()
        self.preferred = None

    def scale(self):
        return self.preferred or 120 * max((self.scales[i] for i in self.active), default=1)

    def event(self, wire, target, op, args, surface):
        if target == 2:
            item = self.names.pop(args[0], None)
            if item:
                output, version = item
                self.active.discard(output)
                del self.scales[output]
                if version >= 3:
                    wire.send(output, 0)
        elif target == surface:
            if op == 0 and args[0] in self.scales:
                self.active.add(args[0])
            elif op == 1:
                self.active.discard(args[0])
        elif op == 3 and 1 <= args[0] <= 32:
            self.scales[target] = args[0]


def resize_edge(view, x, y):
    if view.maximized:
        return 0
    return ((1 if y < 5 else 2 if y >= view.height-5 else 0)
            | (4 if x < 5 else 8 if x >= view.width-5 else 0))


@dataclass
class Contact:
    pos: tuple
    pressed: tuple | None
    grab: int | None
    page: object
    dialog: object
    free: bool


class Touch:
    def __init__(self):
        self.contacts = {}
        self.previous = None

    def geometry(self):
        if len(self.contacts) == 2 and all(p.free for p in self.contacts.values()):
            a, b = (p.pos for p in self.contacts.values())
            return (a[0]+b[0])//2, (a[1]+b[1])//2, dist(a, b)

    def frame(self, view):
        # Combine both motions before measuring the gesture.
        old, self.previous = self.previous, self.geometry()
        if old and self.previous:
            x, y, span = self.previous
            if old[1] != y:
                view.wheel(old[1]-y)
            if old[2] and span and span != old[2]:
                if view.session.emit(view.session.page, "pinch", (x, y, span/old[2])):
                    view.refresh()

    def restore(self, view, point):
        view.pressed = view.scroll_grab = None
        if point.page is not view.session.page or point.dialog is not view.session.dialog:
            return False
        key = point.pressed
        if key is not None and (key not in view.boxes or not view.enabled(key)):
            return False
        view.pressed, view.scroll_grab = key, point.grab
        return True

    def event(self, view, op, body):
        if op != 4 and any(p.page is not view.session.page or p.dialog is not view.session.dialog
                           for p in self.contacts.values()):
            self.event(view, 4, b"")
        if op == 0:
            _, _, _, contact, x, y = struct.unpack("=IIIiii", body)
            if contact in self.contacts:
                return
            pos = x//256, y//256
            page, dialog = view.session.page, view.session.dialog
            hit = view.hit_test(*pos)
            if hit is not None and any(p.pressed == hit for p in self.contacts.values()):
                return
            free = hit is None and not (view.popup or view.menu or dialog)
            view.pressed = view.scroll_grab = None
            view.pointer(*pos, (view.width, view.height), True)
            self.contacts[contact] = Contact(pos, view.pressed, view.scroll_grab, page,
                                             dialog, free and view.scroll_grab is None)
            self.previous = self.geometry()
        elif op == 2:
            _, contact, x, y = struct.unpack("=Iiii", body)
            point = self.contacts.get(contact)
            if point and self.restore(view, point):
                point.pos = x//256, y//256
                if not self.previous:
                    view.mouse_move(*point.pos)
        elif op == 1:
            contact = struct.unpack_from("=i", body, 8)[0]
            if contact not in self.contacts:
                return
            self.frame(view)
            point = self.contacts.pop(contact)
            if self.restore(view, point):
                view.pointer(*point.pos, (view.width, view.height), False)
            self.previous = self.geometry()
            if self.contacts:
                self.restore(view, next(reversed(self.contacts.values())))
                view.refresh()
            else:
                view.mouse_leave()
        elif op == 3:
            self.frame(view)
        elif op == 4 and self.contacts:
            self.contacts.clear()
            self.previous = view.pressed = view.scroll_grab = view.text_drag = None
            view.mouse_leave()
            view.refresh()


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
    elif getattr(wire, "buffer_scale", False):
        wire.send(surface_id, 8, scale//120)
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
        view.keyboard_focused = False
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
        outputs = Outputs()
        touch = Touch()
        touch_id = None
        wire.buffer_scale = False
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
                    if interface == "wl_output":
                        output, version = wire.allocate(), min(3, args[-1])
                        outputs.names[args[0]] = output, version
                        outputs.scales[output] = 1
                        send(2, 0, args[0], interface, version, output)
                    elif interface in interfaces and interface not in bound:
                        bound[interface] = wire.allocate()
                        version = min(args[-1], {"wl_seat": 4, "wl_compositor": 3}.get(interface, 1))
                        if interface == "wl_compositor":
                            wire.buffer_scale = version >= 3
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
                elif target in (2, surface_id, fractional) or target in outputs.scales:
                    if target == fractional:
                        outputs.preferred = args[0]
                    else:
                        outputs.event(wire, target, op, args, surface_id)
                    desired = outputs.scale() if viewport or wire.buffer_scale else 120
                    if desired != scale:
                        scale = desired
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
                    if args[0] & 4 and touch_id is None:
                        touch_id = wire.allocate()
                        send(seat, 2, touch_id)
                    elif not args[0] & 4:
                        touch.event(view, 4, b"")
                    if not args[0] & 2 and keys is not None:
                        keyboard.event(view, 2, ())
                    if args[0] & 1 and pointer is None:
                        pointer = wire.allocate()
                        send(seat, 0, pointer)
                    if args[0] & 2 and keys is None:
                        keys = wire.allocate()
                        send(seat, 1, keys)
                elif target == touch_id:
                    touch.event(view, op, body)
                elif target == pointer:
                    if op in (0, 2):
                        x, y = (v//256 for v in struct.unpack("=ii", body[-8:]))
                        view.mouse_move(x, y)
                    elif op == 1:
                        view.mouse_leave()
                    elif op == 3:
                        serial, _, button, down = args
                        if button == 272:
                            edge = resize_edge(view, x, y)
                            if down and edge:
                                send(top, 6, seat, serial, edge)
                            elif down and y < view.header and not view.hit_test(x, y):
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
                # Uma única leitura pode conter saída e retorno ao mesmo campo
                # antes do próximo done do IME. Invalide o lote na primeira troca.
                if (ime and ime.entered and target in (keys, pointer, touch_id)
                        and text_field(view) is not ime.field):
                    ime.sync(view)
                command, view.window_command = view.window_command, None
                if command == "close":
                    return
                if command:
                    send(top, {"maximize": 9, "restore": 10, "minimize": 13}[command])
            view.expire()
