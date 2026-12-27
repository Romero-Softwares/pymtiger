"""Apresentações vetoriais com relógio monotônico e camadas de profundidade."""
from html import escape
from math import exp, isfinite
from time import monotonic

from .drawing import Drawing


class Slides:
    def __init__(self, width, height, *, duration=.55, interval=4, vertical=False,
                 background="#10182a", reduced_motion=False, clock=monotonic):
        if any(type(n) is not int or n <= 0 for n in (width, height)):
            raise ValueError("Dimensões inválidas")
        if not isfinite(duration) or duration < 0 or not isfinite(interval) or interval < 0:
            raise ValueError("Tempos inválidos")
        self.width, self.height = width, height
        self.duration, self.interval = float(duration), float(interval)
        self.vertical, self.background = bool(vertical), background
        self.reduced_motion = reduced_motion
        self.clock = clock
        self._pages = []
        self.index = self._old = 0
        self._direction = 1
        self._start = None
        self._last = None
        self._offset = (0., 0.)
        self.paused = False

    @staticmethod
    def _page(content, layers):
        page = [(content, 0)]
        for source, depth in layers:
            if not isfinite(depth):
                raise ValueError("Profundidade inválida")
            page.append((source, float(depth)))
        return page

    def add(self, content, *layers):
        """Cada camada adicional é um par (conteúdo, deslocamento máximo em px)."""
        self._pages.append(self._page(content, layers))
        return self

    def replace(self, index, content, *layers):
        if not 0 <= index < len(self._pages):
            raise IndexError(index)
        self._pages[index] = self._page(content, layers)

    def go(self, index, *, direction=None):
        if not 0 <= index < len(self._pages):
            raise IndexError(index)
        if index == self.index:
            return
        direction = direction or (1 if index > self.index else -1)
        now = self.clock()
        start = now
        if (index == self._old and direction == -self._direction
                and self._start is not None and not self.reduced_motion):
            # A curva é simétrica. Espelhar o tempo preserva a posição das páginas.
            elapsed = now - self._start
            if 0 <= elapsed < self.duration:
                start -= self.duration - elapsed
        self._direction = direction
        self._old, self.index = self.index, index
        self._start = start

    def step(self, delta=1):
        if self._pages:
            self.go((self.index + delta) % len(self._pages), direction=1 if delta > 0 else -1)

    def toggle(self):
        self.paused = not self.paused
        if not self.paused:
            self._old = self.index
            self._start = self.clock()

    def _resolve(self, source):
        if callable(source):
            source = source()
        return source if isinstance(source, Drawing) else source.drawing()

    def drawing(self, pointer=None, *, reduce_motion=False):
        if not self._pages:
            raise ValueError("Adicione pelo menos um slide")
        now = self.clock()
        reduced = reduce_motion or self.reduced_motion
        if self._start is None:
            self._start = now
        duration = 0 if reduced or self._old == self.index else self.duration
        elapsed = now - self._start
        autoplay = not reduced and not self.paused and self.interval and len(self._pages) > 1
        if autoplay and elapsed >= duration + self.interval:
            self.step()
            elapsed, duration = 0, self.duration
        t = min(1., max(0., elapsed / duration)) if duration else 1.
        ease = t*t*(3-2*t)
        w, h = self.width, self.height
        target = (0, 0) if pointer is None else tuple(
            max(-1, min(1, 2*v/n-1)) for v, n in zip(pointer, (w, h)))
        decay = exp(-12*(now-self._last)) if self._last is not None else 0
        self._last = now
        self._offset = (0, 0) if reduced else tuple(
            b+(a-b)*decay for a, b in zip(self._offset, target))
        depth_limit = max(abs(depth) for _, depth in self._pages[self.index])
        moving = depth_limit * max(abs(a-b) for a, b in zip(self._offset, target)) > .01
        if not moving and not reduced:
            self._offset = target
        frame = Drawing(w, h)
        live = any(not isinstance(source, Drawing) for source, _ in self._pages[self.index])
        active = moving or t < 1 or live
        frame.animated_slides = not reduced and bool(active or autoplay)
        frame.slide_wait = max(0, duration + self.interval - elapsed) if autoplay and not active else 0
        frame.rect(0, 0, w, h, self.background)
        shift = round((h if self.vertical else w)*self._direction*(1-ease))
        visible = [(self.index, shift)]
        if t < 1 and self.index != self._old:
            visible.insert(0, (self._old, shift-self._direction*(h if self.vertical else w)))
        for index, distance in visible:
            x, y = (0, distance) if self.vertical else (distance, 0)
            for source, depth in self._pages[index]:
                layer = self._resolve(source)
                frame.group(x + (w-layer.width)//2 + round(depth*self._offset[0]),
                            y + (h-layer.height)//2 + round(depth*self._offset[1]), layer)
        return frame

    def show_pc(self, title="PyMTiger", *, force_motion=False):
        from .native_ui import show_window
        from .slide_window import SlideWindow
        view = SlideWindow(self, title)
        view.force_slide_motion = bool(force_motion) and not self.reduced_motion
        return show_window(view)

    def show_qt(self, title="PyMTiger"):
        return self.show_pc(title)

    def svg(self):
        from .slide_web import export
        return export(self)

    def html(self, title="PyMTiger"):
        return ('<!doctype html><meta charset="utf-8"><meta name="viewport" '
                'content="width=device-width,initial-scale=1"><title>' + escape(title) +
                '</title><style>body{margin:0;background:#10182a}body>svg{display:block;'
                'width:100%;height:100vh;touch-action:none}</style>' + self.svg())
