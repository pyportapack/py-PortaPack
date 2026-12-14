# -*- coding: utf-8 -*-
# ------------------------------------------------------------------------------
#
#           py-PortaPack - HotKey globali dei programmi
#
# ------------------------------------------------------------------------------
#
#  Parte di py-PortaPack, clone Python del winPenPack Net Menu 2.9.71.2372.
#  Autore originale: Roberto Bragaglia (lordjim60). Copyright originale
#  (c) 2005-2018 Danilo Leggieri and winPenPack Development Team.
#  Clone Python (c) 2026 Daniele Lolli (UncleDan) feat. Claude Code, modifiche dal dicembre 2026.
#  Licenza GNU General Public License v3 o successiva (come l'originale):
#  vedi il file LICENSE o https://www.gnu.org/licenses/.
#
#  Deriva da Controller\ProcessGlobalHotKey.vb e Utility\GlobalHotKey.vb:
#  - RegisterAll: solo nella prima istanza e con ActiveHotKey, si registrano
#    le voci (MenuItem) con HotKey = True;
#  - ogni HotKey ha un id preso da GlobalAddAtom con un GUID come nome, poi
#    RegisterHotKey(hwnd, id, modificatori, tasto);
#  - modificatori e tasti si convertono dalla codifica del menu
#    (CnvHotKeyModifier, CnvHotKeyCode): A..Z = 0..25, F1..F12 = 26..37;
#  - WM_HOTKEY porta l'id in wParam: RetrieveItem restituisce la voce da
#    avviare (frmMain.WndProc -> ExecuteItem).
#
#  Differenze volute:
#  - hwnd NULL: WM_HOTKEY arriva alla coda del thread dell'interfaccia e non a
#    una finestra, perche' Qt ricrea la finestra quando cambiano i suoi flag
#    (primo piano, ToolWindow) e le HotKey legate al vecchio handle andrebbero
#    perse;
#  - gli errori di registrazione si raccolgono e il menu li mostra in un solo
#    messaggio, invece di una finestra per ogni voce.
#
# ------------------------------------------------------------------------------
"""HotKey globali (RegisterHotKey) delle voci del menu."""

from __future__ import annotations

import ctypes
import uuid
from typing import Callable

from ..model.menu import HotKeyModifier, LeafType, MenuItem, MenuNode

WM_HOTKEY = 0x0312

# GlobalHotKey.KeyModifiers (valori di RegisterHotKey)
MOD_ALT = 1
MOD_CONTROL = 2
MOD_SHIFT = 4

_MODIFIERS = {
    int(HotKeyModifier.ALT): MOD_ALT,
    int(HotKeyModifier.CTRL): MOD_CONTROL,
    int(HotKeyModifier.SHIFT): MOD_SHIFT,
    int(HotKeyModifier.CTRL_ALT): MOD_CONTROL | MOD_ALT,
    int(HotKeyModifier.SHIFT_ALT): MOD_SHIFT | MOD_ALT,
    int(HotKeyModifier.SHIFT_CTRL): MOD_SHIFT | MOD_CONTROL,
    int(HotKeyModifier.SHIFT_CTRL_ALT): MOD_SHIFT | MOD_CONTROL | MOD_ALT,
}

VK_A = 0x41
VK_F1 = 0x70
KEY_Z = 25
KEY_F1 = 26
KEY_F12 = 37


class HotKeyError(Exception):
    """Registrazione fallita (il messaggio e' quello dell'originale)."""


def modifier_flags(value: int) -> int:
    """CnvHotKeyModifier."""
    try:
        return _MODIFIERS[int(value)]
    except (KeyError, ValueError, TypeError):
        raise HotKeyError('Invalid HotKeyModifier') from None


def virtual_key(code: int) -> int:
    """CnvHotKeyCode: fuori dagli intervalli resta 0 (come l'originale)."""
    code = int(code)
    if 0 <= code <= KEY_Z:
        return VK_A + code
    if KEY_F1 <= code <= KEY_F12:
        return VK_F1 + (code - KEY_F1)
    return 0


