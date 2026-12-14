# -*- coding: utf-8 -*-
# Parte di py-PortaPack (GPL v3 o successiva): test delle finestre Proprieta'
# e delle informazioni del programma negli INI.
"""Test di model/item_info.py, MenuXxx.copy_from e ui/properties.py.

I test dell'interfaccia girano senza schermo (QT_QPA_PLATFORM=offscreen) e
sono saltati se PySide6 non e' installato.
"""

import os
import shutil
import tempfile
import unittest
from unittest import mock

try:
    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    from PySide6.QtWidgets import QApplication
except ImportError:                     # pragma: no cover
    QApplication = None

from py_portapack.model import IniFile, MenuItem, MenuNode
from py_portapack.model import item_info
from py_portapack.model.menu import MenuGroupSoftware

HERE = os.path.dirname(os.path.abspath(__file__))


def touch(path: str) -> str:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb'):
        pass
    return path


class TestCopyFrom(unittest.TestCase):
    def test_item(self):
        a = MenuItem('A')
        b = a.clone()
        b.text, b.link, b.hotkey, b.as_admin = 'B', 'x.exe', True, True
        a.copy_from(b)
        self.assertEqual((a.text, a.link, a.hotkey, a.as_admin), ('B', 'x.exe', True, True))
        self.assertEqual(a.key, b.key)

    def test_node_keeps_children(self):
        n = MenuNode('N')
        n.add(MenuItem('x'))
        c = n.clone()
        c.text = 'M'
        n.copy_from(c)
        self.assertEqual(n.text, 'M')
        self.assertEqual(len(n.children), 1)

    def test_group(self):
        g = MenuGroupSoftware('G')
        c = g.clone()
        c.links = ['a.exe', 'b.exe']
        c.window_state = 2
        g.copy_from(c)
        self.assertEqual((g.links, g.window_state), (['a.exe', 'b.exe'], 2))
        self.assertIsNot(g.links, c.links)


