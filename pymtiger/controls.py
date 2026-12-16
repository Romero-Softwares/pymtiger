"""Controles com estado independente da superfície de exibição."""


class Toggle:
    def __init__(self, on_change=None, *, checked=False):
        if on_change is not None and not callable(on_change):
            raise TypeError("on_change deve ser uma função")
        self._on_change = on_change
        self._checked = bool(checked)

    @property
    def checked(self):
        return self._checked

    @property
    def state_text(self):
        return "Ligado" if self.checked else "Desligado"

    def set_checked(self, value):
        value = bool(value)
        if self._checked == value:
            return
        self._checked = value
        if self._on_change is not None:
            self._on_change(value)

    def __call__(self):
        self.set_checked(not self.checked)
