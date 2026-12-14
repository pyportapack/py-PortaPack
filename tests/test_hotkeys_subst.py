# -*- coding: utf-8 -*-
# Parte di py-PortaPack (GPL v3 o successiva): test di shell.hotkeys e shell.subst.
"""HotKey globali (ProcessGlobalHotKey) e unita' virtuali (SubstController),
con API finte: nessuna HotKey e nessuna unita' vera viene toccata."""

import os
import shutil
import tempfile
import unittest

from py_portapack.model import (HotKeyModifier, MenuItem, MenuNode, Options, detect_layout,
                                initialize_environment)
from py_portapack.shell import hotkeys, subst


class FakeApi:
    """GlobalAddAtom / RegisterHotKey finti."""

    def __init__(self, fail_vk=()):
        self.next_atom = 0xC000
        self.atoms = set()
        self.registered = {}
        self.fail_vk = set(fail_vk)

    def add_atom(self, name):
        self.next_atom += 1
        self.atoms.add(self.next_atom)
        return self.next_atom

    def delete_atom(self, atom):
        self.atoms.discard(atom)

    def register(self, hwnd, hotkey_id, modifiers, vk):
        if vk in self.fail_vk or vk == 0:
            return False
        self.registered[hotkey_id] = (modifiers, vk)
        return True

    def unregister(self, hwnd, hotkey_id):
        self.registered.pop(hotkey_id, None)

    def last_error(self):
        return 1409                     # ERROR_HOTKEY_ALREADY_REGISTERED


def item(text, modifier=HotKeyModifier.ALT, code=0, hotkey=True):
    it = MenuItem(text)
    it.hotkey = hotkey
    it.hotkey_modifier = int(modifier)
    it.hotkey_code = code
    return it


class TestConversions(unittest.TestCase):
    def test_modifiers(self):
        self.assertEqual(hotkeys.modifier_flags(HotKeyModifier.ALT), 1)
        self.assertEqual(hotkeys.modifier_flags(HotKeyModifier.CTRL), 2)
        self.assertEqual(hotkeys.modifier_flags(HotKeyModifier.SHIFT), 4)
        self.assertEqual(hotkeys.modifier_flags(HotKeyModifier.CTRL_ALT), 3)
        self.assertEqual(hotkeys.modifier_flags(HotKeyModifier.SHIFT_ALT), 5)
        self.assertEqual(hotkeys.modifier_flags(HotKeyModifier.SHIFT_CTRL), 6)
        self.assertEqual(hotkeys.modifier_flags(HotKeyModifier.SHIFT_CTRL_ALT), 7)
        with self.assertRaises(hotkeys.HotKeyError):
            hotkeys.modifier_flags(9)

    def test_keys(self):
        self.assertEqual(hotkeys.virtual_key(0), ord('A'))
        self.assertEqual(hotkeys.virtual_key(25), ord('Z'))
        self.assertEqual(hotkeys.virtual_key(26), 0x70)        # F1
        self.assertEqual(hotkeys.virtual_key(37), 0x7B)        # F12
        self.assertEqual(hotkeys.virtual_key(40), 0)


class TestHotKeyManager(unittest.TestCase):
    def setUp(self):
        self.root = MenuNode('root')
        cat = MenuNode('Internet')
        self.a = item('Firefox', HotKeyModifier.CTRL_ALT, 5)            # Ctrl+Alt+F
        self.b = item('Thunderbird', HotKeyModifier.SHIFT, 27)          # Shift+F2
        self.c = item('Senza', hotkey=False)
        cat.add(self.a)
        cat.add(self.b)
        self.root.add(cat)
        self.root.add(self.c)
        self.api = FakeApi()
        self.mgr = hotkeys.HotKeyManager(self.api)

    def test_register_all_and_retrieve(self):
        self.mgr.register_all(self.root, active=True, first_instance=True)
        self.assertEqual(sorted(self.api.registered.values()),
                         [(3, ord('F')), (4, 0x71)])
        by_item = {v: k for k, v in self.mgr.registered.items()}
        self.assertIs(self.mgr.retrieve_item(by_item[self.a]), self.a)
        self.assertIsNone(self.mgr.retrieve_item(1))

    def test_inactive_or_second_instance(self):
        self.mgr.register_all(self.root, active=False, first_instance=True)
        self.assertEqual(self.api.registered, {})
        self.mgr.register_all(self.root, active=True, first_instance=False)
        self.assertEqual(self.api.registered, {})

    def test_register_all_replaces_previous(self):
        self.mgr.register_all(self.root, active=True, first_instance=True)
        self.b.hotkey = False
        self.mgr.register_all(self.root, active=True, first_instance=True)
        self.assertEqual(list(self.api.registered.values()), [(3, ord('F'))])
        self.assertEqual(len(self.api.atoms), 1)            # atomi liberati

    def test_errors_reported_and_atom_freed(self):
        self.api.fail_vk = {ord('F')}
        errors = []
        self.mgr.register_all(self.root, True, True, lambda it, exc: errors.append((it, str(exc))))
        self.assertEqual(len(errors), 1)
        self.assertIs(errors[0][0], self.a)
        self.assertIn('Unable to register hotkey. Error code: 1409', errors[0][1])
        self.assertEqual(len(self.api.atoms), 1)            # solo quello di Thunderbird

    def test_unregister_all(self):
        self.mgr.register_all(self.root, True, True)
        self.mgr.unregister_all()
        self.assertEqual(self.api.registered, {})
        self.assertEqual(self.api.atoms, set())
        self.assertEqual(self.mgr.registered, {})


