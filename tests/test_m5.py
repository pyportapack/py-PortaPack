# -*- coding: utf-8 -*-
# Parte di py-PortaPack (GPL v3 o successiva): test di M5 (2.0b2).
"""Procedura guidata dei portatili, esporta/rimuovi software, controllo aggiornamenti."""

import datetime
import os
import pathlib
import shutil
import tempfile
import unittest
import zipfile
from unittest import mock

from py_portapack.model import MenuItem, MenuNode
from py_portapack.model import item_info
from py_portapack.model.paths import detect_layout, initialize_environment
from py_portapack.shell import installer, repackage, upgrades
from py_portapack.ui import wizard_import

from .test_installer import LAUNCHER_INI, make_zip

UPDATE_XML = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel><title>t</title>
<item><name>py-Demo</name><version>2.0</version><revision>3</revision>
<link>https://sourceforge.net/projects/py-portapack/files/py-Software/py-Demo/py-Demo_2.0_win64_rev3.zip/download</link>
<pubDate>Wed, 16 Dec 2026 10:00:00 GMT</pubDate></item>
<item><name>py-Uguale</name><version>1.0</version><revision>1</revision><link>x</link></item>
<item><name>py-PortaPack</name><version>9.9</version><revision>1</revision><link>https://example.invalid/menu</link></item>
<item><version>senza nome</version></item>
</channel></rss>"""


class Suite(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.root = os.path.join(self.tmp, 'suite')
        os.makedirs(self.root)
        self.layout = detect_layout(self.root)
        initialize_environment(self.layout)
        self.src = os.path.join(self.tmp, 'src')
        os.makedirs(self.src)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def install_demo(self, version='1.0', revision='1'):
        ini = LAUNCHER_INI.format(version=version, category='', sub='')
        ini += f'\n[Ini]\nRevision={revision}\n\n[Setup]\nAppName=Demo\n'
        z = make_zip(os.path.join(self.src, 'py-Demo_1.0_win64_rev1.zip'), {
            'py-Demo.exe': b'MZ', 'py-Demo.ini': ini, 'Bin/Demo/demo.exe': b'MZ',
            'Bin/Demo/sub/data.txt': 'd', 'User/Demo/settings.ini': 's'})
        installer.install(z, self.layout)
        item = MenuItem('Demo')
        item.link = self.layout.absolute_to_relative(
            os.path.join(self.layout.drive_dir, 'py-Demo.exe'))
        return item


class TestWizardImport(Suite):
    def make_portable(self, name='Tool'):
        folder = os.path.join(self.src, name)
        os.makedirs(os.path.join(folder, 'res'))
        exe = os.path.join(folder, 'tool.exe')
        for f, data in ((exe, b'MZ'), (os.path.join(folder, 'res', 'a.txt'), b'a')):
            with open(f, 'wb') as fh:
                fh.write(data)
        return exe

    def test_can_import_and_defaults(self):
        exe = self.make_portable()
        self.assertTrue(wizard_import.can_import(exe, self.layout.bin_dir))
        self.assertFalse(wizard_import.can_import(
            os.path.join(self.layout.bin_dir, 'X', 'x.exe'), self.layout.bin_dir))
        self.assertFalse(wizard_import.can_import('C:\\tool.exe', self.layout.bin_dir))
        c = wizard_import.default_choice(exe)
        self.assertEqual((c.folder_name, c.app_name), ('Tool', 'tool'))
        self.assertFalse(wizard_import.valid_folder_name('a/b'))
        self.assertFalse(wizard_import.valid_folder_name(' '))

    def test_copy_folder_and_options(self):
        exe = self.make_portable()
        c = wizard_import.default_choice(exe)
        c.create_documents = c.create_downloads = True
        target = wizard_import.import_portable(c, self.layout.bin_dir, self.layout.documents_dir,
                                               self.layout.downloads_dir)
        self.assertEqual(target, os.path.join(self.layout.bin_dir, 'Tool', 'tool.exe'))
        self.assertTrue(os.path.isfile(os.path.join(self.layout.bin_dir, 'Tool', 'res', 'a.txt')))
        self.assertTrue(os.path.isfile(exe))                       # copia: resta
        self.assertTrue(os.path.isdir(os.path.join(self.layout.documents_dir, 'Tool')))
        self.assertTrue(os.path.isdir(os.path.join(self.layout.downloads_dir, 'Tool')))

    def test_move_only_selected_file(self):
        exe = self.make_portable()
        c = wizard_import.default_choice(exe)
        c.folder_name, c.only_selected_file, c.move = 'Solo', True, True
        target = wizard_import.import_portable(c, self.layout.bin_dir, self.layout.documents_dir,
                                               self.layout.downloads_dir)
        self.assertTrue(os.path.isfile(target))
        self.assertFalse(os.path.exists(exe))
        self.assertFalse(os.path.exists(os.path.join(self.layout.bin_dir, 'Solo', 'res')))
        self.assertFalse(os.path.isdir(os.path.join(self.layout.documents_dir, 'Solo')))


class TestRepackage(Suite):
    def test_export_round_trip(self):
        item = self.install_demo()
        item.description = 'Descrizione'
        self.assertEqual(repackage.app_name(item, self.layout), 'Demo')
        entries = repackage.collect(item, self.layout, repackage.EXPORT, 'Demo')
        paths = {e.path.lower() for e in entries}
        drive = os.path.basename(self.layout.drive_dir).lower()
        self.assertIn(f'{drive}\\py-demo.exe', paths)
        self.assertIn('bin\\demo\\sub\\data.txt', paths)
        self.assertIn('user\\demo\\settings.ini', paths)
        files = repackage.expand(entries, self.layout.data_dir)
        temp = repackage.new_temp_dir()
        try:
            pairs = repackage.zip_list(item, self.layout, files, True, temp, 'https://u')
            names = {n for _f, n in pairs}
            self.assertIn('py-Demo.exe', names)
            self.assertIn('py-Demo.ini', names)
            self.assertIn('Readme\\wpp_description.txt', names)
            target = os.path.join(self.tmp, 'out.zip')
            repackage.create_package(target, pairs)
        finally:
            shutil.rmtree(temp)
        self.assertEqual(installer.detect_package_type(target)[0],
                         installer.PackageType.PY_SOFTWARE)
        with zipfile.ZipFile(target) as zf:
            prop = zf.read('Readme/wpp_property.ini').decode('latin-1')   # INI ANSI
        self.assertIn('WppURL=https://u', prop)

    def test_remove_keeps_unchecked_and_shared_folders(self):
        item = self.install_demo()
        entries = repackage.collect(item, self.layout, repackage.REMOVE, 'Demo')
        for e in entries:
            if e.path.lower().startswith('user\\'):
                e.checked = False
        repackage.remove_files(repackage.expand(entries, self.layout.data_dir), self.layout)
        self.assertFalse(os.path.exists(os.path.join(self.layout.bin_dir, 'Demo')))
        self.assertFalse(os.path.exists(os.path.join(self.layout.drive_dir, 'py-Demo.exe')))
        self.assertTrue(os.path.isdir(self.layout.bin_dir))
        self.assertTrue(os.path.isdir(self.layout.drive_dir))
        self.assertTrue(os.path.isfile(os.path.join(self.layout.user_root, 'Demo',
                                                    'settings.ini')))

    def test_portable_in_bin(self):
        folder = os.path.join(self.layout.bin_dir, 'Tool')
        os.makedirs(folder)
        with open(os.path.join(folder, 'tool.exe'), 'wb') as fh:
            fh.write(b'MZ')
        item = MenuItem('Tool')
        item.link = self.layout.absolute_to_relative(os.path.join(folder, 'tool.exe'))
        self.assertEqual(repackage.app_name(item, self.layout), 'Tool')
        entries = repackage.collect(item, self.layout, repackage.EXPORT, 'Tool')
        self.assertTrue(os.path.isfile(os.path.join(folder, 'wppConfig.ini')))
        self.assertIn('bin\\tool\\tool.exe', {e.path.lower() for e in entries})
        outside = MenuItem('Fuori')
        outside.link = 'C:\\Windows\\notepad.exe'
        with self.assertRaises(repackage.NotSoftwareError):
            repackage.app_name(outside, self.layout)


    def other_launcher(self, name, text):
        with open(os.path.join(self.layout.drive_dir, name + '.ini'), 'w') as fh:
            fh.write(text)

    def lib(self, name):
        folder = os.path.join(self.layout.lib_dir, name)
        os.makedirs(folder)
        with open(os.path.join(folder, 'x.dll'), 'w') as fh:
            fh.write('x')
        return folder

    def add_to_ini(self, text):
        with open(os.path.join(self.layout.drive_dir, 'py-Demo.ini'), 'a') as fh:
            fh.write(text)

    def test_package_name(self):
        item = self.install_demo()
        now = datetime.datetime(2026, 12, 29, 13, 5)
        self.assertEqual(repackage.package_name(item, self.layout, now),
                         'py-Demo_1.0_20261229-1305')
        ini = os.path.join(self.layout.drive_dir, 'py-Demo.ini')
        with open(ini, 'w') as fh:
            fh.write('[Version]\nSoft.Version=1:0\nIni Revision=4\nSystem=64-bit\n')
        self.assertEqual(repackage.package_name(item, self.layout, now),
                         'py-Demo_1-0_win64_rev4_20261229-1305')

    def test_remove_libs_only_if_not_shared(self):
        item = self.install_demo()
        for name in ('Demo', 'Comune', 'Estranea', 'Dem'):
            self.lib(name)
        self.add_to_ini('\n[Functions]\nDirMove=$Lib$\\$AppName$|x\nFileMove=$Lib$\\Comune\\a|b\n')
        self.other_launcher('py-Altro', '[Setup]\nAppName=Altro\n[X]\nPATH=$Lib$\\Comune;%PATH%\n')
        entries = {e.path.lower(): e.checked for e in
                   repackage.collect(item, self.layout, repackage.REMOVE, 'Demo')}
        self.assertTrue(entries['lib\\demo'])
        self.assertFalse(entries['lib\\comune'])
        self.assertNotIn('lib\\estranea', entries)
        self.assertNotIn('lib\\dem', entries)
        self.assertEqual(repackage.shared_folders(item, self.layout, 'Demo'),
                         {'lib\\comune': ['py-Altro']})
        # Nell'esportazione tutte e due sono spuntate.
        entries = {e.path.lower(): e.checked for e in
                   repackage.collect(item, self.layout, repackage.EXPORT, 'Demo')}
        self.assertTrue(entries['lib\\demo'] and entries['lib\\comune'])
        self.assertFalse(entries['lib\\estranea'])

    def test_same_app_name_keeps_folders(self):
        item = self.install_demo()
        self.other_launcher('py-Demo_D', '[Setup]\nAppName=demo\n')
        entries = repackage.collect(item, self.layout, repackage.REMOVE, 'Demo')
        checked = {e.path.lower() for e in entries if e.checked}
        drive = os.path.basename(self.layout.drive_dir).lower()
        self.assertEqual(checked, {f'{drive}\\py-demo.exe', f'{drive}\\py-demo.ini'})
        self.assertGreater(len(entries), 2)

    def test_remove_leaves_no_empty_folders(self):
        item = self.install_demo()
        os.makedirs(os.path.join(self.layout.bin_dir, 'Demo', 'vuota', 'sotto'))
        entries = repackage.collect(item, self.layout, repackage.REMOVE, 'Demo')
        repackage.remove_files(repackage.expand(entries, self.layout.data_dir), self.layout)
        self.assertFalse(os.path.exists(os.path.join(self.layout.bin_dir, 'Demo')))
        self.assertTrue(os.path.isdir(self.layout.bin_dir))

    def test_failed_zip_keeps_old_file(self):
        target = os.path.join(self.tmp, 'a.zip')
        with open(target, 'w') as fh:
            fh.write('vecchio')
        with self.assertRaises(OSError):
            repackage.create_package(target, [(os.path.join(self.tmp, 'manca'), 'manca')])
        with open(target) as fh:
            self.assertEqual(fh.read(), 'vecchio')
        self.assertFalse(os.path.exists(target + '.part'))


class TestUpgrades(Suite):
    def write_list(self):
        xml = os.path.join(self.src, 'update.xml')
        with open(xml, 'w', encoding='utf-8') as fh:
            fh.write(UPDATE_XML)
        z = os.path.join(self.src, 'update.xml.zip')
        with zipfile.ZipFile(z, 'w') as zf:
            zf.write(xml, 'update.xml')
        return z

    def test_ids_and_revisions(self):
        self.assertEqual(upgrades.url_id('http://www.winpenpack.com/main/download.php?view.1303'),
                         'view.1303')
        self.assertEqual(upgrades.url_id('https://sourceforge.net/projects/p/files/py-Software/'
                                         'py-Demo/a.zip/download'), 'py-demo')
        self.assertEqual(upgrades.norm_revision('rev018'), '18')
        self.assertEqual(upgrades.norm_revision('18'), '18')

    def test_download_parse_match(self):
        url = pathlib.Path(self.write_list()).as_uri()
        xml = upgrades.download_list(url, self.layout.cache_dir, self.layout.user_dir)
        found = upgrades.parse_list(xml)
        self.assertEqual([u.name for u in found], ['py-Demo', 'py-Uguale', 'py-PortaPack'])
        self.assertEqual(found[0].pub_date, datetime.datetime(2026, 12, 16, 10, 0))
        demo = self.install_demo(revision='rev1')
        root = MenuNode('root')
        root.add(demo)
        ignored = MenuItem('py-Uguale')
        ignored.link = demo.link
        ignored.ignore_upgrades_alert = True
        root.add(ignored)
        items = upgrades.programs(root, self.root)
        self.assertEqual(items, [demo])
        res = upgrades.match(found, items, self.root, self.layout.upgrades_ini)
        self.assertEqual([u.item for u in res], [demo])
        self.assertEqual(upgrades.menu_upgrade(found, '2.0b2').version, '9.9')
        self.assertIsNone(upgrades.menu_upgrade(found, '10.0'))
        # collegata a un altro indirizzo: il nome non basta piu'
        item_info.set_wpp_url(demo, self.root, self.layout.upgrades_ini,
                              'https://sourceforge.net/projects/p/files/py-Software/Altro/')
        self.assertEqual(upgrades.match(found, items, self.root, self.layout.upgrades_ini), [])

    def test_errors(self):
        with self.assertRaises(upgrades.DownloadError):
            upgrades.download_list(pathlib.Path(self.src, 'manca.zip').as_uri(),
                                   self.layout.cache_dir, self.layout.user_dir)
        bad = os.path.join(self.src, 'bad.zip')
        with open(bad, 'wb') as fh:
            fh.write(b'non zip')
        with self.assertRaises(upgrades.CorruptedListError):
            upgrades.download_list(pathlib.Path(bad).as_uri(), self.layout.cache_dir,
                                   self.layout.user_dir)


try:
    from PySide6.QtWidgets import QApplication
except ImportError:                     # pragma: no cover
    QApplication = None


@unittest.skipIf(QApplication is None, 'PySide6 non installato')
class TestM5Window(Suite):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        super().setUp()
        from py_portapack.app import build_context
        from py_portapack.ui.main_window import MainWindow
        here = os.path.dirname(os.path.abspath(__file__))
        shutil.copy(os.path.join(here, 'data', 'winpenpack_it.xml'), self.layout.user_dir)
        self.ctx = build_context(self.root, True, lambda t: 'it')
        self.win = MainWindow(self.ctx)
        tree = self.win.tree
        self.category = next(tree.topLevelItem(i) for i in range(tree.topLevelItemCount())
                             if isinstance(self.win.comp_of(tree.topLevelItem(i)), MenuNode))
        tree.setCurrentItem(self.category)

    def tearDown(self):
        self.win.quitting = True
        self.win.tray.hide()
        self.win.deleteLater()
        self.app.processEvents()
        super().tearDown()

    def test_install_portable_through_wizard(self):
        folder = os.path.join(self.src, 'Tool')
        os.makedirs(folder)
        exe = os.path.join(folder, 'tool.exe')
        with open(exe, 'wb') as fh:
            fh.write(b'MZ')
        node = self.win.comp_of(self.category)
        n = len(node.children)
        from PySide6.QtWidgets import QMessageBox
        yes = mock.patch('py_portapack.ui.main_window.QMessageBox.question',
                         return_value=QMessageBox.StandardButton.Yes)
        with mock.patch('py_portapack.ui.wizard_import.WizardImportDialog.exec',
                        return_value=1), yes:
            added = self.win.install_portable(exe)
        self.assertIsNotNone(added)
        self.assertEqual(len(node.children), n + 1)
        self.assertEqual(added.text, 'tool')
        self.assertTrue(os.path.isfile(os.path.join(self.layout.bin_dir, 'Tool', 'tool.exe')))

    def test_menu_actions_and_files_dialog(self):
        from PySide6.QtCore import Qt
        from py_portapack.ui.files_list import FilesListDialog
        demo = self.install_demo()
        self.win.insert_component(demo, self.category, self.category.childCount())
        self.win.tree.setCurrentItem(self.category.child(self.category.childCount() - 1))
        self.win.update_actions()
        self.assertTrue(self.win.act_export_sw.isEnabled())
        self.assertTrue(self.win.act_remove_sw.isEnabled())
        self.assertTrue(self.win.act_check_upgrades.isEnabled())
        entries = repackage.collect(demo, self.layout, repackage.EXPORT, 'Demo')
        target = os.path.join(self.tmp, 'demo.zip')
        dlg = FilesListDialog(self.ctx, self.win.lang, demo, repackage.EXPORT, entries, self.win,
                              save_dialog=lambda: target)
        user = dlg.top_node('User')
        user.setCheckState(0, Qt.CheckState.Unchecked)            # tutto il ramo
        self.assertFalse(any(e.checked for e in dlg.entries()
                             if e.path.lower().startswith('user\\')))
        with mock.patch('py_portapack.ui.files_list.QMessageBox.question',
                        return_value=mock.DEFAULT):
            dlg.run()
        with zipfile.ZipFile(target) as zf:
            names = zf.namelist()
        self.assertIn('Bin/Demo/demo.exe', names)
        self.assertFalse(any(n.startswith('User/') for n in names))
        dlg.deleteLater()

    def files_dialog(self, mode, target):
        from py_portapack.ui.files_list import FilesListDialog
        demo = self.install_demo()
        entries = repackage.collect(demo, self.layout, mode, 'Demo')
        dlg = FilesListDialog(self.ctx, self.win.lang, demo, mode, entries, self.win,
                              save_dialog=lambda: target, name='Demo')
        self.addCleanup(dlg.deleteLater)
        return dlg

    def run_remove(self, dlg, answer):
        from PySide6.QtWidgets import QMessageBox
        box = 'py_portapack.ui.files_list.QMessageBox.'
        with mock.patch(box + 'warning', return_value=QMessageBox.StandardButton.Yes), \
                mock.patch(box + 'question', return_value=answer) as ask, \
                mock.patch(box + 'critical'), mock.patch(box + 'information'):
            dlg.run()
        return ask

    def test_remove_asks_to_save_first(self):
        from PySide6.QtWidgets import QMessageBox
        B = QMessageBox.StandardButton
        exe = os.path.join(self.layout.drive_dir, 'py-Demo.exe')
        target = os.path.join(self.tmp, 'demo.zip')
        dlg = self.files_dialog(repackage.REMOVE, target)
        self.assertEqual(self.run_remove(dlg, B.Cancel).call_count, 1)
        self.assertTrue(os.path.isfile(exe) and not dlg.removed)
        # Salvataggio annullato o fallito: non si elimina nulla.
        dlg.save_dialog = lambda: ''
        self.run_remove(dlg, B.Yes)
        self.assertTrue(os.path.isfile(exe) and not dlg.removed)
        dlg.save_dialog = lambda: os.path.join(self.tmp, 'manca', 'demo.zip')
        self.run_remove(dlg, B.Yes)
        self.assertTrue(os.path.isfile(exe) and not dlg.removed and not dlg.busy)
        # Pacchetto completo di Lib, anche con le cartelle utente preservate.
        lib = os.path.join(self.layout.lib_dir, 'Demo')
        os.makedirs(lib)
        with open(os.path.join(lib, 'x.dll'), 'w') as fh:
            fh.write('x')
        with open(os.path.join(self.layout.drive_dir, 'py-Demo.ini'), 'a') as fh:
            fh.write('[Functions]\nDirMove=$Lib$\\$AppName$|x\n')
        dlg = self.files_dialog(repackage.REMOVE, target)
        with open(os.path.join(self.layout.drive_dir, 'py-Demo.ini'), 'a') as fh:
            fh.write('[Functions]\nDirMove=$Lib$\\$AppName$|x\n')
        dlg.chk_preserve_user.setChecked(True)
        self.run_remove(dlg, B.Yes)
        self.assertTrue(dlg.removed)
        with zipfile.ZipFile(target) as zf:
            names = zf.namelist()
        self.assertIn('Lib/Demo/x.dll', names)
        self.assertIn('User/Demo/settings.ini', names)
        self.assertFalse(os.path.exists(exe))
        self.assertTrue(os.path.isfile(os.path.join(self.layout.user_root, 'Demo',
                                                    'settings.ini')))

    def test_remove_without_package(self):
        from PySide6.QtWidgets import QMessageBox
        dlg = self.files_dialog(repackage.REMOVE, '')
        dlg.save_dialog = lambda: self.fail('non si deve salvare')
        self.run_remove(dlg, QMessageBox.StandardButton.No)
        self.assertTrue(dlg.removed)
        self.assertFalse(os.path.exists(os.path.join(self.layout.bin_dir, 'Demo')))
        # Le righe mostrate a gruppi ci sono tutte e la barra arriva in fondo.
        self.assertEqual(dlg.log.count(), dlg.progress.maximum() + 2)
        self.assertEqual(dlg.progress.value(), dlg.progress.maximum())
        dlg.show()
        dlg.btn_cancel.click()                    # alla fine la finestra si chiude
        self.assertFalse(dlg.isVisible())

    def test_shared_folder_marked(self):
        with open(os.path.join(self.layout.drive_dir, 'py-Demo_D.ini'), 'w') as fh:
            fh.write('[Setup]\nAppName=Demo\n')
        dlg = self.files_dialog(repackage.REMOVE, '')
        node = dlg.nodes['\\bin\\demo']
        self.assertIn('py-Demo_D', node.text(0))
        self.assertIn('usata anche da', node.text(0))

    def test_default_format_is_7z(self):
        from py_portapack.ui.files_list import package_path
        dlg = self.files_dialog(repackage.EXPORT, '')
        with mock.patch('py_portapack.ui.files_list.QFileDialog.getSaveFileName',
                        side_effect=lambda _w, _t, start, flt: (start, flt.split(';;')[0])) as ask:
            self.assertRegex(dlg._ask_zip_name(), r'py-Demo_1\.0_\d{8}-\d{4}\.7z$')
        self.assertTrue(ask.call_args[0][3].startswith('7-Zip (*.7z);;'))
        self.assertEqual(package_path('C:\\a\\p.7z', 'p', '.zip'), 'C:\\a\\p.zip')
        self.assertEqual(package_path('C:\\a\\p', 'p', '.7z'), 'C:\\a\\p.7z')
        self.assertEqual(package_path('C:\\a\\mio.zip', 'p', '.7z'), 'C:\\a\\mio.zip')

    def test_remove_action_without_expert_mode(self):
        actions = [a.objectName() for a in self.win.tree_menu.actions()]
        i = actions.index('tsmInstallSoftware')
        self.assertEqual(actions[i + 1], 'tsmRemoveSwFiles')
        self.assertEqual(self.win.act_remove_sw.text(), 'Rimuovi questo software')

    def test_upgrade_notices(self):
        demo = self.install_demo()
        up = upgrades.Upgrade('py-Demo', '2.0', '3', 'https://x/files/py-Software/py-Demo/',
                              datetime.datetime(2026, 12, 16), demo)
        notices = []
        self.win.show_notice = lambda key, *a: notices.append(key)
        self.win.upgrades_checked((True, [], None, None))
        self.win.upgrades_checked((False, [], None, 'MSG_UNREACHABLE_DOWNLOAD_LIST_URL'))
        self.win.upgrades_checked((False, [up], None, None))
        self.assertEqual(notices, ['MSG_NO_UPGRADE_AVAILABLE',
                                   'MSG_UNREACHABLE_DOWNLOAD_LIST_URL',
                                   'MSG_ONE_UPGRADE_AVAILABLE'])
        self.assertEqual(self.win.notice_action, self.win.show_upgrades)
        from py_portapack.ui.upgrades_dialog import UpgradesDialog
        dlg = UpgradesDialog(self.ctx, self.win.lang, [up], parent=self.win)
        dlg._double_clicked(0, 0)
        self.assertEqual(item_info.wpp_url(demo, self.root, self.layout.upgrades_ini), up.link)
        dlg._double_clicked(0, 0)
        self.assertEqual(item_info.wpp_url(demo, self.root, self.layout.upgrades_ini), '')
        dlg.done(0)
        self.assertEqual(self.ctx.options.last_good_web_update, datetime.datetime(2026, 12, 16))


if __name__ == '__main__':
    unittest.main()
