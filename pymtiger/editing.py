"""Edição local por janela com histórico por campo."""


from array import array
from bisect import bisect_right
from dataclasses import dataclass, field
import re
from unicodedata import category, name


def _hangul(code):
    if 0x1100 <= code <= 0x115F or 0xA960 <= code <= 0xA97C:
        return "L"
    if 0x1160 <= code <= 0x11A7 or 0xD7B0 <= code <= 0xD7C6:
        return "V"
    if 0x11A8 <= code <= 0x11FF or 0xD7CB <= code <= 0xD7FB:
        return "T"
    if 0xAC00 <= code <= 0xD7A3:
        return "LV" if (code - 0xAC00) % 28 == 0 else "LVT"
    return None


def _boundary(text, i, flags=None):
    if i == 0 or i == len(text):
        return True
    prev, char = text[i-1], text[i]
    if prev in "\r\n" or char in "\r\n":
        return not (prev == "\r" and char == "\n")
    if prev.isascii() and char.isascii():
        return True
    code = ord(char)
    if 0x1100 <= code <= 0xD7FB:
        right = _hangul(code)
        if right:
            left = _hangul(ord(prev))
            if ((left == "L" and right in ("L", "V", "LV", "LVT"))
                    or (left in ("LV", "V") and right in ("V", "T"))
                    or (left in ("LVT", "T") and right == "T")):
                return False
    if 0x1F1E6 <= code <= 0x1F1FF:
        if flags is None:
            flags = 0
            while flags < i and 0x1F1E6 <= ord(text[i-flags-1]) <= 0x1F1FF:
                flags += 1
        if flags % 2:
            return False
    return not (category(char).startswith("M") or char in "\u200c\u200d"
                or 0x1F3FB <= code <= 0x1F3FF or 0xE0020 <= code <= 0xE007F
                or prev == "\u200d" or "VIRAMA" in name(prev, ""))


def _snap(text, pos, step=1):
    pos = max(0, min(pos, len(text)))
    while not _boundary(text, pos):
        pos += step
    return pos


def _line_end(value, pos):
    end = value.find("\n", pos)
    return len(value) if end < 0 else end


def boundaries(text):
    """Índices editáveis para marcas, sequências emoji e bandeiras."""
    result = [0]
    flags = 0
    for i, char in enumerate(text):
        code = ord(char)
        flag = 0x1F1E6 <= code <= 0x1F1FF
        if i and _boundary(text, i, flags):
            result.append(i)
        flags = flags+1 if flag else 0
    if text:
        result.append(len(text))
    return result


@dataclass
class _History:
    current: str
    undo: list = field(default_factory=list)
    redo: list = field(default_factory=list)


def clipboard_key(view, key, shift, copy, paste):
    """Use o sistema da janela apenas durante a edição do campo ativo."""
    editor = getattr(view, "search", None) or view
    if key not in ("Ctrl+c", "Ctrl+x", "Ctrl+v") or not isinstance(editor, Editor):
        return view.key(key, shift)
    previous = editor.system_copy, editor.system_paste
    try:
        editor.system_copy, editor.system_paste = copy, paste
        return view.key(key, shift)
    finally:
        editor.system_copy, editor.system_paste = previous


