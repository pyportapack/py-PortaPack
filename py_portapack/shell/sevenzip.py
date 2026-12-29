# -*- coding: utf-8 -*-
# ------------------------------------------------------------------------------
#
#        py-PortaPack - pacchetti .7z
#
# ------------------------------------------------------------------------------
#
#  Parte di py-PortaPack (GPL v3 o successiva), dalla 2.1; non c'e'
#  nell'originale, che usa solo gli zip.
#  Copyright (c) 2026 Daniele Lolli (UncleDan) feat. Claude Code.
#
#  Python non sa scrivere i .7z: serve un programma di 7-Zip, cercato in
#  quest'ordine:
#    1. py-7Zip della suite (Bin\7-Zip\7z.exe);
#    2. 7zr.exe in Lib\7zip, scaricato la prima volta dalla pagina ufficiale
#       delle versioni di 7-Zip (versione fissa, controllata con SHA-256);
#    3. 7-Zip installato nel PC.
#
#  Il .7z da installare si estrae in una cartella temporanea e diventa uno zip
#  non compresso con lo stesso nome: da li' vale l'installazione degli zip.
#
# ------------------------------------------------------------------------------
"""Trova (o scarica) 7-Zip, crea i .7z e li converte in zip per l'installazione."""

from __future__ import annotations

import hashlib
import ntpath
import os
import shutil
import subprocess
import tempfile
import threading
import urllib.request
import zipfile
from typing import Callable

from ..model.paths import Layout

SUITE_FOLDER = '7-Zip'                  # [Setup] AppName di py-7Zip
SUITE_EXE = '7z.exe'
LIB_SUBFOLDER = '7zip'
LIB_EXE = '7zr.exe'
DOWNLOAD_VERSION = '26.06'
DOWNLOAD_URL = f'https://github.com/ip7z/7zip/releases/download/{DOWNLOAD_VERSION}/{LIB_EXE}'
DOWNLOAD_SHA256 = 'e80db2dad715a6c5adabe292d31ed54e11f4e9b99ca349827b50573b175891bc'
DOWNLOAD_MAX = 8 * 1024 * 1024
USER_AGENT = 'py-PortaPack'

Tick = Callable[[], None]


class SevenZipError(OSError):
    """7-Zip non trovato, non scaricato o finito con un errore."""


def _nothing() -> None:
    pass


# ----------------------------------------------------------------------
# Il programma
# ----------------------------------------------------------------------
def suite_exe(layout: Layout) -> str:
    path = ntpath.join(layout.bin_dir, SUITE_FOLDER, SUITE_EXE)
    return path if os.path.isfile(path) else ''


def lib_exe(layout: Layout) -> str:
    path = ntpath.join(layout.lib_dir, LIB_SUBFOLDER, LIB_EXE)
    return path if os.path.isfile(path) else ''


def installed_exe() -> str:
    """7-Zip installato: dal registro, poi dalle cartelle dei programmi."""
    folders = []
    try:
        import winreg
        for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
            for value in ('Path64', 'Path'):
                try:
                    with winreg.OpenKey(hive, r'SOFTWARE\7-Zip') as key:
                        folders.append(str(winreg.QueryValueEx(key, value)[0]))
                except OSError:
                    continue
    except ImportError:
        pass
    for var in ('ProgramW6432', 'ProgramFiles', 'ProgramFiles(x86)'):
        if os.environ.get(var):
            folders.append(ntpath.join(os.environ[var], '7-Zip'))
    for folder in folders:
        path = ntpath.join(folder, SUITE_EXE)
        if os.path.isfile(path):
            return path
    return ''


