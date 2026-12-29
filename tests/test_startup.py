# -*- coding: utf-8 -*-
# Parte di py-PortaPack (GPL v3 o successiva): test di splash, prima scelta,
# aggancio ai bordi e file trascinati da Esplora risorse.
"""Test di ui/startup.py e di InstallThisElement (PySide6, offscreen)."""

import os
import shutil
import tempfile
import unittest
from unittest import mock

try:
    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    from PySide6.QtCore import QRect
    from PySide6.QtWidgets import QApplication
except ImportError:                     # pragma: no cover
    QApplication = None

HERE = os.path.dirname(os.path.abspath(__file__))


@unittest.skipIf(QApplication is None, 'PySide6 non installato')
class TestDock(unittest.TestCase):
    def setUp(self):
        from py_portapack.ui.startup import dock_position
        self.dock = dock_position
        self.area = QRect(0, 0, 1000, 800)          # bordo 5% = 50 x 40

    def test_far_from_borders(self):
        self.assertIsNone(self.dock(QRect(300, 300, 200, 200), self.area, 5))

    def test_left_top(self):
        self.assertEqual(self.dock(QRect(30, 20, 200, 200), self.area, 5), (0, 0))

    def test_right_bottom(self):
        self.assertEqual(self.dock(QRect(760, 570, 200, 200), self.area, 5), (800, 600))

    def test_only_one_axis(self):
        self.assertEqual(self.dock(QRect(30, 300, 200, 200), self.area, 5), (0, 300))

    def test_area_offset(self):
        area = QRect(1920, 40, 1000, 800)            # secondo schermo, barra in alto
        self.assertEqual(self.dock(QRect(1950, 60, 200, 200), area, 5), (1920, 40))

    def test_percent_clamped(self):
        # 90% diventa 40%: 400 px di bordo orizzontale
        self.assertEqual(self.dock(QRect(350, 300, 200, 200), self.area, 90)[0], 0)
        self.assertIsNone(self.dock(QRect(30, 300, 200, 200), self.area, -5))

    def test_window_taller_than_area(self):
        self.assertEqual(self.dock(QRect(300, 100, 200, 900), self.area, 5), (300, 0))


