"""Instala e testa demo e Campo em um emulador dedicado. Campo grava uma ficha."""
import argparse
from pathlib import Path
import re
import subprocess


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--serial", required=True)
    parser.add_argument("--build", type=Path, default=Path("exemplos/mobile/android/build"))
    args = parser.parse_args()
    if not re.fullmatch(r"emulator-[0-9]+", args.serial):
        parser.error("Informe o serial de um emulador Android de testes.")

    def adb(*command):
        result = subprocess.run(
            ["adb", "-s", args.serial, *command], check=True, timeout=180,
            stdout=subprocess.PIPE, encoding="utf-8", errors="replace",
        )
        print(result.stdout.strip(), flush=True)
        return result.stdout.splitlines()

    for prop in ("ro.build.version.sdk", "ro.product.cpu.abi"):
        adb("shell", "getprop", prop)
    for root, package, test, expected in (
        (args.build, "demo", "PinchCheck", "PASS"),
        (args.build / "campo", "campo", "CampoCheck",
         "INSTRUMENTATION_RESULT: campo=OK monitor Python + SQLite + filtro + CSV"),
    ):
        apk = root / "outputs/apk"
        for path in ("debug/PyMTigerMobile-debug.apk",
                     "androidTest/debug/PyMTigerMobile-debug-androidTest.apk"):
            if "Success" not in adb("install", "-r", (apk / path).resolve(strict=True)):
                raise SystemExit(f"Falha ao instalar {path}")
        runner = f"org.pymtiger.{package}.test/org.pymtiger.demo.{test}"
        lines = adb("shell", "am", "instrument", "-w", runner)
        if expected not in lines or any("FAIL" in line or "crashed" in line
                                        or (line.startswith("INSTRUMENTATION_CODE:")
                                            and line != "INSTRUMENTATION_CODE: -1")
                                        for line in lines):
            raise SystemExit(f"Falha em {test}")


if __name__ == "__main__":
    main()
