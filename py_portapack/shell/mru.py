# -*- coding: utf-8 -*-
# ------------------------------------------------------------------------------
#
#              py-PortaPack - programmi usati di recente (MRU)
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
#  Deriva da App/Forms/frmMain/NotifyIconController.vb: MRUQueue, loadMRU,
#  MRURefreshSettings. La coda tiene il piu' recente in fondo; nell'INI
#  ([MRU] MRUItem0, MRUItem1...) MRUItem0 e' il piu' recente. Le voci si
#  ritrovano per titolo: la prima voce del menu con quel titolo (separatori
#  esclusi); i titoli che non esistono piu' si scartano.
#
# ------------------------------------------------------------------------------
"""MruQueue: elenco dei programmi recenti, salvato nell'INI per titolo."""

from __future__ import annotations

from typing import Callable

from ..model.menu import LeafType, MenuLeaf, MenuNode
from ..model.options import Options


class MruQueue:
    """MRUQueue: al massimo max_size voci, la piu' recente in fondo."""

    def __init__(self, max_size: int, changed: Callable[[], None] | None = None):
        self._items: list[MenuLeaf] = []
        self._max = max_size
        self.changed = changed or (lambda: None)

    # --- lettura ------------------------------------------------------
    def __len__(self) -> int:
        return len(self._items)

    def __contains__(self, leaf) -> bool:
        return any(i is leaf for i in self._items)

    def oldest_first(self) -> list[MenuLeaf]:
        return list(self._items)

    def newest_first(self) -> list[MenuLeaf]:
        """Ordine in cui l'originale mostra i recenti nel menu della tray."""
        return list(reversed(self._items))

    # --- modifica -----------------------------------------------------
    @property
    def max_size(self) -> int:
        return self._max

    @max_size.setter
    def max_size(self, value: int) -> None:
        if value != self._max:
            self._max = value
            self._trim()
            self.changed()

    def _simple_add(self, leaf: MenuLeaf) -> None:
        self._remove(leaf)
        self._items.append(leaf)

    def _remove(self, leaf: MenuLeaf) -> None:
        for n, i in enumerate(self._items):
            if i is leaf:
                del self._items[n]
                return

    def _trim(self) -> None:
        while len(self._items) > self._max:
            del self._items[0]

    def add(self, leaf: MenuLeaf) -> None:
        self._simple_add(leaf)
        self._trim()
        self.changed()

    def add_range(self, leaves: list[MenuLeaf]) -> None:
        for leaf in leaves:
            self._simple_add(leaf)
        self._trim()
        self.changed()

    def remove(self, leaf: MenuLeaf) -> None:
        self._remove(leaf)
        self.changed()

    def clear(self) -> None:
        self._items.clear()
        self.changed()

    # --- INI ------------------------------------------------------------
    def load(self, root: MenuNode, options: Options) -> None:
        """loadMRU: titoli dall'INI, dal piu' vecchio al piu' recente."""
        by_title: dict[str, MenuLeaf] = {}
        for comp in root.walk():
            if isinstance(comp, MenuLeaf) and comp.leaf_type != LeafType.SEPARATOR:
                by_title.setdefault(comp.text, comp)
        found = [by_title[t] for _key, t in reversed(options.get_mru()) if t in by_title]
        if found:
            self.add_range(found)

    def save(self, options: Options) -> None:
        """MRURefreshSettings."""
        options.set_mru_titles([leaf.text for leaf in self.newest_first()])
