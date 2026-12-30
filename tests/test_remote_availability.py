import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from exemplos.remote import rede
from pymtiger.remote.account import OfferRetry


class AvailabilityTests(unittest.TestCase):
    def test_backoff(self):
        retry = OfferRetry()
        cancel = Mock()
        cancel.wait.return_value = False
        delays = []
        for _ in range(8):
            self.assertTrue(retry.wait(cancel, delays.append))
        retry.ready()
        cancel.wait.return_value = True
        self.assertFalse(retry.wait(cancel, delays.append))
        self.assertEqual(delays, [2, 4, 8, 16, 32, 60, 60, 60, 2])

    def test_restore_network_loss_and_cancel(self):
        profile = Mock()
        settings = dict(allow=True, direct=True, full=False, name="PC",
                        resolution="960×540", quality="Original", fps="10")
        profile.read.return_value = dict(login=["server", "email", "pass"],
                                         settings=settings, offering=True)
        offline = threading.Event()
        client = Mock()

        def share(folder, name, session, ready, fps):
            ready("123")
            raise EOFError()

        client.share.side_effect = share
        original = OfferRetry.wait

        def wait(retry, cancel, notify):
            if client.share.called:
                offline.set()
                return original(retry, cancel, notify)
            return True

        with patch.object(rede, "Account", side_effect=[TimeoutError(), client, Mock()]), \
                patch.object(rede, "monitors", return_value=[None]), \
                patch.object(rede, "Monitor"), patch.object(rede.AccountSession, "desktop"), \
                patch.object(OfferRetry, "wait", wait):
            panel = rede.Seletor(Path("."), account_first=True, profile=profile)
            self.assertTrue(offline.wait(3))
            panel.cancel_attempt({}, {})
            panel.task.join(1)
            self.assertFalse(panel.task.is_alive())
            self.assertFalse(panel.offering)
            self.assertFalse(profile.save.call_args.kwargs["offering"])
            client.close.assert_called_once()
