# -*- coding: utf-8 -*-
# Parte di py-PortaPack (GPL v3 o successiva): elevazione globale (2.0b2).
"""Test della copia elevata di supporto: la pipe vera, ma il server gira in un
thread di questo processo (niente UAC) e l'avvio dei programmi e' finto."""

import ntpath
import os
import shutil
import sys
import tempfile
import threading
import unittest

from py_portapack.model import MenuItem, MenuNode
from py_portapack.model.menu_xml import save_menu
from py_portapack.shell import elevation
from py_portapack.shell.launch import ItemShell



@unittest.skipUnless(sys.platform == 'win32', 'solo Windows')
class TestElevation(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.exe = ntpath.join(self.tmp, 'prova.exe')
        open(self.exe, 'w').close()
        self.menu = ntpath.join(self.tmp, 'menu.xml')
        root = MenuNode('root')
        item = MenuItem('Prova')
        item.link = self.exe
        root.add(item)
        save_menu(root, self.menu)
        self.runs = []
        self.fallbacks = []
        self.notices = []
        self.server = None

    def tearDown(self):
        if self.server is not None:
            self.server.join(5)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def start_server(self, executor=None):
        self.ops = elevation.ElevatedOperations(
            self.menu, self.tmp, launcher=self.launch, notify=self.notices.append,
            fallback=lambda *a: self.fallbacks.append(a) or True)
        return self.ops

    def launch(self, exe, params):
        """Al posto di "runas": il server parte in un thread, PID = questo processo."""
        import shlex
        args = shlex.split(params, posix=False)
        args = [a.strip('"') for a in args]
        i = args.index(elevation.HELPER_ARG)
        pipe, pid, sid, menu, cur = args[i + 1:i + 6]
        self.assertEqual(int(pid), os.getpid())
        self.assertEqual(sid, elevation.current_user_sid())
        self.server = threading.Thread(
            target=elevation.serve,
            args=(pipe, int(pid), sid, menu, cur,
                  lambda *a: self.runs.append(a) or True), daemon=True)
        self.server.start()
        return True

    def test_run_menu_item_through_pipe(self):
        ops = self.start_server()
        self.assertTrue(ops.execute_process(self.exe, '-x', self.tmp, 2))
        self.assertTrue(ops.execute_process(self.exe.upper(), '', '', 0))
        self.assertEqual(self.runs[0], (self.exe, '-x', self.tmp, 2, False))
        self.assertEqual(len(self.runs), 2)
        self.assertEqual(self.fallbacks, [])
        ops.terminate()
        self.server.join(5)
        self.assertFalse(self.server.is_alive())

    def test_path_not_in_menu_uses_runas(self):
        ops = self.start_server()
        other = ntpath.join(self.tmp, 'altro.exe')
        self.assertTrue(ops.execute_process(other, '', '', 0))
        self.assertEqual(self.runs, [])
        self.assertEqual(self.fallbacks, [(other, '', '', 0, True)])
        ops.terminate()

    def test_uac_refused(self):
        ops = elevation.ElevatedOperations(
            self.menu, self.tmp, launcher=lambda exe, params: False,
            notify=self.notices.append,
            fallback=lambda *a: self.fallbacks.append(a) or True)
        ops.execute_process(self.exe, '', '', 0)
        ops.execute_process(self.exe, '', '', 0)
        self.assertEqual(self.notices, ['MSG_ELEVATION_FAILED'])      # una volta sola
        self.assertEqual(len(self.fallbacks), 2)

    def test_item_shell_routes_admin(self):
        shell = ItemShell.__new__(ItemShell)
        shell.executor = lambda *a: self.fail('ShellExecute non atteso')
        calls = []

        class Fake:
            def execute_process(self, *a):
                calls.append(a)
                return True
        shell.elevated = Fake()
        self.assertTrue(shell.run(self.exe, '', '', 0, True))
        self.assertEqual(calls, [(self.exe, '', '', 0)])
        shell.executor = lambda *a: calls.append(('normale',) + a) or True
        shell.run(self.exe, '', '', 0, False)
        self.assertEqual(calls[-1][0], 'normale')

    def test_sddl_and_allowed(self):
        sddl = elevation.pipe_sddl('S-1-5-21-1-2-3-1001')
        self.assertIn('(A;;GRGW;;;S-1-5-21-1-2-3-1001)', sddl)
        with self.assertRaises(ValueError):
            elevation.pipe_sddl('S-1-5)(A;;GA;;;WD')
        self.assertTrue(elevation.is_allowed('C:\\A\\B.EXE', {'c:\\a\\b.exe'}))
        self.assertFalse(elevation.is_allowed('', {''}))
        self.assertEqual(elevation.menu_links(self.menu, self.tmp),
                         {ntpath.normcase(self.exe)})


if __name__ == '__main__':
    unittest.main()
