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
#  per la rimozione anche Cache; poi le cartelle di Lib\: per l'esportazione
#  tutte (spuntate quelle che l'INI del launcher cita con $Lib$\nome), per la
#  rimozione (dalla 2.1) solo quelle citate.
#
#  2.1: in rimozione le cartelle usate anche da un altro launcher (stesso
#  AppName, o citate nel suo INI) restano nell'elenco ma senza spunta. Il nome
#  proposto per il pacchetto e' quello dei py-Software piu' data e ora; il
#  formato predefinito e' .7z (shell/sevenzip.py), lo zip usa il livello
#  normale invece del 9, molto piu' lento per pochi MB.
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

import datetime
import ntpath
import os
import re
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


def package_name(item: MenuItem, layout: Layout,
                 now: datetime.datetime | None = None) -> str:
    """Nome proposto, senza estensione: py-<Nome>_<versione>_win64_rev<N>_<data>-<ora>."""
    cur = layout.root_dir
    launcher = item.is_launcher_software(cur)
    name = (ntpath.splitext(ntpath.basename(item.link_absolute(cur)))[0] if launcher
            else item.text)
    parts = [name, item_info.software_version(item, cur).strip()]
    if launcher:
        bits = re.match(r'\s*(32|64)', item_info.x_system(item, cur))
        parts.append('win' + bits.group(1) if bits else '')
        revision = re.sub(r'\D', '', item_info.x_revision(item, cur))
        parts.append('rev' + revision if revision else '')
    parts.append((now or datetime.datetime.now()).strftime('%Y%m%d-%H%M'))
    text = '_'.join(p for p in parts if p)
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', '-', text).strip(' .')


# Cartelle di primo livello e variabile dell'INI del launcher.
_FOLDER_VARS = (('bin_dir', 'bin'), ('user_root', 'home'), ('documents_dir', 'doc'),
                ('backup_root', 'backup'), ('downloads_dir', 'download'),
                ('cache_root', 'cache'))


def _ini_text(path: str, name: str) -> str:
    """L'INI in minuscolo, con $AppName$ sostituito."""
    if not os.path.isfile(path):
        return ''
    with open(path, 'rb') as fh:
        text = fh.read().decode('latin-1').lower()
    return text.replace('$appname$', name.lower())


def _cites(text: str, variable: str, folder: str) -> bool:
    """True se il testo contiene $variable$\\folder (nome intero)."""
    return re.search(re.escape(f'${variable}$\\{folder.lower()}') + r'(?![\w+-]|\.\w)',
                     text) is not None


def _other_launchers(item: MenuItem, layout: Layout) -> list[tuple[str, str, str]]:
    """(launcher, AppName, testo dell'INI) degli altri launcher, anche in EN\\ e IT\\."""
    own = ntpath.basename(item.config_file_name(layout.root_dir)).lower()
    out = []
    for folder in ('', 'EN', 'IT'):
        base = ntpath.join(layout.drive_dir, folder) if folder else layout.drive_dir
        if not os.path.isdir(base):
            continue
        for f in sorted(os.listdir(base), key=str.lower):
            low = f.lower()
            if not low.endswith('.ini') or low in (own, 'wppconfig.ini'):
                continue
            path = ntpath.join(base, f)
            app = IniFile(path).key('Setup', 'AppName').strip()
            out.append((f[:-4], app.lower(), _ini_text(path, app)))
    return out


def shared_folders(item: MenuItem, layout: Layout, name: str) -> dict[str, list[str]]:
    """Le cartelle del software usate anche da altri launcher: {percorso
    relativo in minuscolo: [launcher]}."""
    others = _other_launchers(item, layout)
    out: dict[str, list[str]] = {}

    def add(folder: str, users: list[str]) -> None:
        rel = _rel(folder, layout.data_dir).lower()
        if users and rel:
            out[rel] = sorted(set(users), key=str.lower)
    if name:
        for attr, variable in _FOLDER_VARS:
            add(ntpath.join(getattr(layout, attr), name),
                [launcher for launcher, app, text in others
                 if app == name.lower() or _cites(text, variable, name)])
    if os.path.isdir(layout.lib_dir):
        for sub in os.listdir(layout.lib_dir):
            add(ntpath.join(layout.lib_dir, sub),
                [launcher for launcher, _app, text in others if _cites(text, 'lib', sub)])
    return out


def _walk_files(folder: str) -> list[str]:
    out = []
    for base, _dirs, files in os.walk(folder):
        out.extend(ntpath.join(base, f) for f in files)
    return sorted(out, key=str.lower)


def collect(item: MenuItem, layout: Layout, mode: str, name: str) -> list[Entry]:
    """Start: i file proposti (spuntati) e le Lib."""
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
    shared = shared_folders(item, layout, name) if mode == REMOVE else {}
    entries: list[Entry] = []
    seen = set()
    for f in files:
        rel = _rel(f, data)
        if rel and os.path.isfile(f) and rel.lower() not in seen:
            seen.add(rel.lower())
            top = '\\'.join(rel.lower().split('\\')[:2])
            entries.append(Entry(rel, top not in shared))
    if os.path.isdir(layout.lib_dir):
        text = _ini_text(ini, name)
        for sub in sorted(os.listdir(layout.lib_dir), key=str.lower):
            full = ntpath.join(layout.lib_dir, sub)
            if os.path.isdir(full):
                rel = _rel(full, data)
                wanted = _cites(text, 'lib', sub)
                if mode == EXPORT:
                    wanted = wanted or ('$lib$\\' + ntpath.splitext(sub)[0].lower()) in text
                elif not wanted:
                    continue
                entries.append(Entry(rel, wanted and rel.lower() not in shared, folder=True))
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
    """CreatePackage (livello normale). target si scrive solo alla fine: con
    un errore resta com'era."""
    part = target + '.part'
    try:
        with zipfile.ZipFile(part, 'w', zipfile.ZIP_DEFLATED, strict_timestamps=False) as zf:
            for f, name in entries:
                step(f, name)
                zf.write(f, name.replace('\\', '/'))
        os.replace(part, target)
    finally:
        if os.path.exists(part):
            os.remove(part)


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
    # 2.1: anche le sottocartelle gia' vuote delle cartelle da cui si e' tolto qualcosa.
    tops = {'\\'.join(_rel(f, layout.data_dir).split('\\')[:2]) for f in files}
    for top in tops:
        full = ntpath.join(layout.data_dir, top)
        if '\\' not in top or not os.path.isdir(full):
            continue
        for base, _dirs, _files in os.walk(full, topdown=False):
            try:
                os.rmdir(base)
            except OSError:
                pass


def new_temp_dir() -> str:
    return tempfile.mkdtemp(prefix='py-PortaPack_')
