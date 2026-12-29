# -*- coding: utf-8 -*-
# ------------------------------------------------------------------------------
#
#        py-PortaPack - finestra Esporta / Rimuovi software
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
#  Deriva da App/Forms/frmFilesList.vb (la logica e' in shell/repackage.py).
#  L'albero mostra i file con le spunte (spuntare una cartella spunta tutto
#  il ramo); Esporta chiede dove salvare il pacchetto (.7z o .zip), Rimuovi
#  chiede conferma e poi se salvare prima un pacchetto, sempre completo (2.1:
#  era la casella "Crea Package prima di eliminare"); se il salvataggio
#  fallisce o si annulla non si elimina nulla. Le opzioni
#  "Preserva cartelle utente" (User, Documents, Downloads) e "Preserva le
#  Lib" tolgono la spunta a quei rami prima di eliminare. Il lavoro gira nel
#  thread dell'interfaccia (con processEvents), non in un thread a parte.
#
# ------------------------------------------------------------------------------
"""frmFilesList: scelta dei file di un software da esportare in uno zip o da eliminare."""

from __future__ import annotations

import ntpath
import os
import shutil
import time

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QApplication, QCheckBox, QDialog, QDialogButtonBox, QFileDialog,
                               QHBoxLayout, QLabel, QListWidget, QMessageBox, QProgressBar,
                               QStyle, QTreeWidget, QTreeWidgetItem, QVBoxLayout)

from ..model import item_info
from ..model.menu import MenuItem
from ..shell import repackage, sevenzip
from .seven_zip import ask_download, no_seven_zip_text

FORM = 'frmFilesList'
_PATH = Qt.ItemDataRole.UserRole
_FOLDER = Qt.ItemDataRole.UserRole + 1
REFRESH_SECONDS = 0.05      # 2.1: con migliaia di file la finestra non si ridisegna per ognuno


def package_path(path: str, proposed: str, wanted: str) -> str:
    """Il percorso con l'estensione del tipo scelto. Vince quella scritta a
    mano, tranne il .7z proposto lasciato li' scegliendo il tipo zip."""
    base, ext = ntpath.splitext(path)
    if ext.lower() not in ('.7z', '.zip'):
        return path + wanted
    if ntpath.basename(path).lower() == (proposed + '.7z').lower():
        return base + wanted
    return path


