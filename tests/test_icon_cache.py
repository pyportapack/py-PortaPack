# -*- coding: utf-8 -*-
# Parte di py-PortaPack (GPL v3 o successiva): test dell'estrazione e della
# cache delle icone.
"""Test di shell/iconextract.py e ui/icon_cache.py (IconCacher).

L'icona di prova viene da python.exe, che ha sempre un'icona. I test che
usano Qt sono saltati se PySide6 non e' installato.
"""

import os
import shutil
import struct
import sys
import tempfile
import unittest

try:
    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    from PySide6.QtWidgets import QApplication
except ImportError:                     # pragma: no cover
    QApplication = None

from py_portapack.model import MenuItem, MenuNode
from py_portapack.model.paths import detect_layout
from py_portapack.shell.iconextract import build_ico, exe_icon, ico_from_pngs

PYTHON_EXE = getattr(sys, '_base_executable', '') or sys.executable


def ico_count(data: bytes) -> int:
    reserved, kind, count = struct.unpack_from('<HHH', data, 0)
    assert (reserved, kind) == (0, 1)
    return count


class TestIconExtract(unittest.TestCase):
    def test_exe_icon(self):
        data = exe_icon(PYTHON_EXE)
        self.assertIsNotNone(data)
        self.assertGreater(ico_count(data), 0)

    def test_no_icon(self):
        self.assertIsNone(exe_icon(os.path.join(tempfile.gettempdir(), 'non-esiste.exe')))
        with tempfile.NamedTemporaryFile(suffix='.exe', delete=False) as f:
            f.write(b'non un exe')
        try:
            self.assertIsNone(exe_icon(f.name))
        finally:
            os.remove(f.name)

    def test_build_ico(self):
        group = struct.pack('<HHH', 0, 1, 2) + struct.pack('<BBBBHHIH', 16, 16, 0, 0, 1, 32, 3, 1) \
            + struct.pack('<BBBBHHIH', 32, 32, 0, 0, 1, 32, 3, 2)
        data = build_ico(group, lambda i: b'abc' if i == 1 else None)   # la 2 manca
        self.assertEqual(ico_count(data), 1)
        self.assertTrue(data.endswith(b'abc'))
        self.assertIsNone(build_ico(b'', lambda i: None))

    def test_ico_from_pngs(self):
        data = ico_from_pngs([(16, 16, b'P1'), (256, 256, b'P22')])
        self.assertEqual(ico_count(data), 2)
        self.assertEqual(data[6], 16)
        self.assertEqual(data[6 + 16], 0)           # 256 si scrive 0
        self.assertTrue(data.endswith(b'P1P22'))


