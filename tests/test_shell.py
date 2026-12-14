# -*- coding: utf-8 -*-
# Parte di py-PortaPack (GPL v3 o successiva): test di shell.launch e shell.mru.
"""Test dell'avvio delle voci (ItemShell) e dei recenti (MRUQueue)."""

import os
import shutil
import tempfile
import unittest

from py_portapack.model import (AutorunMode, MenuGroupSoftware, MenuItem, MenuNode,
                                MenuSeparator, Options, WindowState, detect_layout,
                                initialize_environment)
from py_portapack.model.options import SECTION_HTTP
from py_portapack.shell.launch import ItemShell, ShellError
from py_portapack.shell.mru import MruQueue


class Recorder:
    """Executor finto: registra le chiamate e risponde secondo `ok`."""

    def __init__(self, ok=lambda file: True):
        self.calls = []
        self.ok = ok

    def __call__(self, file, params, work_dir, window_state, as_admin):
        self.calls.append((file, params, work_dir, window_state, as_admin))
        return self.ok(file)


class ShellBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.tmp, 'py-PortaPack'))
        self.layout = detect_layout(self.tmp)
        initialize_environment(self.layout)
        self.options = Options(self.layout.menu_ini, self.tmp)
        self.rec = Recorder()
        self.messages, self.notices, self.done = [], [], []
        self.running = set()
        self.shell = self.make_shell()

    def make_shell(self):
        return ItemShell(self.layout, self.options, executor=self.rec,
                         process_running=lambda n: os.path.basename(n).lower() in self.running,
                         message=lambda k, *a: self.messages.append((k,) + a),
                         notify=lambda k, *a: self.notices.append((k,) + a),
                         executed=self.done.append, os_major=10)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def touch(self, *parts):
        path = os.path.join(self.tmp, *parts)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        open(path, 'w').close()
        return path

    def item(self, link, **kw):
        it = MenuItem(kw.pop('text', 'Prog'))
        it.link = link
        for k, v in kw.items():
            setattr(it, k, v)
        return it


