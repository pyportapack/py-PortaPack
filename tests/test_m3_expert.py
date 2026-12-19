# -*- coding: utf-8 -*-
# Parte di py-PortaPack (GPL v3 o successiva): X Credits, X Expert, autorun.inf (2.0b2).
"""Test dei dati del launcher, della cartella vera del programma, di X Expert e di autorun.inf."""

import os
import shutil
import tempfile
import unittest

try:
    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    from PySide6.QtWidgets import QApplication
except ImportError:                     # pragma: no cover
    QApplication = None

from py_portapack.model import MenuItem
from py_portapack.model import item_info
from py_portapack.model.inifile import IniFile
from py_portapack.model.paths import create_autorun_inf

HERE = os.path.dirname(os.path.abspath(__file__))

INI = """[Version]
Ini Author=Autore
Ini Revision=7
Ini Rev.Author=Revisore
Ini Date=18/12/2026
Launcher=1.4
Soft.Version=3.0.24
Web=https://www.videolan.org/

[Setup]
AppName=VideoLAN

[FileToRun]
PathToExe=$Bin$\\$AppName$\\vlc.exe

[Options]
WriteLog=false
"""


class LauncherBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.drive = os.path.join(self.tmp, 'py-PortaPack', 'py-Drive')
        self.bin = os.path.join(self.tmp, 'py-PortaPack', 'Bin')
        os.makedirs(self.drive)
        os.makedirs(os.path.join(self.bin, 'VideoLAN'))
        self.exe = os.path.join(self.drive, 'py-VideoLAN.exe')
        open(self.exe, 'wb').close()
        with open(os.path.join(self.drive, 'py-VideoLAN.ini'), 'w', encoding='utf-8') as f:
            f.write(INI)
        self.item = MenuItem('py-VideoLAN')
        self.item.link = self.exe
        self.item.description = 'Lettore\r\nmultimediale'

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)


class TestLauncherData(LauncherBase):
    def test_credits_fields(self):
        cur = self.tmp
        self.assertEqual(item_info.x_author(self.item, cur), 'Autore')
        self.assertEqual(item_info.x_revision(self.item, cur), '7')
        self.assertEqual(item_info.x_revision_author(self.item, cur), 'Revisore')
        self.assertEqual(item_info.x_ini_date(self.item, cur), '18/12/2026')
        self.assertEqual(item_info.x_launcher_version(self.item, cur), '1.4')
        self.assertEqual(item_info.x_app_name(self.item, cur), 'VideoLAN')

    def test_not_a_launcher_is_empty(self):
        other = MenuItem('Altro')
        other.link = os.path.join(self.bin, 'VideoLAN', 'vlc.exe')
        self.assertEqual(item_info.x_author(other, self.tmp), '')
        self.assertEqual(item_info.x_real_exe_path(other, self.tmp, self.bin, ''), '')
        self.assertFalse(item_info.x_write_log(other, self.tmp))

    def test_write_log_toggle(self):
        cur = self.tmp
        self.assertFalse(item_info.x_write_log(self.item, cur))
        item_info.set_x_write_log(self.item, cur, True)
        self.assertTrue(item_info.x_write_log(self.item, cur))
        ini = IniFile(os.path.join(self.drive, 'py-VideoLAN.ini'))
        self.assertEqual(ini.key('Options', 'WriteLog'), 'true')

    def test_log_file_next_to_ini(self):
        self.assertEqual(item_info.x_log_file(self.item, self.tmp),
                         os.path.join(self.drive, 'py-VideoLAN.log'))

    def test_real_exe_path(self):
        path = item_info.x_real_exe_path(self.item, self.tmp, self.bin + '\\', '')
        self.assertEqual(os.path.normcase(path),
                         os.path.normcase(os.path.join(self.bin, 'VideoLAN', 'vlc.exe')))

    def test_open_program_folder_uses_real_path(self):
        from py_portapack.model.options import Options
        from py_portapack.model.paths import detect_layout
        from py_portapack.shell.launch import ItemShell
        layout = detect_layout(self.tmp)
        calls = []
        shell = ItemShell(layout, Options(os.path.join(self.tmp, 'o.ini'), self.tmp),
                          executor=lambda *a: (calls.append(a), True)[1])
        shell.open_program_folder(self.item)
        self.assertEqual(os.path.normcase(calls[0][0]),
                         os.path.normcase(os.path.join(self.bin, 'VideoLAN')))