@unittest.skipIf(QApplication is None, 'PySide6 non installato')
class TestStartupForms(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_first_choice_list(self):
        from py_portapack.ui.startup import FirstChoiceDialog, choose_template
        templates = {'it': r'X:\winpenpack_it.xml', 'en': r'X:\winpenpack_en.xml'}
        dialog = FirstChoiceDialog(templates)
        names = [dialog.lsb_menu_files.item(i).text()
                 for i in range(dialog.lsb_menu_files.count())]
        self.assertEqual(names, ['winpenpack_en.xml', 'winpenpack_it.xml'])
        self.assertEqual(dialog.selected_code(), 'en')
        dialog.lsb_menu_files.setCurrentRow(1)
        self.assertEqual(dialog.selected_code(), 'it')
        self.assertIsNone(choose_template({}))

    def test_qt_translator_yes_no(self):
        from PySide6.QtWidgets import QDialogButtonBox
        from py_portapack.ui.startup import install_qt_translator
        try:
            self.assertTrue(install_qt_translator(self.app, 'it'))
            box = QDialogButtonBox(QDialogButtonBox.StandardButton.Yes
                                   | QDialogButtonBox.StandardButton.No)
            texts = {b.text().replace('&', '') for b in box.buttons()}
            self.assertEqual(texts, {'Sì', 'No'})
        finally:
            install_qt_translator(self.app, 'en')

    def test_splash_icon(self):
        """Nello splash l'icona del pack, o quella di py-PortaPack senza pack."""
        from PySide6.QtWidgets import QLabel
        from py_portapack.ui.icons import app_icon
        from py_portapack.ui.startup import SplashScreen

        def shown(pack):
            splash = SplashScreen(pack)
            return next(x for x in splash.findChildren(QLabel) if not x.pixmap().isNull()).pixmap().toImage()
        plain = app_icon().pixmap(192, 192).toImage()
        self.assertEqual(shown(''), plain)
        for pack in ('Personal', 'Forge', 'Web'):
            self.assertEqual(shown(pack), app_icon(pack).pixmap(192, 192).toImage())
            self.assertNotEqual(shown(pack), plain)

    def test_splash_fades(self):
        from py_portapack.ui.startup import SplashScreen
        splash = SplashScreen()
        splash.start()
        for _ in range(25):
            splash._step_in()
        self.assertEqual(splash.windowOpacity(), 1.0)
        splash.close_fading()
        for _ in range(25):
            splash._step_out()
        self.assertFalse(splash.isVisible())
        self.app.processEvents()

    def test_before_load_called_after_choice(self):
        from py_portapack.app import build_context
        tmp = tempfile.mkdtemp()
        try:
            user = os.path.join(tmp, 'winPenPack', 'User', 'winpenpack_launcher')
            os.makedirs(user)
            shutil.copy(os.path.join(HERE, 'data', 'winpenpack_it.xml'), user)
            seen = []
            ctx = build_context(tmp, True, lambda t: seen.append('choice') or 'it',
                                lambda: seen.append(os.path.isfile(ctx_menu(tmp))))
            self.assertEqual(seen, ['choice', True])
            self.assertEqual(ctx.lang.culture, 'it')
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


def ctx_menu(root):
    from py_portapack.model.paths import detect_layout
    return detect_layout(root).menu_file


@unittest.skipIf(QApplication is None, 'PySide6 non installato')
class TestDropFromExplorer(unittest.TestCase):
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
        from py_portapack.model import MenuNode
        tree = self.win.tree
        self.category = next(tree.topLevelItem(i) for i in range(tree.topLevelItemCount())
                             if isinstance(self.win.comp_of(tree.topLevelItem(i)), MenuNode))
        self.win.tree.setCurrentItem(self.category)
        self.dialogs = []

    def tearDown(self):
        self.win.quitting = True
        self.win.tray.hide()
        self.win.deleteLater()
        self.app.processEvents()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def drop(self, path, alternate=False, accept=True):
        def fake_exec(dialog):
            self.dialogs.append(dialog)
            return accept
        with mock.patch('py_portapack.ui.properties.ProgramDialog.exec', fake_exec), \
                mock.patch.object(self.win, 'warn') as warn:
            self.win.files_dropped([path], alternate)
        return warn

    def test_folder_becomes_folder_item(self):
        folder = os.path.join(self.tmp, 'Documenti miei')
        os.makedirs(folder)
        node = self.win.comp_of(self.category)
        n = len(node.children)
        self.drop(folder)
        self.assertTrue(self.dialogs[0].folder_mode)
        added = node.children[-1]
        self.assertEqual(len(node.children), n + 1)
        self.assertEqual(added.text, 'Documenti miei')
        self.assertEqual(added.link, 'Documenti miei')

    def test_file_becomes_item_with_extension(self):
        path = os.path.join(self.tmp, 'nota.txt')
        open(path, 'w').close()
        node = self.win.comp_of(self.category)
        self.drop(path)
        self.assertFalse(self.dialogs[0].folder_mode)
        self.assertEqual(node.children[-1].text, 'nota.txt')

    def test_cancel_adds_nothing(self):
        path = os.path.join(self.tmp, 'nota.txt')
        open(path, 'w').close()
        node = self.win.comp_of(self.category)
        n = len(node.children)
        self.drop(path, accept=False)
        self.assertEqual(len(node.children), n)

    def test_zip_warns_unless_ctrl(self):
        path = os.path.join(self.tmp, 'pacchetto.zip')
        open(path, 'w').close()
        warn = self.drop(path)
        warn.assert_called_once()
        self.assertEqual(self.dialogs, [])
        self.drop(path, alternate=True)
        self.assertEqual(len(self.dialogs), 1)

    def test_many_or_missing_files(self):
        with mock.patch.object(self.win, 'show_notice') as notice:
            self.win.files_dropped(['a', 'b'], False)
            self.win.files_dropped([os.path.join(self.tmp, 'manca.txt')], False)
        self.assertEqual(notice.call_count, 2)
        notice.assert_called_with('MSG_MULTI_DRAG_NOT_ALLOWED')



@unittest.skipIf(QApplication is None, 'PySide6 non installato')
class TestTreeMove(unittest.TestCase):
    """Spostamenti nell'albero (MoveNode, regole di m_DragOverFromNodeEx)."""

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        from PySide6.QtWidgets import QAbstractItemView
        from py_portapack.app import build_context
        from py_portapack.model import MenuItem, MenuNode
        from py_portapack.ui.main_window import MainWindow
        self.Pos = QAbstractItemView.DropIndicatorPosition
        self.tmp = tempfile.mkdtemp()
        self.ctx = build_context(self.tmp, True)
        self.win = MainWindow(self.ctx)
        self.cat = MenuNode('Categoria')
        self.sub = MenuNode('Sotto')
        self.prog = MenuItem('Programma')
        for comp in (self.cat, self.prog):
            self.win.tree.setCurrentItem(None)
            self.win.insert_component(comp, None, self.win.tree.topLevelItemCount())
        self.win.insert_component(self.sub, self.item(self.cat), 0)
        self.root = self.ctx.doc.root

    def tearDown(self):
        self.win.quitting = True
        self.win.tray.hide()
        self.win.deleteLater()
        self.app.processEvents()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def item(self, comp):
        return self.win.find_item(comp)

    def move(self, comp, target, pos):
        return self.win.tree.move_item(self.item(comp), self.item(target) if target else None, pos)

    def test_into_category(self):
        self.assertTrue(self.move(self.prog, self.cat, self.Pos.OnItem))
        self.assertEqual(self.cat.children, [self.sub, self.prog])
        self.assertNotIn(self.prog, self.root.children)

    def test_above_and_back_to_root(self):
        self.assertTrue(self.move(self.prog, self.sub, self.Pos.AboveItem))
        self.assertEqual(self.cat.children, [self.prog, self.sub])
        self.assertTrue(self.move(self.prog, None, self.Pos.OnViewport))
        self.assertIs(self.root.children[-1], self.prog)

    def test_drag_reported_as_move_keeps_item(self):
        """Windows chiude il drag con MoveAction: la voce non deve sparire dall'albero."""
        from PySide6.QtCore import QPointF, Qt
        from PySide6.QtGui import QDrag, QDropEvent
        tree = self.win.tree
        tree.setCurrentItem(self.item(self.prog))
        target = self.item(self.cat)

        class Ev(QDropEvent):
            def source(self_):
                return tree

        def fake_exec(drag, *args):
            pos = QPointF(tree.visualItemRect(target).center())
            tree.dropEvent(Ev(pos, Qt.DropAction.MoveAction, drag.mimeData(),
                              Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier))
            return Qt.DropAction.MoveAction

        with mock.patch.object(QDrag, 'exec', fake_exec):
            tree.startDrag(Qt.DropAction.MoveAction)
        self.assertIn(self.prog, self.cat.children)
        self.assertIsNotNone(self.item(self.prog))
        self.assertIs(self.item(self.prog).parent(), target)

    def test_new_names_first_free_number(self):
        cat = self.win.lang.string('DES_NEW_CATEGORY', 'New Category {0}')
        prog = self.win.lang.string('DES_NEW_PROGRAM', 'New Program {0}')
        self.assertIn('{0}', cat)
        self.assertEqual(self.win.new_name('DES_NEW_CATEGORY', '', True), cat.format(1))
        self.cat.text = cat.format(1)
        self.assertEqual(self.win.new_name('DES_NEW_CATEGORY', '', True), cat.format(2))
        self.assertEqual(self.win.new_name('DES_NEW_PROGRAM', '', False), prog.format(1))

    def test_refused(self):
        other = self.root.children[0]
        self.assertFalse(self.move(self.cat, self.prog, self.Pos.OnItem))   # sotto una voce
        self.assertFalse(self.move(self.cat, self.sub, self.Pos.OnItem))    # dentro se stessa
        self.assertFalse(self.move(self.cat, self.cat, self.Pos.AboveItem))  # nessun cambio
        self.assertIs(self.root.children[0], other)
        self.assertEqual(self.cat.children, [self.sub])

if __name__ == '__main__':
    unittest.main()
