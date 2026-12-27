"""Painel Python da demonstração Android."""
from pymtiger.layout import AdaptiveRow, Card
from pymtiger.mobile import MobileScreen


class Painel:
    def __init__(self, zoom=1.0):
        self.zoom = zoom
        self.points = {}
        self.screen = MobileScreen(
            "PyMTiger Mobile",
            AdaptiveRow(Card("Zoom", lambda: f"{self.zoom:.2f}x", "Use dois dedos"),
                        Card("Contatos", lambda: len(self.points), "Toque na tela"),
                        breakpoint=340),
            width=360, height=640)

    def resize(self, width, height, density):
        # Garante espaço para os dois cartões mesmo em janela dividida.
        minimum_height = 210 if width / density >= 380 else 330
        density = min(density, width / 240, height / minimum_height)
        self.screen.resize(width, height, density=density)
        self.points.clear()
        self.screen.status = f"Android  ·  {self.screen.width:g} × {self.screen.height:g}"

    def cancel(self):
        self.screen.cancel_all()
        self.points.clear()

    def touch(self, phase, pointer, x, y):
        if phase != "down" and pointer not in self.points:
            return
        if phase == "down" and not (0 <= x < self.screen.width * self.screen.density
                                    and 0 <= y < self.screen.height * self.screen.density):
            return
        event = self.screen.touch(phase, pointer, x, y)
        self.zoom *= event.scale
        if phase == "up":
            del self.points[pointer]
        else:
            self.points[pointer] = (event.x, event.y)

    def draw(self, canvas, paint):
        from android.graphics import Color
        from java import jint

        def set_color(value):
            # Força a sobrecarga ARGB de 32 bits de Paint.setColor.
            paint.setColor(jint(Color.parseColor(value)))

        frame = self.screen.drawing()
        for x, y in self.points.values():
            frame.circle(x, y, 12, "#38d9cb")
        for command in frame.commands:
            args = command.args
            if command.operation == "rect":
                x, y, w, h, color, radius, _, _ = args
                set_color(color)
                canvas.drawRoundRect(x, y, x + w, y + h, radius, radius, paint)
            elif command.operation == "text":
                x, y, value, color, size, _, weight = args
                set_color(color)
                paint.setTextSize(size)
                paint.setFakeBoldText(weight >= 600)
                canvas.drawText(str(value), x, y, paint)
            elif command.operation == "circle":
                x, y, radius, color = args
                set_color(color)
                canvas.drawCircle(x, y, radius, paint)
