# -*- coding: utf-8 -*-
# ------------------------------------------------------------------------------
#
#              py-PortaPack - albero del menu (categorie, voci, gruppi)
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
#  Deriva da App/Data/Mnu/*.vb: MenuEnums, MenuComponent, MenuNode, MenuLeaf,
#  MenuItem, MenuGroupSoftware, MenuSeparator.
#
#  Solo dati: niente icone caricate (Icon), niente notifiche di modifica
#  (NotifyPropertyChangedBase), niente lettura dei file INI dei programmi
#  (SoftwareVersion, WppURL...). Arriveranno con l'interfaccia (M2) e con
#  l'installazione dei pacchetti (M5). Le proprieta' che nell'originale
#  dipendono dal disco (LinkType, LinkAbsolute, IsXSoftware) qui sono metodi
#  che ricevono la cartella dell'exe (Globals.CurrentDir).
#
# ------------------------------------------------------------------------------
"""Classi del menu (App/Data/Mnu)."""

from __future__ import annotations

import itertools
import ntpath
import os
from enum import IntEnum

from .paths import FILE_INI_PORTABLE, is_launcher_path, launcher_ini, relative_to_absolute
from .vbcompat import is_valid_uri, net_get_extension


# ------------------------------------------------------------------------------
# MenuEnums.vb (e System.Windows.Forms.FormWindowState)
# ------------------------------------------------------------------------------
# Nell'XML i valori sono scritti come numeri. Come in .NET un enum puo'
# contenere anche un numero fuori elenco: per questo i campi del modello sono
# int e queste classi servono solo a dare un nome ai valori.

class AutorunMode(IntEnum):
    NEVER = 0
    ON_STARTUP_ALWAYS = 1
    IF_NO_INSTANCES = 2
    ON_SHUTDOWN = 3


class HotKeyModifier(IntEnum):
    ALT = 0
    CTRL = 1
    SHIFT = 2
    CTRL_ALT = 3            # "CtrkAlt" nell'originale
    SHIFT_ALT = 4
    SHIFT_CTRL = 5
    SHIFT_CTRL_ALT = 6


# MenuHotKeyCode: KEY_A..KEY_Z = 0..25, F1..F12 = 26..37.
HotKeyCode = IntEnum('HotKeyCode',
                     [(f'KEY_{chr(65 + i)}', i) for i in range(26)]
                     + [(f'F{i}', 25 + i) for i in range(1, 13)])


class ActionOnExe(IntEnum):
    PRE_DEFINED = 0
    EXECUTE_FILE = 1
    EXECUTE_AND_HIDE_WPP = 2
    EXECUTE_AND_CLOSE_WPP = 3


class WindowState(IntEnum):
    """System.Windows.Forms.FormWindowState."""
    NORMAL = 0
    MINIMIZED = 1
    MAXIMIZED = 2


class LinkType(IntEnum):
    NONE = 0
    EXECUTABLE = 1
    FOLDER = 2
    URL = 3
    DOCUMENT = 4


class LeafType(IntEnum):
    SEPARATOR = 0
    ITEM = 1
    GROUP = 2


def get_link_type(link: str, current_dir: str) -> LinkType:
    """MenuLeaf.GetLinkType (+ il controllo iniziale di MenuItem.Link).

    Dipende dal disco: una cartella esistente e' FOLDER, un nome senza
    estensione e' DOCUMENT se il file esiste, altrimenti FOLDER.
    """
    if not relative_to_absolute(link, current_dir):
        return LinkType.NONE
    if is_valid_uri(link):
        return LinkType.URL
    absolute = relative_to_absolute(link, current_dir)
    if os.path.isdir(absolute):
        return LinkType.FOLDER
    ext = net_get_extension(link).lower()
    if ext:
        # FEDELTA': l'originale usa ".exe;.com;.bat".Contains(ext), quindi
        # anche ".e", ".co", ".ba"... valgono come eseguibili.
        if ext in '.exe;.com;.bat':
            return LinkType.EXECUTABLE
        return LinkType.DOCUMENT
    if os.path.isfile(absolute):
        return LinkType.DOCUMENT
    return LinkType.FOLDER