class Win32HotKeyApi:
    """Le quattro funzioni di user32/kernel32 usate da GlobalHotKey."""

    def __init__(self):
        self.user32 = ctypes.WinDLL('user32', use_last_error=True)
        self.kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
        self.user32.RegisterHotKey.argtypes = (ctypes.c_void_p, ctypes.c_int,
                                               ctypes.c_uint, ctypes.c_uint)
        self.user32.UnregisterHotKey.argtypes = (ctypes.c_void_p, ctypes.c_int)
        self.kernel32.GlobalAddAtomW.argtypes = (ctypes.c_wchar_p,)
        self.kernel32.GlobalAddAtomW.restype = ctypes.c_ushort
        self.kernel32.GlobalDeleteAtom.argtypes = (ctypes.c_ushort,)

    def add_atom(self, name: str) -> int:
        return self.kernel32.GlobalAddAtomW(name)

    def delete_atom(self, atom: int) -> None:
        self.kernel32.GlobalDeleteAtom(atom)

    def register(self, hwnd, hotkey_id: int, modifiers: int, vk: int) -> bool:
        return bool(self.user32.RegisterHotKey(hwnd, hotkey_id, modifiers, vk))

    def unregister(self, hwnd, hotkey_id: int) -> None:
        self.user32.UnregisterHotKey(hwnd, hotkey_id)

    @staticmethod
    def last_error() -> int:
        return ctypes.get_last_error()


class HotKeyManager:
    """ProcessGlobalHotKey: le HotKey registrate e le voci collegate."""

    def __init__(self, api=None, hwnd=None):
        self.api = api if api is not None else Win32HotKeyApi()
        self.hwnd = hwnd
        self.registered: dict[int, MenuItem] = {}

    # GlobalHotKey.RegisterGlobalHotKey / UnregisterGlobalHotKey
    def _register_global(self, vk: int, modifiers: int) -> int:
        hotkey_id = self.api.add_atom(str(uuid.uuid4()))
        if hotkey_id == 0:
            raise HotKeyError('Unable to generate unique hotkey ID. Error code: '
                              f'{self.api.last_error()}')
        self.api.unregister(self.hwnd, hotkey_id)
        if not self.api.register(self.hwnd, hotkey_id, modifiers, vk):
            error = self.api.last_error()
            self._unregister_global(hotkey_id)
            raise HotKeyError(f'Unable to register hotkey. Error code: {error}')
        return hotkey_id

    def _unregister_global(self, hotkey_id: int) -> None:
        if hotkey_id != 0:
            self.api.unregister(self.hwnd, hotkey_id)
            self.api.delete_atom(hotkey_id)

    def register(self, item: MenuItem) -> int:
        """Register: solleva HotKeyError se non riesce."""
        hotkey_id = self._register_global(virtual_key(item.hotkey_code),
                                          modifier_flags(item.hotkey_modifier))
        if hotkey_id:
            self.registered[hotkey_id] = item
        return hotkey_id

    def unregister_all(self) -> None:
        for hotkey_id in list(self.registered):
            self._unregister_global(hotkey_id)
        self.registered = {}

    def register_all(self, root: MenuNode, active: bool, first_instance: bool,
                     on_error: Callable[[MenuItem, Exception], None] | None = None) -> None:
        """RegisterAll: prima toglie tutte le HotKey, poi registra le voci."""
        if not first_instance:
            return
        self.unregister_all()
        if not active:
            return
        for comp in root.walk():
            if (isinstance(comp, MenuItem) and comp.leaf_type == LeafType.ITEM
                    and comp.hotkey):
                try:
                    self.register(comp)
                except HotKeyError as exc:
                    if on_error is not None:
                        on_error(comp, exc)

    def retrieve_item(self, hotkey_id: int) -> MenuItem | None:
        """RetrieveItem (l'originale solleva KeyNotFoundException, poi ignorata)."""
        return self.registered.get(hotkey_id & 0xFFFF)


__all__ = ['HotKeyError', 'HotKeyManager', 'WM_HOTKEY', 'modifier_flags', 'virtual_key']
