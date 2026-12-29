# -*- coding: utf-8 -*-
# ------------------------------------------------------------------------------
#
#        py-PortaPack - informazioni del programma lette dagli INI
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
#  Deriva da App/Data/Mnu/MenuItem.vb: SoftwareVersion, OfficialWebSite,
#  WppURL, GetExternalParameter(FromINI), SetExternalParameter(ToINI).
#
#  Queste proprieta' non stanno nel menu XML ma nell'INI del programma:
#  [Version] di py-<Nome>.ini / X-<Nome>.ini per i launcher, oppure
#  wppConfig.ini accanto all'exe per gli altri programmi. La pagina di
#  download (Wpp URL) dei launcher sta invece in upgrades.ini, sezione
#  <nome del launcher>.
#
# ------------------------------------------------------------------------------
"""Versione, sito ufficiale e pagina di download di una voce (dagli INI)."""

from __future__ import annotations

import ntpath
import os

from .inifile import IniFile
from .menu import LinkType, MenuItem
from .paths import relative_to_absolute

SECTION_VERSION = 'Version'
KEY_SOFT_VERSION = 'Soft.Version'
KEY_WEB = 'Web'
KEY_WPP_URL = 'Wpp URL'


def _get(item: MenuItem, current_dir: str, file_name: str, section: str, key: str) -> str:
    """GetExternalParameterFromINI: vuoto se la voce non ha un link."""
    if not item.link_absolute(current_dir):
        return ''
    try:
        return IniFile(file_name).key(section, key)
    except OSError:
        return ''


def _set(item: MenuItem, current_dir: str, file_name: str, section: str, key: str,
         value: str, drive_dir: str = '', shit_mode: bool = False) -> None:
    """SetExternalParameterToINI: scrive solo se l'exe esiste.

    Con ShitMode e un launcher aggiorna anche le copie in <drive>\\EN\\ e
    <drive>\\IT\\, se ci sono.
    """
    link = item.link_absolute(current_dir)
    if not link or not os.path.isfile(link):
        return
    IniFile(file_name).set_key(section, key, value)
    if shit_mode and drive_dir and item.is_launcher_software(current_dir):
        for lang in ('EN', 'IT'):
            copy = ntpath.join(drive_dir, lang, ntpath.basename(file_name))
            if os.path.isfile(copy):
                IniFile(copy).set_key(section, key, value)


def _launcher_name(item: MenuItem, current_dir: str) -> str:
    """Path.GetFileNameWithoutExtension(LinkAbsolute)."""
    base = ntpath.basename(item.link_absolute(current_dir))
    return base.rsplit('.', 1)[0] if '.' in base else base


def software_version(item: MenuItem, current_dir: str) -> str:
    return _get(item, current_dir, item.config_file_name(current_dir),
                SECTION_VERSION, KEY_SOFT_VERSION)


def set_software_version(item: MenuItem, current_dir: str, value: str, **kw) -> None:
    if item.link_type(current_dir) == LinkType.EXECUTABLE:
        _set(item, current_dir, item.config_file_name(current_dir),
             SECTION_VERSION, KEY_SOFT_VERSION, value, **kw)


def official_web_site(item: MenuItem, current_dir: str) -> str:
    return _get(item, current_dir, item.config_file_name(current_dir),
                SECTION_VERSION, KEY_WEB)


def set_official_web_site(item: MenuItem, current_dir: str, value: str, **kw) -> None:
    if item.link_type(current_dir) == LinkType.EXECUTABLE:
        _set(item, current_dir, item.config_file_name(current_dir),
             SECTION_VERSION, KEY_WEB, value, **kw)


def wpp_url(item: MenuItem, current_dir: str, upgrades_ini: str) -> str:
    """WppURL: da upgrades.ini per i launcher, altrimenti da [Version]."""
    if item.is_launcher_software(current_dir):
        return _get(item, current_dir, upgrades_ini,
                    _launcher_name(item, current_dir), KEY_WPP_URL)
    return _get(item, current_dir, item.config_file_name(current_dir),
                SECTION_VERSION, KEY_WPP_URL)


def set_wpp_url(item: MenuItem, current_dir: str, upgrades_ini: str, value: str,
                **kw) -> None:
    if item.link_type(current_dir) != LinkType.EXECUTABLE:
        return
    if item.is_launcher_software(current_dir):
        _set(item, current_dir, upgrades_ini, _launcher_name(item, current_dir),
             KEY_WPP_URL, value, **kw)
    else:
        _set(item, current_dir, item.config_file_name(current_dir),
             SECTION_VERSION, KEY_WPP_URL, value, **kw)


