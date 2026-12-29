# -*- coding: utf-8 -*-
"""Test di IniFile e Options di py-PortaPack (python -m unittest).

Deriva da IniFile.vb e COptions.vb del winPenPack Net Menu 2.9.71.
"""

import datetime
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from py_portapack.model import IniFile, Options  # noqa: E402
from py_portapack.model import options as O  # noqa: E402


class TempIni(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.file = os.path.join(self.tmp, 'winPenPack.ini')

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def text(self):
        if not os.path.exists(self.file):
            return ''
        with open(self.file, 'rb') as f:
            return f.read().decode('mbcs')

    def write(self, text):
        with open(self.file, 'wb') as f:
            f.write(text.encode('mbcs'))


class TestIniFile(TempIni):
    def test_basic(self):
        ini = IniFile(self.file)
        self.assertEqual(ini.key('A', 'k', 'def'), 'def')
        ini.set_key('A', 'k', 'v')
        ini.set_key_bool('A', 'b', True)
        ini.set_key_int('B', 'n', 42)
        self.assertEqual(self.text(), '[A]\r\nk=v\r\nb=Yes\r\n[B]\r\nn=42\r\n')
        self.assertEqual(ini.key('a', 'K'), 'v')            # maiuscole indifferenti
        self.assertTrue(ini.key_bool('A', 'b'))
        self.assertEqual(ini.key_int('B', 'n'), 42)
        self.assertEqual(ini.get_keys('A'), ['k', 'b'])
        ini.remove_key('A', 'k')
        ini.remove_section('B')
        self.assertEqual(self.text(), '[A]\r\nb=Yes\r\n')

    def test_key_ex_writes_default(self):
        ini = IniFile(self.file)
        self.assertEqual(ini.key_ex('S', 'k', 'No'), 'No')
        self.assertEqual(self.text(), '[S]\r\nk=No\r\n')
        ini.set_key('S', 'k', 'Yes')
        self.assertEqual(ini.key_ex('S', 'k', 'No'), 'Yes')

    def test_quotes_stripped_and_truncation(self):
        self.write('[S]\r\nq="C:\\a b\\x.exe"\r\nlong=' + 'x' * 300 + '\r\n')
        ini = IniFile(self.file)
        self.assertEqual(ini.key('S', 'q'), 'C:\\a b\\x.exe')
        self.assertEqual(len(ini.key('S', 'long')), 254)    # FEDELTA': buffer di 255

    def test_bool_and_int_rules(self):
        self.write('[S]\r\nb1=YES\r\nb2=1\r\nb3=true\r\nn=abc\r\n')
        ini = IniFile(self.file)
        self.assertTrue(ini.key_bool('S', 'b1'))
        self.assertFalse(ini.key_bool('S', 'b2'))           # solo "yes" e' vero
        self.assertFalse(ini.key_bool('S', 'b3'))
        self.assertTrue(ini.key_bool('S', 'missing', True))
        with self.assertRaises(ValueError):
            ini.key_int('S', 'n')

    def test_dates(self):
        ini = IniFile(self.file)
        when = datetime.datetime(2026, 12, 10, 21, 5, 9)
        ini.set_key_date('S', 'd', when)
        self.assertEqual(ini.key('S', 'd'), '2026,12,10,21,05,09')
        self.assertEqual(ini.key_date('S', 'd'), when)
        ini.set_key('S', 'bad', '2026,13')
        self.assertEqual(ini.key_date('S', 'bad'), datetime.datetime(1, 1, 1))


class TestOptions(TempIni):
    def opts(self):
        return Options(self.file, 'C:\\Pack')

    def test_defaults_like_original(self):
        o = self.opts()
        self.assertTrue(o.start_up_show_panel)
        self.assertTrue(o.active_autorun)
        self.assertFalse(o.autorun_inf)
        self.assertFalse(o.hold_size)
        self.assertEqual(o.opacity, 1.0)
        self.assertTrue(o.dock_enabled)
        self.assertEqual(o.dock_border_percentage, 5)
        self.assertTrue(o.active_mru)
        self.assertFalse(o.active_sub_menu_mru)
        self.assertEqual(o.mru_number, 5)
        self.assertFalse(o.active_backup)
        self.assertEqual(o.backup_number, 5)
        self.assertFalse(o.active_hotkey)
        self.assertFalse(o.expert_mode)
        self.assertTrue(o.auto_web_check)
        self.assertTrue(o.active_tray_icon)
        self.assertEqual(o.action_click_left, O.ACTION_CLICK_SHOW_MENU)   # 2.0b1
        self.assertEqual(o.tray_icon_path, '')
        self.assertTrue(o.automatic_culture)
        self.assertEqual(o.previous_culture, '')
        self.assertTrue(o.menu_expanded)
        self.assertTrue(o.shit_mode)
        self.assertFalse(o.gradient_background)
        self.assertEqual(o.tree_view_font, ('MS Sans Serif', 8))
        self.assertEqual(o.tree_view_location, (10, 10))
        self.assertEqual(o.tree_view_size, (242, 521))
        self.assertEqual(o.last_good_web_update, datetime.datetime(1, 1, 1))
        self.assertEqual(o.wpp_home_page, O.DEFAULT_HOME_PAGE)
        self.assertEqual(len(o.culture), 2)
        self.assertEqual(self.text(), '')                   # nessun KeyEx finora

    def test_key_ex_options_write_defaults(self):
        o = self.opts()
        self.assertEqual(o.automatic_search_min_character, 3)
        self.assertFalse(o.create_default_language_file)
        self.assertFalse(o.show_all_culture)
        self.assertTrue(o.leave_drives_on_exit)
        self.assertFalse(o.subst_also_as_admin)
        self.assertFalse(o.splitter_opened)
        self.assertFalse(o.association_active_notify)
        self.assertEqual(o.document_wildcard('Images', '*.png;*.jpg'), '*.png;*.jpg')
        self.assertEqual(self.text(),
                         '[Option]\r\nAutomaticSearchMinCharacter=3\r\nSplitterOpened=No\r\n'
                         'AssociationActiveNotify=No\r\n'
                         '[Globalization]\r\nCreateDefaultLanguageFile=No\r\nShowAllCulture=No\r\n'
                         '[Subst Option]\r\nLeaveDrivesOnExit=Yes\r\nSubstAlsoAsAdmin=No\r\n'
                         '[DocumentTypes]\r\nImages=*.png;*.jpg\r\n')

    def test_setters_formats(self):
        o = self.opts()
        o.start_up_show_panel = False
        o.mru_number = 7
        o.opacity = 0.85
        o.action_click_left = O.ACTION_CLICK_SHOW_MENU
        o.tray_icon_path = 'C:\\Pack\\icons\\a.ico'
        o.tree_view_size = (100, 900)
        o.tree_view_location = (-5, 20)
        o.culture = 'it'
        o.menu_expanded = False
        self.assertEqual(self.text(),
                         '[Option]\r\nStartUpShowPanel=No\r\nMRUNumber=7\r\nOpacity=85\r\n'
                         'ActionClickLeft=2\r\nTrayIconPath=icons\\a.ico\r\n'
                         'ListFormWidth=256\r\nListFormHeight=900\r\nListFormLeft=0\r\n'
                         'ListFormTop=20\r\nMenuExpanded=No\r\n'
                         '[Globalization]\r\nCulture=it\r\n')
        self.assertEqual(o.tray_icon_path, 'C:\\Pack\\icons\\a.ico')
        self.assertAlmostEqual(o.opacity, 0.85)

    def test_pack_name(self):
        """2.0.1: PackName (scritto da build_pack) sceglie l'icona del pack."""
        o = Options(self.file, self.tmp)
        self.assertEqual(o.pack_name, '')
        o.pack_name = 'Essentials'
        self.assertEqual(o.pack_name, 'Essentials')
        self.assertEqual(self.text(), '[Option]\r\nPackName=Essentials\r\n')
        self.assertEqual(O.pack_icon_file(''), '')
        self.assertEqual(O.pack_icon_file('essentials'), 'menta_pack_Essentials.ico')
        self.assertEqual(O.pack_icon_file('Altro'), O.PACK_ICON_DEFAULT)
        for name in list(O.PACK_ICONS.values()) + [O.PACK_ICON_DEFAULT]:
            self.assertTrue(os.path.isfile(os.path.join(ROOT, 'alternative-icons', name)), name)

    def test_original_ini_values(self):
        # Valori come li scrive il menu originale (riferimenti/README.md).
        self.write('[Globalization]\r\nCulture=it\r\n[Option]\r\nStartUpShowPanel=Yes\r\n'
                   'ActiveBackup=Yes\r\nBackupNumber=3\r\nTreeViewFontSize=x\r\n')
        o = self.opts()
        self.assertEqual(o.culture, 'it')
        self.assertTrue(o.active_backup)
        self.assertEqual(o.backup_number, 3)
        self.assertEqual(o.tree_view_font, ('MS Sans Serif', 8))   # valore non valido

    def test_mru(self):
        o = self.opts()
        self.assertEqual(o.get_mru(), [])
        o.set_mru_titles(['Nuovo', 'Medio', 'Vecchio'])
        self.assertEqual(self.text(),
                         '[MRU]\r\nMRUItem0=Nuovo\r\nMRUItem1=Medio\r\nMRUItem2=Vecchio\r\n')
        o2 = self.opts()
        self.assertEqual(o2.get_mru(), [('MRUItem0', 'Nuovo'), ('MRUItem1', 'Medio'),
                                        ('MRUItem2', 'Vecchio')])
        o2.get_mru().clear()
        o2.save_mru()
        self.assertEqual(self.text(), '')

    def test_protocols_and_subst(self):
        o = self.opts()
        o.set_protocol_application(O.SECTION_HTTP, 'Firefox')
        o.set_protocol_current_command(O.SECTION_HTTP, 'C:\\Pack\\XDrive\\X-Firefox.exe "%1"')
        self.assertIn('Firefox="$ASuite\\XDrive\\X-Firefox.exe "%1""', self.text())
        self.assertEqual(o.protocol_current_command(O.SECTION_HTTP),
                         'C:\\Pack\\XDrive\\X-Firefox.exe "%1"')
        o.set_subst_path('S:', 'C:\\Pack')
        self.assertEqual(o.subst_drives(), ['S'])
        self.assertEqual(o.subst_path('S'), 'C:\\Pack')
        o.subst_clear()
        self.assertEqual(o.subst_drives(), [])

    def test_dont_ask_again(self):
        o = self.opts()
        self.assertFalse(o.dont_ask_again('Delete'))
        o.set_dont_ask_again('Delete')
        self.assertTrue(o.dont_ask_again('Delete'))
        o.reset_dont_ask_again()
        self.assertFalse(o.dont_ask_again('Delete'))

    def test_layouts(self):
        o = self.opts()
        o.save_form_layout('frmOption', (400, 0), (10, 20))
        self.assertEqual(o.form_layout('frmOption', (300, 200)), (300, 200, 10, 20))
        o.save_grid_column_widths('frmMain', 'dgv', [50, 60])
        self.assertEqual(o.grid_column_widths('frmMain', 'dgv', [1, 2, 3]), [50, 60, 3])
        self.assertIn('[frmOption:$Layout]\r\nTop=20\r\nLeft=10\r\n', self.text())
        self.assertIn('[frmMain:dgv]\r\nH0=50\r\nH1=60\r\n', self.text())


if __name__ == '__main__':
    unittest.main()
