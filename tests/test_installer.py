# -*- coding: utf-8 -*-
# Parte di py-PortaPack (GPL v3 o successiva): test dell'installazione dei pacchetti.
"""Test di shell/installer.py (XInstaller) e di "Installa Software" nella finestra."""

import os
import shutil
import tempfile
import unittest
import zipfile
from unittest import mock

from py_portapack.model.paths import detect_layout, initialize_environment
from py_portapack.shell import installer
from py_portapack.shell.installer import PackageType

HERE = os.path.dirname(os.path.abspath(__file__))

LAUNCHER_INI = """[Version]
Soft.Version={version}

[Group]
Category={category}
Sub Category={sub}
"""


def make_zip(path, files):
    with zipfile.ZipFile(path, 'w') as zf:
        for name, data in files.items():
            if name.endswith('/'):
                zf.writestr(name, '')
            else:
                zf.writestr(name, data)
    return path


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.root = os.path.join(self.tmp, 'suite')
        os.makedirs(self.root)
        self.layout = detect_layout(self.root)
        initialize_environment(self.layout)
        self.src = os.path.join(self.tmp, 'zips')
        os.makedirs(self.src)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def zip(self, name, files):
        return make_zip(os.path.join(self.src, name), files)

    def py_zip(self, version='1.0', category='', sub=''):
        return self.zip('py-Demo_1.0_win64_rev1.zip', {
            'py-Demo.exe': b'MZ',
            'py-Demo.ini': LAUNCHER_INI.format(version=version, category=category, sub=sub),
            'Bin/Demo/demo.exe': b'MZ',
            'User/Demo/': '',
            'ReadMe/release.txt': 'r',
            'ReadMe/wpp_description.txt': 'Programma di prova',
        })


class TestDetect(Base):
    def test_types(self):
        self.assertEqual(installer.detect_package_type(self.py_zip())[0], PackageType.PY_SOFTWARE)
        x = self.zip('X-Demo.zip', {'X-Demo.exe': b'MZ', 'X-Demo.ini': '', 'Bin/a.txt': ''})
        self.assertEqual(installer.detect_package_type(x)[0], PackageType.X_SOFTWARE)
        p = self.zip('p.zip', {'Bin\\Demo\\wppConfig.ini': '', 'Bin\\Demo\\d.exe': b''})
        self.assertEqual(installer.detect_package_type(p)[0], PackageType.PORTABLE_SOFTWARE)
        n = self.zip('Tool-2.1.zip', {'Tool/tool.exe': b'MZ'})
        self.assertEqual(installer.detect_package_type(n)[0], PackageType.NATIVE_PORTABLE)
        u = self.zip('docs.zip', {'a.txt': ''})
        self.assertEqual(installer.detect_package_type(u)[0], PackageType.UNKNOWN)
        with self.assertRaises(installer.InvalidPackageError):
            installer.install(u, self.layout)

    def test_zip_slip_refused(self):
        bad = self.zip('X-Bad.zip', {'X-Bad.exe': b'', 'X-Bad.ini': '', '../evil.txt': 'x'})
        with self.assertRaises(installer.InvalidPackageError):
            installer.install(bad, self.layout)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, 'evil.txt')))

    def test_native_name(self):
        self.assertEqual(installer.native_name(r'C:\x\SumatraPDF-3.5.2-64.zip'), 'SumatraPDF')
        self.assertEqual(installer.native_name(r'C:\x\KeePassXC_2.7.9.zip'), 'KeePassXC')
        self.assertEqual(installer.native_name(r'C:\x\Tool.zip'), 'Tool')


