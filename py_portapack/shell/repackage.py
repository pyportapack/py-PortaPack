# -*- coding: utf-8 -*-
# ------------------------------------------------------------------------------
#
#        py-PortaPack - esporta e rimuovi i file di un software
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
#  Deriva dalla parte non grafica di App/Forms/frmFilesList.vb.
#
#  Il software di una voce e' fatto da: il launcher e il suo INI (anche EN\ e
#  IT\), oppure wppConfig.ini per un portatile in Bin\; poi le cartelle
#  Bin, User, Documents, Backups e Downloads con il nome del programma
#  ([Setup] AppName del launcher, o la cartella del portatile in Bin\);
#  per la rimozione anche Cache, per l'esportazione le cartelle di Lib\
#  (spuntate quelle che l'INI del launcher cita con $Lib$\nome).
#
#  I percorsi sono relativi alla cartella dati (PATH_ROOT): nello zip il
#  launcher e il suo INI vanno nella radice (EN\ -> English_users\, IT\
#  sostituisce l'INI principale), come vuole l'installazione; in Readme\ si
#  aggiungono wpp_description.txt (la descrizione) e wpp_property.ini (le
#  proprieta' della voce: con "Salva le proprieta'" tutte, altrimenti solo
#  Text e Link, MenuItem.WriteToIni Minimal).
#
#  Differenza voluta: dopo la rimozione l'originale cancellava a ritroso le
#  cartelle dei file eliminati CON TUTTO IL CONTENUTO (Directory.Delete
#  ricorsivo), anche i file lasciati senza spunta; qui si eliminano solo le
#  cartelle rimaste vuote.
#
# ------------------------------------------------------------------------------
"""frmFilesList (logica): elenco dei file di un software, zip e rimozione."""

from __future__ import annotations

import ntpath
import os
import stat
import tempfile
import zipfile
from dataclasses import dataclass
from typing import Callable

from ..model import item_info
from ..model.inifile import IniFile
from ..model.menu import LinkType, MenuItem
from ..model.paths import FILE_INI_DESCRIPTION, FILE_INI_PROPERTY, Layout

MENU_DATA = 'MenuData'
EXPORT = 'export'
REMOVE = 'remove'
# Nodi di primo livello da lasciare con "Preserva cartelle utente" / "Preserva le Lib".
USER_FOLDERS = ('User', 'Documents', 'Downloads')
LIB_FOLDER = 'Lib'


class NotSoftwareError(Exception):
    """MSG_NOT_XSOFTWARE / "Unable to process this portable"."""


@dataclass
class Entry:
    """Un nodo dell'albero: percorso relativo alla cartella dati."""
    path: str
    checked: bool
    folder: bool = False


def _rel(path: str, data_dir: str) -> str:
    """AbsoluteToRelative rispetto a PATH_ROOT ("" se fuori)."""
    p = ntpath.normpath(path)
    base = ntpath.normpath(data_dir)
    if ntpath.normcase(p).startswith(ntpath.normcase(base) + '\\'):
        return p[len(base) + 1:]
    return ''


def app_name(item: MenuItem, layout: Layout) -> str:
    """m_CurrentAppName: [Setup] AppName del launcher o cartella in Bin\\ ("" se non c'e')."""
    cur = layout.root_dir
    if item.is_launcher_software(cur):
        return item_info.x_app_name(item, cur)
    rel = _rel(item.link_absolute(cur), layout.bin_dir)
    if not rel or '\\' not in rel:
        raise NotSoftwareError(item.text)
    return rel.split('\\')[0]


def _walk_files(folder: str) -> list[str]:
    out = []
    for base, _dirs, files in os.walk(folder):
        out.extend(ntpath.join(base, f) for f in files)
    return sorted(out, key=str.lower)


def collect(item: MenuItem, layout: Layout, mode: str, name: str) -> list[Entry]:
    """Start: i file proposti (spuntati) e, per l'esportazione, le Lib."""
    cur = layout.root_dir
    if item.link_type(cur) != LinkType.EXECUTABLE:
        raise NotSoftwareError(item.text)
    data = layout.data_dir
    files: list[str] = []
    ini = item.config_file_name(cur)
    if item.is_launcher_software(cur):
        files.append(item.link_absolute(cur))
        files.append(ini)
        for lang in ('EN', 'IT'):
            files.append(ntpath.join(ntpath.dirname(ini), lang, ntpath.basename(ini)))
    else:
        if not os.path.isfile(ini):             # wppConfig.ini con [Version] Web
            iw = IniFile(ini)
            iw.set_key('Version', 'Web', ' ')
        files.append(ini)
    folders = [layout.bin_dir, layout.user_root, layout.documents_dir, layout.backup_root,
               layout.downloads_dir]
    if mode == REMOVE:
        folders.append(layout.cache_root)
    if name:
        for base in folders:
            sub = ntpath.join(base, name)
            if os.path.isdir(sub):
                files.extend(_walk_files(sub))
    entries: list[Entry] = []
    seen = set()
    for f in files:
        rel = _rel(f, data)
        if rel and os.path.isfile(f) and rel.lower() not in seen:
            seen.add(rel.lower())
            entries.append(Entry(rel, True))
    if mode == EXPORT and os.path.isdir(layout.lib_dir):
        text = ''
        if os.path.isfile(ini):
            with open(ini, 'rb') as fh:
                text = fh.read().decode('latin-1').lower()
        for sub in sorted(os.listdir(layout.lib_dir), key=str.lower):
            full = ntpath.join(layout.lib_dir, sub)
            if os.path.isdir(full):
                wanted = ('$lib$\\' + ntpath.splitext(sub)[0].lower()) in text
                entries.append(Entry(_rel(full, data), wanted, folder=True))
    return entries


