import subprocess
import sys
from pathlib import Path
import textwrap
import unittest


class OptionalImportTests(unittest.TestCase):
    def test_core_plot_and_dashboard_do_not_import_optional_science_packages(self):
        script = textwrap.dedent("""
            import importlib.abc
            import sys

            blocked = {"numpy", "pandas", "scipy"}

            class RejectOptionalImports(importlib.abc.MetaPathFinder):
                def find_spec(self, fullname, path=None, target=None):
                    if fullname.partition(".")[0] in blocked:
                        raise AssertionError(f"unexpected optional import: {fullname}")
                    return None

            sys.meta_path.insert(0, RejectOptionalImports())

            from pymtiger import Dashboard, DataStream, Heatmap, LivePlot
            from pymtiger.plot_export import render_pdf, render_png

            stream = DataStream(capacity=8, max_per_frame=8).start()
            stream.push_many((1, None, 3, 4))
            plot = LivePlot("Campo", "V", 0, 10, capacity=8)
            plot.extend(stream.drain())
            heatmap = Heatmap(plot, 2, 2)

            assert heatmap.matrix() == ((1.0, None), (3.0, 4.0))
            assert "1.0" in heatmap.csv()
            assert "<svg" in Dashboard("Mapa", heatmap).svg()
            frame = heatmap.drawing()
            assert render_png(frame)[1:4] == b"PNG"
            assert render_pdf(frame).startswith(b"%PDF-")
            plot.view.select(2, 4)
            assert plot.spectrum(8) == [(0, 3.5), (4, .5)]
            assert plot.spectrum(8, rfft=lambda data: [7, -1]) == plot.spectrum(8)
        """)
        root = Path(__file__).resolve().parents[1]
        result = subprocess.run(
            [sys.executable, "-S", "-c", script],
            cwd=root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=10,
        )

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
