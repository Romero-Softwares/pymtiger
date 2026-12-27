import json
import os
import subprocess
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from wsgiref.util import setup_testing_defaults

from pymtiger.mobile.build import _branding, _profile
from pymtiger.mobile.components import search_page
from pymtiger.mobile.dev import Preview, doctor, inspect_app
from pymtiger.ui import App, Button, Page


class MobileToolsTests(unittest.TestCase):
    def test_profile(self):
        project = Path("exemplos/mobile/android")
        data = _profile("exemplos/mobile/galeria.json")
        with tempfile.TemporaryDirectory() as tmp:
            flags = _branding(project, tmp, data)
            self.assertIn("-PtigerId=org.pymtiger.galeria", flags)
            self.assertIn("#10192D", (Path(tmp) / "res/values/launch.xml").read_text())
            self.assertIn("#101D32", (project / "src/main/res/values/launch.xml").read_text())
            path = Path(tmp) / "bad.json"
            for changes in ({"application_id": "a/b"}, {"version_code": True},
                            {"icon": "../bad.jpg"}, {"name": "%PATH%"}, {"password": "secret"}):
                path.write_text(json.dumps(dict(data, **changes)))
                with self.assertRaises(ValueError):
                    _profile(path)

    def test_doctor(self):
        with patch.dict(os.environ, {}, clear=True), patch("shutil.which", return_value=None):
            checks = doctor("android", True)
            self.assertFalse(checks["gradle"])
            self.assertFalse(checks["PYMTIGER_KEYSTORE"])
            self.assertFalse(doctor("ios")["xcrun"])

    @patch("subprocess.run")
    @patch("shutil.which", side_effect=lambda name: name)
    def test_ios_doctor_outside_mac(self, which, run):
        with patch.object(sys, "platform", "win32"):
            checks = doctor("ios")
        run.assert_not_called()
        self.assertFalse(checks["SDK iphoneos"])
        self.assertFalse(checks["Xcode ativo"])

    @patch("shutil.which", side_effect=lambda name: name)
    def test_ios_doctor_sdks(self, which):
        with tempfile.TemporaryDirectory() as folder:
            outputs = [subprocess.CompletedProcess([], 0, value)
                       for value in ("Xcode 16\nBuild version 1", folder + "\n", folder)]
            with patch.object(sys, "platform", "darwin"), patch("subprocess.run", side_effect=outputs) as run:
                self.assertTrue(all(doctor("ios").values()))
            self.assertEqual([c.args[0] for c in run.call_args_list], [
                ("xcodebuild", "-version"),
                ("xcrun", "--sdk", "iphoneos", "--show-sdk-path"),
                ("xcrun", "--sdk", "iphonesimulator", "--show-sdk-path"),
            ])

    @patch("shutil.which", side_effect=lambda name: name)
    def test_ios_doctor_broken_tools(self, which):
        failures = [subprocess.CalledProcessError(1, "xcodebuild"),
                    subprocess.TimeoutExpired("xcrun", 10),
                    subprocess.CompletedProcess([], 0, "")]
        with patch.object(sys, "platform", "darwin"), patch("subprocess.run", side_effect=failures):
            checks = doctor("ios")
        self.assertFalse(checks["Xcode ativo"])
        self.assertFalse(checks["SDK iphoneos"])
        self.assertFalse(checks["SDK iphonesimulator"])

    def test_history(self):
        app = App("Demo", Page("A"), Page("B"), Page("C"))
        session = app.session()
        for command in ("p1", "p1", "p2"):
            session.submit(command, {})
        session.set_enabled(app.pages[1], False)
        self.assertTrue(session.back())
        self.assertEqual(session.index, 0)
        self.assertFalse(session.back())
        self.assertFalse(app.session().back())

    def test_search_and_observers(self):
        def rows(state, query):
            return [(s,) for s in ("azul", "verde", "verde claro") if query in s]

        app = App("Demo", search_page("Cores", ["Cor"], rows, page_size=1))
        session = app.session()
        snapshots = []
        cancel = session.observe_state(snapshots.append)
        session.submit("a0", {"query": " verde "})
        self.assertEqual(snapshots, [{"query": "verde"}])
        snapshots[0].clear()
        self.assertEqual(session.state["query"], "verde")
        session.submit("next", {"query": "verde"})
        self.assertEqual(list(session.table_page()[0]), [("verde claro",)])
        cancel()
        cancel()
        session.submit("a1", {"query": "verde"})
        self.assertEqual(session.offset, 0)
        self.assertEqual(session.values["query"], "")
        self.assertEqual(len(snapshots), 1)
        self.assertEqual(inspect_app(app)["pages"][0]["controls"][-1]["page_size"], 1)

    def test_reversible(self):
        button = Button("Salvar", lambda s, v: s.update(x=1), reversible=True)
        session = App("Demo", Page("A", actions=(button,))).session()
        changes = []
        session.observe_state(changes.append)
        session.submit("a0", {})
        session.restore_action()
        session.restore_action(redo=True)
        self.assertEqual(changes, [{"x": 1}, {}, {"x": 1}])

    def test_preview(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = Path.cwd()
            os.chdir(tmp)
            try:
                path = Path("tiger_example.py")
                code = "from pymtiger.ui import App, Page\napp = App('Demo', Page('First'))"
                path.write_text(code)
                preview = Preview(path.stem, tmp)
                env = {}
                setup_testing_defaults(env)
                path.write_text(code.replace("First", "Other"))
                statuses = []
                body = b"".join(preview(env, lambda status, headers: statuses.append(status)))
                self.assertIn(b"Other", body)
                self.assertEqual(statuses, ["200 OK"])
                path.write_text("invalid python")
                with self.assertRaises(SyntaxError):
                    preview.reload()
                self.assertEqual(preview.app.pages[0].title, "Other")
            finally:
                sys.modules.pop(path.stem, None)
                os.chdir(old)
