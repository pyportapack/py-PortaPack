# -*- coding: utf-8 -*-
# ------------------------------------------------------------------------------
#
#              py-PortaPack - cache delle icone dei programmi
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
#  Deriva da App/Controller/IconCacher.vb e Utility/IconExtractor.vb.
#
#  Le icone dei programmi vengono copiate in file numerati 0.ico, 1.ico...
#  (GetNextFileName) e il menu XML ne conserva il percorso relativo in
#  <PathCache>, cosi' l'albero si disegna senza rileggere ogni exe.
#
#  Differenze volute:
#   - cartella: <cartella dati>\py-PortaPack Icons\ (PIANO §8.11) invece di
#     Cache\winpenpack_launcher\; le icone ancora nella vecchia cache
#     restano valide e vengono pulite come le nuove;
#   - per gli eseguibili si copia l'icona intera (tutte le dimensioni, vedi
#     shell/iconextract.py); per gli altri file l'icona che mostra Windows,
#     in 16, 32 e 48 pixel (l'originale: solo 16x16);
#   - per i documenti l'originale cercava prima l'icona del programma
#     associato (associazioni del menu e CAFE): le associazioni sono
#     disabilitate (PIANO §8.7), quindi si usa subito l'icona di Windows.
#
# ------------------------------------------------------------------------------
"""IconCacher: estrae le icone nella cartella delle icone e pulisce quelle inutili."""

from __future__ import annotations

import ntpath
import os
import re

from PySide6.QtCore import QBuffer, QByteArray, QFileInfo, QIODevice, QSize
from PySide6.QtWidgets import QApplication, QFileIconProvider

from ..model.menu import MenuComponent, MenuItem, MenuNode
from ..model.paths import Layout, absolute_to_relative, relative_to_absolute
from ..model.vbcompat import net_get_extension
from ..shell.iconextract import exe_icon, ico_from_pngs

SHELL_SIZES = (16, 32, 48)
EXE_EXTENSIONS = ('.exe', '.dll')
_NUMBERED = re.compile(r'\d+\.ico', re.IGNORECASE)


class IconError(Exception):
    """ApplicationException dell'originale (MSG_FILE_NOT_EXIST, icona non estraibile)."""


def shell_icon(path: str) -> bytes | None:
    """L'icona che Windows mostra per un file, come .ico (serve una QApplication)."""
    if QApplication.instance() is None:
        return None
    icon = QFileIconProvider().icon(QFileInfo(path))
    if icon.isNull():
        return None
    images = []
    for size in SHELL_SIZES:
        pix = icon.pixmap(QSize(size, size))
        if pix.isNull():
            continue
        data = QByteArray()
        buf = QBuffer(data)
        buf.open(QIODevice.OpenModeFlag.WriteOnly)
        pix.toImage().save(buf, 'PNG')
        buf.close()
        images.append((pix.width(), pix.height(), bytes(data)))
    return ico_from_pngs(images) if images else None


def icon_bytes(path: str) -> bytes | None:
    """Utility.IconExtractor.ExtractIcon: l'icona di un file come .ico."""
    data = None
    if net_get_extension(path).lower() in EXE_EXTENSIONS:
        data = exe_icon(path)
    return data or shell_icon(path)


