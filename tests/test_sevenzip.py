# -*- coding: utf-8 -*-
# Parte di py-PortaPack (GPL v3 o successiva): test dei pacchetti .7z (2.1).
"""Scelta di 7-Zip, scaricamento di 7zr.exe, creazione e installazione dei .7z."""

import hashlib
import io
import os
import subprocess
import unittest
from unittest import mock

from py_portapack.shell import installer, repackage, sevenzip

from .test_m5 import Suite

INSTALLED = sevenzip.installed_exe()
BASE = 'py_portapack.shell.sevenzip.'


class TestFind(Suite):
    def put(self, *parts):
        path = os.path.join(*parts)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'wb') as fh:
            fh.write(b'MZ')
        return path

    def test_order(self):
        """py-7Zip, poi 7zr.exe in Lib\\7zip, poi 7-Zip installato."""
        asked = []

        def confirm():
            asked.append(True)
            return False
        with mock.patch(BASE + 'installed_exe', return_value='C:\\inst\\7z.exe'):
            self.assertEqual(sevenzip.find(self.layout, confirm), 'C:\\inst\\7z.exe')
            self.assertEqual(asked, [True])
            lib = self.put(self.layout.lib_dir, '7zip', '7zr.exe')
            self.assertEqual(sevenzip.find(self.layout, confirm), lib)
            suite = self.put(self.layout.bin_dir, '7-Zip', '7z.exe')
            self.assertEqual(sevenzip.find(self.layout, confirm), suite)
            self.assertEqual(asked, [True])
        os.remove(lib)
        os.remove(suite)
        with mock.patch(BASE + 'installed_exe', return_value=''), \
                self.assertRaises(sevenzip.SevenZipError):
            sevenzip.find(self.layout, confirm)

    def test_download_checked(self):
        data = b'MZ finto'
        target = os.path.join(self.layout.lib_dir, '7zip', '7zr.exe')
        with mock.patch(BASE + 'urllib.request.urlopen', side_effect=lambda *a, **k: io.BytesIO(data)), \
                mock.patch(BASE + 'installed_exe', return_value=''):
            with self.assertRaises(sevenzip.SevenZipError):       # impronta diversa
                sevenzip.find(self.layout, lambda: True)
            self.assertFalse(os.path.exists(target))
            with mock.patch(BASE + 'DOWNLOAD_SHA256', hashlib.sha256(data).hexdigest()):
                self.assertEqual(sevenzip.find(self.layout, lambda: True), target)
        with mock.patch(BASE + 'urllib.request.urlopen', side_effect=OSError('rete')):
            os.remove(target)
            with mock.patch(BASE + 'installed_exe', return_value='X'):
                self.assertEqual(sevenzip.find(self.layout, lambda: True), 'X')

    def test_errors_and_warnings_stop(self):
        import sys
        for code in (1, 2):
            with self.assertRaises(sevenzip.SevenZipError):
                sevenzip.run(sys.executable, ['-c', f'raise SystemExit({code})'], self.tmp)


@unittest.skipUnless(os.environ.get('PYPORTAPACK_7Z') or INSTALLED, '7-Zip non trovato')
class TestArchive(Suite):
    exe = os.environ.get('PYPORTAPACK_7Z') or INSTALLED

    def test_round_trip(self):
        item = self.install_demo()
        for name in ('perch\u00e9 \u20ac [1].txt', '-x', '@lista.txt'):
            with open(os.path.join(self.layout.bin_dir, 'Demo', name), 'w') as fh:
                fh.write(name if name == '-x' else 'z')
        files = repackage.expand(repackage.collect(item, self.layout, repackage.EXPORT, 'Demo'),
                                 self.layout.data_dir)
        temp = repackage.new_temp_dir()
        target = os.path.join(self.src, 'py-Demo_1.0.7z')
        try:
            pairs = repackage.zip_list(item, self.layout, files, True, temp)
            sevenzip.create(self.exe, target, pairs, self.layout.data_dir)
        finally:
            __import__('shutil').rmtree(temp)
        with open(target, 'rb') as fh:
            self.assertEqual(fh.read(2), b'7z')
        repackage.remove_files(files, self.layout)
        self.assertFalse(os.path.exists(os.path.join(self.layout.bin_dir, 'Demo')))
        work = os.path.join(self.tmp, 'w')
        os.makedirs(work)
        converted = sevenzip.to_zip(self.exe, target, work)
        self.assertEqual(os.path.basename(converted), 'py-Demo_1.0.zip')
        result = installer.install(converted, self.layout)
        self.assertEqual(result.package_type, installer.PackageType.PY_SOFTWARE)
        self.assertEqual(sorted(files), sorted(repackage.expand(
            repackage.collect(item, self.layout, repackage.EXPORT, 'Demo'), self.layout.data_dir)))

    def test_failed_create_keeps_old_file(self):
        target = os.path.join(self.tmp, 'a.7z')
        with open(target, 'w') as fh:
            fh.write('vecchio')
        with self.assertRaises(OSError):
            sevenzip.create(self.exe, target, [(os.path.join(self.layout.data_dir, 'manca'), 'manca')],
                            self.layout.data_dir)
        with open(target) as fh:
            self.assertEqual(fh.read(), 'vecchio')
        self.assertFalse(os.path.exists(target + '.part'))

    def test_unsafe_paths_stay_inside(self):
        """Un .7z con "..\\fuori.txt" non scrive fuori dalla cartella temporanea."""
        good = os.path.join(self.src, 'aa')
        os.makedirs(good)
        with open(os.path.join(good, 'fuori.txt'), 'w') as fh:
            fh.write('x')
        archive = os.path.join(self.tmp, 'cattivo.7z')
        # Intestazione non compressa: il nome "aa\\" diventa "..\\" con lo stesso CRC ricalcolato.
        subprocess.run([self.exe, 'a', '-t7z', '-mx=0', '-mhc=off', '-y', archive, 'aa\\fuori.txt'],
                       cwd=self.src, check=True, stdout=subprocess.DEVNULL)
        import struct
        import zlib
        with open(archive, 'rb') as fh:
            data = bytearray(fh.read())
        offset, size = struct.unpack_from('<QQ', data, 12)
        start = 32 + offset
        header = bytes(data[start:start + size]).replace('aa'.encode('utf-16-le'),
                                                         '..'.encode('utf-16-le'))
        self.assertIn('..'.encode('utf-16-le'), header)
        data[start:start + size] = header
        struct.pack_into('<L', data, 28, zlib.crc32(header))
        struct.pack_into('<L', data, 8, zlib.crc32(bytes(data[12:32])))
        with open(archive, 'wb') as fh:
            fh.write(data)
        work = os.path.join(self.tmp, 'w')
        os.makedirs(work)
        try:
            sevenzip.to_zip(self.exe, archive, work)
        except sevenzip.SevenZipError:
            pass
        self.assertFalse(os.path.exists(os.path.join(work, 'fuori.txt')))
        self.assertFalse(os.path.exists(os.path.join(self.tmp, 'fuori.txt')))

    def test_corrupt_archive(self):
        bad = os.path.join(self.tmp, 'rotto.7z')
        with open(bad, 'w') as fh:
            fh.write('non 7z')
        work = os.path.join(self.tmp, 'w')
        os.makedirs(work)
        with self.assertRaises(sevenzip.SevenZipError):
            sevenzip.to_zip(self.exe, bad, work)


if __name__ == '__main__':
    unittest.main()
