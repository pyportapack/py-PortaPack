# -*- coding: utf-8 -*-
# Parte di py-PortaPack (GPL v3 o successiva): test di packs/build_pack.py.
import os
import shutil
import sys
import tempfile
import unittest
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'packs'))

import build_pack as bp  # noqa: E402
import zip_split  # noqa: E402
from py_portapack.model.menu import MenuItem, MenuNode, MenuSeparator  # noqa: E402
from py_portapack.model.menu_xml import load_menu  # noqa: E402
from py_portapack.model.options import Options  # noqa: E402


def make_package(folder, name, version='1.0', rev=1, launcher=False, extra=None):
    """Zip come quelli di build_custom di py-Launch."""
    app = name[3:]
    suffix = '_launcher' if launcher else ''
    path = os.path.join(folder, f'{name}_{version}_win64_rev{rev}{suffix}.zip')
    with zipfile.ZipFile(path, 'w') as zf:
        zf.writestr(f'{name}.exe', b'MZ')
        zf.writestr(f'{name}.ini', '[Setup]\r\nAppName=' + app + '\r\n')
        zf.writestr(f'User/{app}/', b'')
        zf.writestr(f'Bin/{app}/{app.lower()}.exe', b'MZ')
        zf.writestr('ReadMe/release.txt', 'note')
        for entry in extra or ():
            zf.writestr(entry, b'')
    return path


def write_ini(folder, text):
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, 'pack.ini')
    with open(path, 'w', encoding='utf-8') as f:
        f.write(text)
    return path


class TestPackIni(unittest.TestCase):
    def test_repository_packs(self):
        packs = {p.name: p for p in bp.list_packs()}
        self.assertEqual(sorted(packs), ['Essentials', 'Forge', 'Giga', 'Personal', 'Standard', 'Web'])
        forge = [n for n, _ in packs['Forge'].software]
        self.assertIn('py-Python', forge)
        self.assertIn('py-Git', forge)
        self.assertIn('py-RegShot', forge)
        self.assertEqual(packs['Forge'].portable, [])
        self.assertEqual(packs['Personal'].software, [])
        # 2.0b3: ogni pack del repository ha la sua icona per la voce delle informazioni.
        self.assertEqual(sorted(bp.PACK_ICONS), sorted(n.casefold() for n in packs))
        self.assertEqual(bp.PACK_ICONS['personal'], 'rosa_pack_Personal.ico')
        self.assertEqual(packs['Personal'].portable, [])
        self.assertTrue(packs['Standard'].software)
        # 19/12/2026: Notepad++ come py-Notepad++ (launcher da X-Notepad++ di wPP).
        self.assertIn('py-Notepad++', [n for n, _ in packs['Essentials'].software])
        self.assertNotIn('Notepad++', [n for n, _, _ in packs['Essentials'].portable])
        # Standard: come wPP 4.5.1, con KeePassXC, py-Notepad++ ed EjectUSB.
        std = [n for n, _ in packs['Standard'].software]
        self.assertNotIn('py-VSCodium', std)
        self.assertIn('py-Cafe', std)
        self.assertEqual(packs['Standard'].entries,       # come X-Cafe in wPP
                         {'py-Cafe': [('py-Cafe avvio', '', 2),
                                      ('py-Cafe chiusura', '/exit', 3)]})
        self.assertIn('py-MagicMailMonitor', std)
        self.assertEqual([n for n, _, _ in packs['Standard'].portable],
                         ['KeePassXC', 'EjectUSB'])
        self.assertIn('py-Notepad++', std)
        self.assertEqual(packs['Standard'].autorun, {'EjectUSB': 3})   # alla chiusura
        # Giga: Standard piu' SumatraPDF, VSCodium, OBS, Kdenlive, Zen e Inkscape;
        # EjectUSB solo in Standard, per tenerlo il piu' vicino possibile a wPP.
        # Cafe e MagicMailMonitor solo in Standard.
        only_std = ('py-Cafe', 'py-MagicMailMonitor')
        self.assertEqual(packs['Giga'].software,
                         [s for s in packs['Standard'].software if s[0] not in only_std]
                         + [('py-VSCodium', 'Sviluppo/Web'), ('py-OBS-Studio', 'Multimedia'),
                            ('py-Kdenlive', 'Multimedia'), ('py-Zen', 'Internet'),
                            ('py-Inkscape', 'Grafica'), ('py-HeidiSQL', 'Sviluppo/Web'),
                            ('py-WinHTTrack', 'Internet')])
        self.assertEqual([n for n, _, _ in packs['Giga'].portable],
                         ['KeePassXC', 'SumatraPDF'])
        self.assertEqual(packs['Giga'].autorun, {})
        self.assertEqual(packs['Personal'].base_name, f'py-PortaPack_Personal_{bp.VERSION}_win64')
        self.assertEqual(packs['Personal'].file_name(onedir=True),
                         f'py-PortaPack_Personal_{bp.VERSION}_onedir_win64')

    def test_defaults_and_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            ini = write_ini(os.path.join(tmp, 'Prova'),
                            '[Pack]\nVersion=2.0\n[Software]\npy-VideoLAN=Multimedia\npy-Zen=\n')
            pack = bp.find_pack(ini)
            self.assertEqual(pack.name, 'Prova')
            self.assertEqual(pack.version, '2.0')
            self.assertEqual(pack.software, [('py-VideoLAN', 'Multimedia'), ('py-Zen', '')])

    def test_rejects_non_py_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            ini = write_ini(tmp, '[Software]\nX-VideoLAN=Multimedia\n')
            with self.assertRaises(bp.PackError):
                bp.Pack(ini)

    def test_missing_pack(self):
        with self.assertRaises(bp.PackError):
            bp.find_pack('NonEsiste')


