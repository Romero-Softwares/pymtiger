import json
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from pymtiger.mobile.build import build_android


class AndroidBuildTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(self.root)
        self.project = Path("exemplos/mobile/android")
        self.project.mkdir(parents=True)
        (self.project / "build.gradle").touch()
        self.jar = Path("platforms/android-35/android.jar")
        self.jar.parent.mkdir(parents=True)
        self.jar.touch()
        env = patch.dict(os.environ, {"ANDROID_HOME": str(self.root)}, clear=True)
        env.start()
        self.addCleanup(env.stop)
        which = patch("shutil.which", return_value="gradle")
        which.start()
        self.addCleanup(which.stop)
        runner = patch("subprocess.run")
        self.run_gradle = runner.start()
        self.addCleanup(runner.stop)
        self.run_gradle.return_value.returncode = 0

    @unittest.skipIf(sys.version_info < (3, 11), "tomllib")
    def test_default_android_profile(self):
        from pymtiger.mobile.build import _profile
        profile = Path("pyproject.toml")
        profile.write_text("""[project]
name = "Galeria"
version = "1.0"
authors = [{name = "Tiger"}]
[tool.pymtiger.android]
app = "app"
application_id = "org.tiger.app"
version_code = 1
""", encoding="utf-8")
        data = _profile(profile)
        self.assertEqual((data["min_sdk"], data["target_sdk"], data["compile_sdk"]), (24, 35, 35))
        with profile.open("a", encoding="utf-8") as stream:
            stream.write("compile_sdk = 34\n")
        self.assertEqual(_profile(profile)["target_sdk"], 34)

    @unittest.skipIf(sys.version_info < (3, 11), "tomllib")
    def test_pyproject(self):
        source = """[project]
name = "loja"
version = "2.1.3"
authors = [{name = "José & Cia", email = "privado@example.org"}]
[tool.pymtiger.android]
app = "loja"
application_id = "br.exemplo.loja"
version_code = 42
min_sdk = 26
compile_sdk = 37
target_sdk = 36
"""
        config = Path("pyproject.toml")
        config.write_text(source, "utf8")
        Path("loja.py").touch()
        with self.assertRaisesRegex(RuntimeError, "Android 37"):
            build_android("apk")
        jar = Path("platforms/android-37.0/android.jar")
        jar.parent.mkdir()
        jar.touch()
        props = jar.with_name("source.properties")
        props.write_bytes(b"AndroidVersion.ApiLevel=37.0\n")
        jar.with_name("package.xml").touch()
        Path("build-tools/34.0.0").mkdir(parents=True)
        with self.assertRaisesRegex(RuntimeError, "AAPT2 37"):
            build_android("apk")
        aapt = self.root / "build-tools/37.0.0" / ("aapt2.exe" if os.name == "nt" else "aapt2")
        aapt.parent.mkdir()
        aapt.touch()
        (self.project / "src/main/res").mkdir(parents=True)

        def inspect(command, **kwargs):
            env = kwargs["env"]
            self.assertEqual(env["ANDROID_HOME"], env["ANDROID_SDK_ROOT"])
            platform = Path(env["ANDROID_HOME"]) / "platforms/android-37"
            self.assertTrue((platform / "android.jar").is_file())
            self.assertFalse((platform / "package.xml").exists())
            self.assertEqual((platform / props.name).read_bytes(), b"AndroidVersion.ApiLevel=37\n")
            self.assertIn(f"-Pandroid.aapt2FromMavenOverride={aapt}", command)
            for flag in ("appModule=loja", "tigerId=br.exemplo.loja", "tigerCode=42",
                         "tigerVersion=2.1.3", "tigerName=loja", "tigerMinSdk=26",
                         "tigerCompileSdk=37", "tigerTargetSdk=36"):
                self.assertIn("-P" + flag, command)
            assets = next(x.split("=", 1)[1] for x in command if x.startswith("-PtigerIdentity="))
            data = (Path(assets) / "pymtiger-app.json").read_text("utf8")
            self.assertEqual(json.loads(data)["owner"], "José & Cia")
            self.assertNotIn("privado", data)
            return self.run_gradle.return_value

        self.run_gradle.side_effect = inspect
        with self.assertRaisesRegex(RuntimeError, "Artefato ausente"):
            build_android("apk")
        self.assertEqual(props.read_bytes(), b"AndroidVersion.ApiLevel=37.0\n")
        self.assertFalse(Path(self.run_gradle.call_args.kwargs["env"]["ANDROID_HOME"]).exists())
        jar.parent.rename("platforms/android-37")
        self.run_gradle.side_effect = None
        with self.assertRaisesRegex(RuntimeError, "Artefato ausente"):
            build_android("aab", offline=True)
        self.assertEqual(self.run_gradle.call_args.kwargs["env"]["ANDROID_HOME"], str(self.root))
        self.assertIn(f"-Pandroid.aapt2FromMavenOverride={aapt}", self.run_gradle.call_args.args[0])
        for field in ("target_sdk = 38", "version_code = false", 'owner = ""'):
            key = field.split()[0]
            lines = [line for line in source.splitlines() if not line.startswith(key)]
            config.write_text("\n".join(lines + [field]), "utf8")
            with self.assertRaisesRegex(ValueError, key):
                build_android("apk")

    def test_external_host(self):
        from pymtiger.mobile.dev import doctor
        host = self.root / "host separado"
        os.environ["PYMTIGER_ANDROID_HOST"] = str(host)
        with self.assertRaisesRegex(RuntimeError, "PYMTIGER_ANDROID_HOST"):
            build_android("apk")
        host.mkdir()
        (host / "build.gradle").touch()
        self.assertTrue(doctor("android")["build.gradle"])
        path = host / "build/app/outputs/apk/debug/PyMTigerMobile-debug.apk"
        path.parent.mkdir(parents=True)
        with ZipFile(path, "w") as package:
            package.writestr("AndroidManifest.xml", "demo")
        Path("demo.py").touch()
        self.assertEqual(build_android("apk", app="demo"), path)
        args = self.run_gradle.call_args.kwargs
        self.assertEqual(args["cwd"], host)
        self.assertEqual(args["env"]["PYMTIGER_APP_DIR"], str(self.root))
        self.assertTrue((Path(args["env"]["PYMTIGER_LIBRARY_DIR"]) / "mobile/build.py").is_file())

    def test_debug(self):
        path = self.project / "build/outputs/apk/debug/PyMTigerMobile-debug.apk"
        path.parent.mkdir(parents=True)
        with ZipFile(path, "w") as package:
            package.writestr("AndroidManifest.xml", "demo")
        os.environ["PYMTIGER_STORE_PASSWORD"] = "example"
        self.assertEqual(build_android("apk", offline=True), path)
        call = self.run_gradle.call_args
        self.assertEqual(call.args[0], ["gradle", "assembleDebug", "--offline"])
        self.assertNotIn("PYMTIGER_STORE_PASSWORD", call.kwargs["env"])

    def test_app_module_offline(self):
        module = Path("demo/tickets.py")
        module.parent.mkdir()
        module.touch()
        local = self.root / "build-tools/34.0.0" / ("aapt2.exe" if os.name == "nt" else "aapt2")
        local.parent.mkdir(parents=True)
        local.touch()
        path = self.project / "build/app/outputs/apk/debug/PyMTigerMobile-debug.apk"
        path.parent.mkdir(parents=True)
        with ZipFile(path, "w") as package:
            package.writestr("AndroidManifest.xml", "demo")
        self.assertEqual(build_android("apk", app="demo.tickets", offline=True), path)
        command = self.run_gradle.call_args.args[0]
        self.assertIn("-PappModule=demo.tickets", command)
        self.assertIn(f"-Pandroid.aapt2FromMavenOverride={local}", command)

    def test_invalid_app_module(self):
        for name in ("../app", "demo.py", "foo -Pcampo", "absent", ""):
            with self.assertRaisesRegex(RuntimeError, "--app"):
                build_android("apk", app=name)
        with self.assertRaisesRegex(RuntimeError, "--campo"):
            build_android("apk", app="demo", campo=True)
        self.run_gradle.assert_not_called()

    def test_campo_arm64(self):
        path = self.project / "build/campo/arm64-v8a/outputs/apk/debug/PyMTigerMobile-debug.apk"
        path.parent.mkdir(parents=True)
        with ZipFile(path, "w") as package:
            package.writestr("AndroidManifest.xml", "campo")
            package.writestr("lib/arm64-v8a/python.so",
                             b"\x7fELF\x02\x01\x01".ljust(18, b"\0") + b"\xb7\0" + bytes(44))
        self.assertEqual(build_android("apk", campo=True, abi="arm64-v8a"), path)
        command = self.run_gradle.call_args.args[0]
        self.assertIn("-Pcampo", command)
        self.assertIn("-PpymtigerAbi=arm64-v8a", command)
        with ZipFile(path, "a") as package:
            package.writestr("lib/x86_64/python.so", "mock")
        with self.assertRaisesRegex(RuntimeError, "Arquitetura"):
            build_android("apk", campo=True, abi="arm64-v8a")

    def test_mislabeled_or_truncated_library(self):
        path = self.project / "build/campo/arm64-v8a/outputs/apk/debug/PyMTigerMobile-debug.apk"
        path.parent.mkdir(parents=True)
        x86 = b"\x7fELF\x02\x01\x01".ljust(18, b"\0") + b"\x3e\0" + bytes(44)
        for header in (x86, x86[:18] + b"\xb7\0", b""):
            with self.subTest(header=header):
                with ZipFile(path, "w") as package:
                    package.writestr("AndroidManifest.xml", "campo")
                    package.writestr("lib/arm64-v8a/python.so", header)
                with self.assertRaisesRegex(RuntimeError, "python.so"):
                    build_android("apk", campo=True, abi="arm64-v8a")

    def test_invalid_abi(self):
        for kind, abi in (("apk", "../"), ("aab", "arm64-v8a")):
            with self.assertRaisesRegex(RuntimeError, "--abi"):
                build_android(kind, abi=abi)
        self.run_gradle.assert_not_called()

    def test_missing_requirements(self):
        with self.assertRaisesRegex(RuntimeError, "PYMTIGER_KEYSTORE"):
            build_android("aab", release=True)
        self.jar.unlink()
        with self.assertRaisesRegex(RuntimeError, "ANDROID_HOME"):
            build_android("apk")
        self.run_gradle.assert_not_called()

    def test_release(self):
        with TemporaryDirectory(dir=self.root.parent) as external:
            store = Path(external) / "test.jks"
            store.touch()
            os.environ.update(PYMTIGER_KEYSTORE=str(store), PYMTIGER_KEY_ALIAS="demo",
                              PYMTIGER_STORE_PASSWORD="example", PYMTIGER_KEY_PASSWORD="example")
            path = self.project / "build/outputs/bundle/release/PyMTigerMobile-release.aab"
            path.parent.mkdir(parents=True)
            with ZipFile(path, "w") as package:
                package.writestr("base/manifest/AndroidManifest.xml", "demo")
            with self.assertRaisesRegex(RuntimeError, "sem assinatura"):
                build_android("aab", release=True)
            command = self.run_gradle.call_args.args[0]
            self.assertIn("bundleRelease", command)
            self.assertNotIn("example", command)
            with ZipFile(path, "a") as package:
                package.writestr("META-INF/TEST.RSA", "mock")
            self.assertEqual(build_android("aab", release=True), path)
            self.assertIn("-verify", self.run_gradle.call_args.args[0])
            apk = self.project / "build/outputs/apk/release/PyMTigerMobile-release.apk"
            apk.parent.mkdir(parents=True)
            with ZipFile(apk, "w") as package:
                package.writestr("AndroidManifest.xml", "demo")
            from subprocess import CompletedProcess
            self.run_gradle.side_effect = [CompletedProcess([], 0), CompletedProcess([], 1)]
            with self.assertRaisesRegex(RuntimeError, "apksigner"):
                build_android("apk", release=True)
            self.assertEqual(self.run_gradle.call_args.args[0][1:], ["verify", str(apk)])

    def test_failed_build_and_missing_output(self):
        self.run_gradle.return_value.returncode = 1
        with self.assertRaisesRegex(RuntimeError, "Gradle falhou"):
            build_android("apk")
        self.run_gradle.return_value.returncode = 0
        with self.assertRaisesRegex(RuntimeError, "ausente"):
            build_android("apk")
