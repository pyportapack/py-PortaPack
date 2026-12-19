# -*- coding: utf-8 -*-
# ------------------------------------------------------------------------------
#
#              py-PortaPack - API di Windows per avviare i programmi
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
#  Deriva da App/Utility/Shell.vb (ExecuteProcess, IsProcessRunning).
#  L'originale usa Process.Start con UseShellExecute=True, cioe'
#  ShellExecuteEx: qui si chiama direttamente ShellExecuteExW con il verbo
#  "open" oppure "runas" (esegui come amministratore).
#
# ------------------------------------------------------------------------------
"""ShellExecuteExW ed elenco dei processi tramite ctypes."""

from __future__ import annotations

import contextlib
import ctypes
import ntpath
import os
import sys
from ctypes import wintypes

from ..model.menu import WindowState
from ..model.vbcompat import net_get_full_path

SW_SHOWNORMAL = 1
SW_SHOWMINIMIZED = 2
SW_SHOWMAXIMIZED = 3

# ProcessWindowStyle -> nCmdShow, come fa Process.Start.
_SHOW = {int(WindowState.NORMAL): SW_SHOWNORMAL,
         int(WindowState.MINIMIZED): SW_SHOWMINIMIZED,
         int(WindowState.MAXIMIZED): SW_SHOWMAXIMIZED}

SEE_MASK_NOCLOSEPROCESS = 0x00000040
SEE_MASK_FLAG_NO_UI = 0x00000400


class _SHELLEXECUTEINFOW(ctypes.Structure):
    _fields_ = [('cbSize', wintypes.DWORD), ('fMask', ctypes.c_ulong),
                ('hwnd', wintypes.HWND), ('lpVerb', wintypes.LPCWSTR),
                ('lpFile', wintypes.LPCWSTR), ('lpParameters', wintypes.LPCWSTR),
                ('lpDirectory', wintypes.LPCWSTR), ('nShow', ctypes.c_int),
                ('hInstApp', wintypes.HINSTANCE), ('lpIDList', ctypes.c_void_p),
                ('lpClass', wintypes.LPCWSTR), ('hkeyClass', wintypes.HKEY),
                ('dwHotKey', wintypes.DWORD), ('hIconOrMonitor', wintypes.HANDLE),
                ('hProcess', wintypes.HANDLE)]


# Variabili che il runtime hook PySide6 di PyInstaller imposta per il menu
# (pyi_rth_pyside6): ereditate, fanno caricare a un altro programma Qt (es.
# okular per i PDF) i plugin del menu, e l'avvio fallisce con "no Qt platform
# plugin could be initialized".
_FROZEN_ONLY_VARS = ('QT_PLUGIN_PATH', 'QML2_IMPORT_PATH')


def _long_path(path: str) -> str:
    """GetLongPathNameW; se il percorso non esiste o la chiamata fallisce, path."""
    try:
        size = ctypes.windll.kernel32.GetLongPathNameW(path, None, 0)
        if not size:
            return path
        buf = ctypes.create_unicode_buffer(size)
        if ctypes.windll.kernel32.GetLongPathNameW(path, buf, size):
            return buf.value
    except (AttributeError, OSError):
        pass
    return path


def child_environment(environ=None) -> dict[str, str]:
    """Ambiente per i programmi avviati dal menu, senza le aggiunte di PyInstaller.

    Avviando dai sorgenti l'ambiente resta com'e'. Nell'exe si tolgono le
    variabili di _FROZEN_ONLY_VARS e _PYI_*, dal PATH le cartelle dentro
    _MEIPASS (PySide6 vi aggiunge _MEIPASS\\PySide6 per le sue DLL), e si
    imposta PYINSTALLER_RESET_ENVIRONMENT=1 perche' un altro programma fatto
    con PyInstaller (come i launcher py-Launch) non riusi i dati del menu.
    """
    env = dict(os.environ if environ is None else environ)
    meipass = getattr(sys, '_MEIPASS', None)
    if not getattr(sys, 'frozen', False) or not meipass:
        return env
    for name in [k for k in env
                 if k.upper() in _FROZEN_ONLY_VARS or k.upper().startswith('_PYI_')]:
        del env[name]
    # _MEIPASS puo' avere i nomi corti 8.3 (C:\Users\DANIEL~1.LOL\...) e il
    # PATH quelli lunghi: si confrontano entrambe le forme.
    owns = {ntpath.normcase(ntpath.normpath(p)) for p in (meipass, _long_path(meipass))}

    def inside(path: str) -> bool:
        p = ntpath.normcase(ntpath.normpath(_long_path(path)))
        return any(p == own or p.startswith(own + '\\') for own in owns)
    for key in [k for k in env if k.upper() == 'PATH']:
        parts = [p for p in env[key].split(os.pathsep) if p and not inside(p)]
        env[key] = os.pathsep.join(parts)
    env['PYINSTALLER_RESET_ENVIRONMENT'] = '1'
    return env


@contextlib.contextmanager
def _clean_environment():
    """Applica child_environment al processo per la durata di uno ShellExecuteEx.

    ShellExecuteEx non accetta un ambiente: il figlio eredita quello del
    processo, che quindi si cambia e poi si rimette com'era.
    """
    wanted = child_environment()
    saved = dict(os.environ)
    if wanted == saved:
        yield
        return
    try:
        for key in [k for k in os.environ if k not in wanted]:
            del os.environ[key]
        os.environ.update(wanted)
        yield
    finally:
        for key in [k for k in os.environ if k not in saved]:
            del os.environ[key]
        os.environ.update(saved)