class TestFindPackage(unittest.TestCase):
    def test_newest_and_subfolder(self):
        with tempfile.TemporaryDirectory() as tmp:
            sub = os.path.join(tmp, 'py-Zen')
            os.makedirs(sub)
            old = make_package(tmp, 'py-Zen', '1.0', 1)
            new = make_package(sub, 'py-Zen', '1.1', 2)
            os.utime(old, (1, 1))
            with open(os.path.join(sub, 'py-Zen_launcher_1.3.1_rev2.source.zip'), 'wb'):
                pass
            self.assertEqual(bp.find_package(tmp, 'py-Zen'), new)
            self.assertIsNone(bp.find_package(tmp, 'py-Chrome'))

    def test_win32(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, 'py-Cafe_4.0_win32_rev5.zip')
            with open(path, 'wb'):
                pass
            self.assertEqual(bp.find_package(tmp, 'py-Cafe'), path)

    def test_name_prefix_is_exact(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_package(tmp, 'py-KeePass-1')
            self.assertIsNone(bp.find_package(tmp, 'py-KeePass'))


class TestBuild(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.pkgs = os.path.join(self.tmp.name, 'pkgs')
        self.out = os.path.join(self.tmp.name, 'out')
        os.makedirs(self.pkgs)
        self.logs = []

    def pack(self, software):
        lines = ''.join(f'{n}={c}\n' for n, c in software)
        ini = write_ini(os.path.join(self.tmp.name, 'Prova'),
                        f'[Pack]\nVersion=9\n[Software]\n{lines}')
        return bp.Pack(ini)

    def build(self, pack, **kw):
        kw.setdefault('make_zip', False)
        return bp.build(pack, self.out, self.pkgs, log=self.logs.append, **kw)

    def test_structure_only(self):
        target = self.build(self.pack([]))
        data = os.path.join(target, 'py-PortaPack')
        for sub in ('Bin', 'Documents', 'Downloads', 'Lib', 'py-Drive',
                    os.path.join('User', 'py-portapack_launcher')):
            self.assertTrue(os.path.isdir(os.path.join(data, sub)), sub)
        with open(os.path.join(data, 'py-Drive', 'py-Launch.cfg'), 'rb') as f:
            self.assertTrue(f.read().startswith(b'[Setup]\r\n'))
        # 2.0.1: anche senza programmi il nome del pack e' nell'INI del menu.
        ini = Options(os.path.join(data, 'User', 'py-portapack_launcher', 'py-PortaPack.ini'), target)
        self.assertTrue(ini.pack_name)
        # Senza programmi niente menu: lo crea il menu al primo avvio.
        self.assertFalse(os.path.exists(os.path.join(
            data, 'User', 'py-portapack_launcher', 'py-portapack.xml')))
        self.assertTrue(any('py-PortaPack.exe' in m for m in self.logs))

    def test_packages_and_menu(self):
        make_package(self.pkgs, 'py-VideoLAN')
        make_package(self.pkgs, 'py-Firefox', launcher=True)
        make_package(self.pkgs, 'py-Zen')
        exe = os.path.join(self.tmp.name, 'py-PortaPack.exe')
        with open(exe, 'wb') as f:
            f.write(b'MZ')
        target = self.build(self.pack([('py-VideoLAN', 'Multimedia'), ('py-Firefox', 'Internet'),
                                       ('py-Zen', 'internet')]), menu_exe=exe)
        data = os.path.join(target, 'py-PortaPack')
        self.assertTrue(os.path.isfile(os.path.join(target, 'py-PortaPack.exe')))
        self.assertTrue(os.path.isfile(os.path.join(data, 'py-Drive', 'py-VideoLAN.exe')))
        self.assertTrue(os.path.isfile(os.path.join(data, 'py-Drive', 'py-VideoLAN.ini')))
        self.assertTrue(os.path.isfile(os.path.join(data, 'Bin', 'VideoLAN', 'videolan.exe')))
        self.assertTrue(os.path.isdir(os.path.join(data, 'User', 'Firefox')))
        self.assertTrue(os.path.isfile(os.path.join(data, 'ReadMe', 'py-Zen', 'release.txt')))
        doc = load_menu(os.path.join(data, 'User', 'py-portapack_launcher', 'py-portapack.xml'))
        cats = doc.root.children[:2]
        self.assertEqual([c.text for c in cats], ['Multimedia', 'Internet'])
        # Dopo i programmi, come wPP: separatore, Documenti, Download e cartelle.
        rest = doc.root.children[2:]
        self.assertIsInstance(rest[0], MenuSeparator)
        self.assertEqual([c.text for c in rest[1:]],
                         ['Documenti', 'Download', 'Cartelle di py-PortaPack',
                          'py-PortaPack Prova v9'])
        # 2.0.1: il nome del pack nell'INI del menu (icona della finestra e della tray).
        ini = Options(os.path.join(data, 'User', 'py-portapack_launcher', 'py-PortaPack.ini'), target)
        self.assertEqual(ini.pack_name, 'Prova')
        self.assertEqual(rest[1].link, 'py-PortaPack\\Documents')
        self.assertTrue(rest[1].is_not_on_mru)
        icons = 'py-PortaPack\\User\\py-portapack_launcher\\FolderIcons\\'
        self.assertEqual([c.icon_source_path for c in rest[1:]],
                         [icons + 'beige_O.ico', icons + 'rosso_R.ico',
                          icons + 'oro.ico', icons + 'viola_pack.ico'])
        self.assertEqual([(i.text, i.link) for i in rest[3].children][:2],
                         [('Root', '$ASuite'), ('Backups', 'py-PortaPack\\Backups')])
        self.assertEqual(rest[3].children[-1].link, 'py-PortaPack\\py-Drive')
        self.assertEqual([i.text for i in rest[4].children],
                         ['Elenco applicazioni', 'Licenza', 'Scarica altri programmi', 'Segnala bug'])
        self.assertEqual([i.text for i in cats[1].children], ['py-Firefox', 'py-Zen'])
        self.assertEqual(cats[0].children[0].link, 'py-PortaPack\\py-Drive\\py-VideoLAN.exe')

    def test_portable(self):
        folder = os.path.join(self.pkgs, 'portable', 'KeePassXC')
        os.makedirs(folder)
        with zipfile.ZipFile(os.path.join(folder, 'KeePassXC-2.7.12-Win64.zip'), 'w') as zf:
            zf.writestr('KeePassXC-2.7.12-Win64/KeePassXC.exe', b'MZ')
            zf.writestr('KeePassXC-2.7.12-Win64/.portable', b'')
        folder = os.path.join(self.pkgs, 'portable', 'SumatraPDF')
        os.makedirs(folder)
        with open(os.path.join(folder, 'SumatraPDF-3.6.1-64.exe'), 'wb') as f:
            f.write(b'MZ')
        ini = write_ini(os.path.join(self.tmp.name, 'Prova'),
                        '[Pack]\nVersion=9\n[Portable]\nKeePassXC=Sicurezza|KeePassXC.exe\n'
                        'SumatraPDF=Ufficio|SumatraPDF*.exe|3\n')
        pack = bp.Pack(ini)
        self.assertEqual(pack.portable[0], ('KeePassXC', 'Sicurezza', 'KeePassXC.exe'))
        self.assertEqual(pack.autorun, {'SumatraPDF': 3})
        data = os.path.join(self.build(pack), 'py-PortaPack')
        self.assertTrue(os.path.isfile(os.path.join(data, 'Bin', 'KeePassXC', '.portable')))
        self.assertFalse(os.path.exists(os.path.join(data, 'py-Drive', 'KeePassXC.exe')))
        doc = load_menu(os.path.join(data, 'User', 'py-portapack_launcher', 'py-portapack.xml'))
        items = {c.text: c.children[0] for c in doc.root.children[:2]}
        self.assertEqual(items['Sicurezza'].text, 'KeePassXC')
        self.assertEqual(items['Ufficio'].link, 'py-PortaPack\\Bin\\SumatraPDF\\SumatraPDF-3.6.1-64.exe')
        self.assertEqual(items['Ufficio'].autorun_mode, 3)
        self.assertEqual(items['Sicurezza'].autorun_mode, 0)

    def test_entries(self):
        ini = write_ini(os.path.join(self.tmp.name, 'Prova'),
                        '[Software]\npy-Cafe=Utility\n[Entries]\n'
                        'py-Cafe avvio=py-Cafe||2\npy-Cafe chiusura=py-cafe|/exit|3\n')
        pack = bp.Pack(ini)
        self.assertEqual(pack.entries, {'py-Cafe': [('py-Cafe avvio', '', 2),
                                                    ('py-Cafe chiusura', '/exit', 3)]})
        root = bp.build_menu([('Utility', t, 'py-Cafe.exe', a, p)
                              for t, p, a in pack.entries['py-Cafe']])
        items = root.children[0].children
        self.assertEqual([(i.text, i.parameters, i.autorun_mode) for i in items],
                         [('py-Cafe avvio', '', 2), ('py-Cafe chiusura', '/exit', 3)])
        with tempfile.TemporaryDirectory() as tmp:
            for bad in ('x=py-Zen||2', 'x=py-Cafe||7', 'x=py-Cafe|a|1|z'):
                with self.assertRaises(bp.PackError):
                    bp.Pack(write_ini(tmp, f'[Software]\npy-Cafe=Utility\n[Entries]\n{bad}\n'))

    def test_portable_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(bp.PackError):
                bp.Pack(write_ini(tmp, '[Portable]\nSumatraPDF=Ufficio\n'))
            with self.assertRaises(bp.PackError):
                bp.Pack(write_ini(tmp, '[Portable]\nEjectUSB=Sistema|EjectUSB.exe|9\n'))
        ini = write_ini(os.path.join(self.tmp.name, 'Prova'),
                        '[Portable]\nSumatraPDF=Ufficio|SumatraPDF.exe\n')
        with self.assertRaises(bp.PackError):
            self.build(bp.Pack(ini))
        self.build(bp.Pack(ini), skip_missing=True)

    def test_onedir_runtime_copied(self):
        build = os.path.join(self.tmp.name, 'onedir')
        os.makedirs(os.path.join(build, 'py-PortaPack-runtime', 'lang'))
        exe = os.path.join(build, 'py-PortaPack.exe')
        with open(exe, 'wb') as f:
            f.write(b'MZ')
        target = self.build(self.pack([]), menu_exe=exe)
        self.assertTrue(os.path.isdir(os.path.join(target, 'py-PortaPack-runtime', 'lang')))
        self.assertEqual(os.path.basename(target), 'py-PortaPack_Prova_9_onedir_win64')

    def test_readme_next_to_menu(self):
        src = os.path.join(self.tmp.name, 'readme')
        os.makedirs(src)
        with open(os.path.join(src, 'py-PortaPack_menu_it.txt'), 'wb') as f:
            f.write(b'Versione: %VERSION%\r\n')
        with open(os.path.join(src, 'license_en.txt'), 'wb') as f:
            f.write(b'GPL %VERSION%')
        target = os.path.join(self.tmp.name, 'pack')
        os.makedirs(target)
        bp.copy_readme(self.pack([]), target, src)
        with open(os.path.join(target, 'ReadMe', 'py-PortaPack_menu_it.txt'), 'rb') as f:
            self.assertEqual(f.read(), b'Versione: 9\r\n')

    def test_repository_readme(self):
        target = self.build(self.pack([]))
        names = os.listdir(os.path.join(target, 'ReadMe'))
        for lang in ('it', 'en'):
            for stem in ('authors', 'credits', 'license', 'py-PortaPack_info', 'py-PortaPack_menu'):
                self.assertIn(f'{stem}_{lang}.txt', names)
        self.assertIn('py-PortaPack_home.html', names)
        with open(os.path.join(target, 'ReadMe', 'py-PortaPack_menu_en.txt'), encoding='utf-8-sig') as f:
            text = f.read()
        self.assertIn('Version: 9', text)
        self.assertNotIn('%VERSION%', text)

    def test_missing_package(self):
        pack = self.pack([('py-VideoLAN', 'Multimedia'), ('py-Chrome', 'Internet')])
        make_package(self.pkgs, 'py-VideoLAN')
        with self.assertRaises(bp.PackError):
            self.build(pack)
        target = self.build(pack, skip_missing=True)
        self.assertFalse(os.path.exists(os.path.join(target, 'py-PortaPack', 'py-Drive',
                                                     'py-Chrome.exe')))
        self.assertTrue(any('py-Chrome' in m for m in self.logs))

    def test_rejects_unsafe_or_unknown_entries(self):
        for bad in ('../evil.txt', 'Altro/file.txt'):
            with self.subTest(bad=bad):
                for f in os.listdir(self.pkgs):
                    os.remove(os.path.join(self.pkgs, f))
                make_package(self.pkgs, 'py-Zen', extra=[bad])
                with self.assertRaises(bp.PackError):
                    self.build(self.pack([('py-Zen', '')]))
        self.assertFalse(os.path.exists(os.path.join(self.out, 'evil.txt')))

    def test_zip(self):
        make_package(self.pkgs, 'py-Zen')
        zip_path = self.build(self.pack([('py-Zen', '')]), make_zip=True)
        self.assertTrue(zip_path.endswith('py-PortaPack_Prova_9_win64.zip'))
        with zipfile.ZipFile(zip_path) as zf:
            names = zf.namelist()
        base = 'py-PortaPack_Prova_9_win64/py-PortaPack/'
        self.assertIn(base + 'py-Drive/py-Zen.exe', names)
        self.assertIn(base + 'Downloads/', names)          # cartella vuota tenuta
        self.assertTrue(all(n.startswith('py-PortaPack_Prova_9_win64/') for n in names))

    def big_package(self):
        """py-Zen con un file incomprimibile, per avere piu' volumi."""
        path = make_package(self.pkgs, 'py-Zen')
        with zipfile.ZipFile(path, 'a') as zf:
            zf.writestr('Bin/Zen/big.bin', os.urandom(300_000))
            zf.writestr('Bin/Zen/àèì.txt', 'nome non ASCII')

    def volumes(self):
        folder = os.path.join(self.out, bp.SPLIT_DIR)
        return sorted(os.listdir(folder))

    def test_split_direct(self):
        self.big_package()
        last = self.build(self.pack([('py-Zen', '')]), split=100_000)
        self.assertEqual(last, os.path.join(self.out, 'split', 'py-PortaPack_Prova_9_win64.zip'))
        vols = self.volumes()
        self.assertEqual(vols[-1], 'py-PortaPack_Prova_9_win64.zip')
        self.assertEqual(vols[0], 'py-PortaPack_Prova_9_win64.z01')
        self.assertGreaterEqual(len(vols), 4)
        for v in vols:
            self.assertLessEqual(os.path.getsize(os.path.join(self.out, 'split', v)), 100_000)
        # Niente zip intero accanto alla cartella del pack.
        self.assertFalse(os.path.exists(os.path.join(self.out, 'py-PortaPack_Prova_9_win64.zip')))
        # Stesse voci dello zip normale.
        normal = self.build(self.pack([('py-Zen', '')]), make_zip=True)
        with zipfile.ZipFile(normal) as zf:
            self.assertEqual(zip_split.verify_split(last), len(zf.infolist()))

    def test_split_existing_zip(self):
        self.big_package()
        normal = self.build(self.pack([('py-Zen', '')]), make_zip=True)
        shutil.rmtree(normal[:-4])          # la cartella non serve: si divide lo zip
        last = self.build(self.pack([('py-Zen', '')]), split=100_000)
        self.assertFalse(os.path.exists(normal[:-4]))
        self.assertTrue(any('Verifica' in m for m in self.logs))
        with zipfile.ZipFile(normal) as zf:
            self.assertEqual(zip_split.verify_split(last), len(zf.infolist()))
        # Una nuova divisione toglie i volumi in piu' della precedente.
        before = len(self.volumes())
        self.build(self.pack([('py-Zen', '')]), split=400_000)
        self.assertLess(len(self.volumes()), before)

    def test_split_corrupt_zip(self):
        self.big_package()
        normal = self.build(self.pack([('py-Zen', '')]), make_zip=True)
        with open(normal, 'r+b') as f:
            f.seek(os.path.getsize(normal) // 2)
            f.write(b'\x00' * 64)
        with self.assertRaises(bp.PackError):
            self.build(self.pack([('py-Zen', '')]), split=100_000)

    def test_split_verify_detects_damage(self):
        self.big_package()
        last = self.build(self.pack([('py-Zen', '')]), split=100_000)
        first = os.path.join(self.out, 'split', 'py-PortaPack_Prova_9_win64.z02')
        with open(first, 'r+b') as f:
            f.seek(50_000)
            f.write(b'\xff' * 32)
        with self.assertRaises(zip_split.SplitError):
            zip_split.verify_split(last)
        os.remove(first)
        with self.assertRaises(zip_split.SplitError):
            zip_split.verify_split(last)

    def test_single_zip_by_default(self):
        """I volumi si fanno solo a richiesta; quelli vecchi si segnalano."""
        self.big_package()
        whole = os.path.join(self.out, 'py-PortaPack_Prova_9_win64.zip')
        self.assertEqual(self.build(self.pack([('py-Zen', '')]), make_zip=True), whole)
        self.assertFalse(os.path.exists(os.path.join(self.out, 'split')))
        self.assertTrue(any('Zip integro' in m for m in self.logs))
        self.build(self.pack([('py-Zen', '')]), split=100_000)
        self.build(self.pack([('py-Zen', '')]), make_zip=True)
        self.assertTrue(any('build precedente' in m for m in self.logs))

    def test_split_zip64(self):
        """Oltre 65535 voci anche i volumi usano i record zip64."""
        os.makedirs(self.out, exist_ok=True)
        whole = os.path.join(self.out, 'tante.zip')
        with zipfile.ZipFile(whole, 'w') as zf:
            for i in range(66_000):
                zf.writestr(zipfile.ZipInfo(f'd/{i}'), b'x')
        with zipfile.ZipFile(whole) as zf:
            self.assertEqual(len(zf.infolist()), 66_000)
        base = os.path.join(self.out, 'volumi')
        for limit in (1_000_000, 20_000_000):
            last = zip_split.split_zip(whole, base, limit)[-1]
            self.assertEqual(zip_split.verify_split(last), 66_000)

    def test_personal_only_onefile(self):
        build = os.path.join(self.tmp.name, 'onedir')
        os.makedirs(os.path.join(build, 'py-PortaPack-runtime'))
        exe = os.path.join(build, 'py-PortaPack.exe')
        with open(exe, 'wb') as f:
            f.write(b'MZ')
        self.assertEqual(bp.main(['Personal', '--menu', exe, '--out', self.out]), 1)

    def test_split_cli_options(self):
        self.assertEqual(bp.main(['Personal', '--split', '--no-zip', '--out', self.out]), 1)
        self.assertEqual(bp.main(['Personal', '--split', '0', '--out', self.out]), 1)

    def test_menu_package_only_program(self):
        for onedir in (False, True):
            src = os.path.join(self.tmp.name, 'menu' + ('d' if onedir else ''))
            os.makedirs(src)
            exe = os.path.join(src, 'py-PortaPack.exe')
            with open(exe, 'wb') as f:
                f.write(b'MZ')
            if onedir:
                os.makedirs(os.path.join(src, 'py-PortaPack-runtime'))
                with open(os.path.join(src, 'py-PortaPack-runtime', 'x.dll'), 'wb') as f:
                    f.write(b'x')
            self.assertEqual(bp.main(['--menu-package', '--menu', exe, '--out', self.out]), 0)
            name = f'py-PortaPack_Menu_{bp.VERSION}{"_onedir" if onedir else ""}_win64'
            with zipfile.ZipFile(os.path.join(self.out, name + '.zip')) as zf:
                names = zf.namelist()
            self.assertIn(f'{name}/py-PortaPack.exe', names)
            self.assertTrue(any(n.startswith(f'{name}/ReadMe/') for n in names))
            self.assertFalse(any(n.startswith(f'{name}/py-PortaPack/') for n in names))
            self.assertEqual(onedir, f'{name}/py-PortaPack-runtime/x.dll' in names)
        self.assertEqual(bp.main(['--menu-package', '--menu',
                                  os.path.join(self.tmp.name, 'manca.exe'), '--out', self.out]), 1)


class TestProjectDir(unittest.TestCase):
    """Cartella del progetto fuori dal repository (PYPORTAPACK_PROJECT)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.old = os.environ.get(bp.PROJECT_ENV)
        self.addCleanup(self.restore)

    def restore(self):
        if self.old is None:
            os.environ.pop(bp.PROJECT_ENV, None)
        else:
            os.environ[bp.PROJECT_ENV] = self.old

    def test_project_defaults(self):
        os.environ[bp.PROJECT_ENV] = self.tmp.name
        os.makedirs(os.path.join(self.tmp.name, 'py-Software'))
        self.assertEqual(bp.project_dir(), self.tmp.name)
        self.assertEqual(bp.default_out_dir(), os.path.join(self.tmp.name, 'py-PortaPack'))
        self.assertEqual(bp.default_packages_dir(), os.path.join(self.tmp.name, 'py-Software'))
        self.assertEqual(bp.default_menu_exe(), os.path.join(
            self.tmp.name, 'py-PortaPack', 'build', 'onefile', 'py-PortaPack.exe'))

    def test_without_project(self):
        os.environ[bp.PROJECT_ENV] = os.path.join(self.tmp.name, 'manca')
        self.assertIsNone(bp.project_dir())
        self.assertEqual(bp.default_out_dir(), os.path.join(bp.REPO, 'dist', 'packs'))
        self.assertEqual(bp.default_menu_exe(),
                         os.path.join(bp.REPO, 'dist', 'onefile', 'py-PortaPack.exe'))


class TestBuildMenu(unittest.TestCase):
    def test_top_level_entries(self):
        root = bp.build_menu([('', 'Zen', 'a.exe'), ('Internet', 'Firefox', 'b.exe')])
        self.assertIsInstance(root.children[0], MenuItem)
        self.assertIsInstance(root.children[1], MenuNode)


if __name__ == '__main__':
    unittest.main()