@unittest.skipIf(QApplication is None, 'PySide6 non installato')
class TestIconCacher(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        from py_portapack.ui.icon_cache import IconCacher
        self.tmp = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.tmp, 'py-PortaPack', 'Bin', 'Prog'))
        self.exe = os.path.join(self.tmp, 'py-PortaPack', 'Bin', 'Prog', 'prog.exe')
        shutil.copyfile(PYTHON_EXE, self.exe)
        self.layout = detect_layout(self.tmp)
        self.cacher = IconCacher(self.layout)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def item(self, link='py-PortaPack\\Bin\\Prog\\prog.exe') -> MenuItem:
        item = MenuItem('Prog')
        item.link = link
        return item

    def test_folder_name(self):
        self.assertEqual(self.layout.icons_dir,
                         os.path.join(self.tmp, 'py-PortaPack', 'py-PortaPack Icons'))

    def test_update_icon_numbers_files(self):
        a, b = self.item(), self.item()
        self.assertTrue(self.cacher.update_icon(a))
        self.assertTrue(self.cacher.update_icon(b))
        self.assertEqual(a.icon_cache_path, 'py-PortaPack\\py-PortaPack Icons\\0.ico')
        self.assertEqual(b.icon_cache_path, 'py-PortaPack\\py-PortaPack Icons\\1.ico')
        with open(os.path.join(self.layout.icons_dir, '0.ico'), 'rb') as f:
            self.assertEqual(f.read(), exe_icon(self.exe))   # icona intera dell'exe
        self.assertTrue(self.cacher.is_cached_icon(a.icon_cache_path))

    def test_icon_source(self):
        item = self.item()
        item.icon_source_path = 'py-PortaPack\\Bin\\Prog\\prog.exe'
        self.cacher.update_icon(item)
        self.assertTrue(item.icon_cache_path.endswith('0.ico'))
        ico = os.path.join(self.tmp, 'scelta.ico')
        with open(ico, 'wb') as f:
            f.write(exe_icon(self.exe))
        item.icon_source_path = 'scelta.ico'
        self.assertTrue(self.cacher.update_icon(item))
        self.assertEqual(item.icon_cache_path, '')      # il .ico si usa direttamente

    def test_document_uses_windows_icon(self):
        doc = os.path.join(self.tmp, 'py-PortaPack', 'Documents', 'nota.txt')
        os.makedirs(os.path.dirname(doc))
        with open(doc, 'w') as f:
            f.write('x')
        item = self.item('py-PortaPack\\Documents\\nota.txt')
        self.assertTrue(self.cacher.update_icon(item))
        path = os.path.join(self.tmp, item.icon_cache_path)
        with open(path, 'rb') as f:
            self.assertGreater(ico_count(f.read()), 0)

    def test_errors(self):
        from py_portapack.ui.icon_cache import IconError
        missing = self.item('py-PortaPack\\Bin\\Nope\\nope.exe')
        with self.assertRaises(IconError):
            self.cacher.update_icon(missing)
        missing.icon_cache_path = 'vecchia.ico'
        self.assertFalse(self.cacher.try_update_icon(missing))
        self.assertEqual(missing.icon_cache_path, '')
        cat = MenuNode('Cat')
        cat.icon_cache_path = 'x.ico'
        self.assertTrue(self.cacher.update_icon(cat))   # categoria senza icona scelta
        self.assertEqual(cat.icon_cache_path, '')

    def test_rebuild_and_clear(self):
        used, unused = self.item(), self.item()
        self.cacher.update_icon(used)
        self.cacher.update_icon(unused)
        os.remove(os.path.join(self.tmp, used.icon_cache_path))
        self.cacher.rebuild_icon(used.link, used.icon_cache_path)
        self.assertTrue(os.path.isfile(os.path.join(self.tmp, used.icon_cache_path)))
        other = os.path.join(self.layout.icons_dir, 'mia icona.ico')
        open(other, 'wb').close()
        old = os.path.join(self.layout.cache_dir, '7.ico')
        os.makedirs(self.layout.cache_dir)
        open(old, 'wb').close()
        root = MenuNode('root')
        root.add(used)
        removed = self.cacher.clear_unused_icons(root)
        self.assertEqual(sorted(os.path.basename(p) for p in removed), ['1.ico', '7.ico'])
        self.assertTrue(os.path.isfile(other))           # non creata dal menu: resta
        self.assertTrue(os.path.isfile(os.path.join(self.tmp, used.icon_cache_path)))

    def test_startup_rebuilds_missing_icons(self):
        from py_portapack.app import build_context
        user = os.path.join(self.tmp, 'py-PortaPack', 'User', 'py-portapack_launcher')
        os.makedirs(user)
        with open(os.path.join(user, 'py-portapack.xml'), 'w', encoding='utf-8') as f:
            f.write('<start>\n  <files>\n    <file name="Prog">\n'
                    '      <path>py-PortaPack\\Bin\\Prog\\prog.exe</path>\n'
                    '      <PathCache>py-PortaPack\\py-PortaPack Icons\\4.ico</PathCache>\n'
                    '    </file>\n  </files>\n</start>\n')
        ctx = build_context(self.tmp)
        self.assertIsNotNone(ctx.icons)
        self.assertTrue(os.path.isfile(os.path.join(self.layout.icons_dir, '4.ico')))


if __name__ == '__main__':
    unittest.main()
