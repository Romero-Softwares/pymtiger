import os
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from exemplos.remote import medir
from pymtiger.remote import credentials


class CompatibilityTests(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "linux" and hasattr(os, "RTLD_NOLOAD"),
                         "Linux com RTLD_NOLOAD")
    def test_linux_system_library_issues_certificates_without_preload(self):
        load = credentials.c.CDLL

        def hidden_symbols(name, mode):
            if name == credentials._ssl.__file__:
                return object()
            if mode == os.RTLD_NOLOAD:
                raise OSError("not loaded")
            self.assertTrue(Path(name).is_absolute())
            return load(name, mode=mode)

        with TemporaryDirectory() as tmp, patch.object(credentials.c, "CDLL", hidden_symbols):
            path = Path(tmp) / "tls"
            fingerprint = credentials.issue(path, "127.0.0.1")
            self.assertTrue((path / "host.pem").is_file())
            medir.cycle(path, fingerprint, samples=2)

    def test_linux_no_system_provider(self):
        with patch.object(sys, "platform", "linux"), \
                patch.object(credentials.c, "CDLL", side_effect=OSError("missing")):
            with self.assertRaisesRegex(RuntimeError, "diretórios do sistema"):
                credentials._provider()

    def test_worker_error_aborts_measurement(self):
        with patch.object(medir.RemoteHost, "run", side_effect=ValueError("Cabeçalho inválido")):
            with self.assertRaisesRegex(ValueError, "Cabeçalho inválido"):
                medir.cycle(Path("."), "0" * 64)

    def test_loaded_crypto(self):
        posix = SimpleNamespace(name="posix", RTLD_NOLOAD=4)
        for version, symbol, soname in (
            ((3, 5, 10), "EVP_PKEY_Q_keygen", "libcrypto.so.3"),
            ((1, 1, 1), "EC_KEY_new_by_curve_name", "libcrypto.so.1.1"),
        ):
            library = SimpleNamespace(X509_new=True, **{symbol: True})
            with self.subTest(version=version), patch.object(credentials, "os", posix), \
                    patch.object(credentials.ssl, "OPENSSL_VERSION_INFO", version), \
                    patch.object(credentials.c, "CDLL", side_effect=[object(), library]) as load:
                self.assertIs(credentials._provider(), library)
                load.assert_called_with(soname, mode=posix.RTLD_NOLOAD)

    def test_missing_crypto(self):
        with patch.object(credentials.c, "CDLL", side_effect=OSError("missing")):
            with self.assertRaisesRegex(RuntimeError, "libcrypto"):
                credentials._provider()

    def test_frames_with_interleaved_messages(self):
        sink = medir.TimedSink(3)
        with patch.object(medir, "monotonic", side_effect=[0, .05, .1]):
            for sequence in (3, 5, 7, 11):
                sink.show(sequence, object())
        self.assertEqual(sink.fps(), 20)
        with self.assertRaises(ValueError):
            medir.TimedSink(1)
