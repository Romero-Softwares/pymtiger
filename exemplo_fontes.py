"""Galeria de títulos. Use o argumento web para abrir no navegador."""
import sys

from pymtiger.ui import App, Column, DARK, DisplayText, Page


app = App("PyMTiger", Page("Tipografia", layout=Column(
    DisplayText("PyMTiger", size=68, depth=7, color="#77eaff", side="#1570ae"),
    DisplayText("Ideias em movimento", style="script", size=30, color="#ffe09a"),
    DisplayText("Estúdio Aurora", style="classic", size=45, depth=4,
                color="#ffbd99", side="#aa4355"),
    DisplayText("SISTEMA ONLINE", style="tech", size=32, color="#70f5bd"),
)), theme=DARK)


if __name__ == "__main__":
    app.run(sys.argv[1] if len(sys.argv) > 1 else "desktop")
