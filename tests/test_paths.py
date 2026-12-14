# -*- coding: utf-8 -*-
"""Test di cartelle e percorsi di py-PortaPack (python -m unittest).

Deriva da Globals.vb del winPenPack Net Menu 2.9.71 e dalla decisione 8.2 di
PIANO.md (py-PortaPack\\ prioritaria, winPenPack\\ accettata, py-Drive\\/XDrive\\).
"""

import ntpath
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(HERE, 'data')
sys.path.insert(0, ROOT)

from py_portapack.model import paths as P  # noqa: E402
from py_portapack.model import vbcompat as V  # noqa: E402


class TempRoot(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def mkdir(self, *parts):
        path = os.path.join(self.root, *parts)
        os.makedirs(path, exist_ok=True)
        return path


class TestDetectLayout(TempRoot):
    def test_nothing_creates_py(self):
        lay = P.detect_layout(self.root)
        self.assertEqual(lay.kind, P.KIND_PY)
        self.assertEqual(lay.data_dir, os.path.join(self.root, 'py-PortaPack'))
        self.assertEqual(lay.drive_dir, os.path.join(self.root, 'py-PortaPack', 'py-Drive'))
        self.assertEqual(lay.menu_file, os.path.join(
            self.root, 'py-PortaPack', 'User', 'py-portapack_launcher', 'py-portapack.xml'))
        self.assertEqual(lay.menu_ini, os.path.join(
            self.root, 'py-PortaPack', 'User', 'py-portapack_launcher', 'py-PortaPack.ini'))
        self.assertEqual(lay.menu_bak, os.path.join(
            self.root, 'py-PortaPack', 'User', 'py-portapack_launcher', 'py-portapack.bak'))
        self.assertEqual(lay.backup_dir, os.path.join(
            self.root, 'py-PortaPack', 'Backups', 'py-portapack_launcher'))
        self.assertEqual(lay.names.backup_prefix, 'py-PortaPackLauncher_')
        self.assertFalse(os.listdir(self.root))     # detect non crea nulla

    def test_winpenpack_original_names(self):
        self.mkdir('winPenPack', 'XDrive')
        lay = P.detect_layout(self.root)
        self.assertEqual(lay.kind, P.KIND_WPP)
        self.assertEqual(lay.menu_file, os.path.join(
            self.root, 'winPenPack', 'User', 'winpenpack_launcher', 'winpenpack.xml'))
        self.assertEqual(lay.menu_ini, os.path.join(
            self.root, 'winPenPack', 'User', 'winpenpack_launcher', 'winPenPack.ini'))
        self.assertEqual(lay.drive_dir, os.path.join(self.root, 'winPenPack', 'XDrive'))
        self.assertEqual(lay.cache_dir, os.path.join(
            self.root, 'winPenPack', 'Cache', 'winpenpack_launcher'))
        self.assertEqual(lay.names.backup_prefix, 'winPenPackLauncher_')

    def test_real_case_kept(self):
        self.mkdir('WINPENPACK')
        lay = P.detect_layout(self.root)
        self.assertEqual(lay.kind, P.KIND_WPP)
        self.assertEqual(lay.data_dir, os.path.join(self.root, 'WINPENPACK'))

    def test_py_wins_over_winpenpack(self):
        self.mkdir('winPenPack')
        self.mkdir('py-PortaPack')
        self.assertEqual(P.detect_layout(self.root).kind, P.KIND_PY)

    def test_drive_rules(self):
        self.mkdir('py-PortaPack', 'XDrive')
        lay = P.detect_layout(self.root)
        self.assertEqual(lay.drive_name, 'XDrive')          # solo XDrive: si usa
        self.mkdir('py-PortaPack', 'py-Drive')
        self.assertEqual(P.detect_layout(self.root).drive_name, 'py-Drive')  # entrambe

    def test_all_four_combinations(self):
        # Cartella esterna e cartella dei launcher si scelgono in modo indipendente.
        for outer, kind in (('py-PortaPack', P.KIND_PY), ('winPenPack', P.KIND_WPP)):
            for drive in ('py-Drive', 'XDrive'):
                with self.subTest(outer=outer, drive=drive):
                    shutil.rmtree(self.root)
                    os.makedirs(self.root)
                    self.mkdir(outer, drive)
                    lay = P.detect_layout(self.root)
                    self.assertEqual(lay.kind, kind)
                    self.assertEqual(lay.drive_dir, os.path.join(self.root, outer, drive))

    def test_winpenpack_with_py_drive(self):
        self.mkdir('winPenPack', 'py-Drive')
        self.mkdir('winPenPack', 'XDrive')
        self.assertEqual(P.detect_layout(self.root).drive_name, 'py-Drive')

    def test_winpenpack_without_drive_creates_py_drive(self):
        self.mkdir('winPenPack')
        lay = P.detect_layout(self.root)
        self.assertEqual(lay.drive_name, 'py-Drive')
        P.initialize_environment(lay)
        self.assertEqual(os.listdir(lay.drive_dir), ['py-Launch.cfg'])
        self.assertFalse(os.path.exists(os.path.join(lay.data_dir, 'XDrive')))

    def test_language_file_and_templates(self):
        user = self.mkdir('py-PortaPack', 'User', 'py-portapack_launcher')
        lang = self.mkdir('py-PortaPack', 'User', 'py-portapack_launcher', 'Lang')
        for name in ('winpenpack_it.xml', 'winpenpack_en.xml', 'py-portapack_it.xml',
                     'winpenpack_xxx.xml', 'other.xml'):
            open(os.path.join(user, name), 'w').close()
        open(os.path.join(lang, 'winPenPack.it.ini'), 'w').close()
        lay = P.detect_layout(self.root)
        self.assertEqual(lay.menu_templates(), {
            'it': os.path.join(user, 'py-portapack_it.xml'),
            'en': os.path.join(user, 'winpenpack_en.xml')})
        self.assertEqual(lay.language_file('it'), os.path.join(lang, 'winPenPack.it.ini'))
        self.assertEqual(lay.language_file('en'), os.path.join(lang, 'py-PortaPack.en.ini'))


class TestInitializeEnvironment(TempRoot):
    EXPECTED = ['Backups', 'Bin', 'Cache', 'Documents', 'Downloads', 'Lib', 'User']

    def test_py(self):
        lay = P.detect_layout(self.root)
        self.assertEqual(P.initialize_environment(lay), [])
        self.assertEqual(sorted(os.listdir(lay.data_dir)), sorted(self.EXPECTED + ['py-Drive']))
        self.assertTrue(os.path.isdir(lay.lang_dir))
        self.assertTrue(os.path.isdir(lay.backup_dir))
        self.assertTrue(os.path.isdir(lay.cache_dir))
        with open(os.path.join(DATA, 'X-Launcher.cfg'), 'rb') as f:
            original = f.read()
        with open(os.path.join(lay.drive_dir, 'py-Launch.cfg'), 'rb') as f:
            self.assertEqual(f.read(), original)    # stesso contenuto dell'originale

    def test_wpp_cfg_identical_to_zip(self):
        self.mkdir('winPenPack', 'XDrive')
        lay = P.detect_layout(self.root)
        P.initialize_environment(lay)
        with open(os.path.join(DATA, 'X-Launcher.cfg'), 'rb') as f:
            original = f.read()
        with open(os.path.join(lay.drive_dir, 'X-Launcher.cfg'), 'rb') as f:
            self.assertEqual(f.read(), original)

    def test_existing_cfg_untouched(self):
        # Qualunque cfg gia' presente (anche il vecchio py-Launcher.cfg) basta.
        for name in ('X-Launcher.cfg', 'py-Launcher.cfg', 'py-Launch.cfg'):
            with self.subTest(cfg=name):
                shutil.rmtree(self.root)
                drive = self.mkdir('py-PortaPack', 'py-Drive')
                with open(os.path.join(drive, name), 'w') as f:
                    f.write('mio')
                P.initialize_environment(P.detect_layout(self.root))
                self.assertEqual(os.listdir(drive), [name])


class TestRelativeToAbsolute(unittest.TestCase):
    CUR = 'C:\\Pack'

    def r2a(self, s):
        return P.relative_to_absolute(s, self.CUR)

    def test_cases(self):
        self.assertEqual(self.r2a(''), '')
        self.assertEqual(self.r2a('http://x/y'), 'http://x/y')
        self.assertEqual(self.r2a('WWW.x.it'), 'WWW.x.it')
        self.assertEqual(self.r2a('winPenPack\\Bin'), 'C:\\Pack\\winPenPack\\Bin')
        self.assertEqual(self.r2a('./'), 'C:\\Pack\\')
        self.assertEqual(self.r2a('..\\Other'), 'C:\\Other')
        self.assertEqual(self.r2a('$cmd.exe'), 'cmd.exe')
        self.assertEqual(self.r2a('$ASuite\\a.exe'), 'C:\\Pack\\a.exe')
        self.assertEqual(self.r2a('$Drive\\Tools\\a.exe'), 'C:\\Tools\\a.exe')
        self.assertEqual(self.r2a('$DRIVE'), 'C:\\')
        self.assertEqual(self.r2a('D:\\x\\..\\y'), 'D:\\y')
        self.assertEqual(self.r2a('\\x'), ntpath.abspath('\\x'))
        with self.assertRaises(ValueError):
            self.r2a('a|b')

    def test_absolute_to_relative(self):
        a2r = P.absolute_to_relative
        self.assertEqual(a2r('C:\\Pack', self.CUR), '$ASuite')
        self.assertEqual(a2r('c:\\pack\\Bin\\a.exe', self.CUR), 'Bin\\a.exe')
        self.assertEqual(a2r('C:\\Other\\a.exe', self.CUR), '$Drive\\Other\\a.exe')
        self.assertEqual(a2r('D:\\a.exe', self.CUR), 'D:\\a.exe')
        meta = P.absolute_to_meta_relative
        self.assertEqual(meta('C:\\Pack\\Bin', self.CUR), '$ASuite\\Bin')
        self.assertEqual(meta('Bin', self.CUR), 'Bin')
        self.assertTrue(P.is_same_drive('C:\\x', self.CUR))
        self.assertFalse(P.is_same_drive('D:\\x', self.CUR))
        self.assertTrue(P.is_in_dir('Cache\\K_1.ico', 'C:\\Pack\\Cache', self.CUR))


class TestLaunchers(TempRoot):
    def test_launcher_names(self):
        self.assertTrue(P.is_launcher_path('C:\\P\\winPenPack\\XDrive\\X-Zen.exe'))
        self.assertTrue(P.is_launcher_path('C:\\P\\py-PortaPack\\py-Drive\\py-Zen.exe'))
        self.assertTrue(P.is_launcher_path('C:\\P\\py-PortaPack\\py-Drive\\X-Zen.exe'))
        self.assertFalse(P.is_launcher_path('C:\\P\\py-PortaPack\\Bin\\py-Zen.exe'))
        self.assertEqual(P.launcher_ini('C:\\D\\py-Zen.exe'), 'C:\\D\\py-Zen.ini')
        self.assertEqual(P.launcher_base_name('py-Firefox.exe'), 'Firefox')
        self.assertEqual(P.launcher_base_name('X-Firefox.ini'), 'Firefox')
        self.assertIsNone(P.launcher_base_name('firefox.exe'))

    def test_find_launcher_py_first(self):
        for name in ('X-Zen.exe', 'py-Zen.exe', 'X-Vlc.exe'):
            open(os.path.join(self.root, name), 'w').close()
        self.assertEqual(P.find_launcher(self.root, 'Zen'), os.path.join(self.root, 'py-Zen.exe'))
        self.assertEqual(P.find_launcher(self.root, 'Vlc'), os.path.join(self.root, 'X-Vlc.exe'))
        self.assertIsNone(P.find_launcher(self.root, 'Nessuno'))


class TestVbCompat(unittest.TestCase):
    def test_cint(self):
        self.assertEqual(V.vb_cint(' 12 '), 12)
        self.assertEqual(V.vb_cint('2.5'), 2)       # arrotondamento bancario
        self.assertEqual(V.vb_cint('3.5'), 4)
        self.assertEqual(V.vb_cint('&HFF'), 255)
        self.assertEqual(V.vb_cint('&HFFFFFFFF'), -1)
        self.assertEqual(V.vb_cint('&O17'), 15)
        self.assertEqual(V.vb_cint(True), -1)
        for bad in ('', 'x', '1,5x'):
            with self.assertRaises(ValueError):
                V.vb_cint(bad)
        with self.assertRaises(OverflowError):
            V.vb_cint('3000000000')

    def test_extension(self):
        self.assertEqual(V.net_get_extension('a.EXE'), '.EXE')
        self.assertEqual(V.net_get_extension('.bashrc'), '.bashrc')
        self.assertEqual(V.net_get_extension('a.'), '')
        self.assertEqual(V.net_get_extension('d.x\\a'), '')
        self.assertEqual(V.net_change_extension('a\\b.xml', '.bak'), 'a\\b.bak')
        self.assertEqual(V.net_change_extension('a.d\\b', '.bak'), 'a.d\\b.bak')

    def test_trim(self):
        self.assertEqual(V.net_trim('\u00a0 a \r\n'), 'a')



class TestBundledNames(unittest.TestCase):
    """Modelli del menu e file di lingua inclusi, con i nomi di py-PortaPack."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_bundled_templates_for_py_layout(self):
        lay = P.detect_layout(self.tmp)
        P.initialize_environment(lay)
        found = lay.menu_templates()
        self.assertEqual(sorted(found), ['en', 'es', 'it', 'sv'])
        for path in found.values():
            self.assertTrue(os.path.basename(path).startswith('py-portapack_'))
            with open(path, encoding='utf-8') as f:
                self.assertNotIn('winpenpack', f.read().lower())

    def test_user_templates_win(self):
        lay = P.detect_layout(self.tmp)
        P.initialize_environment(lay)
        own = os.path.join(lay.user_dir, 'py-portapack_it.xml')
        open(own, 'w').close()
        self.assertEqual(lay.menu_templates(), {'it': own})

    def test_no_bundled_templates_for_winpenpack(self):
        os.makedirs(os.path.join(self.tmp, 'winPenPack'))
        lay = P.detect_layout(self.tmp)
        P.initialize_environment(lay)
        self.assertEqual(lay.menu_templates(), {})

    def test_bundled_language_files(self):
        from py_portapack.i18n import bundled_file
        for culture in ('en', 'es', 'it', 'sv'):
            self.assertTrue(os.path.isfile(bundled_file(culture)), culture)
            self.assertTrue(os.path.basename(bundled_file(culture)).startswith('py-PortaPack.'))

if __name__ == '__main__':
    unittest.main()


class FolderIconsTest(TempRoot):
    """install_folder_icons (aggiunta 1.0b2): icone alternative in FolderIcons."""

    def test_copia_solo_le_mancanti(self):
        src = os.path.join(self.root, 'src')
        os.makedirs(src)
        for name, data in (('oro.ico', b'oro'), ('oro_pieno.ico', b'pieno'), ('leggimi.txt', b'x')):
            with open(os.path.join(src, name), 'wb') as f:
                f.write(data)
        layout = P.detect_layout(self.root)
        self.assertEqual(P.install_folder_icons(layout, src), [])
        dest = layout.folder_icons_dir
        self.assertEqual(sorted(os.listdir(dest)), ['oro.ico', 'oro_pieno.ico'])
        # un'icona modificata dall'utente resta; una cancellata torna
        with open(os.path.join(dest, 'oro.ico'), 'wb') as f:
            f.write(b'mia')
        os.remove(os.path.join(dest, 'oro_pieno.ico'))
        self.assertEqual(P.install_folder_icons(layout, src), [])
        with open(os.path.join(dest, 'oro.ico'), 'rb') as f:
            self.assertEqual(f.read(), b'mia')
        self.assertTrue(os.path.isfile(os.path.join(dest, 'oro_pieno.ico')))

    def test_sorgente_mancante(self):
        layout = P.detect_layout(self.root)
        self.assertEqual(P.install_folder_icons(layout, os.path.join(self.root, 'nessuna')), [])
        self.assertFalse(os.path.isdir(layout.folder_icons_dir))

    def _src(self, icons):
        src = os.path.join(self.root, 'src')
        os.makedirs(src, exist_ok=True)
        for name, data in icons:
            with open(os.path.join(src, name), 'wb') as f:
                f.write(data)
        return src

    def test_con_winpenpack_le_icone_vanno_in_py_portapack(self):
        self.mkdir('winPenPack')
        src = self._src((('oro.ico', b'oro'),))
        layout = P.detect_layout(self.root)
        self.assertEqual(layout.kind, P.KIND_WPP)
        self.assertEqual(layout.folder_icons_dir, ntpath.join(
            self.root, 'py-PortaPack', 'User', 'py-portapack_launcher', 'FolderIcons'))
        self.assertEqual(P.install_folder_icons(layout, src), [])
        self.assertTrue(os.path.isfile(os.path.join(layout.folder_icons_dir, 'oro.ico')))
        self.assertFalse(os.path.isdir(os.path.join(layout.user_dir, 'FolderIcons')))
        # la py-PortaPack\ con le sole icone non cambia la cartella del menu
        self.assertEqual(P.detect_layout(self.root).kind, P.KIND_WPP)
        # con qualcos'altro dentro py-PortaPack\ invece si', come prima
        self.mkdir('py-PortaPack', 'py-Drive')
        self.assertEqual(P.detect_layout(self.root).kind, P.KIND_PY)

    def test_solo_icone_senza_winpenpack(self):
        self.mkdir('py-PortaPack', 'User', 'py-portapack_launcher', 'FolderIcons')
        self.assertEqual(P.detect_layout(self.root).kind, P.KIND_PY)

    def test_copie_identiche_in_winpenpack(self):
        wpp = self.mkdir('winPenPack', 'User', 'winpenpack_launcher', 'FolderIcons')
        src = self._src((('oro.ico', b'oro'), ('verde.ico', b'verde')))
        for name, data in (('oro.ico', b'oro'), ('verde.ico', b'mia'),
                           ('copia di oro.ico', b'oro'), ('altra.ico', b'altra')):
            with open(os.path.join(wpp, name), 'wb') as f:
                f.write(data)
        layout = P.detect_layout(self.root)
        P.install_folder_icons(layout, src)
        moved = P.duplicate_wpp_folder_icons(layout, src)
        py_oro = ntpath.join(layout.folder_icons_dir, 'oro.ico')
        self.assertEqual(moved, {ntpath.join(wpp, 'copia di oro.ico'): py_oro,
                                 ntpath.join(wpp, 'oro.ico'): py_oro})
        self.assertEqual(P.remove_files(moved), [])
        self.assertEqual(sorted(os.listdir(wpp)), ['altra.ico', 'verde.ico'])

    def test_icona_py_modificata_non_cancella(self):
        wpp = self.mkdir('winPenPack', 'User', 'winpenpack_launcher', 'FolderIcons')
        src = self._src((('oro.ico', b'oro'),))
        with open(os.path.join(wpp, 'oro.ico'), 'wb') as f:
            f.write(b'oro')
        layout = P.detect_layout(self.root)
        py = self.mkdir('py-PortaPack', 'User', 'py-portapack_launcher', 'FolderIcons')
        with open(os.path.join(py, 'oro.ico'), 'wb') as f:
            f.write(b'mia')
        self.assertEqual(P.duplicate_wpp_folder_icons(layout, src), {})

    def test_voci_del_menu_spostate(self):
        from py_portapack.model.menu import MenuItem, MenuNode
        wpp = self.mkdir('winPenPack', 'User', 'winpenpack_launcher', 'FolderIcons')
        old = ntpath.join(wpp, 'oro.ico')
        new = ntpath.join(self.root, 'py-PortaPack', 'User', 'py-portapack_launcher',
                          'FolderIcons', 'oro.ico')
        root = MenuNode('radice')
        cat = MenuNode('Giochi')
        cat.icon_source_path = P.absolute_to_relative(old, self.root)
        item = MenuItem('x')
        item.icon_source_path = 'Bin\\x.exe'
        cat.children.append(item)
        root.children.append(cat)
        self.assertTrue(P.retarget_icons(root, {old: new}, self.root))
        self.assertEqual(cat.icon_source_path, P.absolute_to_relative(new, self.root))
        self.assertEqual(item.icon_source_path, 'Bin\\x.exe')
        self.assertFalse(P.retarget_icons(root, {old: new}, self.root))

    def test_icone_del_repository(self):
        from py_portapack.app import folder_icons_source
        names = os.listdir(folder_icons_source())
        for name in ('oro.ico', 'oro_pieno.ico', 'bronzo_pieno.ico', 'verde_O.ico'):
            self.assertIn(name, names)
