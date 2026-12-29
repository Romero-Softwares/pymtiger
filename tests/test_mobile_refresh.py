import unittest
from threading import Event
from unittest.mock import Mock

from pymtiger.mobile.android_ui import finish_refresh, render, start_refresh
from pymtiger.ui import App, Column, Field, Page, PullToRefresh


class RefreshTest(unittest.TestCase):
    def setUp(self):
        self.page = Page("Lista", layout=Column(Field("q", "Busca")))
        self.view = Mock()
        self.view.contentWidth.return_value = 360
        self.view.value.return_value = "rascunho"

    def session(self, load):
        page = self.page.pull_to_refresh(load)
        return App("Teste", page, Page("Outra"), initial={"x": 1}).session()

    def finish(self, session):
        session._refresh_job[0].join(2)
        self.assertTrue(finish_refresh(session, self.view))

    def test_config(self):
        render(self.session(lambda: None), self.view)
        self.view.pullToRefresh.assert_called_once_with("#00A86B", 72, 160, False)
        self.assertIsNone(self.page.refresh)
        for options in (dict(color="red"), dict(threshold=0), dict(animation_ms=-1)):
            with self.assertRaises(ValueError):
                PullToRefresh(lambda: None, **options)

    def test_single_worker_and_draft(self):
        gate = Event()
        session = self.session(lambda: {"x": 2} if gate.wait(2) else {})
        self.assertTrue(start_refresh(session))
        self.assertFalse(start_refresh(session))
        self.assertFalse(finish_refresh(session, self.view))
        gate.set()
        self.finish(session)
        self.assertEqual(session.state["x"], 2)
        self.assertEqual(session.values["q"], "rascunho")

    def test_failure_and_retry(self):
        session = self.session(Mock(side_effect=[ConnectionError("privado"), {"x": 3}]))
        start_refresh(session)
        self.finish(session)
        self.assertTrue(session.error)
        self.assertNotIn("privado", session.message)
        self.assertEqual(session.state["x"], 1)
        self.assertTrue(start_refresh(session))
        self.finish(session)
        self.assertFalse(session.error)
        self.assertEqual(session.state["x"], 3)

    def test_navigation(self):
        session = self.session(lambda: {"x": 4})
        start_refresh(session)
        session.index = 1
        self.finish(session)
        self.assertEqual(session.state["x"], 1)
        self.assertFalse(start_refresh(session))
