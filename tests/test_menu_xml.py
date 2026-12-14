# -*- coding: utf-8 -*-
"""Test del menu XML di py-PortaPack (solo libreria standard: python -m unittest).

Deriva dal comportamento di DataProviderOldXML.vb (winPenPack Net Menu 2.9.71).
I modelli in tests/data/winpenpack_<xx>.xml vengono dallo zip ufficiale
wpp_menu_net_2.9.71.zip (GPL, come il menu).
"""

import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(HERE, 'data')
sys.path.insert(0, ROOT)

from py_portapack.model import (IniFile, LinkType, MenuGroupSoftware, MenuItem,  # noqa: E402
                              MenuNode, MenuSeparator, apply_legacy_settings, check_icons,
                              get_link_type, load_menu, menu_to_bytes, menu_to_text,
                              parse_menu, save_menu)

LANGS = ('en', 'es', 'it', 'sv')


def model(lang):
    with open(os.path.join(DATA, f'winpenpack_{lang}.xml'), 'rb') as f:
        return f.read()


def strip_option(data: bytes) -> bytes:
    """Il file senza il blocco <Option>: e' cio' che scrive Save dell'originale."""
    start = data.index(b'  <Option>')
    end = data.index(b'</Option>\r\n') + len(b'</Option>\r\n')
    return data[:start] + data[end:]


class TestRoundTrip(unittest.TestCase):
    """Requisito di M1: round-trip identico byte per byte dei 4 modelli."""

    def test_models_are_what_we_expect(self):
        for lang in LANGS:
            data = model(lang)
            self.assertTrue(data.startswith(b'<start>\r\n  <files>\r\n'), lang)
            self.assertTrue(data.endswith(b'</start>\r\n'), lang)
            self.assertFalse(data.startswith(b'\xef\xbb\xbf'), lang)     # niente BOM
            self.assertNotIn(b'\n', data.replace(b'\r\n', b''), lang)    # solo CRLF

    def test_round_trip_identical(self):
        for lang in LANGS:
            with self.subTest(lang=lang):
                data = model(lang)
                doc = parse_menu(data)
                self.assertIsNone(doc.load_error)
                self.assertEqual(menu_to_bytes(doc, keep_legacy=True), data)

    def test_round_trip_with_current_dir(self):
        # Con la cartella dell'exe (controlli sul disco attivi) non cambia nulla.
        with tempfile.TemporaryDirectory() as tmp:
            for lang in LANGS:
                data = model(lang)
                self.assertEqual(menu_to_bytes(parse_menu(data, tmp), keep_legacy=True), data)

    def test_original_save_drops_option_block(self):
        # Save dell'originale non riscrive <Option>: il resto e' identico.
        for lang in LANGS:
            with self.subTest(lang=lang):
                data = model(lang)
                self.assertEqual(menu_to_bytes(parse_menu(data)), strip_option(data))

    def test_second_round_trip_is_stable(self):
        for lang in LANGS:
            once = menu_to_bytes(parse_menu(model(lang)))
            self.assertEqual(menu_to_bytes(parse_menu(once)), once)


class TestModelContent(unittest.TestCase):
    def test_tree_it(self):
        doc = parse_menu(model('it'))
        root = doc.root
        self.assertEqual(root.text, 'Root')
        names = [c.text for c in root.children]
        self.assertEqual(names[:3], ['Software', 'Download', 'Documenti'])
        self.assertIsInstance(root.children[3], MenuSeparator)
        folder = root.children[4]
        self.assertIsInstance(folder, MenuNode)
        self.assertEqual(folder.text, 'Cartelle di winPenPack')
        self.assertEqual(folder.children[0].text, 'Root')
        self.assertEqual(folder.children[0].link, './')
        self.assertEqual(root.children[5].link, 'http://www.winpenpack.com/main/page.php?26')

    def test_utf8_sv(self):
        doc = parse_menu(model('sv'))
        self.assertIn('Hämtade filer', [c.text for c in doc.root.children])

    def test_legacy_option(self):
        doc = parse_menu(model('it'))
        opts = dict(doc.legacy_option)
        self.assertEqual(opts['StartUpShowPanel'], '1')
        self.assertEqual(opts['ActionClickLeft'], '2')
        self.assertNotIn('TrayIconPath', opts)          # testo vuoto: ignorato
        self.assertEqual([n for n, _ in doc.legacy_blocks], ['Option'])
        self.assertEqual(doc.legacy_mru, [])