class TestAutorunInf(unittest.TestCase):
    def test_only_removable_and_enabled(self):
        self.assertIsNone(create_autorun_inf('C:\\x', 'py-PortaPack.exe', True, False))
        self.assertIsNone(create_autorun_inf('C:\\x', 'py-PortaPack.exe', False, True))

    def test_writes_icon_and_label_only(self):
        tmp = tempfile.mkdtemp()
        try:
            # La radice vera del disco non si usa nei test: splitdrive restituisce
            # la cartella temporanea come se fosse il disco.
            import py_portapack.model.paths as paths
            old = paths.ntpath.splitdrive
            paths.ntpath.splitdrive = lambda p: (tmp, p[len(tmp):]) if p.startswith(tmp) else old(p)
            try:
                suite = os.path.join(tmp, 'Suite')
                os.makedirs(suite)
                target = create_autorun_inf(suite, 'py-PortaPack.exe', True, True)
            finally:
                paths.ntpath.splitdrive = old
            self.assertEqual(target, tmp + '\\autorun.inf')
            with open(target, encoding='mbcs') as f:
                text = f.read()
            self.assertIn('[autorun]', text)
            self.assertIn('icon=Suite\\py-PortaPack.exe,0', text)
            self.assertIn('label=py-PortaPack', text)
            self.assertNotIn('open=', text.lower())
            # un file esistente non si tocca
            with open(target, 'w') as f:
                f.write('mio')
            paths.ntpath.splitdrive = lambda p: (tmp, p[len(tmp):]) if p.startswith(tmp) else old(p)
            try:
                self.assertIsNone(create_autorun_inf(suite, 'py-PortaPack.exe', True, True))
            finally:
                paths.ntpath.splitdrive = old
            with open(target) as f:
                self.assertEqual(f.read(), 'mio')
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


@unittest.skipIf(QApplication is None, 'PySide6 non installato')
class TestExpertMenu(LauncherBase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        super().setUp()
        from py_portapack.app import build_context
        from py_portapack.ui.main_window import MainWindow
        user = os.path.join(self.tmp, 'py-PortaPack', 'User', 'py-portapack_launcher')
        os.makedirs(user)
        shutil.copy(os.path.join(HERE, 'data', 'winpenpack_it.xml'),
                    os.path.join(user, 'py-portapack.xml'))
        self.calls = []
        self.ctx = build_context(self.tmp, True, lambda t: 'it')
        self.ctx.shell.executor = lambda *a: (self.calls.append(a), True)[1]
        self.win = MainWindow(self.ctx)

    def tearDown(self):
        self.win.quitting = True
        self.win.tray.hide()
        self.win.deleteLater()
        self.app.processEvents()
        super().tearDown()

    def test_info_actions_for_launcher(self):
        self.ctx.options.expert_mode = False
        self.win.update_info_actions(self.item)
        self.assertTrue(self.win.act_x_credits.isEnabled())
        self.assertTrue(self.win.act_web_site.isEnabled())
        self.assertFalse(self.win.x_expert.menuAction().isVisible())
        self.ctx.options.expert_mode = True
        self.win.update_info_actions(self.item)
        self.assertTrue(self.win.x_expert.menuAction().isVisible())
        self.assertTrue(self.win.act_edit_x_log.isEnabled())
        self.assertFalse(self.win.act_file_association.isEnabled())   # sospese

    def test_credits_dialog_values(self):
        from py_portapack.ui.about_author import XCredits, XCreditsDialog
        credits = XCredits.of(self.item, self.tmp)
        self.assertEqual(credits.description, 'Lettoremultimediale')
        dlg = XCreditsDialog(self.ctx.lang, credits, self.win)
        self.assertEqual(dlg.values['lblOfSoftwareVersion'].text(), '3.0.24')
        self.assertIn('py-VideoLAN', dlg.windowTitle())
        dlg.deleteLater()

    def test_site_search_url(self):
        self.assertEqual(self.win.site_search_url(self.item),
                         'https://sourceforge.net/projects/py-portapack/files/py-Software/py-VideoLAN/')
        other = MenuItem('Blocco note')
        other.link = 'C:\\Windows\\notepad.exe'
        self.assertIn('github.com/search', self.win.site_search_url(other))

    def test_edit_ini_and_personal_folder(self):
        self.win.edit_x_ini(self.item)
        self.assertTrue(self.calls[-1][0].lower().endswith('py-videolan.ini'))
        self.win.open_personal_folder(self.item, self.bin, 'Bin')
        self.assertEqual(os.path.normcase(self.calls[-1][0]),
                         os.path.normcase(os.path.join(self.bin, 'VideoLAN')))


if __name__ == '__main__':
    unittest.main()