def download(layout: Layout, tick: Tick = _nothing, timeout: float = 30) -> str:
    """Scarica 7zr.exe in Lib\\7zip; il file si scrive solo se l'impronta torna."""
    box: dict = {}

    def work() -> None:
        try:
            req = urllib.request.Request(DOWNLOAD_URL, headers={'User-Agent': USER_AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                box['data'] = resp.read(DOWNLOAD_MAX + 1)
        except Exception as exc:                # noqa: BLE001 - rete, certificati
            box['error'] = exc
    thread = threading.Thread(target=work, daemon=True, name='py-PortaPack 7zr')
    thread.start()
    while thread.is_alive():
        thread.join(0.05)
        tick()
    if 'error' in box:
        raise SevenZipError(f'{DOWNLOAD_URL}: {box["error"]}') from box['error']
    if hashlib.sha256(box['data']).hexdigest() != DOWNLOAD_SHA256:
        raise SevenZipError(f'{DOWNLOAD_URL}: SHA-256')
    folder = ntpath.join(layout.lib_dir, LIB_SUBFOLDER)
    os.makedirs(folder, exist_ok=True)
    path = ntpath.join(folder, LIB_EXE)
    part = path + '.part'
    with open(part, 'wb') as fh:
        fh.write(box['data'])
    os.replace(part, path)
    return path


def find(layout: Layout, confirm_download: Callable[[], bool] = lambda: False,
         tick: Tick = _nothing) -> str:
    """Il programma da usare: suite, Lib\\7zip (scaricato se confirm_download()
    lo permette), 7-Zip installato. SevenZipError se non ce n'e' nessuno."""
    path = suite_exe(layout) or lib_exe(layout)
    if path:
        return path
    error: SevenZipError | None = None
    if confirm_download():
        try:
            return download(layout, tick)
        except OSError as exc:
            error = exc if isinstance(exc, SevenZipError) else SevenZipError(str(exc))
    path = installed_exe()
    if path:
        return path
    raise error or SevenZipError('7-Zip')


def run(exe: str, args: list[str], cwd: str, tick: Tick = _nothing) -> None:
    """Avvia 7-Zip senza finestra; anche gli avvisi (codice 1: file non letti)
    sono errori, perche' il pacchetto sarebbe incompleto."""
    with tempfile.TemporaryFile() as out:
        proc = subprocess.Popen([exe, *args], cwd=cwd, stdin=subprocess.DEVNULL, stdout=out,
                                stderr=subprocess.STDOUT,
                                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        try:
            while True:
                try:
                    code = proc.wait(0.05)
                    break
                except subprocess.TimeoutExpired:
                    tick()
        except BaseException:
            proc.kill()
            proc.wait()
            raise
        if code:
            out.seek(0)
            text = out.read().decode('utf-8', 'replace').strip()
            raise SevenZipError(f'7-Zip: {code}\n{text[-600:]}')


# ----------------------------------------------------------------------
# Creazione
# ----------------------------------------------------------------------
def create(exe: str, target: str, entries: list[tuple[str, str]], data_dir: str,
           tick: Tick = _nothing) -> None:
    """Un .7z con le coppie (file, nome nell'archivio).

    I file che tengono il percorso della cartella dati si leggono da li'; gli
    altri (launcher, INI, Readme) passano da una cartella temporanea. target
    si scrive solo alla fine: con un errore resta com'era."""
    direct, renamed = [], []
    base = ntpath.normcase(ntpath.normpath(data_dir))
    for path, name in entries:
        same = ntpath.normcase(ntpath.join(base, name)) == ntpath.normcase(ntpath.normpath(path))
        (direct if same else renamed).append((path, name))
    part = target + '.part'
    temp = tempfile.mkdtemp(prefix='py-PortaPack_7z_')
    try:
        if os.path.exists(part):
            os.remove(part)
        stage = ntpath.join(temp, 'files')
        os.makedirs(stage)
        for path, name in renamed:
            copy = ntpath.join(stage, name)
            os.makedirs(ntpath.dirname(copy), exist_ok=True)
            shutil.copy2(path, copy)
        for number, (group, folder) in enumerate(((renamed, stage), (direct, data_dir))):
            if not group:
                continue
            names = ntpath.join(temp, f'list{number}.txt')
            with open(names, 'w', encoding='utf-8', newline='\r\n') as fh:
                fh.writelines(f'"{name}"\n' for _path, name in group)
            run(exe, ['a', '-t7z', '-mx=1', '-y', '-bd', '-ssw', '-spd', '-scsUTF-8',
                      '-sccUTF-8', part, f'-i@{names}'], folder, tick)
        os.replace(part, target)
    finally:
        shutil.rmtree(temp, ignore_errors=True)
        if os.path.exists(part):
            os.remove(part)


# ----------------------------------------------------------------------
# Installazione
# ----------------------------------------------------------------------
def to_zip(exe: str, archive: str, folder: str, tick: Tick = _nothing) -> str:
    """Converte archive in <folder>\\<stesso nome>.zip, non compresso.

    I nomi non sicuri (percorsi assoluti, "..") li ferma 7-Zip in estrazione e
    poi, sullo zip, l'installazione; i collegamenti non sono ammessi."""
    files = ntpath.join(folder, 'files')
    os.makedirs(files)
    run(exe, ['x', '-t7z', '-y', '-bd', '-sccUTF-8', f'-o{files}', '--',
              os.path.abspath(archive)], folder, tick)
    target = ntpath.join(folder, ntpath.splitext(ntpath.basename(archive))[0] + '.zip')
    with zipfile.ZipFile(target, 'w', zipfile.ZIP_STORED, strict_timestamps=False) as zf:
        for base, dirs, names in os.walk(files):
            for name in dirs + names:
                full = ntpath.join(base, name)
                if os.path.islink(full) or os.path.isjunction(full):
                    raise SevenZipError(f'{name}: link')
                zf.write(full, ntpath.relpath(full, files).replace('\\', '/'))
                tick()
    shutil.rmtree(files, ignore_errors=True)
    return target
