# -*- coding: utf-8 -*-
# ------------------------------------------------------------------------------
#
#        py-PortaPack - lista degli aggiornamenti disponibili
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
#  Deriva da App/Forms/frmUpgrades.vb. Una riga per aggiornamento: nome,
#  versione e revisione installate e nuove, collegamento (WppURL). Clic sul
#  nome: apre la pagina del pacchetto; doppio clic: collega o scollega la
#  voce all'indirizzo del pacchetto (upgrades.ini). Alla chiusura la data
#  dell'aggiornamento piu' recente va in LastGoodWebUpdate.
#  Semplificazioni: niente colonne Lingua e Nuovo, niente ricerca e menu
#  contestuale della griglia (Avvia, Proprieta'...): si usano dal menu.
#
# ------------------------------------------------------------------------------
"""frmUpgrades: la griglia degli aggiornamenti trovati."""

from __future__ import annotations

from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QLabel, QTableWidget,
                               QTableWidgetItem, QVBoxLayout)

from ..model import item_info
from ..shell import upgrades as upg

FORM = 'frmUpgrades'
COL_NAME, COL_CUR_VER, COL_CUR_REV, COL_NEW_VER, COL_NEW_REV, COL_LINKED = range(6)


class UpgradesDialog(QDialog):
    def __init__(self, ctx, lang, items: list[upg.Upgrade], icons=None, open_url=None,
                 parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.lang = lang
        self.items = items
        self.open_url = open_url or (lambda url: None)
        t = lambda c, d: lang.text(FORM, c, d)                       # noqa: E731
        h = lambda c, d: lang.text(FORM, c, d, 'HeaderText')         # noqa: E731
        self.setWindowTitle(lang.title(FORM, 'List Of Upgrades Available'))
        self.resize(720, 420)
        layout = QVBoxLayout(self)
        self.lbl_total = QLabel(f"{t('lblDesTotUpgrades', 'Upgrade availables')}: {len(items)}")
        layout.addWidget(self.lbl_total)
        self.grid = QTableWidget(len(items), 6)
        self.grid.setHorizontalHeaderLabels([
            'Software', h('Column3', 'Current Version'), h('Column4', 'Current Revision'),
            h('Column5', 'New Version'), h('Column6', 'New Revision'), 'Link'])
        self.grid.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.grid.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.grid.verticalHeader().setVisible(False)
        cur = ctx.layout.root_dir
        for row, up in enumerate(items):
            it = up.item
            name = QTableWidgetItem(it.text if it else up.name)
            if icons is not None and it is not None:
                name.setIcon(icons(it))
            name.setToolTip(it.description if it else '')
            values = [name,
                      QTableWidgetItem(item_info.software_version(it, cur) if it else ''),
                      QTableWidgetItem(item_info.x_revision(it, cur) if it else ''),
                      QTableWidgetItem(up.version), QTableWidgetItem(up.revision),
                      QTableWidgetItem('')]
            if up.pub_date:
                values[COL_NEW_VER].setToolTip(up.pub_date.strftime('%d/%m/%Y'))
            for col, cell in enumerate(values):
                self.grid.setItem(row, col, cell)
            self._refresh_link(row)
        self.grid.resizeColumnsToContents()
        self.grid.cellClicked.connect(self._clicked)
        self.grid.cellDoubleClicked.connect(self._double_clicked)
        layout.addWidget(self.grid, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.button(QDialogButtonBox.StandardButton.Close).setText(t('btnOK', 'Close'))
        buttons.rejected.connect(self.close)
        layout.addWidget(buttons)

    def _linked(self, up: upg.Upgrade) -> bool:
        if up.item is None:
            return False
        url = item_info.wpp_url(up.item, self.ctx.layout.root_dir, self.ctx.layout.upgrades_ini)
        return bool(url) and upg.url_id(url) == up.url_id

    def _refresh_link(self, row: int) -> None:
        self.grid.item(row, COL_LINKED).setText('\U0001F517' if self._linked(self.items[row])
                                                else '')

    def _clicked(self, row: int, col: int) -> None:
        """grdUpgrades_CellContentClick: la pagina del pacchetto."""
        if col == COL_NAME and self.items[row].link:
            self.open_url(self.items[row].link)

    def _double_clicked(self, row: int, _col: int) -> None:
        """grdUpgrades_CellDoubleClick: collega o scollega la voce all'indirizzo."""
        up = self.items[row]
        if up.item is None:
            return
        lay = self.ctx.layout
        value = '' if self._linked(up) else up.link
        item_info.set_wpp_url(up.item, lay.root_dir, lay.upgrades_ini, value)
        self._refresh_link(row)

    def done(self, result: int) -> None:      # frmUpgrades_FormClosing (Chiudi, Esc, X)
        dates = [u.pub_date for u in self.items if u.pub_date]
        if dates:
            self.ctx.options.last_good_web_update = max(dates)
        super().done(result)