class FilesListDialog(QDialog):
    """La finestra; removed e' True se i file sono stati eliminati (si toglie la voce)."""

    def __init__(self, ctx, lang, item: MenuItem, mode: str, entries: list[repackage.Entry],
                 parent=None, save_dialog=None, name: str | None = None):
        super().__init__(parent)
        self.ctx = ctx
        self.lang = lang
        self.item = item
        self.mode = mode
        self.app_name = name            # cartella del programma (repackage.app_name)
        self.removed = False
        self.busy = False
        self.zip_file = ''
        self.save_dialog = save_dialog or self._ask_zip_name
        t = lambda c, d: lang.text(FORM, c, d)          # noqa: E731
        mode_text = (lang.string('DES_REPACKAGE', 'Repackage') if mode == repackage.EXPORT
                     else lang.string('DES_REMOVE', 'Remove'))
        title = lang.title(FORM, 'Software {0} ( {1} )')
        try:
            title = title.format(mode_text, item.text)
        except (IndexError, KeyError, ValueError):
            pass
        self.setWindowTitle(title)
        self.resize(640, 520)
        layout = QVBoxLayout(self)

        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.itemChanged.connect(self._item_changed)
        layout.addWidget(self.tree, 3)
        self._fill(entries)
        if mode == repackage.REMOVE:
            self._mark_shared()

        row = QHBoxLayout()
        self.chk_preserve_user = QCheckBox(t('chkPreserveUserFolder', 'Preserve user folders'))
        self.chk_leave_libs = QCheckBox(t('chkLeaveLibs', 'Preserve Libs'))
        self.chk_save_property = QCheckBox(t('chkSaveProperty', 'Save properties'))
        self.chk_save_property.setChecked(True)
        if mode == repackage.EXPORT:
            for chk in (self.chk_preserve_user, self.chk_leave_libs):
                chk.setVisible(False)
        for chk in (self.chk_preserve_user, self.chk_leave_libs, self.chk_save_property):
            row.addWidget(chk)
        row.addStretch(1)
        layout.addLayout(row)

        self.log = QListWidget()
        self.log.setUniformItemSizes(True)
        self.pending: list[str] = []
        self.files_done = 0
        self.refreshed = 0.0
        layout.addWidget(self.log, 1)
        status = QHBoxLayout()
        self.lbl_status = QLabel(f'{mode_text}: {item.text}')
        self.progress = QProgressBar()
        status.addWidget(self.lbl_status, 1)
        status.addWidget(self.progress, 1)
        layout.addLayout(status)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok
                                   | QDialogButtonBox.StandardButton.Cancel)
        self.btn_ok = buttons.button(QDialogButtonBox.StandardButton.Ok)
        self.btn_cancel = buttons.button(QDialogButtonBox.StandardButton.Cancel)
        self.btn_ok.setText(t('btnOk', 'Ok'))
        self.btn_cancel.setText(t('btnCancel', 'Cancel'))
        buttons.accepted.connect(self.run)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    # --- albero -----------------------------------------------------------
    def _fill(self, entries: list[repackage.Entry]) -> None:
        style = self.style()
        folder_icon = style.standardIcon(QStyle.StandardPixmap.SP_DirIcon)
        file_icon = style.standardIcon(QStyle.StandardPixmap.SP_FileIcon)
        data_name = ntpath.basename(self.ctx.layout.data_dir)
        self.tree.blockSignals(True)
        self.root_item = QTreeWidgetItem([data_name])
        self.root_item.setIcon(0, folder_icon)
        self.root_item.setCheckState(0, Qt.CheckState.Checked)
        self.tree.addTopLevelItem(self.root_item)
        nodes = self.nodes = {}
        for entry in entries:
            parent = self.root_item
            parts = entry.path.split('\\')
            key = ''
            for i, part in enumerate(parts):
                key = f'{key}\\{part.lower()}'
                node = nodes.get(key)
                last = i == len(parts) - 1
                if node is None:
                    node = QTreeWidgetItem([part])
                    node.setIcon(0, file_icon if last and not entry.folder else folder_icon)
                    node.setCheckState(0, Qt.CheckState.Unchecked)
                    parent.addChild(node)
                    nodes[key] = node
                if last:
                    node.setData(0, _PATH, entry.path)
                    node.setData(0, _FOLDER, entry.folder)
                    node.setCheckState(0, Qt.CheckState.Checked if entry.checked
                                       else Qt.CheckState.Unchecked)
                elif entry.checked:
                    node.setCheckState(0, Qt.CheckState.Checked)     # AddFile/AddFolder
                parent = node
        self.tree.blockSignals(False)
        self.root_item.setExpanded(True)

    def _mark_shared(self) -> None:
        """2.1: accanto alle cartelle comuni i launcher che le usano (senza spunta)."""
        name = self._name()
        for rel, users in repackage.shared_folders(self.item, self.ctx.layout, name).items():
            node = self.nodes.get('\\' + rel)
            if node is None:
                continue
            note = self.lang.message('DES_USED_ALSO_BY', 'also used by {0}', ', '.join(users))
            self.tree.blockSignals(True)
            node.setText(0, f'{node.text(0)}  ({note})')
            node.setToolTip(0, note)
            node.parent().setExpanded(True)
            self.tree.blockSignals(False)

    def _name(self) -> str:
        if self.app_name is None:
            self.app_name = repackage.app_name(self.item, self.ctx.layout)
        return self.app_name

    def _item_changed(self, node: QTreeWidgetItem, _col: int) -> None:
        """treeZipFiles_AfterCheck: la spunta vale per tutto il ramo."""
        self.tree.blockSignals(True)
        self._set_branch(node, node.checkState(0))
        self.tree.blockSignals(False)

    def _set_branch(self, node: QTreeWidgetItem, state) -> None:
        for i in range(node.childCount()):
            child = node.child(i)
            child.setCheckState(0, state)
            self._set_branch(child, state)

    def top_node(self, name: str) -> QTreeWidgetItem | None:
        for i in range(self.root_item.childCount()):
            child = self.root_item.child(i)
            if child.text(0).lower() == name.lower():
                return child
        return None

    def entries(self) -> list[repackage.Entry]:
        """Le foglie dell'albero con la loro spunta."""
        out = []
        stack = [self.root_item]
        while stack:
            node = stack.pop()
            path = node.data(0, _PATH)
            if path and node.childCount() == 0:
                out.append(repackage.Entry(path, node.checkState(0) == Qt.CheckState.Checked,
                                           bool(node.data(0, _FOLDER))))
            stack.extend(node.child(i) for i in range(node.childCount()))
        return out

    # --- lavoro -----------------------------------------------------------
    def _say(self, text: str) -> None:
        self.pending.append(text.replace('\n', ' '))
        self._refresh()

    def _file_done(self, text: str) -> None:
        """Un file fatto: riga e avanzamento si mostrano a gruppi."""
        self.files_done += 1
        self.pending.append(text.replace('\n', ' '))
        if time.monotonic() - self.refreshed >= REFRESH_SECONDS:
            self._refresh()

    def _refresh(self) -> None:
        self.log.addItems(self.pending)
        self.pending.clear()
        self.log.setCurrentRow(self.log.count() - 1)
        if self.files_done:
            self.progress.setValue(self.files_done)
        QApplication.processEvents()
        self.refreshed = time.monotonic()

    def _busy(self, on: bool) -> None:
        self.busy = on
        for w in (self.tree, self.btn_ok, self.btn_cancel, self.chk_preserve_user,
                  self.chk_leave_libs):
            w.setEnabled(not on)

    def reject(self) -> None:
        """La finestra non si chiude a meta' di un'esportazione o di una rimozione."""
        if not self.busy:
            super().reject()

    def _ask_zip_name(self) -> str:
        """Dove salvare: .7z predefinito, .zip come secondo tipo."""
        name = repackage.package_name(self.item, self.ctx.layout)
        start = ntpath.join(self.ctx.layout.documents_dir, name + '.7z')
        path, flt = QFileDialog.getSaveFileName(self, self.windowTitle(), start,
                                                '7-Zip (*.7z);;Zip (*.zip)')
        if not path:
            return ''
        path = os.path.normpath(path)
        wanted = package_path(path, name, '.zip' if '*.zip' in flt else '.7z')
        if wanted != path and os.path.exists(wanted) and QMessageBox.question(
                self, self.windowTitle(),
                self.lang.message('MSG_OVERWRITE_FILE', '{0} already exists.\nReplace it?', wanted),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            return ''
        return wanted

    def run(self) -> None:
        """btnOk_Click."""
        msg = self.lang.message
        if self.mode == repackage.REMOVE and QMessageBox.warning(
                self, self.windowTitle(),
                msg('MSG_DELETE_SW_ARE_YOU_SURE',
                    'Deleting all software files of {0}\nAre you sure?', self.item.text),
                QMessageBox.StandardButton.No | QMessageBox.StandardButton.Yes,
                QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            return
        self.log.clear()
        save = True
        if self.mode == repackage.REMOVE:
            B = QMessageBox.StandardButton
            answer = QMessageBox.question(
                self, self.windowTitle(),
                msg('MSG_SAVE_PACKAGE_BEFORE_REMOVE',
                    'Save a package of {0} before removing it?', self.item.text),
                B.Yes | B.No | B.Cancel, B.Yes)
            if answer not in (B.Yes, B.No):
                return
            save = answer == B.Yes
        if save:
            self.zip_file = self.save_dialog()
            if not self.zip_file or not self.export():
                return
            if self.mode == repackage.EXPORT:
                return
        self.remove()

    def export(self) -> bool:
        msg = self.lang.message
        layout = self.ctx.layout
        # Prima di una rimozione il pacchetto e' completo (anche le Lib e le
        # cartelle comuni), qualunque siano le spunte dell'albero.
        entries = (self.entries() if self.mode == repackage.EXPORT else
                   repackage.collect(self.item, layout, repackage.EXPORT, self._name()))
        files = repackage.expand(entries, layout.data_dir)
        temp = repackage.new_temp_dir()
        self._busy(True)
        try:
            seven = ''
            if self.zip_file.lower().endswith('.7z'):
                try:
                    seven = sevenzip.find(
                        layout, lambda: ask_download(self, self.lang, self.windowTitle()),
                        QApplication.processEvents)
                except sevenzip.SevenZipError as exc:
                    self._busy(False)
                    QMessageBox.critical(self, self.windowTitle(),
                                         no_seven_zip_text(self.lang, exc))
                    return False
            url = item_info.wpp_url(self.item, layout.root_dir, layout.upgrades_ini)
            pairs = repackage.zip_list(self.item, layout, files,
                                       self.chk_save_property.isChecked(), temp, url)
            self.progress.setMaximum(max(1, len(pairs)))
            self.progress.setValue(0)
            self.files_done = 0
            self._say(msg('MSG_START_ZIPPING_FILES', 'Zipping files...'))

            def step(f, name):
                self._file_done(msg('MSG_ZIPPING_FILE', 'Zipped {0} to  {1} ...', f, name))
            if seven:
                self._say(self.zip_file)
                self.progress.setMaximum(0)             # 7-Zip non dice a che punto e'
                sevenzip.create(seven, self.zip_file, pairs, layout.data_dir,
                                QApplication.processEvents)
                self.progress.setMaximum(1)
                self.progress.setValue(1)
            else:
                repackage.create_package(self.zip_file, pairs, step)
        except (OSError, ValueError) as exc:
            self._busy(False)
            self.progress.setMaximum(1)
            self.progress.setValue(0)
            QMessageBox.critical(self, self.windowTitle(),
                                 msg('MSG_ZIP_ERROR', 'Error creating ZIP {0}', self.zip_file)
                                 + f'\n\n{exc}')
            return False
        finally:
            shutil.rmtree(temp, ignore_errors=True)
        self._say(msg('MSG_END_ZIPPING_FILES', 'Zip Ended'))
        self.chk_save_property.setEnabled(False)
        if self.mode == repackage.EXPORT:
            created = msg('MSG_ZIP_FILE_CREATED', '{0} created', self.zip_file)
            self.lbl_status.setText(created)
            if QMessageBox.question(
                    self, self.windowTitle(),
                    created + '\n' + msg('MSG_OPEN_DESTINATION_FOLDER',
                                         'Open the destination folder?'),
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.Yes) == QMessageBox.StandardButton.Yes:
                os.startfile(ntpath.dirname(self.zip_file))        # Shell.OpenFolder
            self.busy = False
            self.btn_cancel.setEnabled(True)
        return True

    def remove(self) -> None:
        """thRemovePackage."""
        msg = self.lang.message
        layout = self.ctx.layout
        self.tree.blockSignals(True)
        if self.chk_preserve_user.isChecked():
            for name in repackage.USER_FOLDERS:
                node = self.top_node(name)
                if node is not None:
                    node.setCheckState(0, Qt.CheckState.Unchecked)
                    self._set_branch(node, Qt.CheckState.Unchecked)
        if self.chk_leave_libs.isChecked():
            node = self.top_node(repackage.LIB_FOLDER)
            if node is not None:
                node.setCheckState(0, Qt.CheckState.Unchecked)
                self._set_branch(node, Qt.CheckState.Unchecked)
        self.tree.blockSignals(False)
        files = repackage.expand(self.entries(), layout.data_dir)
        self._busy(True)
        self.progress.setMaximum(max(1, len(files)))
        self.progress.setValue(0)
        self.files_done = 0
        self._say(msg('MSG_START_DELETING_FILES', 'Deleting files...'))

        def step(f):
            self._file_done(msg('MSG_DELETING_FILE', 'Deleting {0} ...', f))
        try:
            repackage.remove_files(files, layout, step)
        except OSError as exc:
            self._busy(False)
            QMessageBox.critical(self, self.windowTitle(),
                                 msg('MSG_DELETE_SW_ERROR',
                                     "Error deleting files (maybe '{0}' are running)",
                                     self.item.text) + f'\n\n{exc}')
            return
        self._say(msg('MSG_END_DELETING_FILE', 'Delete Ended'))
        self.removed = True
        self.busy = False
        done = msg('MSG_ITEM_REMOVED', '{0} removed', self.item.text)
        self.lbl_status.setText(done)
        QMessageBox.information(self, self.windowTitle(), done)
        self.btn_cancel.setEnabled(True)
