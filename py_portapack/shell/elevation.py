# -*- coding: utf-8 -*-
# ------------------------------------------------------------------------------
#
#        py-PortaPack - elevazione globale (una sola richiesta UAC)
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
#  Deriva da App/Controller/ElevatedOperations.vb e App/AdminListener/
#  (RemoteConnector, RemoteOperations, LocalOperations).
#
#  Nell'originale, al primo "Esegui come amministratore" il menu avviava una
#  sua copia elevata (un solo UAC) che restava in ascolto con .NET Remoting
#  e da quel momento avviava i programmi come amministratore; se l'UAC era
#  rifiutato compariva MSG_ELEVATION_FAILED e si usava l'avvio normale
#  (LocalOperations, qui ShellExecute "runas" a ogni avvio). Con il menu gia'
#  elevato non serve la copia. Alla chiusura del menu la copia termina.
#
#  Deciso il 10/12/2026 (PIANO §4 e rischio 3): una copia di supporto con una
#  named pipe, con questi limiti (piu' stretti dell'originale, che accettava
#  chiunque):
#   - la pipe ha un nome casuale e una DACL che ammette solo l'utente del
#     menu (piu' SYSTEM e Administrators); niente client remoti;
#   - la copia accetta solo il processo del menu che l'ha avviata (PID
#     controllato con GetNamedPipeClientProcessId);
#   - avvia solo percorsi che sono voci del menu (il menu XML si rilegge a
#     ogni richiesta);
#   - termina quando il processo del menu finisce, anche se si chiude male.
#
#  Le richieste sono una riga JSON per connessione: {"op": "run", "file",
#  "parameters", "work_dir", "window_state"} oppure {"op": "terminate"};
#  la risposta e' {"ok": true/false}.
#
# ------------------------------------------------------------------------------
"""Elevazione globale: copia elevata del menu che avvia i programmi come amministratore."""

from __future__ import annotations

import ctypes
import json
import ntpath
import os
import secrets
import subprocess
import sys
import threading
import time
from ctypes import wintypes
from typing import Callable

HELPER_ARG = '--admin-helper'
PIPE_PREFIX = '\\\\.\\pipe\\py-PortaPack-admin-'
MAX_REQUEST = 64 * 1024

PIPE_ACCESS_DUPLEX = 0x00000003
FILE_FLAG_FIRST_PIPE_INSTANCE = 0x00080000
PIPE_TYPE_BYTE = 0x0
PIPE_READMODE_BYTE = 0x0
PIPE_WAIT = 0x0
PIPE_REJECT_REMOTE_CLIENTS = 0x00000008
ERROR_PIPE_CONNECTED = 535
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
SDDL_REVISION_1 = 1
SYNCHRONIZE = 0x00100000
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
INFINITE = 0xFFFFFFFF
TOKEN_QUERY = 0x0008
TOKEN_USER_CLASS = 1


class _SECURITY_ATTRIBUTES(ctypes.Structure):
    _fields_ = [('nLength', wintypes.DWORD), ('lpSecurityDescriptor', ctypes.c_void_p),
                ('bInheritHandle', wintypes.BOOL)]


def _k32():
    k = ctypes.WinDLL('kernel32', use_last_error=True)
    k.CreateNamedPipeW.restype = wintypes.HANDLE
    k.CreateNamedPipeW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                   wintypes.DWORD, wintypes.DWORD, wintypes.DWORD,
                                   wintypes.DWORD, ctypes.c_void_p]
    k.ConnectNamedPipe.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
    k.DisconnectNamedPipe.argtypes = [wintypes.HANDLE]
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    k.ReadFile.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD,
                           ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
    k.WriteFile.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD,
                            ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
    k.FlushFileBuffers.argtypes = [wintypes.HANDLE]
    k.GetNamedPipeClientProcessId.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.ULONG)]
    k.OpenProcess.restype = wintypes.HANDLE
    k.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    k.WaitNamedPipeW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD]
    k.GetCurrentProcess.restype = wintypes.HANDLE
    k.LocalFree.argtypes = [ctypes.c_void_p]
    return k