def expand(entries: list[Entry], data_dir: str) -> list[str]:
    """_CreateRemoveFilesList / _CreateZipList: i file spuntati, assoluti."""
    out = []
    for e in entries:
        if not e.checked:
            continue
        full = ntpath.join(data_dir, e.path)
        if e.folder:
            if os.path.isdir(full):
                out.extend(_walk_files(full))
        else:
            out.append(full)
    return out


def write_property_ini(item: MenuItem, file_name: str, minimal: bool, wpp_url: str = '') -> None:
    """MenuItem.WriteToIni."""
    ini = IniFile(file_name)
    ini.set_key(MENU_DATA, 'Text', item.text)
    ini.set_key(MENU_DATA, 'Link', item.link)
    if not minimal:
        b = lambda v: 'Yes' if v else 'No'          # noqa: E731 - KeyBool
        for key, value in (('ActionOnExe', str(int(item.action_on_exe))),
                           ('AsAdmin', b(item.as_admin)),
                           ('AutorunMode', str(int(item.autorun_mode))),
                           ('HideSoftwareMenu', b(item.hide_software_menu)),
                           ('HotKey', b(item.hotkey)),
                           ('HotKeyCode', str(int(item.hotkey_code))),
                           ('HotKeyModifier', str(int(item.hotkey_modifier))),
                           ('IsNotOnMRU', b(item.is_not_on_mru)),
                           ('Parameters', item.parameters),
                           ('SendTo', b(item.send_to)),
                           ('ShortcutDesktop', b(item.shortcut_desktop)),
                           ('WindowState', str(int(item.window_state))),
                           ('WorkingDir', item.working_dir),
                           ('WppURL', wpp_url)):
            ini.set_key(MENU_DATA, key, value)


def zip_list(item: MenuItem, layout: Layout, files: list[str], save_property: bool,
             temp_dir: str, wpp_url: str = '') -> list[tuple[str, str]]:
    """thCreatePackage + CreateZipList: (file, nome nello zip)."""
    data = layout.data_dir
    drive = ntpath.basename(layout.drive_dir).lower() + '\\'
    ini_name = item.config_file_name(layout.root_dir).lower()
    out: list[tuple[str, str]] = []
    has_it = False
    for f in files:
        if ntpath.normcase(f).startswith(ntpath.normcase(layout.cache_root) + '\\'):
            continue                                    # IsWppPath(Cache): mai nello zip
        name = _rel(f, data) or ntpath.basename(f)
        low = name.lower()
        if low.startswith(drive + 'en\\'):
            name = 'English_users\\' + ntpath.basename(name)
        elif low.startswith(drive + 'it\\'):
            name = ntpath.basename(name)
            has_it = True
        elif low.startswith(drive):
            name = ntpath.basename(name)
        out.append((f, name))
    if has_it:      # l'INI italiano sostituisce quello principale
        for i, (f, _n) in enumerate(out):
            if ini_name in f.lower():
                del out[i]
                break
    if item.description:
        desc = ntpath.join(temp_dir, FILE_INI_DESCRIPTION)
        with open(desc, 'w', encoding='utf-8') as fh:
            fh.write(item.description)
        out.append((desc, 'Readme\\' + FILE_INI_DESCRIPTION))
    prop = ntpath.join(temp_dir, FILE_INI_PROPERTY)
    write_property_ini(item, prop, not save_property, wpp_url)
    out.append((prop, 'Readme\\' + FILE_INI_PROPERTY))
    return out


def create_package(target: str, entries: list[tuple[str, str]],
                   step: Callable[[str, str], None] = lambda f, n: None) -> None:
    """CreatePackage (livello 9)."""
    with zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for f, name in entries:
            step(f, name)
            zf.write(f, name.replace('\\', '/'))


def remove_files(files: list[str], layout: Layout,
                 step: Callable[[str], None] = lambda f: None) -> None:
    """RemovePackage: file (anche in sola lettura), poi le cartelle rimaste vuote."""
    for f in files:
        if os.path.isfile(f):
            mode = os.stat(f).st_mode
            if not mode & stat.S_IWRITE:
                os.chmod(f, mode | stat.S_IWRITE)
            os.remove(f)
        step(f)
    stop = {ntpath.normcase(ntpath.normpath(p)) for p in (
        layout.data_dir, layout.drive_dir, layout.bin_dir, layout.user_root,
        layout.documents_dir, layout.backup_root, layout.downloads_dir, layout.cache_root,
        layout.lib_dir)}
    for f in reversed(files):
        folder = ntpath.dirname(f)
        while (ntpath.normcase(ntpath.normpath(folder)) not in stop
               and _rel(folder, layout.data_dir) and os.path.isdir(folder)):
            try:
                os.rmdir(folder)                         # solo se vuota
            except OSError:
                break
            folder = ntpath.dirname(folder)


def new_temp_dir() -> str:
    return tempfile.mkdtemp(prefix='py-PortaPack_')
