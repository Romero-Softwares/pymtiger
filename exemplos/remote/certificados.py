"""Emita credenciais descartáveis em uma pasta nova fora do repositório."""
import hashlib
import ipaddress
import os
from pathlib import Path
import shutil
import ssl
import subprocess
import sys


def openssl():
    binary = shutil.which("openssl")
    if not binary and shutil.which("git"):
        path = Path(shutil.which("git")).resolve().parents[1] / "usr/bin/openssl.exe"
        if path.exists():
            binary = str(path)
    return binary


def issue(directory, ip):
    ip = ipaddress.IPv4Address(ip)
    binary = openssl()
    if not binary:
        raise RuntimeError("Instale OpenSSL 3 para emitir certificados")
    directory = Path(directory)
    directory.mkdir(mode=0o700, exist_ok=False)

    def run(*args):
        subprocess.run([binary, *args], cwd=directory, check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=30)

    run("req", "-new", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256",
        "-nodes", "-days", "2", "-subj", "/CN=Remote Lab", "-keyout", "ca.key",
        "-out", "ca.pem", "-addext", "basicConstraints=critical,CA:TRUE",
        "-addext", "keyUsage=critical,keyCertSign,cRLSign",
        "-addext", "subjectKeyIdentifier=hash")
    for role, usage in (("host", "serverAuth"), ("viewer", "clientAuth")):
        run("req", "-new", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256",
            "-nodes", "-subj", "/CN=" + role, "-out", role + ".csr", "-keyout", role + ".key")
        ext = ("basicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature\n"
               "subjectKeyIdentifier=hash\nauthorityKeyIdentifier=keyid:always\n"
               f"extendedKeyUsage={usage}\n")
        if role == "host":
            ext += f"subjectAltName=IP:{ip}\n"
        (directory / "ext.cnf").write_text(ext, encoding="ascii")
        run("x509", "-req", "-in", role + ".csr", "-CA", "ca.pem", "-CAkey", "ca.key",
            "-CAcreateserial", "-days", "1", "-extfile", "ext.cnf", "-out", role + ".pem")
        os.chmod(directory / (role + ".key"), 0o600)
    (directory / "ca.key").unlink()
    cert = ssl.PEM_cert_to_DER_cert((directory / "viewer.pem").read_text("ascii"))
    return hashlib.sha256(cert).hexdigest()


if __name__ == "__main__":
    print("SHA-256 do visualizador", issue(*sys.argv[1:]))
