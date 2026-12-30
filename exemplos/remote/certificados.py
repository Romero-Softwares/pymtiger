"""Emita credenciais descartáveis em uma pasta nova fora do repositório."""
import sys

from pymtiger.remote.credentials import issue


if __name__ == "__main__":
    print("SHA-256 do visualizador", issue(*sys.argv[1:]))
