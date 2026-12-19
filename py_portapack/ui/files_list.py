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
#  il ramo); Esporta chiede dove salvare lo zip, Rimuovi chiede conferma e,
#  con "Crea Package prima di eliminare", esporta prima. Le opzioni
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

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QApplication, QCheckBox, QDialog, QDialogButtonBox, QFileDialog,
                               QHBoxLayout, QLabel, QListWidget, QMessageBox, QProgressBar,
                               QStyle, QTreeWidget, QTreeWidgetItem, QVBoxLayout)

from ..model import item_info
from ..model.menu import MenuItem
from ..shell import repackage

FORM = 'frmFilesList'
_PATH = Qt.ItemDataRole.UserRole
_FOLDER = Qt.ItemDataRole.UserRole + 1


class FilesListDialog(QDialog):
    """La finestra; removed e' True se i file sono stati eliminati (si toglie la voce)."""

    def __init__(self, ctx, lang, item: MenuItem, mode: str, entries: list[repackage.Entry],
                 parent=None, save_dialog=None):
        super().__init__(parent)
        self.ctx = ctx
        self.lang = lang
        self.item = item
        self.mode = mode
        self.removed = False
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

        row = QHBoxLayout()
        self.chk_export_before = QCheckBox(t('chkExportBeforeRemove', 'Create package before remove'))
        self.chk_preserve_user = QCheckBox(t('chkPreserveUserFolder', 'Preserve user folders'))
        self.chk_leave_libs = QCheckBox(t('chkLeaveLibs', 'Preserve Libs'))
        self.chk_save_property = QCheckBox(t('chkSaveProperty', 'Save properties'))
        self.chk_save_property.setChecked(mode == repackage.EXPORT)
        if mode == repackage.EXPORT:
            for chk in (self.chk_export_before, self.chk_preserve_user, self.chk_leave_libs):
                chk.setVisible(False)
        else:
            self.chk_export_before.toggled.connect(self._export_before_toggled)
            self._export_before_toggled(False)
        for chk in (self.chk_export_before, self.chk_preserve_user, self.chk_leave_libs,
                    self.chk_save_property):
            row.addWidget(chk)
        row.addStretch(1)
        layout.addLayout(row)

        self.log = QListWidget()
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
        nodes: dict[str, QTreeWidgetItem] = {}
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

    def _export_before_toggled(self, on: bool) -> None:
        for chk in (self.chk_preserve_user, self.chk_leave_libs, self.chk_save_property):
            chk.setEnabled(on)
        self.chk_save_property.setChecked(on)
        if not on:
            self.chk_preserve_user.setChecked(False)
            self.chk_leave_libs.setChecked(False)

    # --- lavoro -----------------------------------------------------------
    def _say(self, text: str) -> None:
        self.log.addItem(text.replace('\n', ' '))
        self.log.setCurrentRow(self.log.count() - 1)
        QApplication.processEvents()

    def _busy(self, on: bool) -> None:
        for w in (self.tree, self.btn_ok, self.btn_cancel, self.chk_export_before):
            w.setEnabled(not on)

    def _ask_zip_name(self) -> str:
        start = ntpath.join(self.ctx.layout.documents_dir, self.item.text + '.zip')
        supported = self.lang.message('DES_FILES_SUPPORTED', 'Supported files')
        path, _flt = QFileDialog.getSaveFileName(self, self.windowTitle(), start,
                                                 f'{supported} (*.zip)')
        return os.path.normpath(path) if path else ''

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
        if self.mode == repackage.EXPORT or self.chk_export_before.isChecked():
            self.zip_file = self.save_dialog()
            if not self.zip_file or not self.export():
                return
            if self.mode == repackage.EXPORT:
                return
        self.remove()

    def export(self) -> bool:
        msg = self.lang.message
        layout = self.ctx.layout
        files = repackage.expand(self.entries(), layout.data_dir)
        temp = repackage.new_temp_dir()
        self._busy(True)
        try:
            url = item_info.wpp_url(self.item, layout.root_dir, layout.upgrades_ini)
            pairs = repackage.zip_list(self.item, layout, files,
                                       self.chk_save_property.isChecked(), temp, url)
            self.progress.setMaximum(max(1, len(pairs)))
            self.progress.setValue(0)
            self._say(msg('MSG_START_ZIPPING_FILES', 'Zipping files...'))

            def step(f, name):
                self.progress.setValue(self.progress.value() + 1)
                self._say(msg('MSG_ZIPPING_FILE', 'Zipped {0} to  {1} ...', f, name))
            repackage.create_package(self.zip_file, pairs, step)
        except OSError as exc:
            self._busy(False)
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
        self._say(msg('MSG_START_DELETING_FILES', 'Deleting files...'))

        def step(f):
            self.progress.setValue(self.progress.value() + 1)
            self._say(msg('MSG_DELETING_FILE', 'Deleting {0} ...', f))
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
        done = msg('MSG_ITEM_REMOVED', '{0} removed', self.item.text)
        self.lbl_status.setText(done)
        QMessageBox.information(self, self.windowTitle(), done)
        self.btn_cancel.setEnabled(True)