class TestInstall(Base):
    def test_py_software(self):
        result = installer.install(self.py_zip(category='Multimedia'), self.layout)
        drive, data = self.layout.drive_dir, self.layout.data_dir
        self.assertEqual(os.path.basename(drive), 'py-Drive')
        self.assertTrue(os.path.isfile(os.path.join(drive, 'py-Demo.exe')))
        self.assertTrue(os.path.isfile(os.path.join(data, 'Bin', 'Demo', 'demo.exe')))
        self.assertTrue(os.path.isdir(os.path.join(data, 'User', 'Demo')))
        self.assertTrue(os.path.isfile(os.path.join(data, 'ReadMe', 'py-Demo', 'release.txt')))
        self.assertEqual(result.package_name, 'py-Demo')
        item = result.items[0]
        self.assertEqual(item.text, 'py-Demo')
        self.assertEqual(item.link, os.path.join('py-PortaPack', 'py-Drive', 'py-Demo.exe'))
        self.assertEqual(item.description, 'Programma di prova')
        self.assertEqual(item.category, 'Multimedia')

    def test_py_software_uses_existing_xdrive(self):
        # solo XDrive\ (con tutte e due vince py-Drive\)
        shutil.rmtree(self.layout.drive_dir, ignore_errors=True)
        os.makedirs(os.path.join(self.layout.data_dir, 'XDrive'))
        layout = detect_layout(self.root)
        installer.install(self.py_zip(), layout)
        self.assertTrue(os.path.isfile(os.path.join(layout.data_dir, 'XDrive', 'py-Demo.exe')))
        names = os.listdir(os.path.join(layout.data_dir, 'XDrive'))
        self.assertIn('py-Launch.cfg', names)          # solo il cfg dei launcher py-
        self.assertNotIn('X-Launcher.cfg', names)

    def test_x_software(self):
        path = self.zip('X-Demo_1.0.zip', {
            'X-Demo.exe': b'MZ',
            'X-Demo.ini': LAUNCHER_INI.format(version='1', category='Utility', sub=''),
            'english_users/X-Demo.ini': LAUNCHER_INI.format(version='1', category='', sub=''),
            'Bin/Demo/demo.exe': b'MZ',
            'ReadMe/license_it.txt': 'no',
            'ReadMe/wpp_description.txt': 'Descrizione',
            'readme.txt': 'no',
        })
        result = installer.install(path, self.layout, culture='en')
        drive, data = self.layout.drive_dir, self.layout.data_dir
        self.assertTrue(os.path.isfile(os.path.join(drive, 'X-Demo.exe')))
        with open(os.path.join(drive, 'X-Launcher.cfg'), 'rb') as f:
            cfg = f.read()
        self.assertIn(b'Root=..\r\n', cfg)            # i launcher X- trovano Bin\
        self.assertTrue(os.path.isfile(os.path.join(drive, 'en', 'X-Demo.ini')))
        self.assertTrue(os.path.isfile(os.path.join(drive, 'it', 'X-Demo.ini')))
        self.assertTrue(os.path.isfile(os.path.join(data, 'Bin', 'Demo', 'demo.exe')))
        self.assertFalse(os.path.exists(os.path.join(data, 'ReadMe', 'license_it.txt')))
        self.assertFalse(os.path.exists(os.path.join(data, 'readme.txt')))
        self.assertFalse(os.path.isdir(os.path.join(data, 'english_users')))
        # lingua diversa dall'italiano: l'INI inglese diventa quello attivo
        with open(os.path.join(drive, 'X-Demo.ini')) as f:
            self.assertIn('Category=\n', f.read())
        self.assertEqual([i.text for i in result.items], ['X-Demo'])
        self.assertEqual(result.items[0].description, 'Descrizione')
        self.assertEqual(result.items[0].link, os.path.join('py-PortaPack', 'py-Drive', 'X-Demo.exe'))

    def test_packed_portable(self):
        path = self.zip('Demo.zip', {
            'Bin/Demo/wppConfig.ini': '[Setup]\nAppName=Demo\n[FileToRun]\nPathToExe=Bin\\Demo\\d.exe\n',
            'Bin/Demo/d.exe': b'MZ',
        })
        result = installer.install(path, self.layout)
        self.assertEqual(result.package_type, PackageType.PORTABLE_SOFTWARE)
        self.assertEqual((result.items[0].text, result.items[0].link), ('Demo', 'Bin\\Demo\\d.exe'))

    def test_native_portable(self):
        path = self.zip('Tool-2.1.zip', {'Tool-2.1/tool.exe': b'MZ', 'Tool-2.1/help.exe': b'MZ',
                                         'Tool-2.1/doc/a.txt': ''})
        result = installer.install(path, self.layout)
        folder = os.path.join(self.layout.bin_dir, 'Tool')
        self.assertTrue(os.path.isfile(os.path.join(folder, 'doc', 'a.txt')))
        self.assertEqual(result.items[0].link,
                         os.path.join('py-PortaPack', 'Bin', 'Tool', 'tool.exe'))

    def test_read_only_file_overwritten(self):
        installer.install(self.py_zip(), self.layout)
        exe = os.path.join(self.layout.data_dir, 'Bin', 'Demo', 'demo.exe')
        os.chmod(exe, 0o444)
        try:
            installer.install(self.py_zip(), self.layout)
            self.assertFalse(os.access(exe, os.W_OK))
        finally:
            os.chmod(exe, 0o666)

    def test_same_package_exists(self):
        self.assertFalse(installer.same_package_exists(self.py_zip(), self.layout))
        installer.install(self.py_zip(version='1.0'), self.layout)
        self.assertTrue(installer.same_package_exists(self.py_zip(version='1.0'), self.layout))
        self.assertFalse(installer.same_package_exists(self.py_zip(version='2.0'), self.layout))

    def test_read_from_ini(self):
        from py_portapack.model import MenuItem
        ini = os.path.join(self.tmp, 'wpp_property.ini')
        with open(ini, 'w') as f:
            f.write('[MenuData]\nText=Nome\nLink=Bin\\x.exe\nParameters=-p\nAsAdmin=Yes\n')
        item = MenuItem('Vecchio')
        installer.read_from_ini(item, ini)
        self.assertEqual((item.text, item.link, item.parameters, item.as_admin),
                         ('Nome', 'Bin\\x.exe', '-p', True))