FULL = (
    '<start>\r\n'
    '  <files>\r\n'
    '    <icon>root.ico</icon>\r\n'
    '    <description>Radice</description>\r\n'
    '    <files name="Cat &amp; &quot;Co&quot; &apos;x&apos; &lt;y&gt;">\r\n'
    '      <icon>cat.exe</icon>\r\n'
    '      <PathCache>winPenPack\\Cache\\winpenpack_launcher\\K_1.ico</PathCache>\r\n'
    '      <description>Riga 1\r\nRiga 2</description>\r\n'
    '      <file name="Programma">\r\n'
    '        <icon>p.ico</icon>\r\n'
    '        <PathCache>c.ico</PathCache>\r\n'
    '        <description>desc</description>\r\n'
    '        <path>winPenPack\\XDrive\\X-Firefox.exe</path>\r\n'
    '        <parameters>-a &quot;b c&quot;</parameters>\r\n'
    '        <SendTo>1</SendTo>\r\n'
    '        <ShortcutDesktop>1</ShortcutDesktop>\r\n'
    '        <Autorun>2</Autorun>\r\n'
    '        <HotKey>1</HotKey>\r\n'
    '        <HotKeyModifier>6</HotKeyModifier>\r\n'
    '        <HotKeyCode>37</HotKeyCode>\r\n'
    '        <WindowState>2</WindowState>\r\n'
    '        <WorkingDir>winPenPack\\Bin</WorkingDir>\r\n'
    '        <AsAdmin>1</AsAdmin>\r\n'
    '        <ActionOnExe>3</ActionOnExe>\r\n'
    '        <DontInsertMRU>1</DontInsertMRU>\r\n'
    '        <HideSoftwareMenu>1</HideSoftwareMenu>\r\n'
    '        <IgnoreUpgradesAlert>1</IgnoreUpgradesAlert>\r\n'
    '        <AssociationsPriority>1</AssociationsPriority>\r\n'
    '      </file>\r\n'
    '      <GroupSoftware name="Gruppo">\r\n'
    '        <icon>g.ico</icon>\r\n'
    '        <path0>a.exe</path0>\r\n'
    '        <path1>b.exe</path1>\r\n'
    '        <description>gd</description>\r\n'
    '        <Autorun>3</Autorun>\r\n'
    '        <WindowState>1</WindowState>\r\n'
    '        <ActionOnExe>2</ActionOnExe>\r\n'
    '        <AsAdmin>1</AsAdmin>\r\n'
    '        <DontInsertMRU>1</DontInsertMRU>\r\n'
    '        <HideSoftwareMenu>1</HideSoftwareMenu>\r\n'
    '      </GroupSoftware>\r\n'
    '      <Separator/>\r\n'
    '      <files name="Vuota">\r\n'
    '      </files>\r\n'
    '    </files>\r\n'
    '  </files>\r\n'
    '</start>\r\n'
)


