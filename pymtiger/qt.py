"""Janela opcional para aplicações PySide6."""
from functools import partial

from PySide6.QtCore import Qt, QTimer, QByteArray
from PySide6.QtSvgWidgets import QSvgWidget
from PySide6.QtWidgets import (QApplication, QColorDialog, QComboBox, QDialog,
                               QGridLayout, QPushButton, QVBoxLayout)

from .controls import Toggle
from .process import Selector


class Window(QDialog):
    def __init__(self, board, tick=None):
        super().__init__()
        self.board = board
        self.tick = tick
        self.setWindowTitle(board.title)
        layout = QVBoxLayout(self)
        self.canvas = QSvgWidget()
        self.canvas.setMinimumSize(200, 120)
        layout.addWidget(self.canvas, 1)
        grid = QGridLayout()
        layout.addLayout(grid)
        self.controls = {}
        for i, (name, action) in enumerate(board.actions.items()):
            if isinstance(action, Selector):
                widget = QComboBox()
                widget.addItems([f"{name} · {option}" for option in action.options])
                widget.activated.connect(partial(self.activate, name))
                widget.setToolTip(name)
            else:
                widget = QPushButton(name.replace("&", "&&"))
                widget.setAutoDefault(False)
                widget.setCheckable(isinstance(action, Toggle))
                widget.clicked.connect(partial(self.activate, name))
            widget.setAccessibleName(name)
            grid.addWidget(widget, i // 3, i % 3)
            self.controls[name] = widget
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.advance)
        self.refresh()
        self.resize(900, 680)

    def showEvent(self, event):
        super().showEvent(event)
        if self.tick:
            self.timer.start(1000)

    def hideEvent(self, event):
        self.timer.stop()
        super().hideEvent(event)

    def advance(self):
        self.tick()
        self.refresh()

    def activate(self, name, index=None):
        action = self.board.actions[name]
        if isinstance(action, Selector):
            action.select(action.options[index])
        else:
            action()
        self.refresh()

    def refresh(self):
        for name, widget in self.controls.items():
            action = self.board.actions[name]
            if isinstance(action, Toggle):
                widget.setChecked(action.checked)
                widget.setText(name.replace("&", "&&") + " · " + action.state_text)
            elif isinstance(action, Selector):
                widget.setCurrentIndex(action.options.index(action.value))
        self.canvas.load(QByteArray(self.board.svg().encode()))
        self.canvas.renderer().setAspectRatioMode(Qt.AspectRatioMode.KeepAspectRatio)
        self.canvas.setAccessibleName(self.board.title + " " + self.board.status)


def edit_color(board, field="accent"):
    from PySide6.QtGui import QColor
    if field not in vars(board.theme) or field == "font":
        raise ValueError("Cor desconhecida")
    color = QColorDialog.getColor(QColor(getattr(board.theme, field)), title=field)
    if color.isValid():
        board.theme = board.theme.customize(**{field: color.name()})


def run(board, tick):
    app = QApplication.instance() or QApplication([])
    window = Window(board, tick)
    return window.exec()
