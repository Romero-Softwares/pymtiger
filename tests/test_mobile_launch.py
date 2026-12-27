from pathlib import Path
import unittest
from xml.etree import ElementTree


class AndroidLaunchTest(unittest.TestCase):
    def test_launcher_resources(self):
        root = Path(__file__).resolve().parents[1] / "exemplos/mobile/android/src"
        android = "{http://schemas.android.com/apk/res/android}"
        for variant in ("main", "app", "campo"):
            with self.subTest(variant=variant):
                app = ElementTree.parse(root / variant / "AndroidManifest.xml").find("application")
                launcher = next(activity for activity in app.findall("activity")
                                if activity.find("intent-filter/category") is not None)
                campo = variant == "campo"
                icon = "@drawable/campo" if campo else "@mipmap/ic_launcher"
                self.assertEqual(app.get(android + "icon"), icon)
                theme = "CampoLaunch" if campo else "TigerLaunch"
                self.assertEqual(launcher.get(android + "theme"), "@style/" + theme)
                res = root / ("campo" if campo else "main") / "res"
                for folder in ("values", "values-v31"):
                    styles = ElementTree.parse(res / folder / "launch.xml")
                    self.assertIsNotNone(styles.find(f"style[@name='{theme}']"))
        for folder in ("mipmap-anydpi", "mipmap-anydpi-v26"):
            self.assertTrue((root / "main/res" / folder / "ic_launcher.xml").is_file())
