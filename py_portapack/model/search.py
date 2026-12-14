# -*- coding: utf-8 -*-
# ------------------------------------------------------------------------------
#
#                   py-PortaPack - ricerca nelle voci del menu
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
#  Deriva da App/Forms/frmMain/TabSearchController.vb (EntryOnLeaf):
#  cerca il testo, senza distinguere le maiuscole, nel titolo della voce e,
#  con la ricerca estesa, anche nella descrizione. Trova solo le voci
#  (non i gruppi di programmi ne' le categorie); la categoria e' quella che
#  contiene direttamente la voce (per le voci in radice il nome della radice).
#
# ------------------------------------------------------------------------------
"""search_items: la ricerca della scheda Cerca."""

from __future__ import annotations

from .menu import LeafType, MenuItem, MenuLeaf, MenuNode


def search_items(root: MenuNode, text: str, extended: bool = False) -> list[tuple[MenuItem, str]]:
    """(voce, categoria) delle voci che contengono text."""
    needle = text.lower()
    found: list[tuple[MenuItem, str]] = []

    def visit(node: MenuNode) -> None:
        for comp in node.children:
            if isinstance(comp, MenuNode):
                visit(comp)
            elif isinstance(comp, MenuLeaf) and comp.leaf_type != LeafType.SEPARATOR:
                hay = comp.text.lower()
                if extended:
                    hay += ' ' + comp.description.lower()
                if needle in hay and isinstance(comp, MenuItem):
                    found.append((comp, node.text))

    visit(root)
    return found