class TestItemShell(ShellBase):
    def test_exe_relative(self):
        exe = self.touch('py-PortaPack', 'Bin', 'App', 'app.exe')
        it = self.item('.\\py-PortaPack\\Bin\\App\\app.exe', parameters='-x')
        self.shell.execute(it)
        self.assertEqual(self.rec.calls, [(exe, '-x', os.path.dirname(exe), 0, False)])
        self.assertEqual(self.done, [it])
        self.assertEqual(self.notices, [])

    def test_exe_working_dir_and_state(self):
        exe = self.touch('a', 'app.exe')
        it = self.item(exe, working_dir=self.tmp, window_state=int(WindowState.MAXIMIZED))
        self.shell.execute(it)
        self.assertEqual(self.rec.calls[0][2:], (self.tmp, 2, False))

    def test_as_admin_from_item_and_menu(self):
        exe = self.touch('app.exe')
        self.shell.execute(self.item(exe, as_admin=True))
        self.assertTrue(self.rec.calls[-1][4])
        self.assertEqual(self.notices, [('MSG_PGM_EXECUTED_ASADMIN', 'Prog')])
        self.shell.execute(self.item(exe), as_admin=True)
        self.assertTrue(self.rec.calls[-1][4])

    def test_as_admin_ignored_on_xp(self):
        self.shell.os_major = 5
        self.shell.execute(self.item(self.touch('app.exe'), as_admin=True))
        self.assertFalse(self.rec.calls[0][4])

    def test_document_opens_itself(self):
        doc = self.touch('doc.txt')
        self.shell.execute(self.item(doc, parameters='ignorati'))
        self.assertEqual(self.rec.calls, [(doc, '', self.tmp, 0, False)])

    def test_document_primary_association(self):
        doc = self.touch('doc.txt')
        self.options.set_associated_program('txt', 'C:\\Ed\\ed.exe')
        self.shell.execute(self.item(doc))
        self.assertEqual(self.rec.calls, [('C:\\Ed\\ed.exe', '"' + doc + '"', self.tmp, 0, False)])

    def test_document_order_without_priority(self):
        doc = self.touch('doc.txt')
        self.options.set_associated_program('txt', 'P.exe')
        self.options.set_associated_program_alt('txt', 'A.exe')
        self.rec.ok = lambda f: f == 'A.exe'
        self.shell.execute(self.item(doc))
        self.assertEqual([c[0] for c in self.rec.calls], ['P.exe', doc, 'A.exe'])

    def test_document_order_with_priority(self):
        doc = self.touch('doc.txt')
        self.options.set_associated_program('txt', 'P.exe')
        self.options.set_associated_program_alt('txt', 'A.exe')
        self.rec.ok = lambda f: f == doc
        self.shell.execute(self.item(doc, associations_priority=True))
        self.assertEqual([c[0] for c in self.rec.calls], ['P.exe', 'A.exe', doc])

    def test_bat_goes_through_associations(self):
        # FEDELTA': solo .exe e' confrontato; .bat non riceve i parametri.
        bat = self.touch('run.bat')
        self.shell.execute(self.item(bat, parameters='-p'))
        self.assertEqual(self.rec.calls, [(bat, '', self.tmp, 0, False)])

    def test_cafe(self):
        doc = self.touch('doc.odt')
        cafe = os.path.join(self.layout.bin_dir, 'cafe')
        os.makedirs(cafe)
        with open(os.path.join(cafe, 'cafe.ini'), 'w') as f:
            f.write('[associations]\nodt=writer.exe\n[alternative]\nodt=Host\n')
        seen = []
        self.rec.ok = lambda f: (seen.append(os.getcwd()), f == 'writer.exe')[1]
        before = os.getcwd()
        self.shell.execute(self.item(doc))
        self.assertEqual([c[0] for c in self.rec.calls], [doc, 'writer.exe'])
        self.assertEqual(os.path.normcase(seen[-1]), os.path.normcase(cafe))
        self.assertEqual(os.getcwd(), before)

    def test_unable_to_start(self):
        self.rec.ok = lambda f: False
        it = self.item(self.touch('doc.txt'))
        self.shell.execute(it)
        self.assertEqual(self.messages, [('MSG_UNABLE_START_APPLICATION', 'Prog')])
        self.assertEqual(self.done, [it])          # FEDELTA': conta come eseguito

    def test_folder(self):
        folder = os.path.join(self.tmp, 'Docs')
        os.makedirs(folder)
        self.shell.execute(self.item(folder, parameters='/e'))
        self.assertEqual(self.rec.calls, [(folder, '/e', '', 0, False)])

    def test_folder_missing(self):
        it = self.item(os.path.join(self.tmp, 'nonce'))
        with self.assertRaises(ShellError) as cm:
            self.shell.execute(it)
        self.assertEqual(cm.exception.key, 'MSG_FOLDER_NOT_EXIST')
        self.assertEqual(self.done, [])

    def test_no_link(self):
        self.shell.execute(self.item(''))
        self.assertEqual(self.messages, [('MSG_UNABLE_START_APPLICATION', 'Prog')])
        self.assertEqual(self.done, [])

    def test_url_with_firefox_launcher(self):
        ff = self.touch('py-PortaPack', 'py-Drive', 'py-Firefox.exe')
        self.shell.execute(self.item('https://example.org'))
        self.assertEqual(self.rec.calls, [(ff, 'https://example.org', self.tmp, 0, False)])

    def test_url_default_browser(self):
        self.shell.execute(self.item('http://example.org'))
        self.assertEqual(self.rec.calls, [('http://example.org', '', self.tmp, 0, False)])

    def test_url_suite_browser(self):
        self.options.default_suite_browser = 'Opera'
        self.options.set_protocol_command(SECTION_HTTP, 'Opera', self.tmp + '\\o.exe %1')
        self.shell.execute(self.item('http://e.org'))
        self.assertEqual(self.rec.calls[0][:2], (self.tmp + '\\o.exe ', 'http://e.org'))

    def test_url_http_application_set(self):
        self.touch('py-PortaPack', 'py-Drive', 'py-Firefox.exe')
        self.options.set_protocol_application(SECTION_HTTP, 'Opera')
        self.shell.execute(self.item('http://e.org'))
        self.assertEqual(self.rec.calls[0][0], 'http://e.org')

    def test_group(self):
        a, b = self.touch('a.exe'), self.touch('b.exe')
        g = MenuGroupSoftware('G')
        g.links = [a, b]
        g.window_state = 1
        self.shell.execute(g)
        self.assertEqual([(c[0], c[3]) for c in self.rec.calls], [(a, 1), (b, 1)])
        self.assertEqual(self.done, [g])

    def test_separator(self):
        with self.assertRaises(ValueError):
            self.shell.execute(MenuSeparator())

    def test_if_no_instances(self):
        exe = self.touch('app.exe')
        self.running.add('app.exe')
        self.shell.execute(self.item(exe), notify=False, if_no_instances=True)
        self.assertEqual(self.rec.calls, [])
        self.running.clear()
        self.shell.execute(self.item(exe), notify=False, if_no_instances=True)
        self.assertEqual(len(self.rec.calls), 1)

    def test_autorun(self):
        root = MenuNode('root')
        cat = MenuNode('cat')
        root.add(cat)
        names = {}
        for mode in AutorunMode:
            it = self.item(self.touch(f'{mode.name}.exe'), autorun_mode=int(mode))
            names[mode] = it.link
            cat.add(it)
        cat.add(MenuSeparator())
        self.shell.autorun(root, on_start=True)
        self.assertEqual([c[0] for c in self.rec.calls],
                         [names[AutorunMode.ON_STARTUP_ALWAYS], names[AutorunMode.IF_NO_INSTANCES]])
        self.rec.calls.clear()
        self.shell.autorun(root, on_start=False)
        self.assertEqual([c[0] for c in self.rec.calls], [names[AutorunMode.ON_SHUTDOWN]])
        self.assertEqual(self.done, [])

    def test_open_program_folder(self):
        exe = self.touch('Bin', 'app.exe')
        self.shell.open_program_folder(self.item(exe))
        self.assertEqual(self.rec.calls[0][0], os.path.dirname(exe))
        with self.assertRaises(ShellError):
            self.shell.open_program_folder(self.item(os.path.join(self.tmp, 'no', 'x.exe')))



