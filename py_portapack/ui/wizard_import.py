# -*- coding: utf-8 -*-
# ------------------------------------------------------------------------------
#
#        py-PortaPack - procedura guidata dei programmi portatili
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
#  Deriva da App/Forms/frmWizardImportApp.vb e da frmMain.InstallPortable.
#  Un .exe o un .bat trascinato (o scelto con "Installa software") fuori da
#  Bin\ si copia o si sposta in Bin\<cartella>: tutta la sua cartella (dopo
#  MSG_WARNING_COPY_FOLDER) o solo il file; poi diventa una voce del menu e,
#  a richiesta, si creano Documents\<cartella> e Downloads\<cartella>.
#  "Sposta" e' disattivato se il file e' gia' sotto una cartella Bin.
#
# ------------------------------------------------------------------------------
"""frmWizardImportApp: copia o sposta un portatile in Bin\\ e ne fa una voce."""

from __future__ import annotations

import ntpath
import os
import shutil
from dataclasses import dataclass

from PySide6.QtWidgets import (QCheckBox, QDialog, QDialogButtonBox, QFormLayout, QGroupBox,
                               QHBoxLayout, QLineEdit, QRadioButton, QVBoxLayout)

FORM = 'frmWizardImportApp'
_BAD_CHARS = '<>:"/\\|?*'


@dataclass
class ImportChoice:
    """Le scelte della procedura guidata."""
    file_name: str
    folder_name: str
    app_name: str
    move: bool = False
    only_selected_file: bool = False
    create_documents: bool = False
    create_downloads: bool = False


def can_import(file_name: str, bin_dir: str) -> bool:
    """InstallPortable: non dentro Bin\\ e non nella radice di un'unita'."""
    folder = ntpath.dirname(file_name)
    if ntpath.splitdrive(folder)[1] in ('', '\\', '/'):
        return False
    norm = ntpath.normcase(ntpath.normpath(file_name))
    return not norm.startswith(ntpath.normcase(ntpath.normpath(bin_dir)) + '\\')


def valid_folder_name(name: str) -> bool:
    name = name.strip()
    return bool(name) and name not in ('.', '..') and not any(c in _BAD_CHARS for c in name)


def default_choice(file_name: str) -> ImportChoice:
    """FileName (setter): cartella = cartella del file, nome = nome del file."""
    return ImportChoice(file_name, ntpath.basename(ntpath.dirname(file_name)),
                        ntpath.splitext(ntpath.basename(file_name))[0])


def import_portable(choice: ImportChoice, bin_dir: str, documents_dir: str,
                    downloads_dir: str) -> str:
    """Copia o sposta e restituisce il percorso del programma dentro Bin\\."""
    if not valid_folder_name(choice.folder_name):
        raise ValueError(choice.folder_name)
    target_dir = ntpath.join(bin_dir, choice.folder_name.strip())
    exe_name = ntpath.basename(choice.file_name)
    if choice.only_selected_file:
        os.makedirs(target_dir, exist_ok=True)
        target = ntpath.join(target_dir, exe_name)
        if choice.move:
            shutil.move(choice.file_name, target)
        else:
            shutil.copy2(choice.file_name, target)
    else:
        source_dir = ntpath.dirname(choice.file_name)
        if choice.move:
            if os.path.isdir(target_dir):       # MoveDirectory(..., True): unisce
                shutil.copytree(source_dir, target_dir, dirs_exist_ok=True)
                shutil.rmtree(source_dir)
            else:
                shutil.move(source_dir, target_dir)
        else:
            shutil.copytree(source_dir, target_dir, dirs_exist_ok=True)
    for wanted, base in ((choice.create_documents, documents_dir),
                         (choice.create_downloads, downloads_dir)):
        if wanted:
            os.makedirs(ntpath.join(base, choice.folder_name.strip()), exist_ok=True)
    return ntpath.join(target_dir, exe_name)


class WizardImportDialog(QDialog):
    """La finestra: nome del programma e della cartella, Copia/Sposta, opzioni."""

    def __init__(self, lang, file_name: str, bin_dir: str, parent=None):
        super().__init__(parent)
        self.lang = lang
        self.choice = default_choice(file_name)
        self.folder_changed = False
        t = lambda name, default: lang.text(FORM, name, default)    # noqa: E731
        self.setWindowTitle(lang.title(FORM, 'Import Application'))
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.txt_app_name = QLineEdit(self.choice.app_name)
        self.txt_folder_name = QLineEdit(self.choice.folder_name)
        self.txt_folder_name.textEdited.connect(self._folder_edited)
        form.addRow(t('lblOfAppName', 'Application name'), self.txt_app_name)
        form.addRow(t('lblOfFolderName', 'Folder name'), self.txt_folder_name)
        layout.addLayout(form)

        actions = QGroupBox(t('fraActions', 'Action'))
        row = QHBoxLayout(actions)
        self.opt_copy = QRadioButton(t('optCopyFolder', 'Copy').strip())
        self.opt_move = QRadioButton(t('optMoveFolder', 'Move').strip())
        self.opt_copy.setChecked(True)
        lowered = ntpath.normcase(ntpath.dirname(file_name))
        if ntpath.normcase(ntpath.basename(ntpath.normpath(bin_dir))) in lowered.split('\\'):
            self.opt_move.setEnabled(False)       # gia' sotto una cartella Bin
        row.addWidget(self.opt_copy)
        row.addWidget(self.opt_move)
        layout.addWidget(actions)

        options = QGroupBox(t('fraOptions', 'Options'))
        col = QVBoxLayout(options)
        self.chk_documents = QCheckBox(t('chkCreateDocumentsFolder', 'Create Documents folder'))
        self.chk_downloads = QCheckBox(t('chkCreateDownloadsFolder', 'Create Downloads folder'))
        self.chk_only_file = QCheckBox(t('chkOnlySelectedFile', 'Only Selected File'))
        self.chk_only_file.toggled.connect(self._only_file_toggled)
        for chk in (self.chk_documents, self.chk_downloads, self.chk_only_file):
            col.addWidget(chk)
        layout.addWidget(options)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok
                                   | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText(t('btnOk', 'OK'))
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(t('btnCancel', 'Cancel'))
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        self.ok_button = buttons.button(QDialogButtonBox.StandardButton.Ok)
        self.txt_folder_name.textChanged.connect(
            lambda text: self.ok_button.setEnabled(valid_folder_name(text)))
        self.ok_button.setEnabled(valid_folder_name(self.choice.folder_name))
        layout.addWidget(buttons)

    def _folder_edited(self, _text: str) -> None:
        self.folder_changed = True              # txtFolderName_KeyPress

    def _only_file_toggled(self, _on: bool) -> None:
        """chkOnlySelectedFile_CheckedChanged: cartella = nome del file."""
        if not self.folder_changed:
            self.txt_folder_name.setText(
                ntpath.splitext(ntpath.basename(self.choice.file_name))[0])

    def _accept(self) -> None:
        c = self.choice
        c.app_name = self.txt_app_name.text().strip() or c.app_name
        c.folder_name = self.txt_folder_name.text().strip()
        c.move = self.opt_move.isChecked()
        c.only_selected_file = self.chk_only_file.isChecked()
        c.create_documents = self.chk_documents.isChecked()
        c.create_downloads = self.chk_downloads.isChecked()
        self.accept()
