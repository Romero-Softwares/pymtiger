import io
import os
from pathlib import Path
import plistlib
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from pymtiger.__main__ import main
from pymtiger.mobile.ios import build_ipa


class IOSBuildTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(temp.name)
        self.project = Path("Meu App.xcodeproj")
        self.project.mkdir()
        self.options = Path("ExportOptions.plist")
        self.options.write_bytes(plistlib.dumps({"method": "debugging"}))
        doctor = patch("pymtiger.mobile.ios.doctor", return_value={"SDK iphonesimulator": False})
        self.checks = doctor.start()
        self.addCleanup(doctor.stop)
        runner = patch("pymtiger.mobile.ios.subprocess.run", side_effect=self.xcode)
        self.run_xcode = runner.start()
        self.addCleanup(runner.stop)
        self.mode = "ok"

    def xcode(self, cmd, **kwargs):
        self.assertTrue(kwargs["check"])
        self.assertGreater(kwargs["timeout"], 0)
        if cmd[1] == "archive":
            self.archive = cmd[cmd.index("-archivePath") + 1]
            self.assertIn("generic/platform=iOS", cmd)
            return
        self.assertEqual(cmd[1], "-exportArchive")
        self.assertIn(self.archive, cmd)
        options = Path(cmd[cmd.index("-exportOptionsPlist") + 1])
        self.assertEqual(plistlib.loads(options.read_bytes())["destination"], "export")
        export = Path(cmd[cmd.index("-exportPath") + 1])
        export.mkdir()
        if self.mode == "missing":
            return
        path = export / "Demo.ipa"
        if self.mode == "bad":
            path.write_bytes(b"broken")
            return
        if self.mode == "multiple":
            (export / "Other.ipa").touch()
        with ZipFile(path, "w") as package:
            root = "Payload/Demo.app/"
            info = {"CFBundleIdentifier": "com.example.demo", "CFBundleExecutable": "Demo"}
            package.writestr(root + "Info.plist", plistlib.dumps(info, fmt=plistlib.FMT_BINARY))
            if self.mode != "unsigned":
                package.writestr(root + "_CodeSignature/CodeResources", b"resources")
            if self.mode != "incomplete":
                package.writestr(root + "Demo", b"binary")

    def build(self):
        return build_ipa(self.project, "Meu App", self.options)

    def test_project(self):
        path = self.build()
        self.assertEqual(list(Path("build/ios").iterdir()), [path])
        self.assertEqual(path.name, "Demo.ipa")
        self.assertIn("-project", self.run_xcode.call_args_list[0].args[0])

    def test_workspace_cli(self):
        Path("Demo.xcworkspace").mkdir()
        argv = ["pymtiger", "build", "ipa", "--project", "Demo.xcworkspace",
                "--scheme", "Demo", "--export-options", str(self.options)]
        with patch("sys.argv", argv), patch("sys.stdout", new_callable=io.StringIO) as out:
            main()
        self.assertIn("Demo.ipa", out.getvalue())
        self.assertIn("-workspace", self.run_xcode.call_args_list[0].args[0])

    def test_cli_options(self):
        for args in (["ipa"], ["apk", "--scheme", "Demo"],
                     ["ipa", "--project", str(self.project), "--scheme", "Demo",
                      "--export-options", str(self.options), "--offline"]):
            with patch("sys.argv", ["pymtiger", "build", *args]), patch("sys.stderr", io.StringIO()):
                with self.assertRaises(SystemExit) as error:
                    main()
                self.assertEqual(error.exception.code, 2)
        self.run_xcode.assert_not_called()

    def test_invalid_export_preserves_previous(self):
        path = self.build()
        original = path.read_bytes()
        for self.mode in ("missing", "multiple", "bad", "unsigned", "incomplete"):
            with self.subTest(mode=self.mode), self.assertRaises(RuntimeError):
                self.build()
            self.assertEqual(path.read_bytes(), original)

    def test_no_upload_or_invalid_plist(self):
        for data in (b"invalid", plistlib.dumps([]), plistlib.dumps({"destination": "upload"})):
            self.options.write_bytes(data)
            with self.assertRaises(ValueError):
                self.build()
        self.run_xcode.assert_not_called()

    def test_device_sdk_required(self):
        self.checks.return_value = {"SDK iphoneos": False}
        with self.assertRaisesRegex(RuntimeError, "iphoneos"):
            self.build()
        self.run_xcode.assert_not_called()

    def test_archive_failure_stops_export(self):
        for error in (subprocess.TimeoutExpired("archive", 1800),
                      subprocess.CalledProcessError(65, "archive")):
            self.run_xcode.reset_mock()
            self.run_xcode.side_effect = error
            with self.assertRaisesRegex(RuntimeError, "archive"):
                self.build()
            self.run_xcode.assert_called_once()
