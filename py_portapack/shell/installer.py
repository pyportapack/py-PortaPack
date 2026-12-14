# -*- coding: utf-8 -*-
# ------------------------------------------------------------------------------
#
#              py-PortaPack - installazione dei pacchetti zip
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
#  Deriva da App/Controller/XInstaller.vb ("Installa Software"), con i tipi
#  decisi in PIANO.md §8.10, riconosciuti in quest'ordine:
#   1. py-Software: py-<Nome>.exe e py-<Nome>.ini nella radice dello zip;
#      exe e INI nella cartella dei launcher (py-Drive\ o XDrive\, vedi
#      Layout.drive_dir), Bin\ User\ Lib\ (e ogni altra cartella) nella
#      cartella dati, ReadMe\ in ReadMe\py-<Nome>\ (come packs/build_pack.py);
#   2. X-Software (InstallXSoftware): "*x-*.ini" e "*x-*.exe" nello zip;
#      x-*.exe/.ini nella cartella dei launcher, english_users\x-*.ini in
#      <launcher>\en\, il resto nella cartella dati; i file ReadMe* (tranne
#      descrizione e proprieta'), readme.txt, src.zip... non si estraggono;
#      se manca, X-Launcher.cfg viene creato accanto ai launcher: senza, i
#      launcher X- in py-Drive\ cercherebbero Bin\ dentro py-Drive\ (i py-
#      creano allo stesso modo solo py-Launch.cfg);
#   3. Portable Software dell'originale (InstallPackedPortableSoftware):
#      Bin\*\wppConfig.ini; tutto nella cartella dati;
#   4. portatile nativo: ogni altro zip con almeno un .exe va in
#      Bin\<Nome>\ (senza l'eventuale unica cartella di primo livello).
#  ReadMe\wpp_description.txt e' la descrizione della voce,
#  ReadMe\wpp_property.ini le sue proprieta' ([MenuData], MenuItem.ReadFromIni).
#
#  Differenze volute:
#   - la descrizione vale per tutte le voci del pacchetto anche se nello zip
#     viene dopo l'INI (l'originale la usava solo se arrivava prima);
#   - nomi con ".." o con l'unita' vengono rifiutati (zip slip);
#   - la categoria di destinazione puo' venire da [Group] dell'INI del
#     launcher (vedi target_category in ui/main_window.py).
#
# ------------------------------------------------------------------------------
"""Installazione di pacchetti py-Software, X-Software e portatili (XInstaller)."""

from __future__ import annotations

import enum
import fnmatch
import ntpath
import os
import re
import shutil
import stat
import tempfile
import zipfile
from dataclasses import dataclass, field

from ..model.inifile import IniFile
from ..model.menu import MenuItem
from ..model.paths import Layout, ensure_launcher_cfg

FILE_INI_PORTABLE = 'wppConfig.ini'
FILE_INI_DESCRIPTION = 'wpp_description.txt'
FILE_INI_PROPERTY = 'wpp_property.ini'
IGNORED_FILES = ('readme.txt', 'java_download.html', 'wpp_home.html', 'src.zip', 'warning.txt')
ENGLISH_USERS = 'english_users'
MENU_DATA = 'MenuData'                  # MenuItem.ReadFromIni: INI_SECTION
# Ogni tipo di pacchetto crea, se manca, solo il cfg dei propri launcher
# accanto agli exe (deciso il 12/12/2026): senza, un launcher prende come
# radice la propria cartella e cerca Bin\ dentro py-Drive\.
PY_LAUNCHER_CFG = 'py-Launch.cfg'
X_LAUNCHER_CFG = 'X-Launcher.cfg'
VERSION_RE = re.compile(r'[ _-]+v?\d.*$', re.I)


class PackageType(enum.Enum):
    PY_SOFTWARE = 'py-Software'
    X_SOFTWARE = 'X-Software'
    PORTABLE_SOFTWARE = 'Portable Software'
    NATIVE_PORTABLE = 'portable'
    UNKNOWN = 'unknown'


