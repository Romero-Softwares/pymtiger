"""Execute na raiz com python -m exemplos.mobile.exemplo_toques."""
from pymtiger.layout import AdaptiveRow, Card
from pymtiger.mobile import MobileScreen


def main():
    zoom = 1.0
    content = AdaptiveRow(Card("Ampliação", lambda: f"{zoom:.1f}x"),
                          Card("Modo", "Simulação"))
    screen = MobileScreen("Painel móvel", content, width=1080, height=2400, density=3)
    for width, height in ((1080, 2400), (2400, 1080)):
        screen.resize(width, height)
        screen.touch("down", 0, 300, 450)
        screen.touch("down", 1, 600, 450)
        zoom *= screen.touch("move", 1, 750, 450).scale
        screen.touch("up", 1, 750, 450)
        screen.touch("up", 0, 300, 450)
        frame = screen.drawing()
        print(f"{frame.width:g} × {frame.height:g} | zoom {zoom:g}x")


if __name__ == "__main__":
    main()