# ------------------------------------------------------------------------------
# MenuComponent.vb
# ------------------------------------------------------------------------------

_key_counter = itertools.count(1)


def _new_key() -> str:
    """MenuComponent.Keys.NewKey: "K_1", "K_2"... unico nel processo."""
    return f'K_{next(_key_counter)}'


class MenuComponent:
    """Base comune: testo, descrizione e icona."""

    def __init__(self, text: str = ''):
        self.text = text
        self.description = ''
        self.icon_cache_path = ''       # <PathCache>: icona estratta nella cache
        self.icon_source_path = ''      # <icon>: icona scelta dall'utente
        self.key = _new_key()

    def icon_path(self, current_dir: str) -> str:
        """MenuComponent.IconPath: prima la cache, poi l'icona scelta (assoluta)."""
        if self.icon_cache_path:
            return self.icon_cache_path
        if self.icon_source_path:
            return relative_to_absolute(self.icon_source_path, current_dir)
        return ''

    def explore(self, depth: int, explorer) -> None:     # pragma: no cover
        raise NotImplementedError


# ------------------------------------------------------------------------------
# MenuNode.vb (categoria, <files>)
# ------------------------------------------------------------------------------

class MenuNode(MenuComponent):
    """Categoria: contiene altre categorie, voci, gruppi e separatori."""

    def __init__(self, text: str = ''):
        super().__init__(text)
        self.children: list[MenuComponent] = []

    def add(self, item: MenuComponent) -> None:
        if item is self:
            raise ValueError('Unable to add the same instance')
        self.children.append(item)

    def remove(self, item: MenuComponent) -> None:
        self.children.remove(item)

    def child_clear(self) -> None:
        self.children.clear()

    def clone(self) -> MenuNode:
        """MenuNode.Clone. FEDELTA': la lista dei figli e' condivisa, non copiata."""
        node = MenuNode(self.text)
        node.description = self.description
        node.icon_cache_path = self.icon_cache_path
        node.icon_source_path = self.icon_source_path
        node.key = self.key
        node.children = self.children
        return node

    def copy_from(self, other: MenuNode) -> None:
        """MenuNode.Copy (i figli restano condivisi, come nell'originale)."""
        self.text = other.text
        self.description = other.description
        self.icon_cache_path = other.icon_cache_path
        self.icon_source_path = other.icon_source_path
        self.key = other.key
        self.children = other.children

    def explore(self, depth: int, explorer) -> None:
        explorer.entry_on_node(depth, self)
        for child in self.children:
            child.explore(depth + 1, explorer)
        explorer.exit_on_node(depth, self)

    def walk(self):
        """Tutti i discendenti, in ordine (comodita' per la GUI e i test)."""
        for child in self.children:
            yield child
            if isinstance(child, MenuNode):
                yield from child.walk()


# ------------------------------------------------------------------------------
# MenuLeaf.vb
# ------------------------------------------------------------------------------

class MenuLeaf(MenuComponent):
    """Base delle foglie: voce, gruppo di programmi, separatore."""

    leaf_type: LeafType = LeafType.ITEM

    def __init__(self, text: str = ''):
        super().__init__(text)
        self.autorun_mode = int(AutorunMode.NEVER)
        self.action_on_exe = int(ActionOnExe.PRE_DEFINED)
        self.window_state = int(WindowState.NORMAL)
        self.hide_software_menu = False
        self.is_not_on_mru = False
        self.as_admin = False

    def explore(self, depth: int, explorer) -> None:
        explorer.entry_on_leaf(depth, self)

    def _copy_leaf_to(self, other: MenuLeaf) -> None:
        other.description = self.description
        other.icon_cache_path = self.icon_cache_path
        other.icon_source_path = self.icon_source_path
        other.key = self.key
        other.autorun_mode = self.autorun_mode
        other.action_on_exe = self.action_on_exe
        other.window_state = self.window_state
        other.hide_software_menu = self.hide_software_menu
        other.is_not_on_mru = self.is_not_on_mru
        other.as_admin = self.as_admin


