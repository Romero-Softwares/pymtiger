"""Prévia local com dois contatos simulados pelo mouse."""
from pymtiger.layout import AdaptiveRow, Card
from pymtiger.mobile import Insets, MobileScreen
from pymtiger.plot_export import render_png


class Preview:
    def __init__(self):
        self.zoom = 1.0
        self.points = {}
        self.screen = MobileScreen(
            "PyMTiger Mobile",
            AdaptiveRow(Card("Zoom", lambda: f"{self.zoom:.2f}x", "Arraste para ampliar"),
                        Card("Contatos", lambda: len(self.points), "Clique direito fixa")),
            width=1080, height=2400, density=3, insets=Insets(top=96, bottom=60))

    def rotate(self):
        if self.screen.width < self.screen.height:
            self.screen.resize(1600, 720, density=2, insets=Insets(left=64, bottom=24, right=16))
        else:
            self.screen.resize(1080, 2400, density=3, insets=Insets(top=96, bottom=60))
        self.points.clear()

    def cancel(self):
        self.screen.cancel_all()
        self.points.clear()

    def contact(self, phase, pointer, x, y):
        s = self.screen
        if phase == "down":
            if pointer in self.points or not (0 <= x < s.width and 0 <= y < s.height):
                return
        elif pointer not in self.points:
            return
        event = s.touch(phase, pointer, x*s.density + s.insets.left,
                        y*s.density + s.insets.top)
        self.zoom *= event.scale
        if phase == "up":
            del self.points[pointer]
        else:
            self.points[pointer] = (event.x, event.y)

    def image(self):
        s = self.screen
        s.status = f"{s.width:g} x {s.height:g}  -  {s.density}x"
        frame = s.drawing()
        frame.width, frame.height = int(frame.width), int(frame.height)
        for pointer, (x, y) in self.points.items():
            frame.circle(x, y, 10, "#ff9955" if pointer else "#38d9cb")
        return render_png(frame)


def main():
    import tkinter as tk

    model = Preview()
    root = tk.Tk()
    root.title("Prévia móvel")
    bar = tk.Frame(root)
    bar.pack()
    surface = tk.Frame(root, bg="#475569")
    surface.pack()
    panel = tk.Label(surface, bd=0, highlightthickness=0, padx=0, pady=0)

    def refresh():
        s = model.screen
        i = s.insets
        panel.image = tk.PhotoImage(data=model.image())
        panel.configure(image=panel.image)
        panel.pack(padx=(int(i.left/s.density), int(i.right/s.density)),
                   pady=(int(i.top/s.density), int(i.bottom/s.density)))

    def action(callback):
        def run(event=None):
            callback()
            refresh()
        return run

    def mouse(event, phase, pointer=0):
        model.contact(phase, pointer, event.x, event.y)
        refresh()

    tk.Button(bar, text="Girar", command=action(model.rotate)).pack(side="left")
    tk.Button(bar, text="Cancelar (Esc)", command=action(model.cancel)).pack(side="left")
    panel.bind("<Button-1>", lambda e: mouse(e, "down"))
    panel.bind("<B1-Motion>", lambda e: mouse(e, "move"))
    panel.bind("<ButtonRelease-1>", lambda e: mouse(e, "up"))
    panel.bind("<Button-3>", lambda e: mouse(e, "up" if 1 in model.points else "down", 1))
    root.bind("<Escape>", action(model.cancel))
    root.bind("<FocusOut>", lambda e: action(model.cancel)() if e.widget is root else None)
    refresh()
    root.mainloop()


if __name__ == "__main__":
    main()