class TestItemInfo(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.upgrades = os.path.join(self.tmp, 'upgrades.ini')

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_launcher(self):
        exe = touch(os.path.join(self.tmp, 'py-Drive', 'py-Foo.exe'))
        ini = os.path.join(self.tmp, 'py-Drive', 'py-Foo.ini')
        IniFile(ini).set_key('Version', 'Soft.Version', '1.0')
        item = MenuItem('Foo')
        item.link = 'py-Drive\\py-Foo.exe'
        self.assertTrue(os.path.isfile(exe))
        self.assertEqual(item_info.software_version(item, self.tmp), '1.0')
        item_info.set_software_version(item, self.tmp, '2.0')
        item_info.set_official_web_site(item, self.tmp, 'https://example.org')
        item_info.set_wpp_url(item, self.tmp, self.upgrades, 'https://dl.example.org')
        self.assertEqual(IniFile(ini).key('Version', 'Soft.Version'), '2.0')
        self.assertEqual(item_info.official_web_site(item, self.tmp), 'https://example.org')
        # Pagina di download dei launcher: upgrades.ini, sezione col nome del launcher.
        self.assertEqual(IniFile(self.upgrades).key('py-Foo', 'Wpp URL'), 'https://dl.example.org')
        self.assertEqual(item_info.wpp_url(item, self.tmp, self.upgrades), 'https://dl.example.org')

    def test_portable_program(self):
        touch(os.path.join(self.tmp, 'Bin', 'Bar', 'bar.exe'))
        item = MenuItem('Bar')
        item.link = 'Bin\\Bar\\bar.exe'
        item_info.set_wpp_url(item, self.tmp, self.upgrades, 'u')
        cfg = os.path.join(self.tmp, 'Bin', 'Bar', 'wppConfig.ini')
        self.assertEqual(IniFile(cfg).key('Version', 'Wpp URL'), 'u')
        self.assertFalse(os.path.exists(self.upgrades))

    def test_missing_or_not_executable(self):
        item = MenuItem('X')
        item.link = 'Bin\\Nope\\nope.exe'           # exe che non esiste: niente INI
        item_info.set_software_version(item, self.tmp, '1')
        self.assertFalse(os.path.exists(os.path.join(self.tmp, 'Bin', 'Nope')))
        doc = MenuItem('D')
        doc.link = 'https://example.org'            # non eseguibile: ignorato
        item_info.set_official_web_site(doc, self.tmp, 'x')
        self.assertEqual(item_info.official_web_site(MenuItem('vuoto'), self.tmp), '')


@unittest.skipIf(QApplication is None, 'PySide6 non installato')
class TestDialogs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        from py_portapack.app import build_context
        self.tmp = tempfile.mkdtemp()
        user = os.path.join(self.tmp, 'winPenPack', 'User', 'winpenpack_launcher')
        os.makedirs(user)
        shutil.copy(os.path.join(HERE, 'data', 'winpenpack_it.xml'), user)
        self.ctx = build_context(self.tmp, True, lambda t: 'it')
        self.exe = touch(os.path.join(self.tmp, 'winPenPack', 'Bin', 'Foo', 'foo.exe'))
        self.warnings = []
        patcher = mock.patch('py_portapack.ui.properties.QMessageBox.warning',
                             side_effect=lambda *a: self.warnings.append(a[2]))
        patcher.start()
        self.addCleanup(patcher.stop)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def program(self, item=None, folder_mode=None):
        from py_portapack.ui.properties import ProgramDialog
        item = item or MenuItem('New Program 1')
        return item, ProgramDialog(self.ctx, item, self.ctx.doc.root, folder_mode)

    def test_texts_from_language(self):
        _item, dlg = self.program()
        self.assertEqual(dlg.windowTitle(), 'Proprietà')
        self.assertEqual(dlg.tabs.tabText(0), 'Generale')
        self.assertEqual(dlg.cmb_window_state.itemText(1), 'Minimizzato')

    def test_checks(self):
        item, dlg = self.program()
        dlg.txt_name.setText('')
        dlg.on_ok()
        dlg.txt_name.setText('Foo')
        dlg.on_ok()                                  # manca il link
        self.assertEqual(len(self.warnings), 2)
        self.assertEqual(self.warnings[0], "Non e' stato inserito il nome")
        self.assertEqual(self.warnings[1], 'Digitare il link')
        self.assertEqual(item.link, '')

    def test_link_validator_blocks_chars(self):
        _item, dlg = self.program()
        dlg.txt_link.setFocus()
        from PySide6.QtTest import QTest
        QTest.keyClicks(dlg.txt_link, 'a|b*c')
        self.assertEqual(dlg.txt_link.text(), 'abc')

    def test_ok_writes_item_and_ini(self):
        item, dlg = self.program()
        dlg._set_link(self.exe)
        self.assertEqual(dlg.txt_link.text(), 'winPenPack\\Bin\\Foo\\foo.exe')
        self.assertTrue(dlg.txt_version.isEnabled())
        self.assertTrue(dlg.link_ok)
        dlg.txt_version.setText('3.1')
        dlg.txt_parameters.setText('-x')
        dlg.cmb_action_on_exe.setCurrentIndex(2)
        dlg.chk_as_admin.setChecked(True)
        dlg.on_ok()
        self.assertEqual(self.warnings, [])
        self.assertEqual(item.link, 'winPenPack\\Bin\\Foo\\foo.exe')
        self.assertEqual((item.parameters, item.action_on_exe, item.as_admin), ('-x', 2, True))
        cfg = os.path.join(os.path.dirname(self.exe), 'wppConfig.ini')
        self.assertEqual(IniFile(cfg).key('Version', 'Soft.Version'), '3.1')

    def test_folder_disables_exe_fields(self):
        item, dlg = self.program(folder_mode=True)
        self.assertTrue(dlg.folder_mode)
        dlg._set_link(os.path.dirname(self.exe))
        self.assertFalse(dlg.txt_parameters.isEnabled())
        dlg.txt_parameters.setText('ignorato')
        dlg.on_ok()
        self.assertEqual(item.parameters, '')

    def test_hotkey_in_use(self):
        other = next(c for c in self.ctx.doc.root.walk() if isinstance(c, MenuItem))
        other.hotkey, other.hotkey_modifier, other.hotkey_code = True, 1, 5
        item, dlg = self.program()
        dlg._set_link(self.exe)
        dlg.chk_hotkey.setChecked(True)
        dlg.cmb_hotkey_modifier.setCurrentIndex(1)
        dlg.cmb_hotkey_code.setCurrentIndex(5)
        self.assertTrue(dlg.is_hotkey_used())
        dlg.on_ok()
        self.assertEqual(self.warnings, ['Impossibile associare questo hotkey al programma selezionato'])
        # La stessa voce non e' in conflitto con se stessa.
        _i, dlg2 = self.program(other.clone())
        self.assertFalse(dlg2.is_hotkey_used())

    def test_category(self):
        from py_portapack.ui.properties import CategoryDialog
        node = MenuNode('Cat')
        node.icon_cache_path = 'C:\\cache.ico'
        dlg = CategoryDialog(self.ctx, node)
        dlg.txt_icon.setText('icone\\nuova.ico')
        dlg.txt_description.setPlainText('riga 1\nriga 2')
        dlg.on_ok()
        self.assertEqual(node.description, 'riga 1\r\nriga 2')
        self.assertEqual((node.icon_source_path, node.icon_cache_path), ('icone\\nuova.ico', ''))
        dlg = CategoryDialog(self.ctx, node)
        dlg.txt_name.setText('')
        dlg.on_ok()
        self.assertEqual(node.text, 'Cat')

    def test_group(self):
        from py_portapack.ui.properties import GroupDialog
        group = MenuGroupSoftware('G')
        group.links = ['a.exe']
        dlg = GroupDialog(self.ctx, group)
        self.assertFalse(dlg.btn_add.isEnabled())
        dlg.txt_link.setText('b.exe')
        self.assertTrue(dlg.btn_add.isEnabled())
        dlg.add_link()
        dlg.lsv_links.setCurrentRow(1)
        dlg.move_link(-1)
        self.assertEqual(dlg.links(), ['b.exe', 'a.exe'])
        dlg.txt_link.setText('c.exe')
        dlg.replace_link()
        dlg.lsv_links.setCurrentRow(1)
        dlg.delete_link()
        dlg.cmb_window_state.setCurrentIndex(1)
        dlg.on_ok()
        self.assertEqual(group.links, ['c.exe'])
        self.assertEqual(group.window_state, 1)


@unittest.skipIf(QApplication is None, 'PySide6 non installato')
class TestMainWindowProperties(unittest.TestCase):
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

    def tearDown(self):
        self.win.quitting = True
        self.win.tray.hide()
        self.win.deleteLater()
        self.app.processEvents()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def fake_dialog(self, result, change=None):
        """Finta finestra: modifica la copia ricevuta e restituisce result."""
        class Fake:
            def __init__(fake, ctx, comp, *a, **k):
                fake.comp = comp

            def exec(fake):
                if change:
                    change(fake.comp)
                return result
        return Fake

    def test_edit_ok_and_cancel(self):
        item = next(c for c in self.ctx.doc.root.walk() if isinstance(c, MenuItem))
        old = item.text
        rename = lambda c: setattr(c, 'text', 'Rinominato')
        with mock.patch('py_portapack.ui.main_window.ProgramDialog',
                        self.fake_dialog(0, rename)):
            self.assertFalse(self.win.edit_properties(item))
        self.assertEqual(item.text, old)
        with mock.patch('py_portapack.ui.main_window.ProgramDialog',
                        self.fake_dialog(1, rename)):
            self.assertTrue(self.win.edit_properties(item))
        self.assertEqual(item.text, 'Rinominato')
        self.assertEqual(self.win.find_item(item).text(0), 'Rinominato')

    def test_add_group_and_program(self):
        root = self.ctx.doc.root
        index = next(i for i, c in enumerate(root.children) if isinstance(c, MenuNode))
        node = root.children[index]
        cat = self.win.tree.topLevelItem(index)
        self.win.tree.setCurrentItem(self.win.tree.topLevelItem(0))
        self.assertFalse(self.win.act_add_group.isEnabled())     # solo sulle categorie
        self.win.tree.setCurrentItem(cat)
        self.assertTrue(self.win.act_add_group.isEnabled())
        self.assertTrue(self.win.act_property.isEnabled())
        n = len(node.children)
        with mock.patch('py_portapack.ui.main_window.GroupDialog', self.fake_dialog(1)):
            self.win.add_group()
        added = node.children[-1]
        self.assertIsInstance(added, MenuGroupSoftware)
        self.assertEqual(added.text, 'Nuovo gruppo 1')     # lingua del menu, primo numero libero
        self.win.tree.setCurrentItem(cat)
        with mock.patch('py_portapack.ui.main_window.ProgramDialog', self.fake_dialog(0)):
            self.win.add_program()                   # Annulla: niente di nuovo
        self.assertEqual(len(node.children), n + 1)


if __name__ == '__main__':
    unittest.main()
