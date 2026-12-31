"""Credenciais efêmeras de laboratório com OpenSSL nativo."""
import _ssl
import ctypes as c
from contextlib import ExitStack
import hashlib
import ipaddress
import os
from pathlib import Path
import secrets
import ssl
import sys

P, I, S = c.c_void_p, c.c_int, c.c_char_p


def _linux_paths(soname):
    arch = getattr(sys.implementation, "_multiarch", "")
    if arch and arch not in (".", "..") and "/" not in arch:
        yield f"/usr/lib/{arch}/{soname}"
        yield f"/lib/{arch}/{soname}"
    for root in ("/usr/lib64", "/lib64", "/usr/lib", "/lib"):
        yield f"{root}/{soname}"


def _provider():
    legacy = ssl.OPENSSL_VERSION_INFO[:3] == (1, 1, 1)
    if not legacy and ssl.OPENSSL_VERSION_INFO[0] != 3:
        raise RuntimeError("O emissor requer Python com OpenSSL 3 ou 1.1.1")
    # Nunca procurar bibliotecas no PATH ou no diretório atual.
    module = Path(_ssl.__file__)
    if os.name == "nt":
        module = module.with_name("libcrypto-1_1.dll" if legacy else "libcrypto-3.dll")
    symbol = "EC_KEY_new_by_curve_name" if legacy else "EVP_PKEY_Q_keygen"
    candidates = [(str(module), c.DEFAULT_MODE)]
    soname = "libcrypto.so.1.1" if legacy else "libcrypto.so.3"
    if os.name == "posix" and hasattr(os, "RTLD_NOLOAD"):
        candidates.append((soname, os.RTLD_NOLOAD))
    if sys.platform == "linux":
        # Python com OpenSSL estático pode ocultar os símbolos de _ssl.
        candidates.extend((path, c.DEFAULT_MODE) for path in _linux_paths(soname))
    for name, mode in candidates:
        try:
            lib = c.CDLL(name, mode=mode)
            getattr(lib, symbol)
            getattr(lib, "X509_new")
            return lib
        except (OSError, AttributeError) as exc:
            cause = exc
    detail = (f"{soname} não carregada ou incompatível e sem provedor compatível "
              "nos diretórios do sistema" if sys.platform == "linux" else "libcrypto indisponível")
    raise RuntimeError(f"{ssl.OPENSSL_VERSION}: {detail} para emitir "
                       f"certificados ({symbol}, X509_new)") from cause


def issue(directory, ip):
    """Cria uma CA em memória e dois perfis TLS numa pasta nova e privativa."""
    ip = ipaddress.IPv4Address(ip)
    directory = Path(directory)
    lib = _provider()
    with ExitStack() as resources:
        def call(name, result, types=(), *args):
            func = lib[name]
            func.argtypes, func.restype = types, result
            value = func(*args)
            if result and (not value or result is I and value < 0):
                raise RuntimeError("Falha ao emitir certificado em " + name)
            return value

        def own(kind, ptr):
            resources.callback(call, kind + "_free", None, (P,), ptr)
            return ptr

        def pem(kind, obj):
            bio = own("BIO", call("BIO_new", P, (P,), call("BIO_s_mem", P)))
            if kind == "key":
                call("PEM_write_bio_PrivateKey", I, (P, P, P, P, I, P, P),
                     bio, obj, None, None, 0, None, None)
            else:
                call("PEM_write_bio_X509", I, (P, P), bio, obj)
            data = c.create_string_buffer(16384)
            size = call("BIO_read", I, (P, P, I), bio, data, len(data))
            if size == len(data):
                raise ValueError("PEM grande demais")
            return data.raw[:size]

        output = {}
        for role in ("ca", "host", "viewer"):
            ca = role == "ca"
            if ssl.OPENSSL_VERSION_INFO[:3] == (1, 1, 1):
                nid = call("OBJ_txt2nid", I, (S,), b"prime256v1")
                ec = own("EC_KEY", call("EC_KEY_new_by_curve_name", P, (I,), nid))
                call("EC_KEY_generate_key", I, (P,), ec)
                key = own("EVP_PKEY", call("EVP_PKEY_new", P))
                call("EVP_PKEY_set1_EC_KEY", I, (P, P), key, ec)
            else:
                key = own("EVP_PKEY", call("EVP_PKEY_Q_keygen", P, (P, S, S),
                                           None, None, b"EC", S(b"prime256v1")))
            cert = own("X509", call("X509_new", P))
            call("X509_set_version", I, (P, c.c_long), cert, 2)
            serial = call("X509_get_serialNumber", P, (P,), cert)
            call("ASN1_INTEGER_set_uint64", I, (P, c.c_uint64), serial, secrets.randbits(64) or 1)
            for field, offset in (("Before", -60), ("After", 172800 if ca else 86400)):
                stamp = call("X509_getm_not" + field, P, (P,), cert)
                call("X509_gmtime_adj", P, (P, c.c_long), stamp, offset)
            name = call("X509_get_subject_name", P, (P,), cert)
            call("X509_NAME_add_entry_by_txt", I, (P, S, I, S, I, I, I),
                 name, b"CN", 0x1001, b"Remote Lab" if ca else role.encode(), -1, -1, 0)
            if ca:
                authority, issuer, signer = cert, name, key
            call("X509_set_issuer_name", I, (P, P), cert, issuer)
            call("X509_set_pubkey", I, (P, P), cert, key)
            # X509V3_CTX inicializado pela própria biblioteca.
            ctx = (P * 32)()
            call("X509V3_set_ctx", None, (P, P, P, P, P, I), ctx, authority, cert, None, None, 0)
            extensions = {
                b"basicConstraints": b"critical,CA:TRUE" if ca else b"critical,CA:FALSE",
                b"keyUsage": b"critical,keyCertSign,cRLSign" if ca else b"critical,digitalSignature",
                b"subjectKeyIdentifier": b"hash",
            }
            if not ca:
                extensions[b"authorityKeyIdentifier"] = b"keyid:always"
                extensions[b"extendedKeyUsage"] = b"serverAuth" if role == "host" else b"clientAuth"
                if role == "host":
                    extensions[b"subjectAltName"] = f"IP:{ip}".encode()
                output[role + ".key"] = pem("key", key)
            for label, value in extensions.items():
                ext = own("X509_EXTENSION", call("X509V3_EXT_conf", P, (P, P, S, S),
                                                  None, ctx, label, value))
                call("X509_add_ext", I, (P, P, I), cert, ext, -1)
            call("X509_sign", I, (P, P, P), cert, signer, call("EVP_sha256", P))
            output[role + ".pem"] = pem("cert", cert)

    directory.mkdir(mode=0o700)
    for filename, data in output.items():
        with os.fdopen(os.open(directory / filename, os.O_CREAT | os.O_EXCL | os.O_WRONLY |
                               getattr(os, "O_BINARY", 0), 0o600), "wb") as stream:
            stream.write(data)
    return hashlib.sha256(ssl.PEM_cert_to_DER_cert(output["viewer.pem"].decode("ascii"))).hexdigest()
