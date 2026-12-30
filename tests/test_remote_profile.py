import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from exemplos.remote.rede import Seletor
from pymtiger.remote.profile import RemoteProfile
from pymtiger.remote.session import State
from pymtiger.remote.windows import Monitor


@unittest.skipUnless(os.name == "nt", "DPAPI do Windows")
class ProfileTests(unittest.TestCase):
    def test_restore_offer_and_logout(self):
        with tempfile.TemporaryDirectory() as tmp, patch("exemplos.remote.rede.Account") as client:
            folder = Path(tmp)
            profile = RemoteProfile(folder)
            client.return_value.devices.return_value = {}
            panel = Seletor(folder, account_first=True, profile=profile)
            login = dict(server="https://example.org", email="pc@example.org", password="senha-de-teste")
            panel.session.submit("a0", login)
            panel.task.join(3)
            panel.refresh()
            self.assertNotIn(b"senha-de-teste", profile.path.read_bytes())
            panel.remember_device("Escritório")
            panel.session._select_page(1)
            panel.session.submit("a0", dict(panel.session.values, allow=True, direct=True, full=True))
            other = Seletor(folder, account_first=True, profile=profile)
            other.task.join(3)
            other.refresh()
            client.assert_called_with(*login.values())
            self.assertFalse(other.session.values["password"])
            self.assertTrue(other.settings["direct"])
            self.assertEqual(other.recent.names, ["Escritório"])
            with patch("exemplos.remote.rede.monitors", return_value=[Mock()]), \
                    patch("exemplos.remote.rede.Monitor", return_value=Mock(spec=Monitor)), \
                    patch("pymtiger.remote.windows.DesktopInput"):
                other.offer({}, {})
                other.task.join(3)
                self.assertIsNone(other.error)
                self.assertTrue(profile.read()["offering"])
                session = client.return_value.share.call_args.args[2]
                session.request("peer")
                self.assertEqual(session.status()[0], State.VIEW)
                session.request_control(session.status()[1])
                self.assertEqual(session.status()[0], State.CONTROL)
            other.cancel_attempt({}, {})
            self.assertFalse(profile.read()["offering"])
            other.refresh()
            other.task.join(3)
            other.refresh()
            self.assertIsNotNone(other.account)
            self.assertTrue(other.settings["direct"])
            other.connected_at -= 901
            count = client.call_count
            other.list_devices({}, {})
            other.task.join(3)
            other.refresh()
            self.assertEqual(client.call_count, count + 1)
            other.session.submit("a2", other.session.values)
            self.assertFalse(profile.path.exists())
            self.assertFalse(other.settings)