def _advapi():
    a = ctypes.WinDLL('advapi32', use_last_error=True)
    a.OpenProcessToken.argtypes = [wintypes.HANDLE, wintypes.DWORD,
                                   ctypes.POINTER(wintypes.HANDLE)]
    a.GetTokenInformation.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p,
                                      wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]
    a.ConvertSidToStringSidW.argtypes = [ctypes.c_void_p, ctypes.POINTER(wintypes.LPWSTR)]
    a.ConvertStringSecurityDescriptorToSecurityDescriptorW.argtypes = [
        wintypes.LPCWSTR, wintypes.DWORD, ctypes.POINTER(ctypes.c_void_p), ctypes.c_void_p]
    return a


# ------------------------------------------------------------------------------
# Utente e privilegi
# ------------------------------------------------------------------------------
def is_elevated() -> bool:
    """Globals.AppHaveElevatedPrivilege."""
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except (AttributeError, OSError):       # pragma: no cover - fuori da Windows
        return False


def current_user_sid() -> str:
    """SID dell'utente del processo, come stringa (S-1-5-21-...)."""
    advapi = _advapi()
    k32 = _k32()
    token = wintypes.HANDLE()
    if not advapi.OpenProcessToken(k32.GetCurrentProcess(), TOKEN_QUERY, ctypes.byref(token)):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        size = wintypes.DWORD()
        advapi.GetTokenInformation(token, TOKEN_USER_CLASS, None, 0, ctypes.byref(size))
        buf = ctypes.create_string_buffer(size.value)
        if not advapi.GetTokenInformation(token, TOKEN_USER_CLASS, buf, size, ctypes.byref(size)):
            raise ctypes.WinError(ctypes.get_last_error())
        sid = ctypes.cast(buf, ctypes.POINTER(ctypes.c_void_p))[0]   # TOKEN_USER.User.Sid
        text = wintypes.LPWSTR()
        if not advapi.ConvertSidToStringSidW(ctypes.c_void_p(sid), ctypes.byref(text)):
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            return text.value
        finally:
            k32.LocalFree(text)
    finally:
        k32.CloseHandle(token)


def pipe_sddl(user_sid: str) -> str:
    """DACL della pipe: SYSTEM, Administrators e l'utente del menu (lettura e
    scrittura); etichetta Medium, cosi' il menu non elevato puo' scrivere a una
    pipe creata da un processo con integrita' alta."""
    if not user_sid.startswith('S-') or any(c not in '0123456789-S' for c in user_sid):
        raise ValueError(user_sid)
    return f'D:P(A;;GA;;;SY)(A;;GA;;;BA)(A;;GRGW;;;{user_sid})S:(ML;;NW;;;ME)'


def is_allowed(file: str, allowed: set[str]) -> bool:
    """Solo percorsi che sono voci del menu (senza distinguere maiuscole)."""
    return bool(file) and ntpath.normcase(ntpath.normpath(file)) in allowed


def menu_links(menu_file: str, current_dir: str) -> set[str]:
    """I collegamenti delle voci del menu (anche dentro i gruppi di programmi)."""
    from ..model.menu import MenuGroupSoftware, MenuItem
    from ..model.menu_xml import load_menu
    from ..model.paths import relative_to_absolute
    doc = load_menu(menu_file, current_dir)
    out: set[str] = set()
    stack = [doc.root]
    while stack:
        node = stack.pop()
        for child in getattr(node, 'children', []):
            if isinstance(child, MenuItem) and child.link:
                out.add(ntpath.normcase(ntpath.normpath(child.link_absolute(current_dir))))
            elif isinstance(child, MenuGroupSoftware):
                for link in child.links:
                    out.add(ntpath.normcase(ntpath.normpath(
                        relative_to_absolute(link, current_dir))))
            if getattr(child, 'children', None) is not None:
                stack.append(child)
    return out


# ------------------------------------------------------------------------------
# Lato elevato: la copia di supporto
# ------------------------------------------------------------------------------
def _read_line(k32, pipe) -> bytes:
    data = b''
    buf = ctypes.create_string_buffer(4096)
    n = wintypes.DWORD()
    while not data.endswith(b'\n') and len(data) < MAX_REQUEST:
        if not k32.ReadFile(pipe, buf, len(buf), ctypes.byref(n), None) or n.value == 0:
            break
        data += buf.raw[:n.value]
    return data