def shell_execute(file: str, parameters: str = '', work_dir: str = '',
                  window_state: int = WindowState.NORMAL, as_admin: bool = False) -> bool:
    """Shell.ExecuteProcess: True se l'avvio e' riuscito.

    Come l'originale, se il file esiste si passa il percorso completo
    (Path.GetFullPath), altrimenti il testo cosi' com'e' (indirizzi web,
    nomi di programmi nel PATH...). Gli errori non sollevano eccezioni.
    """
    try:
        full = net_get_full_path(file) if file else file
        target = full if full and os.path.isfile(full) else file
    except (OSError, ValueError):
        target = file
    info = _SHELLEXECUTEINFOW()
    info.cbSize = ctypes.sizeof(info)
    info.fMask = SEE_MASK_NOCLOSEPROCESS | SEE_MASK_FLAG_NO_UI
    info.lpVerb = 'runas' if as_admin else 'open'
    info.lpFile = target
    info.lpParameters = parameters or None
    info.lpDirectory = work_dir or None
    info.nShow = _SHOW.get(int(window_state), SW_SHOWNORMAL)
    with _clean_environment():
        ok = ctypes.windll.shell32.ShellExecuteExW(ctypes.byref(info))
    if ok and info.hProcess:
        ctypes.windll.kernel32.CloseHandle(info.hProcess)
    return bool(ok)


# ---------------------------------------------------------------------------
# Elenco dei processi (Process.GetProcesses)
# ---------------------------------------------------------------------------

TH32CS_SNAPPROCESS = 0x00000002
_INVALID_HANDLE = ctypes.c_void_p(-1).value


class _PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [('dwSize', wintypes.DWORD), ('cntUsage', wintypes.DWORD),
                ('th32ProcessID', wintypes.DWORD), ('th32DefaultHeapID', ctypes.c_size_t),
                ('th32ModuleID', wintypes.DWORD), ('cntThreads', wintypes.DWORD),
                ('th32ParentProcessID', wintypes.DWORD), ('pcPriClassBase', ctypes.c_long),
                ('dwFlags', wintypes.DWORD), ('szExeFile', ctypes.c_wchar * 260)]


def process_names() -> list[str]:
    """Process.ProcessName di tutti i processi: nome del file senza ".exe"."""
    k32 = ctypes.windll.kernel32
    k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    snap = k32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if not snap or snap == _INVALID_HANDLE:
        return []
    names = []
    try:
        entry = _PROCESSENTRY32W()
        entry.dwSize = ctypes.sizeof(entry)
        ok = k32.Process32FirstW(wintypes.HANDLE(snap), ctypes.byref(entry))
        while ok:
            exe = entry.szExeFile
            if exe.lower().endswith('.exe'):
                exe = exe[:-4]
            names.append(exe)
            ok = k32.Process32NextW(wintypes.HANDLE(snap), ctypes.byref(entry))
    finally:
        k32.CloseHandle(wintypes.HANDLE(snap))
    return names


def is_process_running(name: str) -> bool:
    """Shell.IsProcessRunning: confronta il nome senza estensione, ignorando le maiuscole."""
    base = ntpath.basename(name)
    stem = base.rsplit('.', 1)[0] if '.' in base else base
    stem = stem.lower()
    return any(stem == p.lower() for p in process_names())


# ---------------------------------------------------------------------------
# Istanze (Globals.IsFirstInstance, Globals.LockThisPathWPP)
# ---------------------------------------------------------------------------

WAIT_OBJECT_0 = 0
FIRST_INSTANCE_MUTEX = 'WPP_ISTANCED'
_held: list[int] = []                   # handle tenuti aperti fino all'uscita


def acquire_mutex(name: str, timeout_ms: int = 200) -> bool:
    """New Mutex(False, name).WaitOne(200): True se il mutex e' nostro.

    FEDELTA': un mutex abbandonato (AbandonedMutexException) conta come non
    acquisito. Il mutex e' condiviso con il winPenPack originale, quindi i due
    menu non partono insieme dalla stessa cartella.
    """
    k32 = ctypes.windll.kernel32
    k32.CreateMutexW.restype = wintypes.HANDLE
    handle = k32.CreateMutexW(None, False, name)
    if not handle:
        return False
    _held.append(handle)
    return k32.WaitForSingleObject(wintypes.HANDLE(handle), timeout_ms) == WAIT_OBJECT_0


def path_lock_name(current_dir: str) -> str:
    """Nome del mutex di LockThisPathWPP per la cartella dell'exe."""
    name = 'WPP!' + current_dir
    return name.replace(':', '!').replace('\\', '!').replace('!!', '!')


def activate_window(title: str) -> bool:
    """AppActivate(title): porta in primo piano la finestra con quel titolo."""
    u32 = ctypes.windll.user32
    u32.FindWindowW.restype = wintypes.HWND
    hwnd = u32.FindWindowW(None, title)
    if not hwnd:
        return False
    u32.ShowWindow(hwnd, 9)             # SW_RESTORE
    return bool(u32.SetForegroundWindow(hwnd))


def disk_space(path: str) -> tuple[int, int]:
    """(totale, libero) in byte del disco che contiene path."""
    free = ctypes.c_ulonglong()
    total = ctypes.c_ulonglong()
    if ctypes.windll.kernel32.GetDiskFreeSpaceExW(path, None, ctypes.byref(total),
                                                   ctypes.byref(free)):
        return total.value, free.value
    return 0, 0


DRIVE_REMOVABLE = 2


def drive_type(path: str) -> int:
    """GetDriveTypeW della radice del disco (DriveInfo.DriveType)."""
    root = ntpath.splitdrive(net_get_full_path(path))[0] + '\\'
    return int(ctypes.windll.kernel32.GetDriveTypeW(root))
