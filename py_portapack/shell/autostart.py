# -*- coding: utf-8 -*-
# ------------------------------------------------------------------------------
#
#           py-PortaPack - avvio con Windows (chiave Run di HKCU)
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
#  Deriva da COptions.StartOnWindowsStartup / StartOnWindowsStartupAllowed e
#  frmOption.btnResetSystemStartup_Click: il valore "<nome del prodotto>" in
#  HKCU\Software\Microsoft\Windows\CurrentVersion\Run contiene il percorso
#  dell'exe. Se punta a un'altra copia del menu non si tocca (Allowed = False).
#
# ------------------------------------------------------------------------------
"""Avvio del menu con Windows (HKCU\\...\\Run)."""

from __future__ import annotations

import os
import sys

RUN_KEY = r'Software\Microsoft\Windows\CurrentVersion\Run'
PRODUCT_NAME = 'py-PortaPack'

try:
    import winreg
except ImportError:                     # pragma: no cover - solo Windows
    winreg = None


def exe_path() -> str:
    """Application.Info.DirectoryPath & "\\" & AssemblyName & ".exe"."""
    if getattr(sys, 'frozen', False):
        return os.path.abspath(sys.executable)
    return os.path.abspath(sys.argv[0]) if sys.argv and sys.argv[0] else sys.executable


def current_value(name: str = PRODUCT_NAME) -> str:
    """Utility.Registry.NvlGetValue: stringa vuota se manca."""
    if winreg is None:
        return ''
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            value, _kind = winreg.QueryValueEx(key, name)
            return str(value)
    except OSError:
        return ''


def allowed(name: str = PRODUCT_NAME, exe: str | None = None) -> bool:
    """StartOnWindowsStartupAllowed: vuoto o uguale a questo exe."""
    value = current_value(name).lower()
    return not value or value == (exe or exe_path()).lower()


def enabled(name: str = PRODUCT_NAME, exe: str | None = None) -> bool:
    """StartOnWindowsStartup (Get)."""
    return current_value(name).lower() == (exe or exe_path()).lower()


def set_enabled(value: bool, name: str = PRODUCT_NAME, exe: str | None = None) -> None:
    """StartOnWindowsStartup (Set), solo se Allowed."""
    if winreg is None or not allowed(name, exe):
        return
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
        if value:
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, exe or exe_path())
        else:
            try:
                winreg.DeleteValue(key, name)
            except OSError:
                pass


def remove(name: str = PRODUCT_NAME) -> None:
    """btnResetSystemStartup_Click: cancella il valore qualunque sia."""
    if winreg is None:
        return
    try:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            winreg.DeleteValue(key, name)
    except OSError:
        pass


__all__ = ['allowed', 'enabled', 'exe_path', 'remove', 'set_enabled']
