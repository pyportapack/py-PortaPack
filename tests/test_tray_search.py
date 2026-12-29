# -*- coding: utf-8 -*-
# Parte di py-PortaPack (GPL v3 o successiva): menu di ricerca della tray (2.0b1).
"""Test del menu di ricerca del clic destro e dei clic sulla tray (offscreen)."""

import os
import shutil
import tempfile
import unittest
from unittest import mock

try:
    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    from PySide6.QtCore import QPoint, QRect, QSize, Qt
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

    def test_left_click_opens_menu_at_once_double_click_does_nothing(self):
        """2.1: niente doppio clic, la configurazione si apre dal menu."""
        shown = []
        self.win.do_show = lambda: shown.append(True)
        self.win.options.action_click_left = ACTION_CLICK_SHOW_MENU
        self.win.tray_activated(QSystemTrayIcon.ActivationReason.Trigger)
        self.assertTrue(self.win.tray_menu.isVisible())          # senza attese
        self.win.tray_activated(QSystemTrayIcon.ActivationReason.DoubleClick)
        self.assertTrue(self.win.tray_menu.isVisible())
        self.assertFalse(self.win.tray_search.isVisible())
        self.assertEqual(shown, [])
        self.win.tray_menu.hide()

    def test_menus_stay_above_the_taskbar(self):
        """I menu restano nell'area libera, anche aperti dall'angolo in basso."""
        from py_portapack.ui import main_window, tray_search
        area = QRect(0, 0, 1920, 1032)
        screen = mock.Mock()
        screen.availableGeometry.return_value = area
        size = QSize(380, 600)
        with mock.patch.object(tray_search, 'QGuiApplication') as app:
            app.screenAt.return_value = screen
            for x, y in ((10, 10), (1620, 954), (1919, 1079), (900, 500)):
                rect = QRect(tray_search.popup_position(QPoint(x, y), size), size)
                self.assertTrue(area.contains(rect), (x, y, rect))
        self.win.options.action_click_left = ACTION_CLICK_SHOW_MENU
        with mock.patch.object(main_window, 'popup_position',
                               return_value=QPoint(7, 9)) as position:
            self.win.tray_activated(QSystemTrayIcon.ActivationReason.Trigger)
        self.assertEqual(self.win.tray_menu.pos(), QPoint(7, 9))
        position.assert_called_once()
        self.win.tray_menu.hide()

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

    def test_exit_is_power_button_on_top(self):
        """2.0b4: Esci e' il tasto di accensione in alto a destra nei due menu,
        solo icona, con il suggerimento nella lingua del menu."""
        from PySide6.QtWidgets import QLabel, QToolButton, QWidgetAction
        from py_portapack.ui.tray_search import EXIT_SIZE
        menu = self.win.tray_menu
        self.assertIn('border-radius', menu.styleSheet())
        self.assertTrue(menu.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground))
        acts = [a for a in menu.actions() if a.isVisible()]
        self.assertEqual(acts[0].objectName(), 'tsmNotifyExit')
        self.assertIsInstance(acts[0], QWidgetAction)
        self.assertTrue(acts[1].isSeparator())
        self.assertNotEqual(acts[-1].objectName(), 'tsmNotifyExit')
        button = self.win.tray_exit_button
        popup = self.win.tray_search
        popup_button = popup.exit_button
        for b in (button, popup_button):
            self.assertIsInstance(b, QToolButton)
            self.assertEqual(b.text(), '')
            self.assertFalse(b.icon().isNull())
            self.assertEqual(b.toolTip(), self.win.t('tsmNotifyExit', 'Exit'))
            self.assertEqual((b.width(), b.height()), (EXIT_SIZE, EXIT_SIZE))
        # 2.1: la stessa riga in cima ai due menu; nella ricerca la casella sta
        # sotto, a tutta larghezza.
        popup.open_at(QPoint(100, 100))
        self.app.processEvents()
        self.assertTrue(popup_button.isVisible())
        titles = [w.findChild(QLabel, 'lblTrayTitle').text()
                  for w in (acts[0].defaultWidget(), popup.header)]
        self.assertEqual(titles, ['py-PortaPack'] * 2)
        self.assertLess(popup.header.geometry().bottom(), popup.search.y())
        self.assertEqual((popup.search.x(), popup.search.width()),
                         (popup.header.x(), popup.header.width()))
        self.assertGreaterEqual(popup.search.height(), popup.search.sizeHint().height())
        self.assertLess(popup.search.geometry().bottom(), popup.height())
        quit_calls = []
        popup.on_exit = lambda: quit_calls.append(True)
        popup_button.click()
        self.assertEqual(quit_calls, [True])
        self.assertFalse(popup.isVisible())
        self.win.quit_app = lambda: quit_calls.append(True)
        acts[0].triggered.disconnect()
        acts[0].triggered.connect(lambda: self.win.quit_app())
        menu.popup(QPoint(100, 100))
        button.click()
        self.assertEqual(quit_calls, [True, True])
        self.assertFalse(menu.isVisible())

    def test_config_and_options_buttons(self):
        """2.1: chiave inglese e cursori accanto a Esci, uguali nei due menu."""
        opened = []
        self.win.do_show = lambda: opened.append('config')
        self.win.show_options = lambda: opened.append('options')
        menu, popup = self.win.tray_menu, self.win.tray_search
        rows = ((menu, self.win.tray_config_button, self.win.tray_options_button,
                 self.win.tray_exit_button, menu.popup),
                (popup, popup.config_button, popup.options_button, popup.exit_button,
                 popup.open_at))
        for window, config, options, exit_button, show in rows:
            self.assertEqual([config.toolTip(), options.toolTip()], ['Configurazione', 'Opzioni'])
            for button, what in ((config, 'config'), (options, 'options')):
                show(QPoint(100, 100))
                self.app.processEvents()
                self.assertLess(config.x(), options.x())
                self.assertLess(options.x(), exit_button.x())
                self.assertEqual(button.y(), exit_button.y())
                self.assertFalse(button.icon().isNull())
                button.click()
                self.assertFalse(window.isVisible())
                self.app.processEvents()
                self.assertEqual(opened.pop(), what)
                self.assertEqual(opened, [])

    def test_menus_same_width(self):
        """2.0b4: il menu completo e' largo come il menu di ricerca."""
        from py_portapack.ui.tray_search import max_menu_width
        menu = self.win.tray_menu
        popup = self.win.tray_search
        popup.open_at(QPoint(100, 100))
        menu.popup(QPoint(100, 100))
        expected = max_menu_width(menu, QPoint(100, 100))
        self.assertEqual(popup.width(), expected)
        self.assertGreaterEqual(menu.width(), expected)
        menu.hide()
        popup.hide()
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
