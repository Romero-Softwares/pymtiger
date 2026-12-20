import unittest
from unittest.mock import patch

from tools import carga_telemetria as carga


class LoadTests(unittest.TestCase):
    @unittest.skipUnless(carga.platform.python_implementation() == "CPython", "Contagem de referências")
    def test_replay_releases_svg_without_cycle_collection(self):
        import gc
        import weakref
        from pymtiger.drawing import Drawing
        from pymtiger.svg import SVG

        frame = Drawing(100, 100)
        frame.group(1, 2, Drawing(10, 10))
        enabled = gc.isenabled()
        gc.disable()
        try:
            target = SVG()
            reference = weakref.ref(target)
            frame.replay(target)
            self.assertEqual(target.parts, ['<g transform="translate(1 2)">', '</g>'])
            del target
            self.assertIsNone(reference())
        finally:
            if enabled:
                gc.enable()

    def test_svg_coordinates_keep_general_format(self):
        from pymtiger.drawing import _Polyline

        points = _Polyline([(0, -0.0), (1e-8, 1e8), (340 / 119, 123.456789)])
        expected = " ".join(f"{x:g},{y:g}" for x, y in points)
        self.assertEqual(points.svg_points, expected)

    def test_worst_overrun_separates_start_acquisition_and_svg(self):
        for late in (False, True):
            clock = [0.0]
            for i in range(10):
                start = i / 10
                end = start + (.125 if late and i == 9 else .05)
                clock.extend([start, start + .015, start + .025, end, end])
            clock.extend([1, 1])
            with patch.object(carga, "sleep"), patch.object(
                carga, "perf_counter", side_effect=clock
            ):
                result = carga.medir(1, 1)
            self.assertEqual(result["pior_atraso"], {
                "lote": 10, "excesso_ms": 25, "inicio_apos_previsto_ms": 15,
                "aquisicao_ms": 10, "svg_ms": 100,
            } if late else None)

    def test_progress_includes_final_partial_period(self):
        with patch.object(carga, "sleep"), patch("builtins.print") as report:
            carga.medir(3, progresso=2)
        first, last = report.call_args_list
        self.assertIn("progresso=66.7% restantes=1s", first.args[0])
        self.assertIn("progresso=100.0% restantes=0s", last.args[0])
        self.assertTrue(last.kwargs["flush"])

    def test_curve_preserves_gaps_and_right_alignment(self):
        from pymtiger.drawing import Drawing

        for capacity in (5, 120, 1025):
            signal = carga.Telemetry("A", "%", 0, 100, capacity=capacity, clock=lambda: 4)
            metric = carga.Metric(signal)
            for timestamp, value in enumerate((10, None, 50, 100), 1):
                self.assertTrue(signal.accept(carga.Sample(timestamp, value)))
            for left in (20, 45):
                with self.subTest(capacity=capacity, left=left):
                    frame = Drawing(360, 250)
                    metric.curve(frame, "red", 0, 100, left)
                    dot, line = frame.commands
                    self.assertEqual(dot.operation, "circle")
                    self.assertEqual(dot.args[:2], (340 - 3*(340-left)/(capacity-1), 90))
                    self.assertEqual(line.operation, "line")
                    self.assertEqual(line.args[0], ((340 - (340-left)/(capacity-1), 50), (340, 0)))

    def test_deadline_is_counted_once_at_first_overrun(self):
        for widgets in (0, 12):
            clock = [0.0]
            for i in range(10):
                start = i / 10
                # O primeiro lote começa vencido e o segundo termina
                # a aquisição tarde. O terceiro cruza o prazo no SVG.
                clock.extend([clock[-1], max(clock[-1], start, 0.11)])
                if widgets:
                    clock.extend([start + (0.12 if i < 2 else 0.05),
                                  start + (0.13 if i < 3 else 0.06)])
                clock.append(start + (0.14 if i < 3 else 0.1))
            clock.extend([clock[-1], clock[-1]])
            with self.subTest(widgets=widgets), patch.object(carga, "sleep"), patch.object(
                carga, "perf_counter", side_effect=clock
            ):
                with patch("builtins.print") as report:
                    result = carga.medir(1, widgets, progresso=1)
                report.assert_called_once()
                self.assertIn("atrasos=3 inicio=1 aquisicao=1 svg=1" if widgets else
                              "atrasos=3 inicio=1 aquisicao=2 svg=0", report.call_args.args[0])
                self.assertEqual(result["lotes_fora_do_prazo"], 3)
                self.assertEqual(result["prazo_vencido_antes_do_inicio"], 1)
                self.assertEqual(result["prazo_vencido_na_aquisicao"], 1 if widgets else 2)
                self.assertEqual(result["prazo_vencido_na_etapa_svg"], 1 if widgets else 0)

    def test_modes(self):
        for widgets in (0, 2):
            with self.subTest(widgets=widgets), patch.object(carga, "sleep"), patch.object(
                carga, "time", side_effect=[carga.time() - 1 + i / 10 for i in range(10)]
            ):
                result = carga.medir(1, widgets)
                self.assertEqual(result["aceitas"], 1000)
                self.assertEqual(result["rejeitadas"], 0)
                self.assertEqual(result["quadros_svg"], 10 if widgets else 0)
                self.assertEqual(result["media_svg_ms"] is None, not widgets)

    def test_bounds(self):
        for duration, widgets in ((0, 1), (1, -1), (1, 101)):
            with self.assertRaises(ValueError):
                carga.medir(duration, widgets)