class InvalidPackageError(Exception):
    """InvalidXSoftwareException: lo zip non e' un pacchetto riconosciuto."""


@dataclass
class InstalledItem:
    text: str
    link: str                           # relativo alla cartella del menu
    description: str = ''
    category: str = ''                  # [Group] Category dell'INI del launcher
    sub_category: str = ''              # [Group] Sub Category


@dataclass
class InstallResult:
    package_name: str
    package_type: PackageType
    items: list[InstalledItem] = field(default_factory=list)
    property_file: str = ''             # wpp_property.ini (file temporaneo)
    folder: str = ''                    # portatile nativo: cartella in Bin\


# ----------------------------------------------------------------------
# Nomi nello zip
# ----------------------------------------------------------------------
def entry_parts(name: str) -> list[str]:
    """Parti del nome di un elemento dello zip ("\\" e "/" valgono uguale)."""
    parts = [p for p in name.replace('\\', '/').split('/') if p]
    if not parts or '..' in parts or ':' in parts[0]:
        raise InvalidPackageError(f'percorso non valido: {name!r}')
    return parts


def _norm(name: str) -> str:
    return name.replace('\\', '/').lower()


def _like(name: str, pattern: str) -> bool:
    """VB Like (senza distinzione di maiuscole): "*" vale anche per le cartelle."""
    return fnmatch.fnmatchcase(_norm(name), pattern)


def detect_package_type(zip_path: str) -> tuple[PackageType, int]:
    """DetectPackageType: tipo e numero di elementi."""
    with zipfile.ZipFile(zip_path) as zf:
        names = zf.namelist()
    roots = [_norm(n) for n in names if '/' not in _norm(n).strip('/')]
    if (any(fnmatch.fnmatchcase(n, 'py-*.exe') for n in roots)
            and any(fnmatch.fnmatchcase(n, 'py-*.ini') for n in roots)):
        return PackageType.PY_SOFTWARE, len(names)
    if (any(_like(n, '*x-*.ini') for n in names)
            and any(_like(n, '*x-*.exe') for n in names)):
        return PackageType.X_SOFTWARE, len(names)
    if any(_like(n, 'bin/*/' + FILE_INI_PORTABLE.lower()) for n in names):
        return PackageType.PORTABLE_SOFTWARE, len(names)
    if any(_norm(n).endswith('.exe') for n in names):
        return PackageType.NATIVE_PORTABLE, len(names)
    return PackageType.UNKNOWN, len(names)


# ----------------------------------------------------------------------
# File
# ----------------------------------------------------------------------
def save_file_from_zip(zf: zipfile.ZipFile, info: zipfile.ZipInfo, target: str) -> None:
    """SaveFileFromZip: sovrascrive anche i file in sola lettura, poi rimette gli attributi."""
    old_mode = None
    if os.path.exists(target):
        old_mode = os.stat(target).st_mode
        if not old_mode & stat.S_IWRITE:
            os.chmod(target, old_mode | stat.S_IWRITE)
    os.makedirs(os.path.dirname(target), exist_ok=True)
    with zf.open(info) as src, open(target, 'wb') as dst:
        shutil.copyfileobj(src, dst)
    if old_mode is not None and not old_mode & stat.S_IWRITE:
        os.chmod(target, old_mode)


def _temp_file(zf: zipfile.ZipFile, info: zipfile.ZipInfo) -> str:
    """Globals.GetTempFile + SaveFileFromZip."""
    fd, path = tempfile.mkstemp(prefix='py-PortaPack_', suffix='.tmp')
    os.close(fd)
    save_file_from_zip(zf, info, path)
    return path


def _read_text(zf: zipfile.ZipFile, info: zipfile.ZipInfo) -> str:
    """ReadTextFileFromZip (ReadAllText: UTF-8 con BOM, altrimenti ANSI)."""
    data = zf.read(info)
    for encoding in ('utf-8-sig', 'cp1252'):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode('latin-1')


