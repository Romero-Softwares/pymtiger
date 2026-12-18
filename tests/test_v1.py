import asyncio
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, AsyncMock, patch

from pymtiger import Sample, Signal, Metric
from pymtiger import insights, connectors, studio
from pymtiger.offline import tween
from pymtiger.wayland_direct import Keyboard


class ReleaseTests(TestCase):
    def test_analysis(self):
        samples = [Sample(i, i * 2, "a") for i in range(10)] + [Sample(10, None, "a", "bad")]
        self.assertEqual(insights.forecast(samples, 11), 22)
        self.assertAlmostEqual(insights.correlate(samples, samples[:-2]), 1)
        self.assertEqual(list(insights.filter_signal([2, 4], .5)), [2, 3])
        self.assertEqual(list(insights.filter_signal([2, 4], .5, highpass=True)), [0, 1])
        self.assertEqual(insights.report(samples)[1], ("a", 11, 10, 0, 9, 18))
        self.assertEqual(tween((1, 2), (3, 4), .5), (2, 3))

    def test_protocols(self):
        inbox = Mock()
        client = Mock()
        client.is_connected.return_value = False
        client.subscribe.return_value = (0, 3)
        connectors.mqtt(client, "a", inbox)
        client.on_connect(client, None, None, 0)
        client.subscribe.assert_called_once_with("a", 1)
        sample = Sample(10, 1, "a")
        raw = json.dumps(vars(sample)).encode()
        receive = client.message_callback_add.call_args.args[1]
        receive(client, None, Mock(payload=raw))
        inbox.put.assert_called_once_with(sample)

        async def stream():
            yield raw

        asyncio.run(connectors.websocket(stream(), inbox))
        self.assertEqual(inbox.put.call_count, 2)
        response = client.read_holding_registers.return_value
        response.isError.return_value = False
        response.registers = [42]
        self.assertAlmostEqual(connectors.modbus(client, "a", 1, scale=.1).value, 4.2)
        response.isError.return_value = True
        with self.assertRaises(OSError):
            connectors.modbus(client, "a", 1)
        client.get_node.return_value.read_value = AsyncMock(return_value=12)
        self.assertEqual(asyncio.run(connectors.opcua(client, "a", "ns=2;i=1")).value, 12)
        with patch.object(connectors, "urlopen") as http:
            http.return_value.__enter__.return_value.read.return_value = raw
            self.assertEqual(connectors.rest("http://localhost"), sample)
            connectors.rest("http://localhost", sample)
            self.assertEqual(json.loads(http.call_args.args[0].data), vars(sample))

    @patch.dict(os.environ, SMTP_HOST="localhost", SMTP_USER="user@example.org",
                SMTP_PASSWORD="test", TELEGRAM_TOKEN="test", TELEGRAM_CHAT_ID="42")
    def test_notifications(self):
        with patch.object(connectors, "SMTP_SSL") as smtp:
            connectors.email("Teste", "OK", "dest@example.org")
            smtp.return_value.__enter__.return_value.send_message.assert_called_once()
        with patch.object(connectors, "rest", return_value={"ok": True}) as post:
            connectors.telegram("OK")
            self.assertEqual(post.call_args.args[1]["chat_id"], "42")

    def test_editor(self):
        app = studio.Studio()
        signals = {"sensor": Signal("Nível", "%", 0, 100)}
        with TemporaryDirectory() as root:
            page = Path(root) / "index.html"
            app.editor(page, signals)
            self.assertIn("data-img", page.read_text("utf8"))
            layout = Path(root) / "layout.json"
            layout.write_text(json.dumps(dict(title="Test", columns=1, items=[["Custom", "sensor"]])))
            plugin = Mock()
            plugin.load.return_value = Metric
            with patch.object(studio, "entry_points", return_value=[plugin]):
                app.enable("Custom")
            self.assertIn("<svg", app.dashboard(layout, signals).svg())
            app.disable("Custom")
            with self.assertRaises(KeyError):
                app.dashboard(layout, signals)

    def test_repeat(self):
        keyboard = Keyboard.__new__(Keyboard)
        keyboard.state = None
        view = Mock()
        keyboard.event(view, 5, (20, 500))
        keyboard.held = (30, "a", False)
        keyboard.deadline = 0
        self.assertAlmostEqual(keyboard.repeat(view, .2), .05)
        view.key.assert_called_once_with("a", False)
        keyboard.event(view, 3, (0, 0, 30, 0))
        self.assertIsNone(keyboard.held)

    def test_failure(self):
        with self.assertLogs("pymtiger", level="ERROR"), self.assertRaises(studio.TigerError) as caught:
            studio.run(int, "abc")
        self.assertIsInstance(caught.exception.__cause__, ValueError)