def _write(k32, pipe, payload: dict) -> None:
    raw = (json.dumps(payload) + '\n').encode('utf-8')
    n = wintypes.DWORD()
    k32.WriteFile(pipe, raw, len(raw), ctypes.byref(n), None)
    k32.FlushFileBuffers(pipe)


def serve(pipe_name: str, parent_pid: int, user_sid: str, menu_file: str, current_dir: str,
          executor: Callable[..., bool] | None = None) -> int:
    """RemoteOperations: risponde alle richieste del menu finche' il menu c'e'."""
    from . import winapi
    executor = executor or winapi.shell_execute
    k32 = _k32()
    advapi = _advapi()
    sd = ctypes.c_void_p()
    if not advapi.ConvertStringSecurityDescriptorToSecurityDescriptorW(
            pipe_sddl(user_sid), SDDL_REVISION_1, ctypes.byref(sd), None):
        return 2
    sa = _SECURITY_ATTRIBUTES(ctypes.sizeof(_SECURITY_ATTRIBUTES), sd, False)

    parent = k32.OpenProcess(SYNCHRONIZE, False, parent_pid)
    if not parent:
        return 3

    def watch_parent():            # il menu e' finito (anche male): si chiude
        k32.WaitForSingleObject(parent, INFINITE)
        os._exit(0)
    threading.Thread(target=watch_parent, daemon=True).start()

    def new_instance(first: bool):
        flags = PIPE_ACCESS_DUPLEX | (FILE_FLAG_FIRST_PIPE_INSTANCE if first else 0)
        handle = k32.CreateNamedPipeW(pipe_name, flags,
                                      PIPE_TYPE_BYTE | PIPE_READMODE_BYTE | PIPE_WAIT
                                      | PIPE_REJECT_REMOTE_CLIENTS,
                                      2, 4096, 4096, 0, ctypes.byref(sa))
        return None if handle in (None, 0, INVALID_HANDLE_VALUE) else handle

    # FILE_FLAG_FIRST_PIPE_INSTANCE: nessun altro processo puo' aver creato la
    # pipe prima; l'istanza successiva si crea prima di chiudere quella usata,
    # cosi' il nome non resta mai libero.
    pipe = new_instance(True)
    if pipe is None:
        return 4
    done = False
    while pipe is not None:
        try:
            done = _handle(k32, pipe, parent_pid, menu_file, current_dir, executor)
        finally:
            nxt = None if done else new_instance(False)
            k32.DisconnectNamedPipe(pipe)
            k32.CloseHandle(pipe)
            pipe = nxt
    return 0 if done else 4


def _handle(k32, pipe, parent_pid: int, menu_file: str, current_dir: str, executor) -> bool:
    """Una richiesta; True se il menu chiede di terminare."""
    if not k32.ConnectNamedPipe(pipe, None) and \
            ctypes.get_last_error() != ERROR_PIPE_CONNECTED:
        return False
    client = wintypes.ULONG()
    if not k32.GetNamedPipeClientProcessId(pipe, ctypes.byref(client)) \
            or client.value != parent_pid:
        _write(k32, pipe, {'ok': False, 'error': 'client'})
        return False
    try:
        request = json.loads(_read_line(k32, pipe).decode('utf-8'))
    except (ValueError, UnicodeDecodeError):
        _write(k32, pipe, {'ok': False, 'error': 'request'})
        return False
    op = request.get('op') if isinstance(request, dict) else None
    if op == 'terminate':                   # RemoteOperations.Terminate
        _write(k32, pipe, {'ok': True})
        return True
    if op == 'ping':
        _write(k32, pipe, {'ok': True})
        return False
    if op != 'run':
        _write(k32, pipe, {'ok': False, 'error': 'op'})
        return False
    file = str(request.get('file', ''))
    if not is_allowed(file, menu_links(menu_file, current_dir)):
        _write(k32, pipe, {'ok': False, 'error': 'not in menu'})
        return False
    ok = executor(file, str(request.get('parameters', '')),
                  str(request.get('work_dir', '')),
                  int(request.get('window_state', 0)), False)
    _write(k32, pipe, {'ok': bool(ok)})
    return False