def is_file_to_be_ignored(name: str) -> bool:
    """IsFileToBeIgnored (solo X-Software)."""
    base = ntpath.basename(name.replace('/', '\\')).lower()
    if base in (FILE_INI_DESCRIPTION, FILE_INI_PROPERTY):
        return False
    if base in IGNORED_FILES:
        return True
    return name.replace('/', '\\').lower().startswith('readme')


def _group(ini_path: str) -> tuple[str, str]:
    if not os.path.isfile(ini_path):
        return '', ''
    ini = IniFile(ini_path)
    return ini.key('Group', 'Category').strip(), ini.key('Group', 'Sub Category').strip()


# ----------------------------------------------------------------------
# Installazione
# ----------------------------------------------------------------------
def install(zip_path: str, layout: Layout, culture: str = '', progress=None) -> InstallResult:
    """XInstaller.Install: InvalidPackageError se lo zip non e' riconosciuto.

    progress(): chiamata a ogni elemento dello zip (EventArgsNext).
    """
    kind, _count = detect_package_type(zip_path)
    step = progress or (lambda: None)
    if kind == PackageType.PY_SOFTWARE:
        return install_py_software(zip_path, layout, step)
    if kind == PackageType.X_SOFTWARE:
        return install_x_software(zip_path, layout, culture, step)
    if kind == PackageType.PORTABLE_SOFTWARE:
        return install_packed_portable(zip_path, layout, step)
    if kind == PackageType.NATIVE_PORTABLE:
        return install_native_portable(zip_path, layout, step)
    raise InvalidPackageError(zip_path)


def install_py_software(zip_path: str, layout: Layout, step) -> InstallResult:
    drive_dir, data_dir = layout.drive_dir, layout.data_dir
    with zipfile.ZipFile(zip_path) as zf:
        infos = zf.infolist()
        launchers = sorted(entry_parts(i.filename)[0][:-4] for i in infos
                           if fnmatch.fnmatchcase(_norm(i.filename), 'py-*.ini'))
        readme_name = launchers[0] if launchers else os.path.splitext(
            os.path.basename(zip_path))[0]
        description, property_file = '', ''
        for info in infos:
            step()
            parts = entry_parts(info.filename)
            lower = _norm('/'.join(parts))
            if lower == 'readme/' + FILE_INI_DESCRIPTION:
                description = _read_text(zf, info)
                continue
            if lower == 'readme/' + FILE_INI_PROPERTY:
                property_file = _temp_file(zf, info)
                continue
            if len(parts) == 1 and not info.is_dir():
                target = os.path.join(drive_dir, parts[0])
            elif parts[0].lower() == 'readme':
                target = os.path.join(data_dir, 'ReadMe', readme_name, *parts[1:])
            else:
                target = os.path.join(data_dir, *parts)
            if info.is_dir():
                os.makedirs(target, exist_ok=True)
            else:
                save_file_from_zip(zf, info, target)
    ensure_launcher_cfg(drive_dir, PY_LAUNCHER_CFG)
    items = []
    for name in launchers:
        exe = os.path.join(drive_dir, name + '.exe')
        if not os.path.isfile(exe):
            continue
        category, sub = _group(os.path.join(drive_dir, name + '.ini'))
        items.append(InstalledItem(name, layout.absolute_to_relative(exe), description,
                                   category, sub))
    if not items:
        raise InvalidPackageError(zip_path)
    package = items[0].text if len(items) == 1 else os.path.splitext(
        os.path.basename(zip_path))[0]
    return InstallResult(package, PackageType.PY_SOFTWARE, items, property_file)


