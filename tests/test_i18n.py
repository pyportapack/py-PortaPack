# -*- coding: utf-8 -*-
# Parte di py-PortaPack (GPL v3 o successiva): test di i18n.
"""Test dei testi nelle varie lingue."""

import os
import shutil
import tempfile
import unittest

from py_portapack import i18n
from py_portapack.model import Options, detect_layout, initialize_environment


class TestLanguage(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.tmp, 'winPenPack'))
        self.layout = detect_layout(self.tmp)
        initialize_environment(self.layout)
        self.options = Options(self.layout.menu_ini, self.tmp)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_bundled_languages(self):
        for code in ('en', 'es', 'it', 'sv'):
            self.assertTrue(os.path.isfile(i18n.bundled_file(code)), code)
        self.assertEqual(i18n.lang_dir_files(self.layout), ['en', 'es', 'it', 'sv'])

    def test_italian(self):
        self.options.automatic_culture = False
        self.options.culture = 'it'
        lang = i18n.Language.for_layout(self.layout, self.options)
        self.assertEqual(lang.culture, 'it')
        self.assertEqual(lang.text('frmMain', 'tsmProperty'), 'Propriet\u00e0')
        self.assertEqual(lang.text('frmMain', 'Column2', prop='HeaderText'), 'Nome')
        self.assertEqual(lang.text('frmMain', 'nonEsiste', 'predefinito'), 'predefinito')
        self.assertEqual(lang.title('frmMain'), 'py-PortaPack')     # rebranding
        self.assertEqual(lang.text('frmProgram', 'chkProgramShortcutDesktop'),
                         'Crea collegamento nel desktop quando py-PortaPack è in esecuzione')
        self.assertEqual(lang.message('MSG_UNABLE_START_APPLICATION', '', 'Foo'),
                         'Impossibile avviare Foo')
        self.assertEqual(lang.message('DES_NOTIFY_ICON', '', 3, 40),
                         'py-PortaPack\nProgrammi inseriti: 3\nSpazio libero: 40%')
        self.assertEqual(lang.list('LST_WINDOW_STATE', ''),
                         ['Normale', 'Minimizzato', 'Massimizzato'])
        # Indirizzi e crediti non cambiano.
        self.assertIn('winpenpack.com', lang.string('URL_CONTACT'))

    def test_unknown_culture_falls_back_to_english(self):
        self.options.automatic_culture = False
        self.options.culture = 'xx'
        lang = i18n.Language.for_layout(self.layout, self.options)
        self.assertEqual(lang.file_name, i18n.bundled_file('en'))

    def test_suite_lang_file_wins(self):
        os.makedirs(self.layout.lang_dir, exist_ok=True)
        own = os.path.join(self.layout.lang_dir, 'winPenPack.it.ini')
        with open(own, 'w') as f:
            f.write('[frmMain]\ntsmProperty.Text=Mie\n')
        self.options.automatic_culture = False
        self.options.culture = 'it'
        lang = i18n.Language.for_layout(self.layout, self.options)
        self.assertEqual(lang.file_name, own)
        self.assertEqual(lang.text('frmMain', 'tsmProperty'), 'Mie')

    def test_no_file(self):
        lang = i18n.Language()
        self.assertEqual(lang.string('MSG_X', 'd'), 'd')
        self.assertEqual(i18n.expand_ctrl_chars('a\\\u00a7b'), 'a\nb')


if __name__ == '__main__':
    unittest.main()