class IconCacher:
    """Controller.IconCacher."""

    def __init__(self, layout: Layout):
        self.layout = layout
        self.current_dir = layout.root_dir

    # --- percorsi ---------------------------------------------------------
    def absolute(self, path: str) -> str:
        try:
            return relative_to_absolute(path, self.current_dir)
        except ValueError:
            return path

    def relative(self, path: str) -> str:
        return absolute_to_relative(path, self.current_dir)

    def cache_dirs(self) -> tuple[str, ...]:
        """La cartella delle icone e la vecchia cache dell'originale."""
        return (self.layout.icons_dir, self.layout.cache_dir)

    def is_cached_icon(self, icon: str) -> bool:
        """IsCachedIcon: un .ico dentro una delle cartelle della cache."""
        if not icon or net_get_extension(icon).lower() != '.ico':
            return False
        folder = ntpath.dirname(self.absolute(icon)).rstrip('\\').casefold()
        return any(folder == d.rstrip('\\').casefold() for d in self.cache_dirs())

    def next_file_name(self) -> str:
        """GetNextFileName: il primo N.ico libero (percorso assoluto)."""
        n = 0
        while True:
            path = ntpath.join(self.layout.icons_dir, f'{n}.ico')
            if not os.path.exists(path):
                return path
            n += 1

    # --- estrazione ---------------------------------------------------------
    def write_icon(self, source: str, target: str) -> bool:
        """Scrive in target l'icona di source; False se non c'e' un'icona."""
        data = icon_bytes(source)
        if not data:
            return False
        os.makedirs(ntpath.dirname(target), exist_ok=True)
        with open(target, 'wb') as f:
            f.write(data)
        return True

    def extract_icon(self, comp: MenuComponent, path: str) -> bool:
        """ExtractIcon: nuova icona in cache per il componente."""
        target = self.next_file_name()
        if not self.write_icon(path, target):
            raise IconError(f'Unable to extract Icon from {path}')
        comp.icon_cache_path = self.relative(target)
        return True

    def rebuild_icon(self, source: str, cache: str) -> None:
        """RebuildIcon: ricrea un'icona sparita dalla cache con lo stesso nome."""
        if not source or source == cache:
            return
        source_abs = self.absolute(source)
        if not os.path.isfile(source_abs):
            return
        if net_get_extension(source_abs).lower() == '.ico':
            return
        try:
            self.write_icon(source_abs, self.absolute(cache))
        except OSError:
            pass

    def update_icon(self, comp: MenuComponent) -> bool:
        """UpdateIcon: dall'icona scelta, altrimenti dal link della voce.

        Solleva IconError se il file non esiste o non ha un'icona.
        """
        if comp.icon_source_path:
            source = self.absolute(comp.icon_source_path)
            if not os.path.isfile(source):
                raise IconError('MSG_FILE_NOT_EXIST')
            ext = net_get_extension(source).lower()
            if ext == '.exe':
                return self.extract_icon(comp, source)
            if ext == '.ico':
                comp.icon_cache_path = ''       # si usa direttamente il .ico
                return True
            raise IconError('Invalid file type')
        if not isinstance(comp, MenuItem):
            # FEDELTA': categoria senza icona scelta: l'originale fa il cast a
            # MenuItem e fallisce; qui si toglie solo la vecchia icona.
            comp.icon_cache_path = ''
            return True
        if not comp.link:
            return False
        link = comp.link_absolute(self.current_dir)
        if net_get_extension(comp.link).lower() == '.exe':
            if not os.path.isfile(link):
                raise IconError('MSG_FILE_NOT_EXIST')
            return self.extract_icon(comp, link)
        # TryToFindIcon: documenti, cartelle e indirizzi web usano l'icona di
        # Windows (le associazioni del menu sono disabilitate, PIANO §8.7).
        if os.path.exists(link):
            try:
                return self.extract_icon(comp, link)
            except IconError:
                return False
        return False

    def try_update_icon(self, comp: MenuComponent) -> bool:
        """UpdateIcon con gli errori ignorati, come fanno le finestre Proprieta'."""
        try:
            return self.update_icon(comp)
        except (IconError, OSError, ValueError):
            comp.icon_cache_path = ''
            return False

    # --- pulizia --------------------------------------------------------------
    def used_icons(self, root: MenuNode, tray_icon_path: str = '') -> set[str]:
        """Le icone della cache usate dal menu (e dalla tray), in percorso assoluto."""
        used: set[str] = set()
        candidates = [tray_icon_path]
        for comp in root.walk():
            candidates += [comp.icon_source_path, comp.icon_cache_path]
        for icon in candidates:
            if self.is_cached_icon(icon):
                used.add(self.absolute(icon).casefold())
        return used

    def clear_unused_icons(self, root: MenuNode, tray_icon_path: str = '') -> list[str]:
        """ClearUnusedIcons: cancella le icone numerate della cache non usate.

        Restituisce i file cancellati. Nella cartella delle icone tocca solo i
        file N.ico creati dal menu.
        """
        used = self.used_icons(root, tray_icon_path)
        removed = []
        for folder in self.cache_dirs():
            try:
                names = os.listdir(folder)
            except OSError:
                continue
            for name in names:
                if not name.lower().endswith('.ico'):
                    continue
                if folder == self.layout.icons_dir and not _NUMBERED.fullmatch(name):
                    continue
                path = ntpath.join(folder, name)
                if path.casefold() in used:
                    continue
                try:
                    os.remove(path)
                    removed.append(path)
                except OSError:
                    pass
        return removed
