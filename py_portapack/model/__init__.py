# -*- coding: utf-8 -*-
# ------------------------------------------------------------------------------
#
#                       py-PortaPack - modello dati (fase M1)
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
#  Solo libreria standard, nessuna interfaccia grafica:
#    paths     cartelle py-PortaPack\ / winPenPack\, py-Drive\ / XDrive\  (Globals.vb)
#    inifile   file INI tramite le API di Windows                      (IniFile.vb)
#    options   opzioni del menu nell'INI                               (COptions.vb)
#    menu      categorie, voci, gruppi di programmi, separatori        (Data/Mnu)
#    menu_xml  lettura e scrittura del menu XML                        (DataProviderOldXML.vb)
#    backup    backup del menu                                         (DataProviderOldXML.vb)
#
# ------------------------------------------------------------------------------
"""Modello dati di py-PortaPack."""

from .backup import clear_backup, make_backup, make_daily_backup
from .inifile import IniFile
from .menu import (ActionOnExe, AutorunMode, HotKeyCode, HotKeyModifier, LeafType, LinkType,
                   MenuComponent, MenuGroupSoftware, MenuItem, MenuLeaf, MenuNode,
                   MenuSeparator, WindowState, get_link_type)
from .menu_xml import (MenuDocument, apply_legacy_settings, check_icons, load_menu,
                       menu_to_bytes, menu_to_text, parse_menu, save_menu)
from .options import Options
from .paths import Layout, detect_layout, initialize_environment, install_folder_icons

__all__ = [
    'ActionOnExe', 'AutorunMode', 'HotKeyCode', 'HotKeyModifier', 'IniFile', 'Layout',
    'LeafType', 'LinkType', 'MenuComponent', 'MenuDocument', 'MenuGroupSoftware', 'MenuItem',
    'MenuLeaf', 'MenuNode', 'MenuSeparator', 'Options', 'WindowState', 'apply_legacy_settings',
    'check_icons', 'clear_backup', 'detect_layout', 'get_link_type', 'initialize_environment', 'install_folder_icons',
    'load_menu', 'make_backup', 'make_daily_backup', 'menu_to_bytes', 'menu_to_text',
    'parse_menu', 'save_menu',
]