class TestChildEnvironment(unittest.TestCase):
    """winapi.child_environment (1.0b3): niente variabili Qt del menu ai figli."""

    def setUp(self):
        import sys
        from unittest import mock
        self.meipass = r'C:\Temp\_MEI12345'
        self.patches = [mock.patch.object(sys, 'frozen', True, create=True),
                        mock.patch.object(sys, '_MEIPASS', self.meipass, create=True)]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()

    def test_exe(self):
        from py_portapack.shell import winapi
        env = winapi.child_environment({
            'QT_PLUGIN_PATH': self.meipass + r'\PySide6\plugins',
            'QML2_IMPORT_PATH': 'x',
            'Path': self.meipass + '\\PySide6;C:\\Windows;C:\\_mei12345\\..\\Temp\\_MEI12345\\;'
                    'C:\\Temp\\_MEI123456',
            '_PYI_ARCHIVE_FILE': 'a', 'OTHER': 'y'})
        self.assertEqual(env, {'Path': 'C:\\Windows;C:\\Temp\\_MEI123456', 'OTHER': 'y',
                               'PYINSTALLER_RESET_ENVIRONMENT': '1'})

    def test_sorgenti(self):
        import sys
        from py_portapack.shell import winapi
        sys.frozen = False
        env = {'QT_PLUGIN_PATH': 'q', 'PATH': 'p'}
        self.assertEqual(winapi.child_environment(env), env)

    def test_ambiente_ripristinato(self):
        from unittest import mock
        from py_portapack.shell import winapi
        seen = {}

        def fake(_info):
            seen.update(os.environ)
            return 1
        with mock.patch.dict(os.environ, {'QT_PLUGIN_PATH': 'q'}), \
                mock.patch.object(winapi.ctypes.windll.shell32, 'ShellExecuteExW', fake):
            before = dict(os.environ)
            winapi.shell_execute('nessun-file.pdf')
            self.assertEqual(dict(os.environ), before)
        self.assertNotIn('QT_PLUGIN_PATH', seen)
        self.assertEqual(seen.get('PYINSTALLER_RESET_ENVIRONMENT'), '1')

class TestMru(ShellBase):
    def leaves(self, *names):
        return [MenuItem(n) for n in names]

    def test_queue(self):
        changes = []
        q = MruQueue(3, changed=lambda: changes.append(1))
        a, b, c, d = self.leaves('a', 'b', 'c', 'd')
        for x in (a, b, c):
            q.add(x)
        q.add(a)
        self.assertEqual(q.newest_first(), [a, c, b])
        q.add(d)
        self.assertEqual(q.newest_first(), [d, a, c])
        q.max_size = 2
        self.assertEqual(q.newest_first(), [d, a])
        q.remove(d)
        self.assertEqual(q.newest_first(), [a])
        self.assertEqual(len(changes), 7)

    def test_save_and_load(self):
        root = MenuNode('root')
        a, b, c = self.leaves('A', 'B', 'C')
        sep = MenuSeparator()
        for x in (a, sep, b, c):
            root.add(x)
        q = MruQueue(5)
        for x in (a, b, c):
            q.add(x)
        q.save(self.options)
        with open(self.layout.menu_ini, 'rb') as f:
            self.assertIn(b'[MRU]\r\nMRUItem0=C\r\nMRUItem1=B\r\nMRUItem2=A\r\n', f.read())
        q2 = MruQueue(5)
        q2.load(root, Options(self.layout.menu_ini, self.tmp))
        self.assertEqual(q2.newest_first(), [c, b, a])

    def test_load_skips_missing_and_uses_first_title(self):
        root = MenuNode('root')
        first, dup = self.leaves('X', 'X')
        root.add(first)
        root.add(dup)
        self.options.set_mru_titles(['X', 'Sparito'])
        q = MruQueue(5)
        q.load(root, Options(self.layout.menu_ini, self.tmp))
        self.assertEqual(q.newest_first(), [first])


if __name__ == '__main__':
    unittest.main()
