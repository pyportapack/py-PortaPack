# -*- coding: utf-8 -*-
# Parte di py-PortaPack (GPL v3 o successiva): menu di ricerca della tray (2.0b1).
"""Test del menu di ricerca del clic destro e dei clic sulla tray (offscreen)."""

import os
import shutil
import tempfile
import unittest

try:
    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtWidgets import QApplication, QSystemTrayIcon
except ImportError:                     # pragma: no cover
    QApplication = None

from py_portapack.model import MenuItem, MenuNode
from py_portapack.model.options import ACTION_CLICK_SHOW_MENU

HERE = os.path.dirname(os.path.abspath(__file__))


def _item(text, hidden=False):
    it = MenuItem(text)
    it.link = 'C:\\' + text + '.exe'
    it.hide_software_menu = hidden
    return it


@unittest.skipIf(QApplication is None, 'PySide6 non installato')
class TestMatchAndFit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_match_flat_case_insensitive(self):
        from py_portapack.ui.tray_search import match_items
        root = MenuNode('root')
        net, gfx = MenuNode('Internet'), MenuNode('Grafica')
        fx, zen, gimp = _item('py-Firefox'), _item('py-Zen'), _item('py-Gimp')
        net.add(fx)
        net.add(zen)
        gfx.add(gimp)
        gfx.add(_item('py-Nascosto', hidden=True))
        root.add(net)
        root.add(gfx)
        self.assertEqual(match_items(root, 'FIRE'), [fx])
        self.assertEqual(match_items(root, 'py-'), [fx, zen, gimp])   # senza categorie
        self.assertEqual(match_items(root, 'nascosto'), [])
        self.assertEqual(match_items(root, '   '), [])

    def test_fit_text_elides_only_when_needed(self):
        from PySide6.QtGui import QFontMetrics
        from PySide6.QtWidgets import QLabel
        from py_portapack.ui.tray_search import fit_text
        fm = QFontMetrics(QLabel().font())
        self.assertEqual(fit_text('Breve', fm, 500), 'Breve')
        long = 'Programma con un nome lunghissimo ' * 5
        short = fit_text(long, fm, 120)
        self.assertNotEqual(short, long)
        self.assertLessEqual(fm.horizontalAdvance(short), 120)

    def test_max_width_is_20_percent(self):
        from PySide6.QtGui import QGuiApplication
        from py_portapack.ui.tray_search import MIN_WIDTH, max_menu_width
        w = QGuiApplication.primaryScreen().availableGeometry().width()
        self.assertEqual(max_menu_width(), max(MIN_WIDTH, int(w * 0.2)))


