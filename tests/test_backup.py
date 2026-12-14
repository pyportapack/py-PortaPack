# -*- coding: utf-8 -*-
"""Test dei backup del menu di py-PortaPack (python -m unittest).

Deriva da MakeBackUp, MakeDailyBackup e ClearBackUp di DataProviderOldXML.vb
(winPenPack Net Menu 2.9.71).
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

from py_portapack.model import backup as B  # noqa: E402

PREFIX = 'winPenPackLauncher_'
NOW = datetime.datetime(2026, 12, 10, 15, 30, 45)


class TestBackup(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.dir = os.path.join(self.tmp, 'Backups', 'winpenpack_launcher')
        os.makedirs(self.dir)
        self.menu = os.path.join(self.tmp, 'winpenpack.xml')
        with open(self.menu, 'w') as f:
            f.write('menu')

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def touch(self, name, text=None):
        with open(os.path.join(self.dir, name), 'w') as f:
            f.write(text if text is not None else name)

    def files(self):
        return sorted(os.listdir(self.dir))

    def test_timestamp_12_hours(self):
        # FEDELTA': "hh" = ore da 01 a 12.
        self.assertEqual(B.format_timestamp(NOW), '2026-12-10-03-30-45')
        self.assertEqual(B.format_timestamp(datetime.datetime(2026, 1, 2, 0, 5, 6)),
                         '2026-01-02-12-05-06')
        self.assertEqual(B.format_timestamp(B.DATE_MAX), '9999-12-31-11-59-59')

    def test_backup_disabled_only_daily(self):
        self.assertEqual(B.make_backup(self.menu, self.dir, PREFIX, False, 5, NOW), [])
        self.assertEqual(self.files(), [])

    def test_backup_enabled_and_trim(self):
        for day in range(1, 5):
            self.touch(f'{PREFIX}2026-12-0{day}-10-00-00.bck')
        errors = B.make_backup(self.menu, self.dir, PREFIX, True, 3, NOW)
        self.assertEqual(errors, [])
        backups = [f for f in self.files() if f.startswith(PREFIX)]
        self.assertEqual(backups, [f'{PREFIX}2026-12-03-10-00-00.bck',
                                   f'{PREFIX}2026-12-04-10-00-00.bck',
                                   f'{PREFIX}2026-12-10-03-30-45.bck'])
        with open(os.path.join(self.dir, backups[-1])) as f:
            self.assertEqual(f.read(), 'menu')
        # Un Daily per ogni giorno passato, creato prima di cancellare.
        self.assertEqual([f for f in self.files() if f.startswith('Daily_')],
                         ['Daily_2026-12-01.bck', 'Daily_2026-12-02.bck',
                          'Daily_2026-12-03.bck', 'Daily_2026-12-04.bck'])

    def test_daily_first_of_day_and_not_today(self):
        self.touch(f'{PREFIX}2026-12-09-01-00-00.bck', 'primo')
        self.touch(f'{PREFIX}2026-12-09-02-00-00.bck', 'secondo')
        self.touch(f'{PREFIX}2026-12-10-01-00-00.bck', 'oggi')
        B.make_daily_backup(self.dir, PREFIX, NOW)
        self.assertEqual([f for f in self.files() if f.startswith('Daily_')],
                         ['Daily_2026-12-09.bck'])
        with open(os.path.join(self.dir, 'Daily_2026-12-09.bck')) as f:
            self.assertEqual(f.read(), 'primo')

    def test_daily_existing_not_overwritten_and_max_10(self):
        self.touch('Daily_2026-11-30.bck', 'vecchio')
        for day in range(1, 13):
            self.touch(f'Daily_2026-10-{day:02d}.bck')
        self.touch(f'{PREFIX}2026-11-30-01-00-00.bck', 'nuovo')
        B.make_daily_backup(self.dir, PREFIX, NOW)
        dailies = [f for f in self.files() if f.startswith('Daily_')]
        self.assertEqual(len(dailies), 10)
        self.assertEqual(dailies[-1], 'Daily_2026-11-30.bck')
        self.assertEqual(dailies[0], 'Daily_2026-10-04.bck')
        with open(os.path.join(self.dir, 'Daily_2026-11-30.bck')) as f:
            self.assertEqual(f.read(), 'vecchio')

    def test_bad_name_stops_silently(self):
        self.touch(f'{PREFIX}x.bck')
        self.assertEqual(B.make_backup(self.menu, self.dir, PREFIX, True, 5, NOW), [])
        self.assertEqual(self.files(), [f'{PREFIX}x.bck'])     # nessun nuovo backup

    def test_missing_dir_silent(self):
        missing = os.path.join(self.tmp, 'nope')
        self.assertEqual(B.make_backup(self.menu, missing, PREFIX, True, 5, NOW), [])

    def test_missing_menu_reports_error(self):
        errors = B.make_backup(os.path.join(self.tmp, 'nope.xml'), self.dir, PREFIX, True, 5, NOW)
        self.assertEqual(len(errors), 1)

    def test_extension_quirk_and_clear(self):
        self.touch(f'{PREFIX}2026-12-01-10-00-00.bck1')         # FEDELTA': trovato
        self.touch(f'{PREFIX}2026-12-02-10-00-00.bck')
        self.touch('Daily_2026-12-01.bck')
        self.touch('altro.txt')
        B.clear_backup(self.dir, PREFIX)
        self.assertEqual(self.files(), ['Daily_2026-12-01.bck', 'altro.txt'])

    def test_py_prefix(self):
        B.make_backup(self.menu, self.dir, 'py-PortaPackLauncher_', True, 5, NOW)
        self.assertEqual(self.files(), ['py-PortaPackLauncher_2026-12-10-03-30-45.bck'])


if __name__ == '__main__':
    unittest.main()