class TestAllFields(unittest.TestCase):
    def test_full_round_trip(self):
        # Tutti i campi, nell'ordine in cui li scrive l'originale.
        doc = parse_menu(FULL.encode('utf-8'))
        self.assertIsNone(doc.load_error)
        self.assertEqual(menu_to_text(doc), FULL)

    def test_full_values(self):
        doc = parse_menu(FULL.encode('utf-8'))
        root = doc.root
        self.assertEqual(root.icon_source_path, 'root.ico')
        cat = root.children[0]
        self.assertEqual(cat.text, 'Cat & "Co" \'x\' <y>')
        self.assertEqual(cat.description, 'Riga 1\r\nRiga 2')     # CRLF conservato
        item, group, sep, empty = cat.children
        self.assertIsInstance(item, MenuItem)
        self.assertEqual(item.parameters, '-a "b c"')
        self.assertEqual((item.autorun_mode, item.hotkey_modifier, item.hotkey_code,
                          item.window_state, item.action_on_exe), (2, 6, 37, 2, 3))
        self.assertTrue(all((item.send_to, item.shortcut_desktop, item.hotkey, item.as_admin,
                             item.is_not_on_mru, item.hide_software_menu,
                             item.ignore_upgrades_alert, item.associations_priority)))
        self.assertIsInstance(group, MenuGroupSoftware)
        self.assertEqual(group.links, ['a.exe', 'b.exe'])
        self.assertIsInstance(sep, MenuSeparator)
        self.assertIsInstance(empty, MenuNode)
        self.assertEqual(empty.children, [])

    def test_defaults_not_written(self):
        root = MenuNode('Root')
        root.add(MenuItem('Vuota'))
        root.add(MenuGroupSoftware('G'))
        self.assertEqual(menu_to_text(root),
                         '<start>\r\n  <files>\r\n    <file name="Vuota">\r\n    </file>\r\n'
                         '    <GroupSoftware name="G">\r\n    </GroupSoftware>\r\n'
                         '  </files>\r\n</start>\r\n')

    def test_hotkey_written_only_with_flag(self):
        root = MenuNode('Root')
        item = MenuItem('x')
        item.hotkey_modifier = 3
        root.add(item)
        self.assertNotIn('HotKeyModifier', menu_to_text(root))
        item.hotkey = True
        text = menu_to_text(root)
        self.assertIn('      <HotKey>1</HotKey>\r\n      <HotKeyModifier>3</HotKeyModifier>\r\n'
                      '      <HotKeyCode>0</HotKeyCode>\r\n', text)