# ------------------------------------------------------------------------------
# MenuItem.vb (voce, <file>)
# ------------------------------------------------------------------------------

class MenuItem(MenuLeaf):
    """Voce del menu: programma, documento, cartella o indirizzo web."""

    leaf_type = LeafType.ITEM

    def __init__(self, text: str = ''):
        super().__init__(text)
        self.link = ''                  # <path>
        self.parameters = ''
        self.working_dir = ''
        self.shortcut_desktop = False
        self.hotkey = False
        self.hotkey_modifier = int(HotKeyModifier.ALT)
        self.hotkey_code = int(HotKeyCode.KEY_A)
        self.send_to = False
        self.ignore_upgrades_alert = False
        self.associations_priority = False

    def link_absolute(self, current_dir: str) -> str:
        return relative_to_absolute(self.link, current_dir)

    def working_dir_absolute(self, current_dir: str) -> str:
        return relative_to_absolute(self.working_dir, current_dir)

    def link_type(self, current_dir: str) -> LinkType:
        return get_link_type(self.link, current_dir)

    def is_launcher_software(self, current_dir: str) -> bool:
        """MenuItem.IsXSoftware, esteso ai launcher py-* e alla cartella py-Drive."""
        return (self.link_type(current_dir) == LinkType.EXECUTABLE
                and is_launcher_path(self.link_absolute(current_dir)))

    def config_file_name(self, current_dir: str) -> str:
        """MenuItem.ConfigFileName: INI del launcher, oppure wppConfig.ini accanto all'exe."""
        link = self.link_absolute(current_dir)
        if self.is_launcher_software(current_dir):
            return launcher_ini(link)
        return ntpath.dirname(link) + '\\' + FILE_INI_PORTABLE

    def clone(self) -> MenuItem:
        item = MenuItem(self.text)
        self._copy_leaf_to(item)
        for name in ('link', 'parameters', 'working_dir', 'shortcut_desktop', 'hotkey',
                     'hotkey_modifier', 'hotkey_code', 'send_to', 'ignore_upgrades_alert',
                     'associations_priority'):
            setattr(item, name, getattr(self, name))
        return item

    def copy_from(self, other: MenuItem) -> None:
        """MenuItem.Copy: riporta nella voce del menu i dati modificati nella copia.

        Versione e sito web stanno nell'INI del programma e la finestra li
        scrive gia' li' (vedi item_info): qui non serve ricopiarli.
        """
        self.text = other.text
        other._copy_leaf_to(self)
        for name in ('link', 'parameters', 'working_dir', 'shortcut_desktop', 'hotkey',
                     'hotkey_modifier', 'hotkey_code', 'send_to', 'ignore_upgrades_alert',
                     'associations_priority'):
            setattr(self, name, getattr(other, name))


# ------------------------------------------------------------------------------
# MenuGroupSoftware.vb (gruppo di programmi, <GroupSoftware>)
# ------------------------------------------------------------------------------

class MenuGroupSoftware(MenuLeaf):
    """Gruppo di programmi avviati insieme."""

    leaf_type = LeafType.GROUP

    def __init__(self, text: str = ''):
        super().__init__(text)
        self.links: list[str] = []      # <path0>, <path1>...

    def clone(self) -> MenuGroupSoftware:
        group = MenuGroupSoftware(self.text)
        self._copy_leaf_to(group)
        group.links = list(self.links)
        return group

    def copy_from(self, other: MenuGroupSoftware) -> None:
        """MenuGroupSoftware.Copy."""
        self.text = other.text
        other._copy_leaf_to(self)
        self.links = list(other.links)


# ------------------------------------------------------------------------------
# MenuSeparator.vb
# ------------------------------------------------------------------------------

class MenuSeparator(MenuLeaf):
    leaf_type = LeafType.SEPARATOR

    def clone(self) -> MenuSeparator:
        return MenuSeparator()
