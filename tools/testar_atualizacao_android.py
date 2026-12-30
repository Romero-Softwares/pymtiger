"""Teste de gesto no emulador selecionado por ANDROID_SERIAL."""
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET


def adb(*args):
    return subprocess.check_output(["adb", *args], timeout=40).decode("utf-8")


def screen(expected=None):
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        output = adb("shell", "uiautomator", "dump", "/data/local/tmp/refresh.xml")
        if "dumped to" in output:
            xml = adb("exec-out", "cat", "/data/local/tmp/refresh.xml")
            if expected is None or re.search(expected, xml):
                return xml
        time.sleep(1)
    raise RuntimeError(f"Janela Android indisponível ou sem {expected!r}")


def marker_bounds(xml):
    for node in ET.fromstring(xml).iter("node"):
        if any("Aguardando gesto" in node.get(key, "") for key in ("text", "content-desc")):
            return node.get("bounds")
    return None


def main(apk, package):
    print("API", adb("shell", "getprop", "ro.build.version.sdk").strip())
    if apk != "--installed":
        print(adb("install", "-r", apk))
    print(adb("shell", "am", "start", "-S", "-n",
              package + "/org.pymtiger.demo.AppActivity"))
    time.sleep(1)
    origin = marker_bounds(screen("Aguardando gesto"))
    if not origin:
        raise RuntimeError("Posição inicial da leitura indisponível")
    width, height = map(int, re.findall(r"(\d+)x(\d+)", adb("shell", "wm", "size"))[-1])
    x = str(width // 2)

    def swipe(start, end):
        adb("shell", "input", "swipe", x, str(int(height * start)),
            x, str(int(height * end)), "500")

    swipe(.8, .2)
    if "Aguardando gesto" in screen():
        raise RuntimeError("Lista não rolou")
    for _ in range(6):
        swipe(.25, .85)
        position = marker_bounds(screen())
        print("Posição da leitura", position, "topo", origin)
        if position == origin:
            break
    else:
        raise RuntimeError("A lista não voltou ao topo ou atualizou antes do topo")
    swipe(.25, .75)
    time.sleep(1.2)
    pattern = r"Última leitura · (\d\d:\d\d:\d\d)"
    match = re.search(pattern, screen(pattern))
    print("Atualização confirmada", match.group(1))


if __name__ == "__main__":
    main(*sys.argv[1:])