class TestSubst(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.tmp, 'py-PortaPack'))
        self.layout = detect_layout(self.tmp)
        initialize_environment(self.layout)
        self.options = Options(self.layout.menu_ini, self.tmp)
        self.runs = []
        self.user = self.layout.user_dir

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def runner(self, bat, as_admin):
        self.runs.append((os.path.basename(bat), as_admin))

    def read(self, name):
        with open(os.path.join(self.user, name), 'rb') as f:
            return f.read().decode('ascii')

    def start(self, existing=(), substituted=None):
        substituted = substituted or {}
        return subst.on_start(self.options, self.user, self.tmp, self.runner,
                              exists=lambda d: d[0] in existing,
                              query=lambda dev: substituted.get(dev, ''),
                              sysdir=r'C:\Windows\system32')

    def test_no_drives(self):
        self.assertEqual(self.start(), [])
        self.assertEqual(self.runs, [])
        self.assertFalse(os.path.exists(os.path.join(self.user, subst.MAKE_DRIVE_BAT_FILE)))
        self.assertEqual(self.read(subst.REMOVE_DRIVE_BAT_FILE), '')

    def test_bat_files_like_the_original(self):
        self.options.set_subst_path('X', r'$ASuite\Docs\\')
        self.options.set_subst_path('Y', 'Z:')
        self.assertEqual(self.start(), [])
        docs = os.path.join(self.tmp, 'Docs')
        self.assertEqual(self.read(subst.MAKE_DRIVE_BAT_FILE),
                         'C:\\Windows\\system32\\subst.exe X: /d\r\n'
                         f'C:\\Windows\\system32\\subst.exe X: "{docs}"\r\n'
                         'C:\\Windows\\system32\\subst.exe Y: /d\r\n'
                         'C:\\Windows\\system32\\subst.exe Y: "Z:\\"\r\n')
        self.assertEqual(self.read(subst.REMOVE_DRIVE_BAT_FILE),
                         'C:\\Windows\\system32\\subst.exe X: /d\r\n'
                         'C:\\Windows\\system32\\subst.exe Y: /d\r\n')
        self.assertEqual(self.runs, [(subst.MAKE_DRIVE_BAT_FILE, False)])

    def test_also_as_admin(self):
        self.options.set_subst_path('X', r'$ASuite\Docs')
        self.options.subst_also_as_admin = True
        self.start()
        self.assertEqual(self.runs, [(subst.MAKE_DRIVE_BAT_FILE, False),
                                     (subst.MAKE_DRIVE_BAT_FILE, True)])

    def test_existing_drives_skipped_and_notified(self):
        docs = os.path.join(self.tmp, 'Docs')
        self.options.set_subst_path('X', r'$ASuite\Docs')
        self.options.set_subst_path('Y', r'$ASuite\Other')
        # X: e' gia' la nostra cartella (nessun avviso), Y: e' un altro disco.
        notify = self.start(existing='XY', substituted={'X:': '\\??\\' + docs,
                                                        'Y:': '\\Device\\HarddiskVolume3'})
        self.assertEqual(notify, ['Y'])
        self.assertEqual(self.runs, [])                     # niente da montare
        self.assertEqual(self.read(subst.MAKE_DRIVE_BAT_FILE), '')

    def test_on_stop(self):
        self.options.set_subst_path('X', r'$ASuite\Docs')
        self.start()
        self.runs.clear()
        self.assertFalse(subst.on_stop(self.options, self.user, runner=self.runner))  # LeaveDrivesOnExit
        self.assertTrue(subst.on_stop(self.options, self.user, True, self.runner))
        self.options.leave_drives_on_exit = False
        self.options.subst_also_as_admin = True
        self.assertTrue(subst.on_stop(self.options, self.user, runner=self.runner))
        self.assertEqual(self.runs, [(subst.REMOVE_DRIVE_BAT_FILE, False)] * 2
                         + [(subst.REMOVE_DRIVE_BAT_FILE, True)])

    def test_on_stop_without_bat(self):
        self.options.leave_drives_on_exit = False
        self.assertFalse(subst.on_stop(self.options, self.user, runner=self.runner))
        self.assertEqual(self.runs, [])

    def test_same_drive(self):
        q = {'X:': '\\??\\C:\\Suite\\Docs'}.get
        self.assertTrue(subst.is_same_drive('X:\\', 'c:\\suite\\docs\\', lambda d: q(d, '')))
        self.assertFalse(subst.is_same_drive('X:\\', 'C:\\Altro', lambda d: q(d, '')))
        self.assertEqual(subst.path_of_substituted_drive('C:\\', lambda d: '\\Device\\HD1'), 'C:\\')


if __name__ == '__main__':
    unittest.main()