def install_x_software(zip_path: str, layout: Layout, culture: str, step) -> InstallResult:
    """InstallXSoftware."""
    drive_dir, data_dir = layout.drive_dir, layout.data_dir
    names: list[str] = []
    description, property_file = '', ''
    multi_language = False
    with zipfile.ZipFile(zip_path) as zf:
        for info in zf.infolist():
            step()
            if is_file_to_be_ignored(info.filename):
                continue
            parts = entry_parts(info.filename)
            directory, file_name = parts[:-1], parts[-1]
            if info.is_dir():
                directory, file_name = parts, ''
            if directory and '/'.join(directory).lower() != ENGLISH_USERS:
                os.makedirs(os.path.join(data_dir, *directory), exist_ok=True)
            if not file_name:
                continue
            lower = '/'.join(parts).lower()
            if lower == 'readme/' + FILE_INI_DESCRIPTION:
                description = _read_text(zf, info)
            elif lower == 'readme/' + FILE_INI_PROPERTY:
                property_file = _temp_file(zf, info)
            elif fnmatch.fnmatchcase(lower, ENGLISH_USERS + '/x-*.ini'):
                save_file_from_zip(zf, info, os.path.join(drive_dir, 'en', file_name))
                multi_language = True
            elif fnmatch.fnmatchcase(lower, 'x-*.ini') or fnmatch.fnmatchcase(lower, 'x-*.exe'):
                save_file_from_zip(zf, info, os.path.join(drive_dir, file_name))
                if lower.endswith('.ini'):
                    names.append(os.path.splitext(file_name)[0])
            else:
                save_file_from_zip(zf, info, os.path.join(data_dir, *parts))
    ensure_launcher_cfg(drive_dir, X_LAUNCHER_CFG)
    if multi_language:
        os.makedirs(os.path.join(drive_dir, 'it'), exist_ok=True)
        for name in names:
            english = os.path.join(drive_dir, 'en', name + '.ini')
            if os.path.isfile(english):
                shutil.copyfile(os.path.join(drive_dir, name + '.ini'),
                                os.path.join(drive_dir, 'it', name + '.ini'))
                if culture.lower() != 'it':
                    shutil.copyfile(english, os.path.join(drive_dir, name + '.ini'))
    items = []
    for name in names:
        category, sub = _group(os.path.join(drive_dir, name + '.ini'))
        link = layout.absolute_to_relative(os.path.join(drive_dir, name + '.exe'))
        items.append(InstalledItem(name, link, description, category, sub))
    if not items:
        raise InvalidPackageError(zip_path)
    package = items[0].text if len(items) == 1 else os.path.splitext(
        os.path.basename(zip_path))[0]
    return InstallResult(package, PackageType.X_SOFTWARE, items, property_file)


def install_packed_portable(zip_path: str, layout: Layout, step) -> InstallResult:
    """InstallPackedPortableSoftware."""
    data_dir = layout.data_dir
    name, link, description, property_file = 'dummy', '', '', ''
    with zipfile.ZipFile(zip_path) as zf:
        for info in zf.infolist():
            step()
            parts = entry_parts(info.filename)
            if info.is_dir():
                os.makedirs(os.path.join(data_dir, *parts), exist_ok=True)
                continue
            lower = '/'.join(parts).lower()
            if lower == 'readme/' + FILE_INI_DESCRIPTION:
                description = _read_text(zf, info)
            elif lower == 'readme/' + FILE_INI_PROPERTY:
                property_file = _temp_file(zf, info)
            else:
                target = os.path.join(data_dir, *parts)
                save_file_from_zip(zf, info, target)
                if parts[-1].lower() == FILE_INI_PORTABLE.lower():
                    ini = IniFile(target)
                    name = ini.key('Setup', 'AppName')
                    link = ini.key('FileToRun', 'PathToExe')
    if property_file:
        ini = IniFile(property_file)
        name = ini.key(MENU_DATA, 'Text')
        link = ini.key(MENU_DATA, 'Link')
    return InstallResult(name, PackageType.PORTABLE_SOFTWARE,
                         [InstalledItem(name, link, description)], property_file)


def native_name(zip_path: str) -> str:
    """Nome del programma dal nome dello zip, senza versione ("SumatraPDF-3.5.2" -> "SumatraPDF")."""
    stem = os.path.splitext(os.path.basename(zip_path))[0]
    return VERSION_RE.sub('', stem) or stem


