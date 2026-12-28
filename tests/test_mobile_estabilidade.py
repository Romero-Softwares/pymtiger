import unittest

from tools.estabilidade_android import analyze, check_device, device_info


class StabilityTest(unittest.TestCase):
    def test_device_metadata(self):
        values = {"ro.build.version.sdk": "37", "ro.build.version.release": "17",
                  "ro.product.cpu.abi": "x86_64", "ro.product.manufacturer": "Google",
                  "ro.product.model": "Test", "PAGE_SIZE": "16384"}
        device = device_info(lambda shell, cmd, key: values[key])
        self.assertEqual(device["abi"], "x86_64")
        check_device(device, 37, 16384)
        check_device(device, None, None)

    def test_rejects_wrong_environment(self):
        for api, size in ((34, None), (None, 4096)):
            with self.subTest(api=api, size=size), self.assertRaises(RuntimeError):
                check_device({"api": 37, "page_size": 16384}, api, size)

    def report(self, growth=0, refs=0, gc=1):
        lines = [
            f"batch={i} cycles=400 refs={refs} native={i * growth} java=2000 gc={gc * i}"
            for i in range(6)
        ]
        return "\n".join(lines + ["INSTRUMENTATION_CODE: -1"])

    def test_complete_run(self):
        rows, errors = analyze(self.report())
        self.assertEqual(errors, [])
        self.assertEqual(sum(row["cycles"] for row in rows), 2400)

    def test_detects_growth_and_missing_gc(self):
        _, errors = analyze(self.report(growth=300000, refs=1, gc=0))
        self.assertEqual(len(errors), 3)

    def test_incomplete_or_failed_instrumentation(self):
        for text in ("INSTRUMENTATION_CODE: -1", self.report().replace("-1", "0"), ""):
            with self.subTest(text=text):
                self.assertTrue(analyze(text)[1])

    def test_extended_run_requires_all_batches_and_exact_exit_code(self):
        self.assertTrue(analyze(self.report(), 30)[1])
        self.assertTrue(analyze(self.report().replace("-1", "-10"))[1])

    def test_extended_run_with_temporary_dips(self):
        for growth in (0, 400000):
            with self.subTest(growth=growth):
                lines = ["batch=0 cycles=400 refs=0 native=9000000 java=2000 gc=0"]
                for i in range(16):
                    size = 2000000 + (i // 3) * growth + (i % 2) * 50000
                    lines.append(f"batch={i+1} cycles=400 refs=0 native={size} java=2000 gc={i+1}")
                lines.append("INSTRUMENTATION_CODE: -1")
                rows, errors = analyze("\n".join(lines), 16)
                self.assertEqual(len(rows), 17)
                self.assertEqual(len(errors), int(bool(growth)))
                if growth:
                    self.assertIn("medianas em native", errors[0])
