import json
import unittest

from pymtiger import LivePlot, ScopeTrigger, Tooltip, scope_html


class ScopeCaptureTests(unittest.TestCase):
    def setUp(self):
        self.plot = LivePlot("X", "V", -5, 5, capacity=8)

    def test_capture_across_batches(self):
        trigger = ScopeTrigger(0, before=2, after=1, hysteresis=1)
        self.plot.extend([-0.5, 1, -2, None, 2, -1, -0.1])
        self.assertIsNone(trigger.poll(self.plot))
        self.plot.push(0)
        self.assertIsNone(trigger.poll(self.plot))
        self.plot.push(4)
        bounds = trigger.poll(self.plot)
        self.assertEqual(bounds, (5, 9))
        self.plot.view.select(1, 3)
        html = scope_html(self.plot, bounds=bounds, markers=[(trigger.index, "Evento")],
                          tooltip=Tooltip("</script>", background="#abcdef"))
        self.assertEqual(html.count("</script>"), 1)
        config = json.JSONDecoder().raw_decode(html.split("const config=", 1)[1])[0]
        self.assertEqual(config["notes"], [[2, "Evento"]])
        self.assertEqual(config["tip"]["background"], "#abcdef")
        self.assertEqual(self.plot.view.bounds, (1, 3))
        self.plot.extend([1] * 5)
        with self.assertRaises(BufferError):
            trigger.poll(self.plot)
        with self.assertRaises(ValueError):
            scope_html(self.plot, bounds=bounds)

    def test_falling_and_loss(self):
        trigger = ScopeTrigger(1, edge="falling", before=0, after=0)
        self.assertIsNone(trigger.poll(self.plot))
        self.plot.extend([2] * 9)
        with self.assertRaises(BufferError):
            trigger.poll(self.plot)
        trigger.reset()
        self.plot.push(1)
        self.assertEqual(trigger.poll(self.plot), (9, 10))
        trigger.reset(self.plot)
        self.assertIsNone(trigger.poll(self.plot))
        self.plot.extend([2, 0])
        self.assertEqual(trigger.poll(self.plot), (11, 12))
        with self.assertRaises(ValueError):
            trigger.poll(LivePlot("Y", "A", 0, 5))

    def test_validation(self):
        for option in (dict(edge="both"), dict(hysteresis=-1), dict(hysteresis=float("nan"))):
            with self.assertRaises(ValueError):
                ScopeTrigger(0, before=1, after=1, **option)
        with self.assertRaises(ValueError):
            ScopeTrigger(0, before=4, after=4).poll(self.plot)
        self.plot.push(1)
        with self.assertRaises(ValueError):
            scope_html(self.plot, markers=[(1, "fora")])
        with self.assertRaises(TypeError):
            scope_html(self.plot, tooltip="dica")