class TestReaderFidelity(unittest.TestCase):
    def test_values_trimmed(self):
        doc = parse_menu(b'<start><files><file name="  a  "><path>  x.exe \r\n</path>'
                         b'</file></files></start>')
        item = doc.root.children[0]
        self.assertEqual((item.text, item.link), ('a', 'x.exe'))

    def test_root_name_ignored_and_unknown_tags(self):
        doc = parse_menu(b'<start><files name="R"><foo>bar</foo><file name="a">'
                         b'<unknown>1</unknown></file></files><other/></start>')
        self.assertIsNone(doc.load_error)
        self.assertEqual(doc.root.text, 'Root')
        self.assertEqual(menu_to_text(doc),
                         '<start>\r\n  <files>\r\n    <file name="a">\r\n    </file>\r\n'
                         '  </files>\r\n</start>\r\n')

    def test_empty_file_element_swallows_siblings(self):
        # FEDELTA': come XmlTextReader + processSingleFileElem: "a" legge fino al
        # </file> di "b"; "c" legge fino alla fine del file.
        doc = parse_menu(b'<start><files><file name="a"/><file name="b"><path>b.exe</path>'
                         b'</file><file name="c"/></files></start>')
        self.assertIsNone(doc.load_error)
        self.assertEqual([c.text for c in doc.root.children], ['a', 'c'])
        self.assertEqual(doc.root.children[0].link, 'b.exe')

    def test_empty_files_element(self):
        doc = parse_menu(b'<start><files><files name="v"/><file name="a"></file>'
                         b'</files></start>')
        self.assertEqual([c.text for c in doc.root.children], ['v', 'a'])

    def test_cdata_ignored_and_comment_splits_text(self):
        doc = parse_menu(b'<start><files><file name="a"><path><![CDATA[x.exe]]></path>'
                         b'<description>uno<!-- c -->due</description></file></files></start>')
        item = doc.root.children[0]
        self.assertEqual(item.link, '')
        self.assertEqual(item.description, 'due')

    def test_entities_and_char_refs(self):
        doc = parse_menu(b'<start><files><file name="&#65;&#x42;&amp;"></file></files></start>')
        self.assertEqual(doc.root.children[0].text, 'AB&')

    def test_malformed_keeps_partial_menu(self):
        doc = parse_menu(b'<start><files><file name="a"></file><file name="b"><path>x'
                         b'</pat></file></files></start>')
        self.assertIsNotNone(doc.load_error)
        self.assertEqual([c.text for c in doc.root.children], ['a', 'b'])

    def test_missing_name_stops_loading(self):
        doc = parse_menu(b'<start><files><file name="a"></file><file></file>'
                         b'<file name="c"></file></files></start>')
        self.assertIsNotNone(doc.load_error)
        self.assertEqual([c.text for c in doc.root.children], ['a'])

    def test_bad_enum_stops_loading(self):
        doc = parse_menu(b'<start><files><file name="a"><Autorun>x</Autorun>'
                         b'<path>a.exe</path></file></files></start>')
        self.assertIsInstance(doc.load_error, ValueError)
        self.assertEqual(doc.root.children[0].link, '')

    def test_enum_out_of_range_kept(self):
        doc = parse_menu(b'<start><files><file name="a"><Autorun>9</Autorun>'
                         b'</file></files></start>')
        self.assertEqual(doc.root.children[0].autorun_mode, 9)
        self.assertIn('<Autorun>9</Autorun>', menu_to_text(doc))

    def test_bool_only_1_is_true(self):
        doc = parse_menu(b'<start><files><file name="a"><AsAdmin>yes</AsAdmin>'
                         b'<SendTo>1</SendTo></file></files></start>')
        item = doc.root.children[0]
        self.assertFalse(item.as_admin)
        self.assertTrue(item.send_to)

    def test_utf16_and_bom(self):
        text = '<?xml version="1.0" encoding="utf-16"?><start><files><file name="è">' \
               '<description>a\r\nb</description></file></files></start>'
        doc = parse_menu(text.encode('utf-16'))
        self.assertIsNone(doc.load_error)
        self.assertEqual(doc.root.children[0].text, 'è')
        self.assertEqual(doc.root.children[0].description, 'a\r\nb')
        doc = parse_menu(b'\xef\xbb\xbf' + text.split('?>', 1)[1].encode('utf-8'))
        self.assertEqual(doc.root.children[0].text, 'è')

    def test_legacy_mru(self):
        doc = parse_menu(b'<start><files></files><MRU><MRUItem0>a</MRUItem0>'
                         b'<MRUItem1>b</MRUItem1></MRU></start>')
        self.assertEqual(doc.legacy_mru, [('MRUItem0', 'a'), ('MRUItem1', 'b')])

    def test_associations_priority_only_for_documents(self):
        data = (b'<start><files><file name="a"><path>x.exe</path>'
                b'<AssociationsPriority>1</AssociationsPriority></file>'
                b'<file name="b"><path>x.txt</path>'
                b'<AssociationsPriority>1</AssociationsPriority></file></files></start>')
        with tempfile.TemporaryDirectory() as tmp:
            doc = parse_menu(data, tmp)
        self.assertFalse(doc.root.children[0].associations_priority)
        self.assertTrue(doc.root.children[1].associations_priority)
        doc = parse_menu(data)          # senza cartella: si tiene il valore
        self.assertTrue(doc.root.children[0].associations_priority)


