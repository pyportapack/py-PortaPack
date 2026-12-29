# -*- coding: utf-8 -*-
# Parte di py-PortaPack (GPL v3 o successiva): test della finestra Opzioni
# (frmOption) e dell'avvio con Windows.
"""Test di ui/options_dialog.py e shell/autostart.py (PySide6, offscreen)."""

import os
import shutil
import tempfile
import unittest
from unittest import mock

try:
    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    from PySide6.QtWidgets import QApplication, QMessageBox
except ImportError:                     # pragma: no cover
    QApplication = None

from py_portapack.shell import autostart

HERE = os.path.dirname(os.path.abspath(__file__))
TEST_NAME = 'py-PortaPack-unittest'


class TestAutostart(unittest.TestCase):
    def tearDown(self):
        autostart.remove(TEST_NAME)

    def test_enable_disable_and_other_copy(self):
        exe = r'C:\Test\py-PortaPack.exe'
        self.assertTrue(autostart.allowed(TEST_NAME, exe))
        self.assertFalse(autostart.enabled(TEST_NAME, exe))
        autostart.set_enabled(True, TEST_NAME, exe)
        self.assertTrue(autostart.enabled(TEST_NAME, exe))
        self.assertEqual(autostart.current_value(TEST_NAME), exe)
        other = r'D:\Other\py-PortaPack.exe'
        self.assertFalse(autostart.allowed(TEST_NAME, other))
        autostart.set_enabled(False, TEST_NAME, other)        # non tocca l'altra copia
        self.assertEqual(autostart.current_value(TEST_NAME), exe)
        autostart.set_enabled(False, TEST_NAME, exe)
        self.assertEqual(autostart.current_value(TEST_NAME), '')