try:
    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    from PySide6.QtWidgets import QApplication
except ImportError:                     # pragma: no cover
    QApplication = None


@unittest.skipIf(QApplication is None, 'PySide6 non installato')
class TestInstallFromMenu(Base):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        super().setUp()
        from py_portapack.app import build_context
        from py_portapack.model import MenuNode
        from py_portapack.ui.main_window import MainWindow
        user = self.layout.user_dir
        shutil.copy(os.path.join(HERE, 'data', 'winpenpack_it.xml'), user)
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

    def test_install_into_selected_category_once(self):
        node = self.win.comp_of(self.category)
        n = len(node.children)
        self.win.install_this_element(self.py_zip())
        self.assertEqual(len(node.children), n + 1)
        self.assertEqual(node.children[-1].text, 'py-Demo')
        self.assertTrue(os.path.isfile(self.ctx.layout.menu_file))
        # di nuovo con la stessa versione: si chiede, "No" non installa
        with mock.patch('py_portapack.ui.main_window.QMessageBox.question',
                        return_value=mock.DEFAULT) as ask:
            self.win.tree.setCurrentItem(self.category)
            self.win.install_this_element(self.py_zip())
        ask.assert_called_once()
        # versione nuova: nessuna domanda e nessuna voce doppia
        self.win.tree.setCurrentItem(self.category)
        self.win.install_this_element(self.py_zip(version='2.0'))
        self.assertEqual(len(node.children), n + 1)

    def test_7z_through_zip(self):
        """2.1: il .7z diventa uno zip con lo stesso nome; senza 7-Zip un avviso."""
        from py_portapack.shell import sevenzip
        seven = os.path.join(self.src, 'py-Demo_1.0.7z')
        with open(seven, 'wb') as f:
            f.write(b'7z')
        done = []

        def to_zip(_exe, archive, folder, _tick):
            done.append(folder)
            return shutil.copy(self.py_zip(), os.path.join(folder, 'py-Demo_1.0.zip'))
        node = self.win.comp_of(self.category)
        n = len(node.children)
        with mock.patch.object(sevenzip, 'find', return_value='7z'), \
                mock.patch.object(sevenzip, 'to_zip', to_zip):
            self.win.install_this_element(seven)
        self.assertEqual(len(node.children), n + 1)
        self.assertFalse(os.path.exists(done[0]))
        with mock.patch.object(sevenzip, 'find', side_effect=sevenzip.SevenZipError('x')), \
                mock.patch.object(self.win, 'warn') as warn:
            self.win.install_this_element(seven)
        self.assertIn('py-7Zip', warn.call_args[0][0])

    def test_group_category_created(self):
        self.win.install_this_element(self.py_zip(category='Prove', sub='Sotto'))
        root = self.ctx.doc.root
        prove = next(c for c in root.children if c.text == 'Prove')
        self.assertEqual(prove.children[0].text, 'Sotto')
        self.assertEqual(prove.children[0].children[0].text, 'py-Demo')

    def test_invalid_zip_warns(self):
        bad = os.path.join(self.src, 'rotto.zip')
        with open(bad, 'w') as f:
            f.write('non zip')
        docs = self.zip('docs.zip', {'a.txt': ''})
        with mock.patch.object(self.win, 'warn') as warn:
            self.win.install_this_element(bad)
            self.win.install_this_element(docs)
        self.assertEqual(warn.call_count, 2)
        self.assertIn('X-File', warn.call_args[0][0])


if __name__ == '__main__':
    unittest.main()