class Editor:
    clipboard = ""
    system_copy = None
    system_paste = None

    def init_editor(self):
        self.anchor = None
        self.history = {}
        self._line_cache = {}

    def line_offsets(self, key, value):
        """Um índice compacto por campo, válido enquanto a string for a mesma."""
        cached = self._line_cache.get(key)
        if cached is None or cached[0] is not value:
            offsets = array("Q", [0])
            offsets.extend(match.end() for match in re.finditer("\n", value))
            self._line_cache[key] = value, offsets
        return self._line_cache[key][1]

    def area_lines(self, key, value, width, size, rows=5, *, raw=False):
        if self.focus != key:
            self._line_cache.pop(key, None)
            end = -1
            for _ in range(rows):
                end = value.find("\n", end + 1)
                if end < 0:
                    break
            return 0, value[:end if end >= 0 else None].split("\n")
        offsets = self.line_offsets(key, value)
        active = bisect_right(offsets, self.cursor) - 1
        start = max(0, active - rows + 1)
        if self.text_drag and self.text_drag[0] == key:
            start = min(self.text_drag[2], len(offsets) - 1)
        lines = []
        for row in range(start, min(len(offsets), start + rows)):
            left = offsets[row]
            right = offsets[row + 1] - 1 if row + 1 < len(offsets) else len(value)
            line = value[left:right]
            if raw:
                lines.append(line)
                continue
            if row == active:
                line = self.visible_editor(line, width, size, offset=left)
            elif self.anchor is not None and left <= self.anchor <= right:
                pos = self.anchor - left
                marker = "⟦" if self.anchor < self.cursor else "⟧"
                line = line[:pos] + marker + line[pos:]
            lines.append(line)
        return start, lines

    def marked(self, value, offset=0):
        cursor = self.cursor - offset
        if self.anchor is None or self.anchor == self.cursor:
            # Mantenha a linha do documento à vista durante a busca.
            # Somente o editor da consulta recebe o cursor e a composição.
            if getattr(self, "search", None) is not None:
                return value
            return value[:cursor] + getattr(self, "preedit", "") + "│" + value[cursor:]
        a, b = sorted((self.anchor - offset, cursor))
        if a < 0:
            return value[:b] + "⟧" + value[b:]
        if b > len(value):
            return value[:a] + "⟦" + value[a:]
        return value[:a] + "⟦" + value[a:b] + "⟧" + value[b:]

    def visible_editor(self, value, width, size, *, offset=0):
        """Desloca a linha ativa até incluir o cursor ou a ponta da seleção."""
        from unicodedata import normalize
        marked = self.marked(value, offset)
        pos = self.cursor - offset + int(self.anchor is not None and offset <= self.anchor < self.cursor)
        start = marked.rfind("\n", 0, pos) + 1
        end = marked.find("\n", pos)
        if end < 0:
            end = len(marked)
        before = normalize("NFC", marked[start:pos])
        after = normalize("NFC", marked[pos:end])
        stops = boundaries(before)
        lo, hi = 0, len(stops)-1
        while lo < hi:
            mid = (lo + hi) // 2
            prefix = ("‹" if mid else "") + before[stops[mid]:]
            if self.fit(prefix + after, width, size).startswith(prefix + after[:1]):
                hi = mid
            else:
                lo = mid + 1
        if lo and hasattr(self, "visible_offsets"):
            raw = value[:self.cursor-offset]
            positions = boundaries(raw)
            hidden = max(0, len(positions)-len(stops)+lo)
            self.visible_offsets[self.focus, offset] = positions[min(hidden, len(positions)-1)]
        prefix = before[stops[lo]:]
        if lo and self.fit("‹" + prefix + after, width, size).startswith("‹" + prefix + after[:1]):
            prefix = "‹" + prefix
        return marked[:start] + prefix + after + marked[end:]

    def find_text(self, field, needle, *, backwards=False):
        """Seleciona a próxima ocorrência literal, respeitando grupos Unicode."""
        value = self.session.values[field.key]
        if not needle:
            return False
        if backwards:
            limit = self.cursor if self.anchor is None else min(self.anchor, self.cursor)
            for start, end in ((0, limit), (max(0, limit - len(needle) + 1), len(value))):
                i = value.rfind(needle, start, end)
                while i >= 0:
                    if _boundary(value, i) and _boundary(value, i + len(needle)):
                        self.anchor, self.cursor = i, i + len(needle)
                        return True
                    i = value.rfind(needle, start, i + len(needle) - 1)
            return False
        for start, end in ((self.cursor, len(value)), (0, self.cursor + len(needle) - 1)):
            i = value.find(needle, start, end)
            while i >= 0:
                if _boundary(value, i) and _boundary(value, i + len(needle)):
                    self.anchor, self.cursor = i, i + len(needle)
                    return True
                i = value.find(needle, i + 1, end)
        return False

    def replace_all(self, field, needle, replacement, *, multiline=False):
        value = self.session.values[field.key]
        if not needle:
            return 0
        chunks = []
        start = pos = 0
        while (i := value.find(needle, pos)) >= 0:
            pos = i + 1
            if _boundary(value, i) and _boundary(value, i + len(needle)):
                chunks.append(value[start:i])
                pos = start = i + len(needle)
        if chunks:
            text = replacement.join(chunks + [value[start:]])
            self.edit(field, "Drop", False, multiline, text, replace_range=(0, len(value)))
        return len(chunks)

    def _clipboard_error(self, message):
        self.session.message = self.session.translate(message)
        self.session.error = True

    def edit(self, field, key, shift, multiline, dropped=None, *, replace_range=None):
        value = self.session.values[field.key]
        p = _snap(value, self.cursor)
        previous = _snap(value, p-1, -1)
        following = _snap(value, p+1)
        a, b = sorted((p, p if self.anchor is None else self.anchor))
        history = self.history.get(id(field))
        if history is None or history.current is not value:
            # Uma atribuição externa pode invalidar todas as posições salvas.
            history = self.history[id(field)] = _History(value)
        undo, redo = history.undo, history.redo
        if key == "Ctrl+l" and multiline:
            self.anchor = value.rfind("\n", 0, p) + 1
            self.cursor = min(len(value), _line_end(value, p) + 1)
            return
        if key == "Ctrl+d":
            for match in re.finditer(r"\w+|[^\w\s]+", value):
                if match.start() <= p < match.end():
                    self.anchor = _snap(value, match.start())
                    self.cursor = _snap(value, match.end())
                    return
            return
        if multiline and key in ("Ctrl+i", "Ctrl+u"):
            a = value.rfind("\n", 0, a) + 1
            b = _line_end(value, max(a, b - 1))
            lines = value[a:b].split("\n")
            if key == "Ctrl+i":
                lines = ["    " + line for line in lines]
            else:
                lines = [line.removeprefix("\t") if line.startswith("\t")
                         else line[min(4, len(line) - len(line.lstrip(" "))):] for line in lines]
            text = "\n".join(lines)
            if text != value[a:b]:
                self.edit(field, "Drop", False, True, text, replace_range=(a, b))
                self.anchor = a
            return
        if key == "Ctrl+a":
            self.anchor, self.cursor = 0, len(value)
            return
        if key in ("Ctrl+c", "Ctrl+x"):
            if a == b:
                return
            selected = value[a:b]
            if self.system_copy and self.system_copy(selected) is False:
                self._clipboard_error("Falha ao copiar para a área de transferência")
                return
            Editor.clipboard = selected
            if key == "Ctrl+c":
                return
        if key in ("Ctrl+z", "Ctrl+y"):
            source, dest = (undo, redo) if key == "Ctrl+z" else (redo, undo)
            if not source:
                return
            a, b, insert, target = source.pop()
        elif key in ("Left", "Right", "Home", "End", "Up", "Down"):
            if shift and self.anchor is None:
                self.anchor = p
            if not shift:
                self.anchor = None
            start = value.rfind("\n", 0, p)+1
            end = _line_end(value, p)
            if not shift and a != b and key in ("Left", "Right"):
                p = a if key == "Left" else b
            elif key == "Up" and start:
                p = min(start-1, value.rfind("\n", 0, start-1)+1+p-start)
            elif key == "Down" and end < len(value):
                p = min(_line_end(value, end+1), end+1+p-start)
            else:
                p = {"Left": previous, "Right": following,
                     "Home": start, "End": end}.get(key, p)
            self.cursor = _snap(value, p)
            return
        else:
            if key in ("Ctrl+v", "Drop"):
                if replace_range is not None:
                    a, b = replace_range
                text = Editor.clipboard if dropped is None else dropped
                if key == "Ctrl+v" and dropped is None and self.system_paste:
                    text = self.system_paste()
                    if text is None:
                        self._clipboard_error("Falha ao ler a área de transferência")
                        return
                    if not text:
                        return
                text = text.replace("\r\n", "\n").replace("\r", "\n")
                insert = text if multiline else text.replace("\n", " ")
            elif key == "Return" and multiline:
                insert = "\n"
            elif key in ("BackSpace", "Delete", "Ctrl+x"):
                insert = ""
                if a == b:
                    if key == "BackSpace":
                        a = previous
                    else:
                        b = following
            elif len(key) == 1 and (key.isprintable() or key in "\u200c\u200d"):
                insert = key
            else:
                return
            if a == b and not insert:
                return
            target = a + len(insert)
            dest = undo
            redo.clear()
        # A operação inversa usa índices exatos, mesmo se a inserção unir grafemas.
        dest.append((a, a + len(insert), value[a:b], p))
        del dest[:-100]
        old = value
        value = old[:a] + insert + old[b:]
        self.anchor, self.cursor = None, _snap(value, target)
        if value != old:
            if multiline:
                self._update_offsets(old, value, a, b, insert)
            history.current = value
            self.session.values[field.key] = value
            self.session.emit(field, "change", value)

    def _update_offsets(self, old, value, a, b, insert):
        for key, (source, offsets) in self._line_cache.items():
            if source is not old or key != getattr(self, "focus", None):
                continue
            left = bisect_right(offsets, a)
            right = bisect_right(offsets, b)
            delta = len(value) - len(old)
            # Para alterações extensas, reconstruir sob demanda evita deslocar
            # milhares de posições em Python e depois descartar o índice.
            if delta and len(offsets) - right > 4096:
                return
            updated = offsets[:left]
            updated.extend(a + match.end() for match in re.finditer("\n", insert))
            if delta:
                updated.extend(offsets[i] + delta for i in range(right, len(offsets)))
            else:
                updated.extend(offsets[right:])
            self._line_cache[key] = value, updated
