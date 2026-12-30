"""Integração opcional no ambiente FastAPI já usado pelo servidor Merotec."""
import os
from pathlib import Path
import socket
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

import test_remote_account

try:
    import uvicorn
    from fastapi import FastAPI
    from server.pymtiger_remote_api import install_pymtiger_remote_api
except ModuleNotFoundError as exc:
    if exc.name not in ("fastapi", "uvicorn"):
        raise
    uvicorn = None


@unittest.skipUnless(uvicorn, "Requer ambiente do servidor")
class RoutesTests(unittest.TestCase):
    def test_remote_env_without_central(self):
        from server import pymtiger_remote_api as api
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ):
            root = Path(folder)
            os.environ.pop("PYMTIGER_REMOTE_ENABLED", None)
            os.environ["PYMTIGER_REMOTE_REGISTER"] = "0"
            (root / ".env").write_text(
                "PYMTIGER_REMOTE_ENABLED=1\nPYMTIGER_REMOTE_REGISTER=1\n", encoding="utf-8-sig")
            with patch.object(api, "__file__", str(root / "api.py")):
                app = FastAPI()
                install_pymtiger_remote_api(app)
                self.assertEqual(api._remote_flags(), (True, False))
                self.assertEqual(app.routes[-2].endpoint().status_code, 200)
                self.assertNotIn("PYMTIGER_REMOTE_ENABLED", os.environ)

    def test_rejection_reasons(self):
        import asyncio
        from fastapi import WebSocket
        from unittest.mock import AsyncMock
        with tempfile.TemporaryDirectory() as folder, patch.dict(
                os.environ, PYMTIGER_REMOTE_ENABLED="0", PYMTIGER_REMOTE_REGISTER="0"):
            for reason, enabled, scheme, headers in (
                ("desativado", False, "wss", []),
                ("WSS ausente", True, "ws", [(b"x-forwarded-proto", b"https")]),
                ("Origin presente", True, "wss", [(b"origin", b"https://example.org")]),
                ("limite de conex", True, "wss", []),
            ):
                with self.subTest(reason=reason):
                    app = FastAPI()
                    install_pymtiger_remote_api(app, Path(folder) / "test.db" if enabled else None)
                    send = AsyncMock()
                    ws = WebSocket({"type": "websocket", "scheme": scheme, "headers": headers},
                                   AsyncMock(), send)
                    with patch("threading.BoundedSemaphore.acquire", return_value=False), \
                            self.assertLogs("server.pymtiger_remote_api", "WARNING") as logs:
                        asyncio.run(app.routes[-1].endpoint(ws))
                    self.assertIn(reason, logs.output[0])
                    self.assertEqual(send.await_args.args[0]["code"], 1008)

    def test_preserves_existing_remote_api(self):
        app = FastAPI()
        app.get("/api/remote/health")(lambda: {"legacy": True})
        app.websocket("/api/remote/ws")(lambda: None)
        before = list(app.routes)
        with patch.dict(os.environ, PYMTIGER_REMOTE_ENABLED="0"):
            install_pymtiger_remote_api(app)
        self.assertEqual(app.routes[:len(before)], before)
        self.assertEqual({r.path for r in app.routes[len(before):]},
                         {"/api/pymtiger/remote/health", "/api/pymtiger/remote/ws"})

    def test_preserves_conflicting_pymtiger_endpoint(self):
        app = FastAPI()
        app.get("/api/pymtiger/remote/health")(lambda: {"legacy": True})
        before = list(app.routes)
        with self.assertLogs("server.pymtiger_remote_api", level="WARNING"):
            install_pymtiger_remote_api(app)
        self.assertEqual(app.routes, before)

    def test_existing_routes(self):
        import runpy
        from types import ModuleType
        legacy = ModuleType("server.remote_control_endpoint")
        legacy.install_remote_control_api = lambda app: app.get("/legacy-test")(lambda: {})
        with patch.dict("sys.modules", {legacy.__name__: legacy}), \
                patch("server.central_api.install_central_api"), patch("server.sync_api.initialize_database"), \
                patch.dict(os.environ, PYMTIGER_REMOTE_ENABLED="0"):
            app = runpy.run_module("server.routes")["app"]
        routes = {route.path: route for route in app.routes}
        self.assertTrue({"/ws", "/api/sync/health", "/api/releases/mtchart/latest",
                         "/legacy-test", "/pymtiger", "/api/pymtiger/modulos",
                         "/api/pymtiger/remote/ws", "/api/pymtiger/remote/health"} <= routes.keys())
        self.assertIn("/api/pymtiger/remote/health", app.openapi()["paths"])
        self.assertEqual(routes["/api/pymtiger/remote/health"].endpoint().status_code, 503)


@unittest.skipUnless(uvicorn, "Executar no Python do servidor com FastAPI e Uvicorn")
class MerotecTests(test_remote_account.AccountTests):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        folder = self.root / "server"
        test_remote_account.issue(folder, "127.0.0.1")
        self.ca = folder / "ca.pem"
        app = FastAPI()
        enabled = self._testMethodName != "test_registration_closed"
        with patch.dict(os.environ, PYMTIGER_REMOTE_REGISTER=str(int(enabled))):
            install_pymtiger_remote_api(app, self.root / "remote.db")
        listener = socket.create_server(("127.0.0.1", 0))
        self.addCleanup(listener.close)
        self.address = "https://127.0.0.1:%d" % listener.getsockname()[1]
        config = uvicorn.Config(app, ssl_certfile=str(folder / "host.pem"),
                                ssl_keyfile=str(folder / "host.key"), log_level="error",
                                ws_ping_interval=1)
        server = uvicorn.Server(config)
        thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 6)
        self.addCleanup(setattr, server, "should_exit", True)
        for _ in range(200):
            if server.started:
                return
            time.sleep(.02)
        self.fail("Uvicorn não iniciou")

    def test_registration_closed(self):
        with self.assertRaisesRegex(PermissionError, "Cadastro fechado"):
            self.client(register=True)

    def test_health(self):
        import json
        import ssl
        from urllib.request import urlopen
        with urlopen(self.address + "/api/pymtiger/remote/health", timeout=5,
                     context=ssl.create_default_context(cafile=self.ca)) as response:
            self.assertEqual(json.load(response), {"ok": True, "registration": True})