@unittest.skipIf(QApplication is None, 'PySide6 non installato')
class TestOptionsDialog(unittest.TestCase):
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
        self.ctx = build_context(self.tmp, True, lambda t: 'it')
        self.win = MainWindow(self.ctx)
        patcher = mock.patch('py_portapack.ui.options_dialog.autostart')
        self.autostart = patcher.start()
        self.autostart.allowed.return_value = True
        self.autostart.enabled.return_value = False
        self.addCleanup(patcher.stop)
        patcher = mock.patch('py_portapack.ui.options_dialog.subst')
        self.subst = patcher.start()
        self.subst.on_start.return_value = []
        self.addCleanup(patcher.stop)
        patcher = mock.patch('py_portapack.ui.options_dialog.time.sleep')
        patcher.start()
        self.addCleanup(patcher.stop)

    def tearDown(self):
        self.win.quitting = True
        self.win.tray.hide()
        self.win.deleteLater()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def dialog(self):
        from py_portapack.ui.options_dialog import OptionsDialog
        return OptionsDialog(self.ctx, self.win)

    def test_tabs_and_texts_from_language(self):
        dlg = self.dialog()
        self.assertEqual(dlg.tabs.count(), 4)
        self.assertEqual(dlg.windowTitle(), 'Opzioni')
        self.assertEqual(dlg.tabs.tabText(0), 'Generale')
        self.assertIn('py-PortaPack', dlg.chkStartOnWindowsStartup.text())   # rebranding
        self.assertEqual(dlg.cmbLeftClick.count(), 3)
        self.assertGreaterEqual(dlg.cmbLanguage.findData('it'), 0)
        self.assertEqual(dlg.trkSearchCharNumber.minimum(), 1)
        self.assertEqual(dlg.trkSearchCharNumber.maximum(), 8)
        self.assertEqual(dlg.trkDockBorderPercentage.maximum(), 40)

    def test_ok_writes_options_and_applies(self):
        o = self.ctx.options
        dlg = self.dialog()
        dlg.chkHideSearch.setChecked(True)
        dlg.trkMRUNumber.setValue(7)
        dlg.chkActiveSubMenuMRU.setChecked(False)
        dlg.trkOpacity.setValue(60)
        dlg.cmbLeftClick.setCurrentIndex(1)
        dlg.txtwppHomePage.setText('https://example.invalid/')
        dlg.chkStartOnWindowsStartup.setChecked(True)
        dlg.on_ok()
        self.assertEqual(dlg.result(), 1)
        self.assertTrue(o.hide_search)
        self.assertEqual(o.mru_number, 7)
        self.assertFalse(o.active_sub_menu_mru)
        self.assertAlmostEqual(o.opacity, 0.6)
        self.assertEqual(o.action_click_left, 1)
        self.assertEqual(o.wpp_home_page, 'https://example.invalid/')
        self.autostart.set_enabled.assert_called_once_with(True)
        self.win.apply_options()
        self.assertFalse(self.win.tabs.isTabVisible(self.win.tabs.indexOf(self.win.search_page)))
        self.assertEqual(self.ctx.mru.max_size, 7)

    def test_cancel_writes_nothing(self):
        o = self.ctx.options
        before = o.hide_stats
        dlg = self.dialog()
        dlg.chkHideStats.setChecked(not before)
        dlg.reject()
        self.assertEqual(o.hide_stats, before)
        self.autostart.set_enabled.assert_not_called()

    def test_tray_icon_choose_and_reset(self):
        ico = os.path.join(self.tmp, 'test.ico')
        shutil.copy(os.path.join(os.path.dirname(HERE), 'py_portapack', 'resources',
                                 'default.ico'), ico)
        dlg = self.dialog()
        with mock.patch('py_portapack.ui.options_dialog.QFileDialog.getOpenFileName',
                        return_value=(ico, '')):
            dlg.open_icon()
        self.assertEqual(dlg.tray_icon, ico)
        self.assertFalse(dlg.picTrayIcon.pixmap().isNull())
        dlg.on_ok()
        self.assertEqual(os.path.normcase(self.ctx.options.tray_icon_path), os.path.normcase(ico))
        self.assertNotIn(':', self.ctx.options.ini.key('Option', 'TrayIconPath', ''))  # relativo
        dlg = self.dialog()
        dlg.reset_icon()
        dlg.on_ok()
        self.assertEqual(self.ctx.options.ini.key('Option', 'TrayIconPath', ''), '')

    def test_clear_buttons(self):
        o = self.ctx.options
        o.set_dont_ask_again('MSG_TEST')
        dlg = self.dialog()
        with mock.patch('py_portapack.ui.options_dialog.QMessageBox.question',
                        return_value=QMessageBox.StandardButton.Yes):
            dlg.clear_dont_ask_again()
        self.assertFalse(o.dont_ask_again('MSG_TEST'))
        dlg.clear_mru()
        self.assertEqual(list(self.ctx.mru.newest_first()), [])
        backup = self.ctx.layout.backup_dir
        os.makedirs(backup, exist_ok=True)
        old = os.path.join(backup, self.ctx.layout.names.backup_prefix + '20260101_000000.bck')
        open(old, 'w').close()
        dlg.clear_backups()
        self.assertFalse(os.path.exists(old))

    def test_virtual_drives_saved_as_meta_relative(self):
        folder = os.path.join(self.tmp, 'Docs')
        os.makedirs(folder)
        dlg = self.dialog()
        dlg.cmbDrive.setCurrentText('X:')
        with mock.patch('py_portapack.ui.options_dialog.QFileDialog.getExistingDirectory',
                        return_value=folder):
            dlg.add_drive()
        self.assertEqual(dlg.drive_rows(), [('X:', folder)])
        self.subst.on_start.return_value = ['X']
        dlg.on_ok()
        # SubstVerify: smonta con l'elenco vecchio, salva, monta il nuovo.
        user_dir = self.ctx.layout.user_dir
        self.subst.on_stop.assert_called_once_with(self.ctx.options, user_dir, execute_anyway=True)
        self.subst.on_start.assert_called_once_with(self.ctx.options, user_dir, self.tmp)
        self.assertEqual(dlg.subst_skipped, ['X'])
        self.assertEqual(self.ctx.options.subst_drives(), ['X'])
        self.assertEqual(self.ctx.options.subst_path('X'), r'$ASuite\Docs')
        dlg = self.dialog()                                  # riletti dall'INI
        self.assertEqual(dlg.drive_rows(), [('X:', folder)])

    def test_unchanged_drives_do_not_touch_subst(self):
        dlg = self.dialog()
        dlg.on_ok()
        self.subst.on_stop.assert_not_called()
        self.subst.on_start.assert_not_called()

    def test_hotkeys_follow_options_and_items(self):
        from py_portapack.model import MenuItem
        from py_portapack.shell.hotkeys import HotKeyManager
        from tests.test_hotkeys_subst import FakeApi
        api = FakeApi()
        self.win.hotkeys = HotKeyManager(api)
        item = next(c for c in self.win.root.walk() if isinstance(c, MenuItem))
        item.hotkey, item.hotkey_modifier, item.hotkey_code = True, 3, 5
        self.win.tree_changed(rebuild_model=False)          # ActiveHotKey spento
        self.assertEqual(api.registered, {})
        dlg = self.dialog()
        dlg.chkActiveHotKey.setChecked(True)
        dlg.on_ok()
        self.assertTrue(dlg.hotkey_changed)
        self.win.register_hotkeys()                         # come show_options dopo OK
        self.assertEqual(list(api.registered.values()), [(3, ord('F'))])
        hotkey_id = next(iter(api.registered))
        with mock.patch.object(self.win, 'execute_item') as run:
            self.win.on_hotkey(hotkey_id)
        run.assert_called_once_with(item)
        item.hotkey_code = 6                                # cambia il tasto: si registra di nuovo
        self.win.tree_changed(rebuild_model=False)
        self.assertEqual(list(api.registered.values()), [(3, ord('G'))])

    def test_menu_actions_present(self):
        names = [a.objectName() for a in self.win.tree_menu.actions()]
        self.assertIn('tsmOptions', names)
        self.assertLess(names.index('tsmSaveList'), names.index('tsmOptions'))
        # 2.1: nella tray le opzioni sono un tasto della riga in cima.
        tray = [a.objectName() for a in self.win.tray_menu.actions()]
        self.assertNotIn('tsmNotifyOptions', tray)
        self.assertNotIn('tsmNotifyConfig', tray)


if __name__ == '__main__':
    unittest.main()
