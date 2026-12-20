# -*- coding: utf-8 -*-
# Parte di py-PortaPack (GPL v3 o successiva): collegamenti Desktop e "Invia a" (2.0b2).
"""Test di ShortcutManager (cartelle finte) e della scrittura di un .lnk vero in TEMP."""

import os
import shutil
import sys
import tempfile
import unittest

from py_portapack.model import MenuItem, MenuNode
from py_portapack.shell.shortcuts import (DESKTOP, SEND_TO, SW_SHOWMAXIMIZED, ShortcutManager,
                                          shortcut_file_name, write_shell_link)


def _item(text, desktop=False, send_to=False):
    it = MenuItem(text)
    it.link = 'C:\\Programmi\\' + text + '.exe'
    it.shortcut_desktop = desktop
    it.send_to = send_to
    return it


class TestShortcutManager(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.dirs = {DESKTOP: os.path.join(self.tmp, 'Desktop'),
                     SEND_TO: os.path.join(self.tmp, 'SendTo')}
        for d in self.dirs.values():
            os.makedirs(d)
        self.written = []

        def writer(file_name, target, *rest):
            self.written.append((file_name, target) + rest)
            open(file_name, 'w').close()
        self.writer = writer

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def mgr(self, first=True, send_to_off=False):
        return ShortcutManager(self.tmp, first, lambda: send_to_off, self.writer,
                               lambda kind: self.dirs[kind])

    def test_sync_creates_and_removes(self):
        root = MenuNode('root')
        a, b = _item('Alfa', desktop=True), _item('Beta', send_to=True)
        root.add(a)
        root.add(b)
        m = self.mgr()
        m.sync(root)
        alfa = os.path.join(self.dirs[DESKTOP], 'Alfa.lnk')
        beta = os.path.join(self.dirs[SEND_TO], 'Beta.lnk')
        self.assertTrue(os.path.isfile(alfa))
        self.assertTrue(os.path.isfile(beta))
        a.shortcut_desktop = False            # cambio di proprieta'
        m.sync(root)
        self.assertFalse(os.path.exists(alfa))
        self.assertTrue(os.path.isfile(beta))
        m.on_stop()                           # chiusura del menu
        self.assertFalse(os.path.exists(beta))

    def test_existing_shortcut_is_not_touched(self):
        root = MenuNode('root')
        root.add(_item('Alfa', desktop=True))
        mine = os.path.join(self.dirs[DESKTOP], 'Alfa.lnk')
        with open(mine, 'w') as f:
            f.write('mio')
        m = self.mgr()
        m.sync(root)
        m.on_stop()
        with open(mine) as f:
            self.assertEqual(f.read(), 'mio')
        self.assertEqual(self.written, [])

    def test_only_first_instance_and_send_to_off(self):
        root = MenuNode('root')
        root.add(_item('Alfa', desktop=True, send_to=True))
        self.mgr(first=False).sync(root)
        self.assertEqual(self.written, [])
        self.mgr(send_to_off=True).sync(root)
        self.assertEqual([os.path.basename(w[0]) for w in self.written], ['Alfa.lnk'])
        self.assertTrue(self.written[0][0].startswith(self.dirs[DESKTOP]))

    def test_rename_moves_shortcut(self):
        root = MenuNode('root')
        a = _item('Alfa', desktop=True)
        root.add(a)
        m = self.mgr()
        m.sync(root)
        a.text = 'Gamma'
        m.sync(root)
        names = sorted(os.listdir(self.dirs[DESKTOP]))
        self.assertEqual(names, ['Gamma.lnk'])

    def test_file_name(self):
        self.assertEqual(shortcut_file_name('C:\\D', 'A/B: c'), 'C:\\D\\A_B_ c.lnk')
        self.assertEqual(shortcut_file_name('C:\\D', 'x.LNK'), 'C:\\D\\x.LNK')


@unittest.skipUnless(sys.platform == 'win32', 'solo Windows')
class TestWriteShellLink(unittest.TestCase):
    def test_real_lnk(self):
        tmp = tempfile.mkdtemp()
        try:
            target = os.path.join(os.environ.get('SystemRoot', 'C:\\Windows'), 'notepad.exe')
            lnk = os.path.join(tmp, 'Prova.lnk')
            write_shell_link(lnk, target, '/A', tmp, 'Descrizione', '', SW_SHOWMAXIMIZED)
            with open(lnk, 'rb') as f:
                data = f.read()
            self.assertEqual(data[:4], b'\x4c\x00\x00\x00')          # HeaderSize
            self.assertIn(b'notepad', data.lower())
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    unittest.main()
