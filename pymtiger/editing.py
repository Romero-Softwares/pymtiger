"""Edição local por janela com histórico por campo."""


from bisect import bisect_left
from unicodedata import category, name


def boundaries(text):
    """Índices editáveis para marcas, sequências emoji e bandeiras."""
    result = [0]
    flags = 0
    for i, char in enumerate(text):
        code = ord(char)
        flag = 0x1F1E6 <= code <= 0x1F1FF
        if i:
            prev = text[i-1]
            join = (category(char).startswith("M") or char in "\u200c\u200d"
                    or 0x1F3FB <= code <= 0x1F3FF or 0xE0020 <= code <= 0xE007F
                    or prev == "\u200d" or "VIRAMA" in name(prev, "")
                    or (flag and flags % 2))
            if prev in "\r\n" or char in "\r\n":
                join = prev == "\r" and char == "\n"
            if not join:
                result.append(i)
        flags = flags+1 if flag else 0
    if text:
        result.append(len(text))
    return result


class Editor:
    clipboard = ""

    def init_editor(self):
        self.anchor = None
        self.history = {}

    def marked(self, value):
        if self.anchor is None or self.anchor == self.cursor:
            return value[:self.cursor] + getattr(self, "preedit", "") + "│" + value[self.cursor:]
        a, b = sorted((self.anchor, self.cursor))
        return value[:a] + "⟦" + value[a:b] + "⟧" + value[b:]

    def visible_editor(self, value, width, size):
        """Desloca a linha ativa até incluir o cursor ou a ponta da seleção."""
        from unicodedata import normalize
        marked = self.marked(value)
        pos = self.cursor + int(self.anchor is not None and self.anchor < self.cursor)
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
        prefix = before[stops[lo]:]
        if lo and self.fit("‹" + prefix + after, width, size).startswith("‹" + prefix + after[:1]):
            prefix = "‹" + prefix
        return marked[:start] + prefix + after + marked[end:]

    def edit(self, field, key, shift, multiline, dropped=None, *, replace_range=None):
        value = self.session.values[field.key]
        stops = boundaries(value)
        index = bisect_left(stops, min(len(value), self.cursor))
        p = stops[index]
        previous = stops[max(0, index-1)]
        following = stops[min(len(stops)-1, index+1)]
        a, b = sorted((p, p if self.anchor is None else self.anchor))
        undo, redo = self.history.setdefault(id(field), ([], []))
        if key == "Ctrl+a":
            self.anchor, self.cursor = 0, len(value)
            return
        if key in ("Ctrl+c", "Ctrl+x"):
            if a == b:
                return
            Editor.clipboard = value[a:b]
            if key == "Ctrl+c":
                return
        if key in ("Ctrl+z", "Ctrl+y"):
            source, dest = (undo, redo) if key == "Ctrl+z" else (redo, undo)
            if not source:
                return
            dest.append((value, p))
            value, p = source.pop()
        elif key in ("Left", "Right", "Home", "End", "Up", "Down"):
            if shift and self.anchor is None:
                self.anchor = p
            if not shift:
                self.anchor = None
            start = value.rfind("\n", 0, p)+1
            end = (value+"\n").index("\n", p)
            if key == "Up" and start:
                p = min(start-1, value.rfind("\n", 0, start-1)+1+p-start)
            elif key == "Down" and end < len(value):
                p = min((value+"\n").index("\n", end+1), end+1+p-start)
            else:
                p = {"Left": previous, "Right": following,
                     "Home": start, "End": end}.get(key, p)
            self.cursor = stops[bisect_left(stops, p)]
            return
        else:
            if key in ("Ctrl+v", "Drop"):
                if replace_range is not None:
                    a, b = replace_range
                text = Editor.clipboard if dropped is None else dropped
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
            undo.append((value, p))
            del undo[:-100]
            redo.clear()
            value, p = value[:a]+insert+value[b:], a+len(insert)
        stops = boundaries(value)
        self.anchor, self.cursor = None, stops[bisect_left(stops, p)]
        if value != self.session.values[field.key]:
            self.session.values[field.key] = value
            self.session.emit(field, "change", value)
