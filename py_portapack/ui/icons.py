# -*- coding: utf-8 -*-
# ------------------------------------------------------------------------------
#
#                   py-PortaPack - icone delle voci del menu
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
#  Deriva da NotifyIconController.GetBitMap e Globals.DefaultIcon: se la voce
#  ha un'icona (cache o scelta dall'utente) si usa quella, altrimenti
#  un'icona per tipo (categoria, cartella, indirizzo web, documento,
#  programma, gruppo).
#  Differenza provvisoria: l'originale estrae le icone dai programmi e le
#  tiene in Cache\ (IconCacher); finche' non arriva py-IconExtract si usa
#  l'icona che Windows mostra per il file (QFileIconProvider).
#
# ------------------------------------------------------------------------------
"""Icone dei componenti del menu."""

from __future__ import annotations

import os

from PySide6.QtCore import QFileInfo
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QFileIconProvider, QStyle

from ..model.menu import LeafType, LinkType, MenuComponent, MenuItem, MenuLeaf, MenuNode
from ..model.options import pack_icon_file
from ..model.paths import relative_to_absolute

RESOURCES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                         'resources')


# Icone alternative: nell'exe in resources\FolderIcons (build.bat), dai
# sorgenti nella cartella alternative-icons del repository.
FOLDER_ICON_DIRS = (os.path.join(RESOURCES, 'FolderIcons'),
                    os.path.join(os.path.dirname(os.path.dirname(RESOURCES)), 'alternative-icons'))


def pack_icon_path(pack_name: str) -> str:
    """Percorso dell'icona del pack; vuoto senza pack o se il file manca."""
    name = pack_icon_file(pack_name)
    if name:
        for folder in FOLDER_ICON_DIRS:
            path = os.path.join(folder, name)
            if os.path.isfile(path):
                return path
    return ''


def app_icon(pack_name: str = '') -> QIcon:
    """Icona del programma (azzurro_py-PortaPack, copia di icon\\default del repository).

    2.0.1: in un pack l'icona del pack, per distinguere quale pack si usa."""
    path = pack_icon_path(pack_name)
    if path:
        icon = QIcon(path)
        if not icon.isNull():
            return icon
    return QIcon(os.path.join(RESOURCES, 'default.ico'))


class IconProvider:
    """Icone per i componenti, con una piccola cache per percorso."""

    def __init__(self, current_dir: str):
        self.current_dir = current_dir
        self._files = QFileIconProvider()
        self._cache: dict[str, QIcon] = {}

    def _std(self, which) -> QIcon:
        return QApplication.style().standardIcon(which)

    def _file_icon(self, path: str) -> QIcon | None:
        if path in self._cache:
            return self._cache[path]
        icon = None
        if os.path.exists(path):
            icon = self._files.icon(QFileInfo(path))
            if icon.isNull():
                icon = None
        self._cache[path] = icon
        return icon

    def forget(self, comp: MenuComponent) -> None:
        """Dimentica l'icona del componente (dopo che la cache e' cambiata)."""
        own = self._own_path(comp)
        if own:
            self._cache.pop(own, None)

    def _own_path(self, comp: MenuComponent) -> str:
        """MenuComponent.IconPath in percorso assoluto (la cache e' relativa)."""
        own = comp.icon_path(self.current_dir)
        if own:
            try:
                own = relative_to_absolute(own, self.current_dir)
            except ValueError:
                return ''
        return own

    def icon(self, comp: MenuComponent) -> QIcon:
        own = self._own_path(comp)
        if own and os.path.isfile(own):
            got = self._cache.get(own)
            if got is None:
                got = QIcon(own)
                if got.isNull() or not got.availableSizes():
                    # un .exe scelto come icona: l'icona che mostra Windows
                    got = self._files.icon(QFileInfo(own))
                self._cache[own] = got
            if not got.isNull():
                return got
        if isinstance(comp, MenuNode):
            return self._std(QStyle.StandardPixmap.SP_DirIcon)
        if isinstance(comp, MenuItem):
            kind = comp.link_type(self.current_dir)
            if kind == LinkType.URL:
                return self._std(QStyle.StandardPixmap.SP_DriveNetIcon)
            if kind == LinkType.FOLDER:
                return self._std(QStyle.StandardPixmap.SP_DirLinkIcon)
            icon = self._file_icon(comp.link_absolute(self.current_dir))
            if icon is not None:
                return icon
            if kind == LinkType.DOCUMENT:
                return self._std(QStyle.StandardPixmap.SP_FileIcon)
            return self._std(QStyle.StandardPixmap.SP_DesktopIcon)
        if isinstance(comp, MenuLeaf) and comp.leaf_type == LeafType.GROUP:
            return self._std(QStyle.StandardPixmap.SP_FileDialogListView)
        return self._std(QStyle.StandardPixmap.SP_FileIcon)