def install_native_portable(zip_path: str, layout: Layout, step) -> InstallResult:
    """Portatile nativo (§8.10): lo zip va in Bin\\<Nome>\\."""
    name = native_name(zip_path)
    folder = os.path.join(layout.bin_dir, name)
    with zipfile.ZipFile(zip_path) as zf:
        infos = [i for i in zf.infolist() if i.filename.strip('/\\')]
        all_parts = [entry_parts(i.filename) for i in infos]
        tops = {p[0].lower() for p in all_parts}
        strip = len(tops) == 1 and any(len(p) > 1 for p in all_parts)
        for info, parts in zip(infos, all_parts):
            step()
            if strip:
                parts = parts[1:]
                if not parts:
                    continue
            target = os.path.join(folder, *parts)
            if info.is_dir():
                os.makedirs(target, exist_ok=True)
            else:
                save_file_from_zip(zf, info, target)
    exes = sorted(f for f in os.listdir(folder) if f.lower().endswith('.exe'))
    best = next((f for f in exes if f.lower().startswith(name.lower())), exes[0] if exes else '')
    link = layout.absolute_to_relative(os.path.join(folder, best)) if best else ''
    return InstallResult(name, PackageType.NATIVE_PORTABLE,
                         [InstalledItem(name, link)], '', folder)


# ----------------------------------------------------------------------
# DetectIfSamePackageExist, MenuItem.ReadFromIni
# ----------------------------------------------------------------------
def same_package_exists(zip_path: str, layout: Layout) -> bool:
    """DetectIfSamePackageExist: stessa [Version] Soft.Version dell'INI gia' installato."""
    with zipfile.ZipFile(zip_path) as zf:
        for info in zf.infolist():
            lower = _norm(info.filename)
            if not (fnmatch.fnmatchcase(lower, '*x-*.ini')
                    or ('/' not in lower and fnmatch.fnmatchcase(lower, 'py-*.ini'))):
                continue
            existing = os.path.join(layout.drive_dir, os.path.basename(lower))
            if not os.path.isfile(existing):
                return False
            temp = _temp_file(zf, info)
            try:
                new_version = IniFile(temp).key('Version', 'Soft.Version', '*')
            finally:
                os.remove(temp)
            return new_version == IniFile(existing).key('Version', 'Soft.Version', 'X')
    return False


def read_from_ini(item: MenuItem, file_name: str) -> None:
    """MenuItem.ReadFromIni ([MenuData] di wpp_property.ini)."""
    ini = IniFile(file_name)
    item.action_on_exe = ini.key_int(MENU_DATA, 'ActionOnExe', item.action_on_exe)
    item.as_admin = ini.key_bool(MENU_DATA, 'AsAdmin', item.as_admin)
    item.autorun_mode = ini.key_int(MENU_DATA, 'AutorunMode', item.autorun_mode)
    item.hide_software_menu = ini.key_bool(MENU_DATA, 'HideSoftwareMenu', item.hide_software_menu)
    item.hotkey = ini.key_bool(MENU_DATA, 'HotKey', item.hotkey)
    item.hotkey_code = ini.key_int(MENU_DATA, 'HotKeyCode', item.hotkey_code)
    item.hotkey_modifier = ini.key_int(MENU_DATA, 'HotKeyModifier', item.hotkey_modifier)
    item.is_not_on_mru = ini.key_bool(MENU_DATA, 'IsNotOnMRU', item.is_not_on_mru)
    item.link = ini.key(MENU_DATA, 'Link')
    item.parameters = ini.key(MENU_DATA, 'Parameters', item.parameters)
    item.send_to = ini.key_bool(MENU_DATA, 'SendTo', item.send_to)
    item.shortcut_desktop = ini.key_bool(MENU_DATA, 'ShortcutDesktop', item.shortcut_desktop)
    item.text = ini.key(MENU_DATA, 'Text', item.text)
    item.window_state = ini.key_int(MENU_DATA, 'WindowState', item.window_state)
    working_dir = ini.key(MENU_DATA, 'WorkingDir')
    if working_dir:                     # l'originale: solo se dentro la suite ed esistente
        item.working_dir = working_dir
