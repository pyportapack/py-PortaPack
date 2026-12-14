# -*- coding: utf-8 -*-
# ------------------------------------------------------------------------------
#
#           py-PortaPack - unita' virtuali (subst)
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
#  Deriva da Controller\SubstController.vb:
#  - OnStart scrive VirtualDrives.bat nella cartella User del menu, con
#    "subst X: /d" e "subst X: "percorso"" per ogni unita' che non esiste
#    ancora, e lo esegue nascosto (anche come amministratore se
#    SubstAlsoAsAdmin, per vederle nei programmi elevati);
#  - un'unita' che esiste gia' viene saltata; se non punta allo stesso
#    percorso (QueryDosDevice) finisce nell'avviso MSG_UNABLE_SUBST_DRIVES;
#  - scrive sempre removeVirtualDrives.bat con "subst X: /d" per tutte;
#  - OnStop lo esegue alla chiusura se LeaveDrivesOnExit e' falso (o sempre,
#    quando la finestra Opzioni cambia l'elenco: OnStop(True)).
#  - Percorsi: come l'originale si tolgono la barra finale e si rimette dopo
#    i due punti ("X:" -> "X:\").
#
#  Differenze volute:
#  - OnStart gira nel thread principale (l'originale usa un thread a bassa
#    priorita'): scrive due file e avvia un BAT senza aspettarlo, e cosi'
#    l'avviso si mostra senza passare da un altro thread;
#  - i BAT si scrivono nella codifica OEM della console, cosi' i percorsi con
#    lettere accentate arrivano giusti a subst (l'originale usava UTF-8);
#  - "come amministratore" usa ShellExecute "runas" (un UAC) al posto del
#    processo elevato via .NET Remoting dell'originale (PIANO, rischio 3).
#
# ------------------------------------------------------------------------------
"""Unita' virtuali della suite con subst.exe (SubstController)."""

from __future__ import annotations

import ctypes
import ntpath
import os
import subprocess
from typing import Callable

from ..model.paths import relative_to_absolute

MAKE_DRIVE_BAT_FILE = 'VirtualDrives.bat'
REMOVE_DRIVE_BAT_FILE = 'removeVirtualDrives.bat'
SUBST_PREFIX = '\\??\\'
CREATE_NO_WINDOW = 0x08000000
SW_HIDE = 0

Runner = Callable[[str, bool], None]


def system_dir() -> str:
    """Environment.GetFolderPath(SpecialFolder.System)."""
    buf = ctypes.create_unicode_buffer(260)
    if ctypes.windll.kernel32.GetSystemDirectoryW(buf, 260):
        return buf.value
    return ntpath.join(os.environ.get('SystemRoot', r'C:\Windows'), 'System32')


def drive_exists(drive: str) -> bool:
    """Shell.DriveExists("X:\\")."""
    return os.path.isdir(drive)


def query_dos_device(device: str) -> str:
    """QueryDosDevice("X:"): '' se l'unita' non c'e'."""
    buf = ctypes.create_unicode_buffer(1024)
    if ctypes.windll.kernel32.QueryDosDeviceW(device, buf, 1024):
        return buf.value
    return ''


def path_of_substituted_drive(path: str, query=query_dos_device) -> str:
    """GetPathOfSubstitutedDrive."""
    root = ntpath.splitdrive(path)[0] + '\\' if ntpath.splitdrive(path)[0] else ''
    if not root:
        raise ValueError('sPath')
    target = query(root.replace('\\', ''))
    if not target:
        return ''
    if target.startswith(SUBST_PREFIX):
        return target[len(SUBST_PREFIX):]
    return root


def is_same_drive(drive: str, path: str, query=query_dos_device) -> bool:
    """IsSameDrive."""
    if path.endswith('\\'):
        path = path[:-1]
    return path_of_substituted_drive(drive, query).lower() == path.lower()


def run_bat(bat: str, as_admin: bool) -> None:
    """Shell.ExecuteProcess nascosto (o ElevatedOperations.ExecuteProcess)."""
    if as_admin:
        ctypes.windll.shell32.ShellExecuteW(None, 'runas', bat, None,
                                            ntpath.dirname(bat), SW_HIDE)
    else:
        subprocess.Popen([bat], cwd=ntpath.dirname(bat), creationflags=CREATE_NO_WINDOW,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL)


def _write_bat(path: str, lines: list[str]) -> None:
    with open(path, 'w', encoding='oem', errors='replace', newline='\r\n') as f:
        for line in lines:
            f.write(line + '\n')


def substituted_path(stored: str, current_dir: str) -> str:
    """Percorso da passare a subst (barra finale tolta, "X:" -> "X:\\")."""
    path = relative_to_absolute(stored, current_dir)
    if path.endswith('\\'):
        path = path[:-1]
    if path.endswith(':'):
        path += '\\'
    return path


def on_start(options, user_dir: str, current_dir: str, runner: Runner = run_bat,
             exists=drive_exists, query=query_dos_device, sysdir: str | None = None) -> list[str]:
    """SubstController.OnStart: restituisce le unita' da segnalare."""
    drives = [d[:1].upper() for d in options.subst_drives() if d]
    sysdir = sysdir or system_dir()
    subst = ntpath.join(sysdir, 'subst.exe')
    skipped: list[str] = []
    to_notify: list[str] = []
    if drives:
        lines = []
        for drive in drives:
            path = substituted_path(options.subst_path(drive), current_dir)
            if not exists(drive + ':\\'):
                lines.append(f'{subst} {drive}: /d')
                lines.append(f'{subst} {drive}: "{path}"')
            else:
                skipped.append(drive)
                if not is_same_drive(drive + ':\\', path, query):
                    to_notify.append(drive)
        make_bat = ntpath.join(user_dir, MAKE_DRIVE_BAT_FILE)
        _write_bat(make_bat, lines)
        if len(drives) - len(skipped) > 0:
            runner(make_bat, False)
            if options.subst_also_as_admin:
                runner(make_bat, True)
    _write_bat(ntpath.join(user_dir, REMOVE_DRIVE_BAT_FILE),
               [f'{subst} {drive}: /d' for drive in drives])
    return to_notify


def on_stop(options, user_dir: str, execute_anyway: bool = False,
            runner: Runner = run_bat) -> bool:
    """SubstController.OnStop: True se ha lanciato removeVirtualDrives.bat."""
    if options.leave_drives_on_exit and not execute_anyway:
        return False
    bat = ntpath.join(user_dir, REMOVE_DRIVE_BAT_FILE)
    try:
        if os.path.getsize(bat) <= 0:
            return False
    except OSError:
        return False
    runner(bat, False)
    if options.subst_also_as_admin:
        runner(bat, True)
    return True


__all__ = ['MAKE_DRIVE_BAT_FILE', 'REMOVE_DRIVE_BAT_FILE', 'is_same_drive', 'on_start',
           'on_stop', 'path_of_substituted_drive', 'substituted_path']