@unittest.skipIf(QApplication is None, 'PySide6 non installato')
class TestTrayClicks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        from py_portapack.app import build_context
        from py_portapack.ui.main_window import MainWindow
        self.tmp = tempfile.mkdtemp()
        user = os.path.join(self.tmp, 'winPenPack', 'User', 'winpenpack_launcher')
        os.makedirs(user)
        shutil.copy(os.path.join(HERE, 'data', 'winpenpack_it.xml'), user)
        self.calls = []
        self.ctx = build_context(self.tmp, True, lambda t: 'it')
        self.ctx.shell.executor = lambda *a: (self.calls.append(a), True)[1]
        self.win = MainWindow(self.ctx)

    def tearDown(self):
        self.win.quitting = True
        self.win.tray_search.close()
        self.win.tray.hide()
        self.win.deleteLater()
        self.app.processEvents()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_no_context_menu_right_click_opens_search(self):
        self.assertIsNone(self.win.tray.contextMenu())
        self.win.tray_activated(QSystemTrayIcon.ActivationReason.Context)
        self.assertTrue(self.win.tray_search.isVisible())
        self.assertEqual(self.win.tray_search.search.text(), '')

    def test_left_click_opens_menu_at_once_double_click_closes_it(self):
        shown = []
        self.win.do_show = lambda: shown.append(True)
        self.win.options.action_click_left = ACTION_CLICK_SHOW_MENU
        self.win.tray_activated(QSystemTrayIcon.ActivationReason.Trigger)
        self.assertTrue(self.win.tray_menu.isVisible())          # senza attese
        self.win.tray_activated(QSystemTrayIcon.ActivationReason.DoubleClick)
        self.assertFalse(self.win.tray_menu.isVisible())
        self.assertEqual(shown, [True])

    def test_swap_clicks(self):
        self.win.options.action_click_left = ACTION_CLICK_SHOW_MENU
        self.win.options.swap_tray_clicks = True
        self.win.tray_activated(QSystemTrayIcon.ActivationReason.Trigger)
        self.assertTrue(self.win.tray_search.isVisible())
        self.assertFalse(self.win.tray_menu.isVisible())
        self.win.tray_activated(QSystemTrayIcon.ActivationReason.Context)
        self.assertFalse(self.win.tray_search.isVisible())
        self.assertTrue(self.win.tray_menu.isVisible())
        self.win.tray_menu.hide()

    def test_exit_is_last_with_one_separator(self):
        acts = [a for a in self.win.tray_menu.actions() if a.isVisible()]
        self.assertEqual(acts[-1].objectName(), 'tsmNotifyExit')
        self.assertTrue(acts[-2].isSeparator())
        self.assertTrue(self.win.tray_menu.separatorsCollapsible())
        popup = self.win.tray_search
        popup.open_at(QPoint(100, 100))
        self.assertTrue(popup.exit_button.isVisible())
        self.assertTrue(popup.exit_separator.isVisible())
        quit_calls = []
        popup.on_exit = lambda: quit_calls.append(True)
        popup.exit_button.click()
        self.assertEqual(quit_calls, [True])
        self.assertFalse(popup.isVisible())

    def test_left_menu_same_look_as_search(self):
        """2.0b3: stessa grafica e stesso pulsante Esci nei due menu."""
        from PySide6.QtWidgets import QToolButton, QWidgetAction
        from py_portapack.ui.tray_search import EXIT_HEIGHT
        menu = self.win.tray_menu
        self.assertIn('border-radius', menu.styleSheet())
        self.assertTrue(menu.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground))
        exit_act = menu.actions()[-1]
        self.assertIsInstance(exit_act, QWidgetAction)
        button = exit_act.defaultWidget()
        self.assertIsInstance(button, QToolButton)
        popup_button = self.win.tray_search.exit_button
        self.assertEqual(button.text(), popup_button.text())
        self.assertEqual(button.height(), EXIT_HEIGHT)
        self.assertEqual(popup_button.height(), EXIT_HEIGHT)
        quit_calls = []
        self.win.quit_app = lambda: quit_calls.append(True)
        exit_act.triggered.disconnect()
        exit_act.triggered.connect(lambda: self.win.quit_app())
        menu.popup(QPoint(100, 100))
        button.click()
        self.assertEqual(quit_calls, [True])
        self.assertFalse(menu.isVisible())
        subs = [a.menu() for a in menu.actions() if a.menu()]
        self.assertTrue(all(s.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
                            for s in subs))

    def test_search_runs_first_match(self):
        leaf = next(c for c in self.ctx.doc.root.walk() if isinstance(c, MenuItem))
        popup = self.win.tray_search
        popup.open_at(QPoint(100, 100))
        popup.search.setText(leaf.text[:4])
        self.assertGreater(popup.list.count(), 0)
        self.assertTrue(all(leaf.text[:4].casefold() in l.text.casefold() for l in popup.leaves))
        first = popup.leaves[0]
        popup.run_selected()
        self.assertFalse(popup.isVisible())
        self.assertEqual(self.ctx.mru.newest_first()[0], first)
        self.assertTrue(self.calls)
        self.assertLessEqual(popup.width(),
                             max(260, int(popup.screen().availableGeometry().width() * 0.2)))
