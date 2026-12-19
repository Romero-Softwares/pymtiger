import json
import socket
import struct
import unittest
from unittest.mock import Mock, patch

from pymtiger import LivePlot
from pymtiger.scope import scope_html
from pymtiger.wayland_direct import Wire


class ScopeTests(unittest.TestCase):
    def test_snapshot(self):
        a = LivePlot("</script>", "V", -1, 1, capacity=4)
        b = LivePlot("B", "V", -1, 1)
        a.extend([0, 1, None, -1, 0, 1])
        b.extend([1] * 5)
        b.view.select(1, 6)
        html = scope_html(a, b)
        self.assertEqual(html.count("</script>"), 1)
        start, channels = json.JSONDecoder().raw_decode(html.split("const [origin,channels]=")[1])[0]
        self.assertEqual(start, 2)
        self.assertEqual(channels[0]["values"], [None, -1, 0])
        self.assertEqual(channels[1]["values"], [1] * 3)
        self.assertEqual(b.view.bounds, (1, 6))

    def test_empty(self):
        with self.assertRaises(ValueError):
            scope_html()
        with self.assertRaises(ValueError):
            scope_html(LivePlot("A", "V", -1, 1))

    def test_wayland_delete_id(self):
        sock = Mock()
        wire = Wire(sock)
        target = wire.allocate()
        packet = struct.pack("=III", 1, (12 << 16) | 1, target)
        sock.recvmsg.return_value = (packet * 2, [], 0, None)
        with patch.object(socket, "CMSG_SPACE", return_value=256, create=True), \
                patch.object(socket, "MSG_CTRUNC", 8, create=True):
            with self.assertRaises(ValueError):
                list(wire.events())
        self.assertEqual(wire.allocate(), target)
        self.assertNotEqual(wire.allocate(), target)
