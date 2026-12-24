"""Monitor de logs UTF-16 e retomada do roteiro local."""
import argparse
from datetime import datetime
from pathlib import Path
import re
import subprocess
import time

from tools.roteiro_local import PYTHON, ROOT, STATE, lock


def resume():
    with lock(STATE) as acquired:
        (STATE / "pausa").unlink(missing_ok=True)
        if not acquired:
            print("Executor já ativo.")
            return ""
        minimum = datetime.now().strftime("%Y%m%d-%H%M%S-%f")[:-3]
    process = subprocess.Popen(
        [PYTHON, "-X", "utf8", "-m", "tools.roteiro_local"], cwd=ROOT,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    print(f"Executor iniciado (PID {process.pid}).")
    return minimum


def monitor(directory, once=False, minimum=""):
    current = ""
    offset = 0
    while True:
        logs = sorted(p for p in directory.glob("*.log")
                      if re.fullmatch(r"\d{8}-\d{6}-\d{3}\.log", p.name)
                      and p.name >= max(current, minimum))
        for path in (logs if current else logs[-1:]):
            try:
                with path.open("rb") as stream:
                    if path.name != current or stream.seek(0, 2) < offset:
                        offset = 0
                    stream.seek(offset)
                    data = stream.read()
            except OSError:
                break
            if not data:
                continue
            try:
                text = data.decode("utf-16-le")
            except UnicodeDecodeError as error:
                if error.end != len(data):
                    raise
                break
            if path.name != current:
                print(f"[Roteiro] {path.name}")
            if not current:
                text = "".join(text.splitlines(keepends=True)[-40:])
            print(text.lstrip("\ufeff").replace("\r\n", "\n"), end="", flush=True)
            current = path.name
            offset += len(data)
        if once:
            return
        time.sleep(0.5)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--diretorio", "-Diretorio", type=Path, default=STATE)
    parser.add_argument("--uma-vez", "-UmaVez", action="store_true")
    parser.add_argument("--somente-monitor", "-SomenteMonitor", action="store_true")
    args = parser.parse_args()
    read_only = args.uma_vez or args.somente_monitor or args.diretorio.resolve() != STATE
    minimum = "" if read_only else resume()
    try:
        monitor(args.diretorio, args.uma_vez, minimum)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
