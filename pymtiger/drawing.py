"""Lista de desenho em coordenadas locais, sem dependência de janela."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Command:
    operation: str
    args: tuple


class Drawing:
    def __init__(self, width, height):
        self.width = width
        self.height = height
        self.commands = []

    def add(self, operation, *args):
        self.commands.append(Command(operation, args))

    def text(self, x, y, value, color, size=14, anchor="start", weight=600):
        self.add("text", x, y, str(value), color, size, anchor, weight)

    def rect(self, x, y, width, height, fill, radius=0, stroke=None, thickness=1):
        self.add("rect", x, y, width, height, fill, radius, stroke, thickness)

    def line(self, points, color, thickness=1, dashed=False):
        self.add("line", tuple((x, y) for x, y in points), color, thickness, dashed)

    def segment(self, x1, y1, x2, y2, color, thickness=1, dashed=False):
        self.add("segment", x1, y1, x2, y2, color, thickness, dashed)

    def group(self, x, y, drawing):
        self.add("group", x, y, tuple(drawing.commands))

    def append(self, fragment):
        """Compatibilidade com extensões SVG da versão 0.2."""
        self.add("raw_svg", fragment)

    def extend(self, fragments):
        for fragment in fragments:
            self.append(fragment)

    def replay(self, target):
        """Envia as operações em ordem para uma superfície de desenho."""
        def visit(commands):
            for command in commands:
                if command.operation == "group":
                    x, y, children = command.args
                    target.push(x, y)
                    try:
                        visit(children)
                    finally:
                        target.pop()
                else:
                    getattr(target, command.operation)(*command.args)
        visit(self.commands)
