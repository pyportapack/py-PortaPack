# -*- coding: utf-8 -*-
# ------------------------------------------------------------------------------
#
#     py-PortaPack - collegamenti temporanei sul Desktop e in "Invia a"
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
#  Deriva da App/Controller/ProcessShortCuts.vb e App/Utility/ShortCuts.vb.
#
#  Le voci con "Collegamento sul desktop" (ShortcutDesktop) o "Invia a"
#  (SendTo) hanno un collegamento .lnk col nome della voce nella cartella
#  Desktop o SendTo dell'utente finche' il menu e' aperto; alla chiusura i
#  collegamenti creati dal menu si tolgono (OnStop). Solo la prima istanza
#  li gestisce e [Debug] SendToOff spegne "Invia a", come l'originale. Un
#  collegamento che esiste gia' con quel nome non si sovrascrive.
#
#  Differenze volute:
#   - i .lnk si scrivono con IShellLinkW via ctypes (l'originale usava
#     WshShell di IWshRuntimeLibrary), senza dipendenze;
#   - lo stato della finestra va nello stile del collegamento come
#     SW_SHOWNORMAL / SW_SHOWMINNOACTIVE / SW_SHOWMAXIMIZED (l'originale
#     passava i valori di FormWindowState, che per WshShell sono sbagliati);
#   - invece di Add/Remove a ogni cambio di proprieta' (TreeNodeComponent)
#     si confronta l'elenco voluto con quello creato (sync): cosi' anche una
#     voce eliminata o rinominata perde subito il vecchio collegamento.
#
# ------------------------------------------------------------------------------
"""ShortcutManager: i collegamenti .lnk delle voci sul Desktop e in "Invia a"."""

from __future__ import annotations

import ctypes
import ntpath
import os
from ctypes import wintypes
from typing import Callable

from ..model.menu import LeafType, MenuItem, MenuNode, WindowState
from ..model.paths import relative_to_absolute

DESKTOP = 'Desktop'
SEND_TO = 'SendTo'

# CSIDL_DESKTOPDIRECTORY e CSIDL_SENDTO (Environment.SpecialFolder)
_CSIDL = {DESKTOP: 0x0010, SEND_TO: 0x0009}

SW_SHOWNORMAL, SW_SHOWMAXIMIZED, SW_SHOWMINNOACTIVE = 1, 3, 7
_SHOW_CMD = {WindowState.NORMAL: SW_SHOWNORMAL, WindowState.MINIMIZED: SW_SHOWMINNOACTIVE,
             WindowState.MAXIMIZED: SW_SHOWMAXIMIZED}

# nomi non ammessi in un file di Windows
_BAD_CHARS = '\\/:*?"<>|'


def special_folder(kind: str) -> str:
    """Environment.GetFolderPath(SpecialFolder.DesktopDirectory / SendTo)."""
    buf = ctypes.create_unicode_buffer(wintypes.MAX_PATH)
    ctypes.windll.shell32.SHGetFolderPathW(None, _CSIDL[kind], None, 0, buf)
    return buf.value


def shortcut_file_name(folder: str, link_name: str) -> str:
    """ShortCuts.ShortCutFileName: il nome finisce con .lnk."""
    name = ''.join('_' if c in _BAD_CHARS else c for c in link_name).strip()
    if not name.lower().endswith('.lnk'):
        name += '.lnk'
    return ntpath.join(folder, name)


# ------------------------------------------------------------------------------
# IShellLinkW + IPersistFile con ctypes
# ------------------------------------------------------------------------------
class _GUID(ctypes.Structure):
    _fields_ = [('d1', wintypes.DWORD), ('d2', wintypes.WORD), ('d3', wintypes.WORD),
                ('d4', ctypes.c_ubyte * 8)]

    def __init__(self, text: str):
        super().__init__()
        ctypes.oledll.ole32.CLSIDFromString(text, ctypes.byref(self))


CLSID_SHELL_LINK = '{00021401-0000-0000-C000-000000000046}'
IID_ISHELL_LINK_W = '{000214F9-0000-0000-C000-000000000046}'
IID_IPERSIST_FILE = '{0000010B-0000-0000-C000-000000000046}'
CLSCTX_INPROC_SERVER = 1


def _method(obj, index: int, *argtypes):
    vtbl = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
    proto = ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, *argtypes)
    fn = proto(vtbl[index])
    return lambda *args: fn(obj, *args)