# ------------------------------------------------------------------------------
# Dati del launcher (MenuItem.XAuthor ... XWriteLog, XFiles, XRealExePath).
# Valgono solo per i launcher (py-*.exe in py-Drive\, X-*.exe in XDrive\):
# per le altre voci sono vuoti, come nell'originale.
# ------------------------------------------------------------------------------
SECTION_OPTIONS = 'Options'
SECTION_SETUP = 'Setup'
SECTION_FILE_TO_RUN = 'FileToRun'


def _launcher_get(item: MenuItem, current_dir: str, section: str, key: str,
                  default: str = '') -> str:
    if not item.is_launcher_software(current_dir):
        return ''
    value = _get(item, current_dir, item.config_file_name(current_dir), section, key)
    return value if value else default


def x_author(item: MenuItem, current_dir: str) -> str:
    return _launcher_get(item, current_dir, SECTION_VERSION, 'Ini Author')


def x_revision(item: MenuItem, current_dir: str) -> str:
    return _launcher_get(item, current_dir, SECTION_VERSION, 'Ini Revision')


def x_revision_author(item: MenuItem, current_dir: str) -> str:
    return _launcher_get(item, current_dir, SECTION_VERSION, 'Ini Rev.Author')


def x_ini_date(item: MenuItem, current_dir: str) -> str:
    return _launcher_get(item, current_dir, SECTION_VERSION, 'Ini Date')


def x_launcher_version(item: MenuItem, current_dir: str) -> str:
    return _launcher_get(item, current_dir, SECTION_VERSION, 'Launcher')


def x_system(item: MenuItem, current_dir: str) -> str:
    """[Version] System: "64-bit" o vuoto."""
    return _launcher_get(item, current_dir, SECTION_VERSION, 'System')


def x_app_name(item: MenuItem, current_dir: str) -> str:
    """XFiles.AppName: [Setup] AppName dell'INI del launcher."""
    return _launcher_get(item, current_dir, SECTION_SETUP, 'AppName')


def x_write_log(item: MenuItem, current_dir: str) -> bool:
    return _launcher_get(item, current_dir, SECTION_OPTIONS, 'WriteLog',
                         'false').lower() == 'true'


def set_x_write_log(item: MenuItem, current_dir: str, value: bool) -> None:
    """XWriteLog: scrive [Options] WriteLog solo se l'INI del launcher esiste."""
    if not item.is_launcher_software(current_dir):
        return
    ini = item.config_file_name(current_dir)
    if os.path.isfile(ini):
        IniFile(ini).set_key(SECTION_OPTIONS, 'WriteLog', 'true' if value else 'false')


def x_log_file(item: MenuItem, current_dir: str) -> str:
    """tsmEditXLog: lo stesso nome dell'INI con estensione .log."""
    ini = item.config_file_name(current_dir)
    return ini.rsplit('.', 1)[0] + '.log'


def x_real_exe_path(item: MenuItem, current_dir: str, bin_dir: str, lib_dir: str) -> str:
    """MenuItem.XRealExePath: [FileToRun] PathToExe con $Bin$, $Lib$ e le chiavi
    di [Setup] sostituite (senza distinguere maiuscole e minuscole, come
    l'originale che porta tutto in minuscolo; qui si conservano le maiuscole).

    Vuoto se la voce non e' un launcher o l'INI non c'e'.
    """
    if not item.is_launcher_software(current_dir):
        return ''
    ini_name = item.config_file_name(current_dir)
    if not os.path.isfile(ini_name):
        return ''
    ini = IniFile(ini_name)
    path = ini.key(SECTION_FILE_TO_RUN, 'PathToExe')
    if not path:
        return ''
    repl = {'$bin$': bin_dir.rstrip('\\'), '$lib$': lib_dir.rstrip('\\')}
    for key in ini.get_keys(SECTION_SETUP):
        repl.setdefault('$' + key.lower() + '$', ini.key(SECTION_SETUP, key))
    low = path.lower()
    out, i = [], 0
    while i < len(path):
        for macro, value in repl.items():
            if low.startswith(macro, i):
                out.append(value)
                i += len(macro)
                break
        else:
            out.append(path[i])
            i += 1
    return relative_to_absolute(''.join(out), current_dir)
