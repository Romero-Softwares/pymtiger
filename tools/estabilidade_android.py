"""Instala apenas as variantes de estabilidade e registra a instrumentação."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
from statistics import median
import subprocess
import time
import zipfile

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "exemplos/mobile/android/build"


def analyze(output, batches=5):
    rows = [dict((key, int(value)) for key, value in re.findall(r"(\w+)=(\d+)", line))
            for line in output.splitlines() if line.startswith("batch=")]
    errors = []
    if output.strip().splitlines()[-1:] != ["INSTRUMENTATION_CODE: -1"]:
        errors.append("Falha da instrumentação")
    if ([row.get("batch") for row in rows] != list(range(batches + 1))
            or any(not {"cycles", "refs", "native", "java", "gc"} <= row.keys()
                   for row in rows)):
        return rows, errors + ["Medições incompletas"]
    if any(row["refs"] or row["cycles"] != 400 for row in rows):
        errors.append("Referências pendentes ou lote incompleto")
    if any(b["gc"] <= a["gc"] for a, b in zip(rows, rows[1:])):
        errors.append("Coleta de lixo não confirmada entre lotes")
    for heap in ("native", "java"):
        samples = [row[heap] for row in rows[1:]]
        if (samples[-1] - samples[0] > 1024 * 1024
                and all(b > a for a, b in zip(samples, samples[1:]))):
            errors.append(f"Crescimento persistente em {heap} acima de 1 MiB")
        elif batches >= 15:
            # Compare five windows to tolerate temporary dips between collections.
            levels = [median(samples[i * batches // 5:(i + 1) * batches // 5])
                      for i in range(5)]
            if (levels[-1] - levels[0] > 1024 * 1024
                    and all(b > a for a, b in zip(levels, levels[1:]))):
                errors.append(f"Crescimento das medianas em {heap} acima de 1 MiB")
    return rows, errors


def device_info(run):
    def prop(name):
        return run("shell", "getprop", name)

    return {
        "api": int(prop("ro.build.version.sdk")),
        "release": prop("ro.build.version.release"),
        "abi": prop("ro.product.cpu.abi"),
        "manufacturer": prop("ro.product.manufacturer"),
        "model": prop("ro.product.model"),
        "page_size": int(run("shell", "getconf", "PAGE_SIZE")),
    }


def check_device(device, api, page_size):
    for key, expected in (("api", api), ("page_size", page_size)):
        if expected is not None and device[key] != expected:
            raise RuntimeError(f"{key}: esperado {expected}, encontrado {device[key]}")


def validate(args):
    sdk = os.getenv("ANDROID_HOME") or os.getenv("ANDROID_SDK_ROOT")
    adb = shutil.which("adb") or str(Path(sdk or ".") / "platform-tools/adb")
    target = [adb] + (["-s", args.serial] if args.serial else [])

    def run(*cmd):
        proc = subprocess.run(target + list(cmd), capture_output=True, text=True,
                              encoding="utf-8", errors="replace",
                              timeout=240 + 10 * args.batches if cmd[:2] == ("shell", "am") else 240)
        if proc.returncode:
            raise RuntimeError(proc.stderr + proc.stdout)
        return proc.stdout.strip()

    report = ROOT / "build/estabilidade"
    report.mkdir(parents=True, exist_ok=True)
    failed = False
    for app, runner in (("demo", "PinchCheck"), ("campo", "CampoCheck")):
        folder = args.build / ("campo" if app == "campo" else "") / "stability/outputs/apk"
        pkg = f"org.pymtiger.{app}.stability"
        data = {"package": pkg, "measurement_batches": args.batches, "errors": []}
        try:
            data["device"] = device_info(run)
            check_device(data["device"], args.expect_api, args.expect_page_size)
            apk = folder / "debug/PyMTigerMobile-debug.apk"
            with zipfile.ZipFile(apk) as archive:
                for abi in ("arm64-v8a", "x86_64"):
                    for entry in (f"assets/{abi}.zip", f"lib/{abi}/libtiger.so",
                                  f"lib/{abi}/libpython3.14.so"):
                        archive.getinfo(entry)
            for path in (apk, folder / "androidTest/debug/PyMTigerMobile-debug-androidTest.apk"):
                if "Success" not in run("install", "-r", str(path)).splitlines():
                    raise RuntimeError(f"Falha ao instalar {path.name}")
            cycles = args.cameras if app == "demo" else 0
            if cycles:
                run("shell", "pm", "grant", pkg, "android.permission.CAMERA")
            output = run("shell", "am", "instrument", "-w", "-r", "-e", "cameras",
                         str(cycles), "-e", "batches", str(args.batches),
                         f"{pkg}.test/org.pymtiger.demo.{runner}")
            data["output"] = output
            data["batches"], data["errors"] = analyze(output, args.batches)
            expected = "stream=PASS" if app == "demo" else "campo=OK monitor Python"
            if expected not in output or (cycles and f"cameras={cycles} " not in output):
                data["errors"].append("Resultado funcional ausente")
            print(output, flush=True)
        except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired, KeyError, zipfile.BadZipFile) as exc:
            data["errors"].append(str(exc))
        path = report / f"{app}-{time.time_ns()}.json"
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        print(path.relative_to(ROOT), data["errors"], flush=True)
        failed |= bool(data["errors"])
    return int(failed)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--serial", help="Identificador do dispositivo no adb")
    parser.add_argument("--expect-api", type=int, help="Exigir esta API antes de instalar")
    parser.add_argument("--expect-page-size", type=int, help="Exigir páginas deste tamanho em bytes")
    parser.add_argument("--build", type=Path, default=BUILD)
    parser.add_argument("--batches", type=int, default=5,
                        help="Lotes de medição por aplicativo (5 a 500), além do aquecimento")
    parser.add_argument("--cameras", type=int, default=0, help="Ciclos de câmera no painel")
    options = parser.parse_args()
    if not 5 <= options.batches <= 500:
        parser.error("--batches deve estar entre 5 e 500")
    if options.cameras < 0:
        parser.error("--cameras deve ser não negativo")
    raise SystemExit(validate(options))