def write_shell_link(file_name: str, target: str, arguments: str = '', work_dir: str = '',
                     description: str = '', icon: str = '',
                     show_cmd: int = SW_SHOWNORMAL) -> None:
    """ShortCuts.CreateShortCut: scrive il .lnk (OSError se non riesce)."""
    ole32 = ctypes.windll.ole32
    init = ole32.CoInitialize(None)          # S_OK / S_FALSE: da chiudere
    try:
        link = ctypes.c_void_p()
        ctypes.oledll.ole32.CoCreateInstance(
            ctypes.byref(_GUID(CLSID_SHELL_LINK)), None, CLSCTX_INPROC_SERVER,
            ctypes.byref(_GUID(IID_ISHELL_LINK_W)), ctypes.byref(link))
        try:
            _method(link, 20, wintypes.LPCWSTR)(target)              # SetPath
            _method(link, 11, wintypes.LPCWSTR)(arguments or '')     # SetArguments
            _method(link, 9, wintypes.LPCWSTR)(work_dir or ntpath.dirname(target))
            _method(link, 7, wintypes.LPCWSTR)(description or '')    # SetDescription
            _method(link, 15, ctypes.c_int)(show_cmd)                # SetShowCmd
            if icon:
                _method(link, 17, wintypes.LPCWSTR, ctypes.c_int)(icon, 0)
            persist = ctypes.c_void_p()
            _method(link, 0, ctypes.c_void_p, ctypes.c_void_p)(      # QueryInterface
                ctypes.byref(_GUID(IID_IPERSIST_FILE)), ctypes.byref(persist))
            try:
                _method(persist, 6, wintypes.LPCWSTR, wintypes.BOOL)(file_name, True)
            finally:
                _method(persist, 2)()                                # Release
        finally:
            _method(link, 2)()                                       # Release
    finally:
        if init in (0, 1):
            ole32.CoUninitialize()


class ShortcutManager:
    """ProcessShortCuts.

    writer(file, target, arguments, work_dir, description, icon, show_cmd) e
    folder(kind) si possono sostituire nei test.
    """

    def __init__(self, current_dir: str, first_instance: bool,
                 send_to_off: Callable[[], bool] = lambda: False,
                 writer=None, folder=None):
        self.current_dir = current_dir
        self.first_instance = first_instance
        self.send_to_off = send_to_off
        # Risolti a ogni uso, cosi' i test possono sostituire le funzioni del modulo.
        self.writer = writer or (lambda *a: write_shell_link(*a))
        self.folder = folder or (lambda kind: special_folder(kind))
        self.created: dict[tuple[str, str], str] = {}    # (tipo, nome) -> file .lnk

    def wanted(self, root: MenuNode) -> dict[tuple[str, str], MenuItem]:
        """EntryOnLeaf: le voci con ShortcutDesktop o SendTo."""
        out: dict[tuple[str, str], MenuItem] = {}
        for c in root.walk():
            if isinstance(c, MenuItem) and c.leaf_type == LeafType.ITEM:
                if c.shortcut_desktop:
                    out.setdefault((DESKTOP, c.text), c)
                if c.send_to and not self.send_to_off():
                    out.setdefault((SEND_TO, c.text), c)
        return out

    def sync(self, root: MenuNode) -> list[str]:
        """Crea i collegamenti che mancano e toglie quelli non piu' voluti.

        Restituisce gli errori (le eccezioni sono ignorate come
        nell'originale, ma si possono mostrare nel log).
        """
        if not self.first_instance:
            return []
        errors: list[str] = []
        wanted = self.wanted(root)
        for key in [k for k in self.created if k not in wanted]:
            self._delete(key)
        for key, item in wanted.items():
            if key in self.created:
                continue
            kind, name = key
            file_name = shortcut_file_name(self.folder(kind), name)
            if os.path.exists(file_name):        # IsShortCutExists: non si tocca
                continue
            try:
                self.writer(file_name, item.link_absolute(self.current_dir),
                            item.parameters, item.working_dir_absolute(self.current_dir),
                            item.description, _icon_location(item, self.current_dir),
                            _SHOW_CMD.get(item.window_state, SW_SHOWNORMAL))
                self.created[key] = file_name
            except OSError as exc:
                errors.append(f'{name}: {exc}')
        return errors

    def _delete(self, key) -> None:
        file_name = self.created.pop(key)
        try:
            os.remove(file_name)
        except OSError:
            pass

    def on_stop(self) -> None:
        """OnStop: alla chiusura del menu si tolgono i collegamenti creati."""
        for key in list(self.created):
            self._delete(key)


def _icon_location(item: MenuItem, current_dir: str) -> str:
    """IconSourcePathAbsolute: l'icona scelta dall'utente; vuoto = quella del programma."""
    if not item.icon_source_path:
        return ''
    return relative_to_absolute(item.icon_source_path, current_dir)