def helper_main(argv: list[str]) -> int:
    """py-PortaPack.exe --admin-helper <pipe> <pid> <sid> <menu> <cartella>."""
    try:
        pipe, pid, sid, menu_file, current_dir = argv
        if not pipe.startswith(PIPE_PREFIX):
            return 1
        return serve(pipe, int(pid), sid, menu_file, current_dir)
    except (ValueError, OSError):
        return 1


# ------------------------------------------------------------------------------
# Lato menu
# ------------------------------------------------------------------------------
def helper_command() -> tuple[str, list[str]]:
    """L'exe e gli argomenti fissi per avviare la copia di supporto."""
    if getattr(sys, 'frozen', False):
        return sys.executable, []
    root = ntpath.dirname(ntpath.dirname(ntpath.dirname(ntpath.abspath(__file__))))
    return sys.executable, [ntpath.join(root, 'pyportapack.py')]


def _quote(args: list[str]) -> str:
    return subprocess.list2cmdline(args)


class ElevatedOperations:
    """ElevatedOperations.Istance: la copia elevata, avviata al primo uso.

    launcher(exe, parametri) avvia la copia con "runas" (sostituibile nei
    test), notify(chiave) mostra MSG_ELEVATION_FAILED.
    """

    def __init__(self, menu_file: str, current_dir: str,
                 launcher: Callable[[str, str], bool] | None = None,
                 notify: Callable[[str], None] | None = None,
                 fallback: Callable[..., bool] | None = None):
        from . import winapi
        self.menu_file = menu_file
        self.current_dir = current_dir
        self.launcher = launcher or (lambda exe, params: winapi.shell_execute(
            exe, params, '', 0, True))
        self.notify = notify or (lambda key: None)
        self.fallback = fallback or winapi.shell_execute
        self.pipe_name = ''
        self.failed = False

    # --- connessione -------------------------------------------------------
    def _request(self, payload: dict, timeout_ms: int = 5000) -> dict:
        k32 = _k32()
        if not k32.WaitNamedPipeW(self.pipe_name, timeout_ms):
            raise OSError('pipe')
        with open(self.pipe_name, 'r+b', buffering=0) as f:
            f.write((json.dumps(payload) + '\n').encode('utf-8'))
            data = b''
            while not data.endswith(b'\n') and len(data) < MAX_REQUEST:
                chunk = f.read(4096)
                if not chunk:
                    break
                data += chunk
        return json.loads(data.decode('utf-8') or '{}')

    def start(self) -> bool:
        """RemoteConnector.RemoteOperationsFactory: avvia la copia e aspetta la pipe."""
        name = PIPE_PREFIX + secrets.token_hex(16)
        exe, fixed = helper_command()
        params = _quote(fixed + [HELPER_ARG, name, str(os.getpid()), current_user_sid(),
                                 self.menu_file, self.current_dir])
        if not self.launcher(exe, params):        # UAC rifiutato
            return False
        self.pipe_name = name
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            try:
                if self._request({'op': 'ping'}, 500).get('ok'):
                    return True
            except (OSError, ValueError):
                time.sleep(0.2)
        self.pipe_name = ''
        return False

    def execute_process(self, file: str, parameters: str = '', work_dir: str = '',
                        window_state: int = 0) -> bool:
        """IElevatedOperations.ExecuteProcess."""
        if not self.pipe_name and not self.failed:
            if not self.start():
                self.failed = True
                self.notify('MSG_ELEVATION_FAILED')
        if self.pipe_name:
            try:
                answer = self._request({'op': 'run', 'file': file, 'parameters': parameters,
                                        'work_dir': work_dir,
                                        'window_state': int(window_state)})
                if answer.get('ok'):
                    return True
                if answer.get('error') != 'not in menu':
                    return False
            except (OSError, ValueError):
                self.pipe_name = ''
        # LocalOperations: ShellExecute "runas" (un UAC per ogni avvio)
        return self.fallback(file, parameters, work_dir, window_state, True)

    def terminate(self) -> None:
        """ElevatedOperations.Terminate (alla chiusura del menu)."""
        if self.pipe_name:
            try:
                self._request({'op': 'terminate'}, 1000)
            except (OSError, ValueError):
                pass
            self.pipe_name = ''
