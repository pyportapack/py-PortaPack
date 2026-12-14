# -*- coding: utf-8 -*-
# Parte di py-PortaPack (GPL v3 o successiva): test dell'interfaccia (PySide6, offscreen).
"""Test della finestra principale senza schermo (QT_QPA_PLATFORM=offscreen).

Saltati se PySide6 non e' installato.
"""

import os
import shutil
import tempfile
import unittest

try:
    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    from PySide6.QtWidgets import QApplication
except ImportError:                     # pragma: no cover
    QApplication = None

from py_portapack.model import MenuItem, MenuNode, Options

HERE = os.path.dirname(os.path.abspath(__file__))


@unittest.skipIf(QApplication is None, 'PySide6 non installato')
class TestMainWindow(unittest.TestCase):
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
        self.win.tray.hide()
        self.win.deleteLater()
        self.app.processEvents()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_first_choice_copies_template(self):
        self.assertTrue(os.path.isfile(self.ctx.layout.menu_file))
        self.assertFalse(self.ctx.options.automatic_culture)
        self.assertEqual(self.ctx.lang.culture, 'it')
        self.assertEqual(self.win.windowTitle(), 'py-PortaPack')

    def test_tree_matches_model(self):
        root = self.ctx.doc.root
        self.assertEqual(self.win.tree.topLevelItemCount(), len(root.children))
        first = self.win.tree.topLevelItem(0)
        self.assertEqual(first.text(0), root.children[0].text)
        self.assertEqual(self.win.tabs.tabText(0), 'Lista')

    def test_add_delete_and_rebuild(self):
        root = self.ctx.doc.root
        n = len(root.children)
        self.win.tree.setCurrentItem(None)
        self.win.insert_component(MenuNode('Nuova'))
        self.assertEqual(len(root.children), n + 1)
        self.assertEqual(root.children[-1].text, 'Nuova')
        item = MenuItem('Prog')
        item.link = 'C:\\x.exe'
        self.win.insert_component(item)             # dentro la categoria scelta
        self.assertEqual(root.children[-1].children, [item])
        self.win.move_up_level()
        self.assertIs(root.children[-1], item)
        self.win.move_sibling(-1)
        self.assertIs(root.children[-2], item)

    def test_execute_updates_mru_and_tray(self):
        self.ctx.options.active_mru = True
        self.ctx.options.active_sub_menu_mru = True
        self.win.apply_options()
        leaf = next(c for c in self.ctx.doc.root.walk() if isinstance(c, MenuItem))
        self.win.execute_item(leaf)
        self.assertEqual(self.ctx.mru.newest_first(), [leaf])
        self.assertEqual([a.text() for a in self.win.tray_recents.actions()],
                         [leaf.text.replace('&', '&&')])
        self.assertTrue(self.calls)

    def test_search(self):
        self.win.txt_search.setText('a')
        self.win.do_search()
        self.assertGreater(self.win.grid.rowCount(), 0)
        self.assertEqual(self.win.grid.horizontalHeaderItem(0).text(), 'Nome')

    def test_shutdown_saves(self):
        os.remove(self.ctx.layout.menu_file)
        self.ctx.shutdown()
        self.assertTrue(os.path.isfile(self.ctx.layout.menu_file))
        o = Options(self.ctx.layout.menu_ini, self.tmp)
        self.assertEqual(o.culture, 'it')


if __name__ == '__main__':
    unittest.main()