class TestLinkType(unittest.TestCase):
    def test_link_types(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.mkdir(os.path.join(tmp, 'Dir'))
            open(os.path.join(tmp, 'noext'), 'w').close()
            self.assertEqual(get_link_type('', tmp), LinkType.NONE)
            self.assertEqual(get_link_type('$', tmp), LinkType.NONE)
            self.assertEqual(get_link_type('www.example.com', tmp), LinkType.URL)
            self.assertEqual(get_link_type('Dir', tmp), LinkType.FOLDER)
            self.assertEqual(get_link_type('a.EXE', tmp), LinkType.EXECUTABLE)
            self.assertEqual(get_link_type('a.bat', tmp), LinkType.EXECUTABLE)
            self.assertEqual(get_link_type('a.co', tmp), LinkType.EXECUTABLE)  # FEDELTA'
            self.assertEqual(get_link_type('a.txt', tmp), LinkType.DOCUMENT)
            self.assertEqual(get_link_type('noext', tmp), LinkType.DOCUMENT)
            self.assertEqual(get_link_type('missing', tmp), LinkType.FOLDER)

    def test_launcher_software(self):
        with tempfile.TemporaryDirectory() as tmp:
            for link, expected in (('winPenPack\\XDrive\\X-Firefox.exe', True),
                                   ('py-PortaPack\\py-Drive\\py-Firefox.exe', True),
                                   ('py-PortaPack\\XDrive\\py-Firefox.exe', True),
                                   ('winPenPack\\Bin\\Firefox\\firefox.exe', False),
                                   ('winPenPack\\XDrive\\X-Firefox.txt', False)):
                item = MenuItem('x')
                item.link = link
                self.assertEqual(item.is_launcher_software(tmp), expected, link)
            item = MenuItem('x')
            item.link = 'winPenPack\\XDrive\\X-Firefox.exe'
            self.assertEqual(item.config_file_name(tmp),
                             os.path.join(tmp, 'winPenPack', 'XDrive', 'X-Firefox.ini'))
            item.link = 'winPenPack\\Bin\\Foo\\foo.exe'
            self.assertEqual(item.config_file_name(tmp),
                             os.path.join(tmp, 'winPenPack', 'Bin', 'Foo', 'wppConfig.ini'))


class TestLoadSave(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.file = os.path.join(self.tmp, 'winpenpack.xml')

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_missing_file_default_category(self):
        doc = load_menu(self.file)
        self.assertFalse(doc.file_exists)
        self.assertEqual([c.text for c in doc.root.children], ['Default Category'])

    def test_save_first_time_and_bak(self):
        shutil.copy(os.path.join(DATA, 'winpenpack_it.xml'), self.file)
        doc = load_menu(self.file, self.tmp)
        save_menu(doc, self.file)
        bak = os.path.join(self.tmp, 'winpenpack.bak')
        with open(bak, 'rb') as f:
            self.assertEqual(f.read(), model('it'))             # il vecchio file
        with open(self.file, 'rb') as f:
            self.assertEqual(f.read(), strip_option(model('it')))
        save_menu(doc, self.file)                               # il .bak viene sostituito
        with open(bak, 'rb') as f:
            self.assertEqual(f.read(), strip_option(model('it')))
        self.assertEqual(sorted(os.listdir(self.tmp)), ['winpenpack.bak', 'winpenpack.xml'])

    def test_save_new_file(self):
        doc = load_menu(self.file)
        save_menu(doc, self.file)
        with open(self.file, 'rb') as f:
            self.assertEqual(f.read(), b'<start>\r\n  <files>\r\n'
                             b'    <files name="Default Category">\r\n    </files>\r\n'
                             b'  </files>\r\n</start>\r\n')
        self.assertFalse(os.path.exists(os.path.join(self.tmp, 'winpenpack.bak')))

    def test_apply_legacy_settings(self):
        ini = os.path.join(self.tmp, 'winPenPack.ini')
        data = model('it').replace(b'</Option>', b'</Option>\r\n  <MRU><MRUItem0>Software'
                                   b'</MRUItem0></MRU>')
        doc = parse_menu(data)
        apply_legacy_settings(doc, IniFile(ini))
        with open(ini, 'rb') as f:
            text = f.read().decode('mbcs')
        self.assertEqual(text,
                         '[Option]\r\nStartUpShowPanel=Yes\r\nListFormWidth=250\r\n'
                         'ListFormHeight=521\r\nStartOnWindowsStartup=No\r\n'
                         'ActiveAutorun=No\r\nAutorunInf=Yes\r\nHoldSize=No\r\n'
                         'MainOnTop=No\r\nHideSearch=No\r\nHideStats=No\r\nActiveMRU=Yes\r\n'
                         'ActiveSubMenuMRU=Yes\r\nMRUNumber=5\r\nActiveBackup=Yes\r\n'
                         'BackupNumber=5\r\nActiveHotKey=No\r\nActionClickLeft=2\r\n'
                         'ActiveTrayIcon=Yes\r\n[MRU]\r\nMRUItem0=Software\r\n')

    def test_legacy_bool_rule(self):
        ini = os.path.join(self.tmp, 'x.ini')
        doc = parse_menu(b'<start><Option><HoldSize>YES</HoldSize><MainOnTop>true</MainOnTop>'
                         b'<HideStats>1</HideStats></Option></start>')
        apply_legacy_settings(doc, IniFile(ini))
        i = IniFile(ini)
        self.assertEqual([i.key('Option', k) for k in ('HoldSize', 'MainOnTop', 'HideStats')],
                         ['Yes', 'No', 'Yes'])


class FakeCacher:
    def __init__(self):
        self.calls = []

    def rebuild_icon(self, source, icon):
        self.calls.append(('rebuild', source, icon))

    def update_icon(self, component):
        self.calls.append(('update', component.text))


class TestCheckIcons(unittest.TestCase):
    def test_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache = os.path.join(tmp, 'winPenPack', 'Cache', 'winpenpack_launcher')
            root = MenuNode('Root')
            ico_missing = MenuNode('a')
            ico_missing.icon_source_path = 'missing.ico'
            ico_missing.icon_cache_path = 'c.ico'
            exe_new = MenuNode('b')
            exe_new.icon_source_path = 'prog.exe'
            dirty = MenuNode('c')
            dirty.icon_cache_path = 'c2.ico'
            doc_item = MenuItem('d')
            doc_item.link = 'doc.txt'
            doc_item.icon_cache_path = 'k.ico'
            root.children += [ico_missing, exe_new, dirty, doc_item]
            cacher = FakeCacher()
            check_icons(root, tmp, cache, cacher)
            self.assertEqual((ico_missing.icon_source_path, ico_missing.icon_cache_path), ('', ''))
            self.assertEqual(dirty.icon_cache_path, '')
            self.assertEqual((doc_item.icon_source_path, doc_item.icon_cache_path), ('k.ico', ''))
            self.assertEqual(cacher.calls, [('rebuild', 'doc.txt', 'k.ico'), ('update', 'b')])


if __name__ == '__main__':
    unittest.main()


class TestSearch(unittest.TestCase):
    def test_search(self):
        from py_portapack.model.search import search_items
        from py_portapack.model import MenuGroupSoftware, MenuItem, MenuNode, MenuSeparator
        root = MenuNode('Root')
        cat = MenuNode('Internet')
        root.add(cat)
        ff = MenuItem('Firefox')
        ff.description = 'Browser web'
        cat.add(ff)
        cat.add(MenuSeparator())
        cat.add(MenuGroupSoftware('Fire group'))
        top = MenuItem('FireFTP')
        root.add(top)
        self.assertEqual(search_items(root, 'FIRE'), [(ff, 'Internet'), (top, 'Root')])
        self.assertEqual(search_items(root, 'browser'), [])
        self.assertEqual(search_items(root, 'browser', extended=True), [(ff, 'Internet')])
        self.assertEqual(len(search_items(root, '')), 2)
