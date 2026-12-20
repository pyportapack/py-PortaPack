# -*- coding: utf-8 -*-
# ------------------------------------------------------------------------------
#
#             py-PortaPack - crediti del launcher (X Credits)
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
#  Deriva da App/Forms/frmAboutAuthor.vb e da frmMain.ShowXCredits: la
#  finestra mostra i dati di [Version] dell'INI del launcher (Ini Author,
#  Ini Revision, Ini Rev.Author, Ini Date, Launcher, Soft.Version) e la
#  descrizione della voce. I testi vengono da [frmAboutAuthor].
#
#  Differenza voluta: la finestra e' modale (l'originale usava Show(parent),
#  non modale), cosi' non resta aperta dietro al menu nascosto nella tray.
#
# ------------------------------------------------------------------------------
"""XCreditsDialog: i crediti dell'INI di un launcher py-/X-."""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QFormLayout, QGroupBox,
                               QLabel, QVBoxLayout)

from ..model import item_info
from ..model.menu import MenuItem

FORM = 'frmAboutAuthor'


@dataclass
class XCredits:
    title: str
    author: str
    revision: str
    revision_author: str
    date: str
    launcher: str
    software_version: str
    description: str

    @classmethod
    def of(cls, item: MenuItem, current_dir: str) -> 'XCredits':
        """frmMain.ShowXCredits: i dati della voce."""
        return cls(item.text,
                   item_info.x_author(item, current_dir),
                   item_info.x_revision(item, current_dir),
                   item_info.x_revision_author(item, current_dir),
                   item_info.x_ini_date(item, current_dir),
                   item_info.x_launcher_version(item, current_dir),
                   item_info.software_version(item, current_dir),
                   (item.description or '').replace('\r\n', '').replace('\n', ''))


class XCreditsDialog(QDialog):
    """frmAboutAuthor."""

    def __init__(self, lang, credits: XCredits, parent=None):
        super().__init__(parent)
        self.setObjectName(FORM)
        t = lambda c, d: lang.text(FORM, c, d)          # noqa: E731
        self.setWindowTitle(f'{lang.title(FORM, "py-PortaPack Credits")} ({credits.title})')
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        box = QVBoxLayout(self)
        data = QGroupBox(credits.title)
        data.setObjectName('fraData')
        form = QFormLayout(data)
        self.values = {}
        for control, default, value in (
                ('lblOfAuthor', 'Author:', credits.author),
                ('lblOfRevision', 'Revision', credits.revision),
                ('lblOfRevAuthor', 'Rev. Author', credits.revision_author),
                ('lblOfDate', 'Date', credits.date),
                ('lblOfLauncher', 'Launcher', credits.launcher),
                ('lblOfSoftwareVersion', 'Software Version', credits.software_version)):
            label = QLabel(value)
            label.setObjectName(control.replace('lblOf', 'lbl'))
            label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            self.values[control] = label
            form.addRow(t(control, default), label)
        box.addWidget(data)
        self.lbl_description = QLabel(credits.description)
        self.lbl_description.setObjectName('lblDescription')
        self.lbl_description.setWordWrap(True)
        self.lbl_description.setVisible(bool(credits.description))
        box.addWidget(self.lbl_description)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok)
        ok = buttons.button(QDialogButtonBox.StandardButton.Ok)
        ok.setText(t('btnOk', '&OK'))
        buttons.accepted.connect(self.accept)
        box.addWidget(buttons)
