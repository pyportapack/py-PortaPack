# -*- coding: utf-8 -*-
# ------------------------------------------------------------------------------
#
#        py-PortaPack - finestre Proprieta' di voce, categoria e gruppo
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
#  Deriva da App/Forms/frmProgram.vb, frmCategory.vb e frmGroupProgram.vb.
#  I testi vengono dalle sezioni [frmProgram], [frmCategory] e
#  [frmGroupProgram] dei file della lingua, con i nomi dei controlli
#  originali.
#
#  Le finestre lavorano su una copia (Clone) e chi le apre riporta i dati
#  nell'elemento del menu solo con OK (Copy), come l'originale.
#
#  Differenze volute:
#   - frmProgram non ha le schede "Associazioni file" e "Protocolli":
#     le associazioni sono disabilitate (PIANO §8.7) e i protocolli
#     (mailto, http, ftp) scrivono nel registro, quindi arrivano con
#     l'integrazione (M4);
#   - anche il gruppo di programmi aggiorna l'icona quando cambia quella
#     scelta (l'originale lo fa solo per voci e categorie);
#   - il link valido e' scritto nel colore del tema (nell'originale nero),
#     quello non valido in rosso come l'originale.
#
#  FEDELTA':
#   - nel link non si possono digitare  " < > | *  (frmProgram.txtProgramLink_KeyPress);
#   - le informazioni (versione, sito, pagina di download) vengono scritte
#     subito negli INI del programma alla pressione di OK;
#   - un nuovo programma prende il nome del file scelto solo se il nome
#     comincia ancora con "New Program" (o con DES_NEW_PROGRAM nella lingua).
#
# ------------------------------------------------------------------------------
"""ProgramDialog, CategoryDialog e GroupDialog (finestre Proprieta')."""

from __future__ import annotations

import ntpath
import os
from typing import TYPE_CHECKING

from PySide6.QtCore import QRegularExpression, Qt
from PySide6.QtGui import QPalette, QRegularExpressionValidator
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QComboBox,
                               QDialog, QDialogButtonBox, QFileDialog, QGridLayout,
                               QHBoxLayout, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QMenu, QMessageBox, QPlainTextEdit,
                               QPushButton, QStyle, QTabWidget, QToolButton, QVBoxLayout,
                               QWidget)

from ..model import item_info
from ..model.menu import (LinkType, MenuGroupSoftware, MenuItem, MenuNode, get_link_type)
from ..model.vbcompat import is_valid_path, is_valid_uri

if TYPE_CHECKING:                       # pragma: no cover
    from ..app import AppContext

HOTKEY_MODIFIERS = ('Alt', 'Ctrl', 'Shift', 'Ctrl + Alt', 'Shift + Alt', 'Shift + Ctrl',
                    'Shift + Ctrl + Alt')
HOTKEY_CODES = tuple(chr(65 + i) for i in range(26)) + tuple(f'F{i}' for i in range(1, 13))

# Caratteri bloccati nel link: GetInvalidFileNameChars e GetInvalidPathChars
# tranne \ / : ? (che servono anche per gli indirizzi web).
LINK_VALIDATOR = QRegularExpression(r'[^"<>|*]*')


# ------------------------------------------------------------------------------
# Comuni
# ------------------------------------------------------------------------------

class DropLineEdit(QLineEdit):
    """Casella di testo che accetta un file trascinato da Esplora risorse.

    extensions vuoto = qualsiasi file; il file deve esistere (txtProgramLink_DragDrop).
    """

    def __init__(self, on_drop, extensions: tuple[str, ...] = (), parent=None):
        super().__init__(parent)
        self._on_drop = on_drop
        self._extensions = extensions
        self.setAcceptDrops(True)

    def _path(self, event) -> str | None:
        urls = event.mimeData().urls() if event.mimeData().hasUrls() else []
        if len(urls) != 1 or not urls[0].isLocalFile():
            return None
        path = os.path.normpath(urls[0].toLocalFile())
        if self._extensions and ntpath.splitext(path)[1].lower() not in self._extensions:
            return None
        return path

    def dragEnterEvent(self, event) -> None:
        if self._path(event) is not None:
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    dragMoveEvent = dragEnterEvent

    def dropEvent(self, event) -> None:
        path = self._path(event)
        if path is not None and os.path.isfile(path):
            event.acceptProposedAction()
            self._on_drop(path)
        else:
            super().dropEvent(event)


class _BaseDialog(QDialog):
    """Parti comuni: testi della lingua, OK/Annulla, scelta dell'icona."""

    FORM = ''

    def __init__(self, ctx: AppContext, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.lang = ctx.lang
        self.current_dir = ctx.layout.root_dir
        self.setWindowTitle(self.lang.title(self.FORM, 'Properties'))
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)

    def t(self, control: str, default: str) -> str:
        return self.lang.text(self.FORM, control, default)

    def label(self, control: str, default: str) -> QLabel:
        lbl = QLabel(self.t(control, default))
        lbl.setObjectName(control)
        return lbl

    def check(self, control: str, default: str) -> QCheckBox:
        chk = QCheckBox(self.t(control, default))
        chk.setObjectName(control)
        return chk

    def button(self, control: str, default: str, slot) -> QPushButton:
        btn = QPushButton(self.t(control, default))
        btn.setObjectName(control)
        btn.clicked.connect(slot)
        return btn

    def combo(self, control: str, items) -> QComboBox:
        cmb = QComboBox()
        cmb.setObjectName(control)
        cmb.addItems(list(items))
        return cmb

    def buttons(self) -> QDialogButtonBox:
        box = QDialogButtonBox()
        ok = box.addButton(self.t('btnOK', 'OK'), QDialogButtonBox.ButtonRole.AcceptRole)
        ok.setObjectName('btnOK')
        self.btn_cancel = box.addButton(self.t('btnCancel', 'Cancel'),
                                        QDialogButtonBox.ButtonRole.RejectRole)
        self.btn_cancel.setObjectName('btnCancel')
        box.accepted.connect(self.on_ok)
        box.rejected.connect(self.reject)
        return box

    def warn(self, key: str, default: str) -> None:
        """Globals.Message.MsgBoxExclamation."""
        QMessageBox.warning(self, self.windowTitle(), self.lang.message(key, default))

    def relative(self, path: str) -> str:
        """Globals.AbsoluteToRelative."""
        return self.ctx.layout.absolute_to_relative(os.path.normpath(path))

    def absolute(self, path: str) -> str:
        try:
            return self.ctx.layout.relative_to_absolute(path)
        except ValueError:
            return self.current_dir

    def choose_icon(self, current: str) -> str | None:
        """btnOpenIcon_Click: *.ico e *.exe, parte dalle icone o dall'icona attuale."""
        icons = self.ctx.layout.icons_dir
        start = (self.absolute(current) if current
                 else icons if os.path.isdir(icons) else self.ctx.layout.cache_dir)
        flt = self.lang.string('DES_FILES_SUPPORTED', 'Supported files') + ' (*.ico *.exe)'
        path, _ = QFileDialog.getOpenFileName(self, self.windowTitle(), start, flt)
        return self.relative(path) if path else None

    def document_filter(self) -> str:
        """Filtro dei tipi di file (btnOpenExecutable_Click, [DocumentTypes])."""
        opts = self.ctx.options
        s = self.lang.string

        def entry(name: str, wildcards: str) -> str:
            pattern = ' '.join(w.strip() for w in wildcards.split(';') if w.strip())
            return f'{name} ({pattern})'

        parts = [
            entry(s('DES_TYPE_EXECUTABLES', 'Executables'),
                  opts.document_wildcard('Executables', '*.exe')),
            entry(s('DES_TYPE_TEXT_DOCUMENT', 'Text documents'),
                  opts.document_wildcard('Text', '*.TXT;*.DOC?;*.ODT;*.SXW;*.RTF;*.SDW;*.HTM?;*.PDF')),
            entry(s('DES_TYPE_SHEET_DOCUMENT', 'Spreadsheets'),
                  opts.document_wildcard('Sheets', '*.XLS;*.XLC;*.XLM;*.XLW;*.XLT; *.ODS;*.OTS;*.SXC;*.STC')),
            entry(s('DES_TYPE_PRESENTATIONS', 'Presentations'),
                  opts.document_wildcard('Presentations', '*.ODP;*.OTP;*.SXI;*.STI; *.PPT;*.PPS;*.PPTM;*.PPTX')),
        ]
        for custom in opts.custom_document_types():
            parts.append(entry(custom, opts.custom_document_wildcard(custom, '*.*')))
        parts.append(entry(s('DES_TYPE_ALL', 'All files'),
                           opts.document_wildcard('AllFiles', '*.*')))
        return ';;'.join(parts)

    def update_icon(self, comp) -> None:
        """IconCacher.UpdateIcon con gli errori ignorati (l'icona resta quella di Windows)."""
        if self.ctx.icons is not None:
            self.ctx.icons.try_update_icon(comp)
        else:
            comp.icon_cache_path = ''

    def on_ok(self) -> None:            # pragma: no cover
        raise NotImplementedError


# ------------------------------------------------------------------------------
# frmProgram
# ------------------------------------------------------------------------------

class ProgramDialog(_BaseDialog):
    """Proprieta' di una voce (programma, documento, cartella, indirizzo web)."""

    FORM = 'frmProgram'
    last_program_folder = ''            # m_LastProgramFolder (Shared)

    def __init__(self, ctx: AppContext, item: MenuItem, root: MenuNode | None = None,
                 folder_mode: bool | None = None, parent=None):
        super().__init__(ctx, parent)
        self.item = item
        self.root = root if root is not None else ctx.doc.root
        self._build()
        self.load(item)
        if folder_mode is not None:
            self.folder_mode = folder_mode

    # --- costruzione ---------------------------------------------------
    def _build(self) -> None:
        self.tabs = QTabWidget()
        self.tabs.setObjectName('TabProperty')

        # Generale
        gen = QWidget()
        g = QGridLayout(gen)
        self.txt_name = QLineEdit(objectName='txtProgramName')
        self.txt_description = QPlainTextEdit(objectName='txtProgramDescription')
        self.txt_description.setTabChangesFocus(True)
        self.txt_link = DropLineEdit(self._link_dropped)
        self.txt_link.setObjectName('txtProgramLink')
        self.txt_link.setValidator(QRegularExpressionValidator(LINK_VALIDATOR, self.txt_link))
        self.txt_link.editingFinished.connect(self.link_validated)
        self.txt_parameters = QLineEdit(objectName='txtProgramParameters')
        self.txt_icon = DropLineEdit(self.txt_icon_dropped, ('.ico', '.exe'))
        self.txt_icon.setObjectName('txtProgramIcon')
        self.btn_open_exe = self.button('btnOpenExecutable', 'Browse',
                                        lambda: self.browse_link(None))
        self.btn_open_exe.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        menu = self.cms_link_browse = QMenu(self)
        act = menu.addAction(self.t('tsmFolderBrowse', 'Folder'))
        act.triggered.connect(lambda: self.browse_link(True))
        act = menu.addAction(self.t('tsmDocumentsBrowse', 'Documents'))
        act.triggered.connect(lambda: self.browse_link(False))
        self.btn_open_exe.customContextMenuRequested.connect(
            lambda pos: menu.exec(self.btn_open_exe.mapToGlobal(pos)))
        self.lbl_parameters = self.label('lblOfProgramParameters', 'Parameters (optional)')
        g.addWidget(self.label('lblOfName', 'Name'), 0, 0, 1, 2)
        g.addWidget(self.txt_name, 1, 0, 1, 2)
        g.addWidget(self.label('lblOfDescription', 'Short description'), 2, 0, 1, 2)
        g.addWidget(self.txt_description, 3, 0, 1, 2)
        g.addWidget(self.label('lblOftxtProgramLink', 'Executable/folder/web page path'), 4, 0, 1, 2)
        g.addWidget(self.txt_link, 5, 0)
        g.addWidget(self.btn_open_exe, 5, 1)
        g.addWidget(self.lbl_parameters, 6, 0, 1, 2)
        g.addWidget(self.txt_parameters, 7, 0)
        g.addWidget(self.label('lblOfIcon', 'Custom Icon path (optional)'), 8, 0, 1, 2)
        g.addWidget(self.txt_icon, 9, 0)
        g.addWidget(self.button('btnOpenIcon', 'Browse', self.open_icon), 9, 1)
        self.tabs.addTab(gen, self.t('TabGeneral', 'General'))

        # Avanzate
        adv = QWidget()
        a = QGridLayout(adv)
        self.lbl_working_dir = self.label('lblOftxtProgramWorkingDir',
                                          'Custom working directory (optional)')
        self.txt_working_dir = QLineEdit(objectName='txtProgramWorkingDir')
        self.cmb_autorun = self.combo('cmbProgramAutorunMode', self.lang.list(
            'LST_AUTOEXECUTE', 'Never;On startup always;On startup if not running;On shutdown always'))
        self.cmb_window_state = self.combo('cmbProgramWindowState', self.lang.list(
            'LST_WINDOW_STATE', 'Normal;Minimized;Maximized'))
        self.chk_hotkey = self.check('chkProgramHotKey', 'Active hotkey for this software')
        self.chk_hotkey.toggled.connect(self.hotkey_toggled)
        self.cmb_hotkey_modifier = self.combo('cmbProgramHotKeyModifier', HOTKEY_MODIFIERS)
        self.cmb_hotkey_code = self.combo('cmbProgramHotKeyCode', HOTKEY_CODES)
        self.cmb_action_on_exe = self.combo('cmbProgramActionOnExe', self.lang.list(
            'LST_ACTION_ON_EXE', 'Pre-defined;Execute file;Execute and hide;Execute and close'))
        self.chk_as_admin = self.check('chkProgramAsAdmin', 'Run As Admin if up to XP')
        self.chk_not_on_mru = self.check('chkProgramIsNotOnMRU', "Don't insert this software in MRU")
        self.chk_shortcut_desktop = self.check(
            'chkProgramShortcutDesktop', 'Create shortcut on desktop when wPP launcher is running')
        self.chk_send_to = self.check('chkSendTo', "Make a 'Send To' Shortcut")
        self.chk_hide = self.check('chkProgramHideSoftwareMenu', 'Hide this software from menu')
        self.chk_assoc_priority = self.check('chkAssociationsPriority',
                                             'Priority to menù associations')
        self.btn_working_dir = self.button('btnOpenWorkingFolder', 'Browse',
                                           self.open_working_folder)
        a.addWidget(self.lbl_working_dir, 0, 0, 1, 3)
        a.addWidget(self.txt_working_dir, 1, 0, 1, 2)
        a.addWidget(self.btn_working_dir, 1, 2)
        a.addWidget(self.label('lblOfcmbProgramAutorunMode', 'AutoExecute'), 2, 0, 1, 2)
        a.addWidget(self.label('lblOfcmbProgramWindowState', 'Window State'), 2, 2)
        a.addWidget(self.cmb_autorun, 3, 0, 1, 2)
        a.addWidget(self.cmb_window_state, 3, 2)
        a.addWidget(self.chk_hotkey, 4, 0, 1, 2)
        a.addWidget(self.label('lblOfcmbProgramActionOnExe', 'On execution'), 4, 2)
        a.addWidget(self.cmb_hotkey_modifier, 5, 0)
        a.addWidget(self.cmb_hotkey_code, 5, 1)
        a.addWidget(self.cmb_action_on_exe, 5, 2)
        for row, chk in enumerate((self.chk_as_admin, self.chk_not_on_mru,
                                   self.chk_shortcut_desktop, self.chk_send_to,
                                   self.chk_hide, self.chk_assoc_priority), start=6):
            a.addWidget(chk, row, 0, 1, 3)
        a.setRowStretch(12, 1)
        self.tabs.addTab(adv, self.t('TabAdvanced', 'Advanced'))

        # Info
        info = QWidget()
        i = QGridLayout(info)
        self.lbl_web = self.label('lblOftxtOfficialWebSite', 'Official web page')
        self.txt_web = QLineEdit(objectName='txtOfficialWebSite')
        self.lbl_version = self.label('lblOftxtSoftwareVersion', 'Version')
        self.txt_version = QLineEdit(objectName='txtSoftwareVersion')
        self.chk_ignore_upgrades = self.check('chkIgnoreUpgradesAlert', 'Ignore Upgrades')
        self.chk_ignore_upgrades.toggled.connect(
            lambda on: self.txt_wpp_url.setEnabled(not on and self.chk_ignore_upgrades.isEnabled()))
        self.lbl_wpp_url = self.label('lblOfTxtWppURL', 'wPP Download Page')
        self.txt_wpp_url = QLineEdit(objectName='txtWppURL')
        for row, w in enumerate((self.lbl_web, self.txt_web, self.lbl_version, self.txt_version,
                                 self.chk_ignore_upgrades, self.lbl_wpp_url, self.txt_wpp_url)):
            i.addWidget(w, row, 0)
        i.setRowStretch(7, 1)
        self.tabs.addTab(info, self.t('TabInfo', 'Info'))

        box = QVBoxLayout(self)
        box.addWidget(self.tabs)
        box.addWidget(self.buttons())
        self.resize(460, 400)

    # --- dati ----------------------------------------------------------
    @property
    def folder_mode(self) -> bool:
        return self._folder_mode

    @folder_mode.setter
    def folder_mode(self, value: bool) -> None:
        self._folder_mode = bool(value)

    def load(self, item: MenuItem) -> None:
        """Datasource (Set)."""
        self.link_type = item.link_type(self.current_dir)
        self.txt_name.setText(item.text)
        self.txt_icon.setText(item.icon_source_path)
        self.txt_description.setPlainText(item.description.replace('\r\n', '\n'))
        self.txt_link.setText(item.link)
        self.txt_parameters.setText(item.parameters)
        self.txt_working_dir.setText(item.working_dir)
        self._set_index(self.cmb_autorun, item.autorun_mode)
        self._set_index(self.cmb_window_state, item.window_state)
        self.chk_hotkey.setChecked(item.hotkey)
        self._set_index(self.cmb_hotkey_modifier, item.hotkey_modifier)
        self._set_index(self.cmb_hotkey_code, item.hotkey_code)
        self._set_index(self.cmb_action_on_exe, item.action_on_exe)
        self.chk_as_admin.setChecked(item.as_admin)
        self.chk_not_on_mru.setChecked(item.is_not_on_mru)
        self.chk_shortcut_desktop.setChecked(item.shortcut_desktop)
        self.chk_send_to.setChecked(item.send_to)
        self.chk_hide.setChecked(item.hide_software_menu)
        self.chk_ignore_upgrades.setChecked(item.ignore_upgrades_alert)
        self.chk_assoc_priority.setChecked(item.associations_priority)
        self.enable_fields(self.link_type == LinkType.EXECUTABLE)
        self.folder_mode = self.link_type in (LinkType.FOLDER, LinkType.URL)
        self.show_if_valid_link()
        self.hotkey_toggled(self.chk_hotkey.isChecked())

    @staticmethod
    def _set_index(combo: QComboBox, value: int) -> None:
        combo.setCurrentIndex(value if 0 <= value < combo.count() else -1)

    def _temp_item(self) -> MenuItem:
        tmp = MenuItem('Dummy')
        tmp.link = self.txt_link.text()
        return tmp

    def enable_fields(self, enabled: bool) -> None:
        """EnableFields: i campi che hanno senso solo per un eseguibile."""
        for w in (self.lbl_parameters, self.txt_parameters, self.lbl_web, self.txt_web,
                  self.lbl_version, self.txt_version, self.lbl_working_dir,
                  self.txt_working_dir, self.chk_send_to, self.chk_ignore_upgrades,
                  self.txt_wpp_url, self.lbl_wpp_url):
            w.setEnabled(enabled)
        self.chk_assoc_priority.setEnabled(self.link_type == LinkType.DOCUMENT)
        if enabled:
            tmp = self._temp_item()
            self.txt_web.setText(item_info.official_web_site(tmp, self.current_dir))
            self.txt_version.setText(item_info.software_version(tmp, self.current_dir))
            self.txt_wpp_url.setText(item_info.wpp_url(tmp, self.current_dir,
                                                       self.ctx.layout.upgrades_ini))
            if self.chk_ignore_upgrades.isChecked():
                self.txt_wpp_url.setEnabled(False)
        else:
            self.txt_web.setText('')
            self.txt_version.setText('')
            self.txt_wpp_url.setText('')
            self.chk_send_to.setChecked(False)

    def hotkey_toggled(self, on: bool) -> None:
        self.cmb_hotkey_code.setEnabled(on)
        self.cmb_hotkey_modifier.setEnabled(on)

    # --- link ------------------------------------------------------------
    def check_valid_link(self) -> bool:
        """CheckValidLink: indirizzo web, percorso assoluto o relativo valido."""
        link = self.txt_link.text()
        if is_valid_uri(link) or is_valid_path(link):
            return True
        try:
            return is_valid_path(self.ctx.layout.relative_to_absolute(link))
        except ValueError:
            return False

    def show_if_valid_link(self) -> None:
        """mShowIfIsValidLink: testo rosso se il link non c'e'."""
        link = self.txt_link.text()
        if self.link_type in (LinkType.DOCUMENT, LinkType.EXECUTABLE):
            ok = os.path.isfile(self.absolute(link))
        elif self.link_type == LinkType.FOLDER:
            ok = os.path.isdir(self.absolute(link))
        else:
            ok = self.check_valid_link()
        self.link_ok = ok
        pal = self.txt_link.palette()
        color = (QApplication.palette().color(QPalette.ColorRole.Text) if ok
                 else Qt.GlobalColor.red)
        pal.setColor(QPalette.ColorRole.Text, color)
        self.txt_link.setPalette(pal)

    def link_validated(self) -> None:
        """txtProgramLink_Validated."""
        try:
            self.link_type = get_link_type(self.txt_link.text(), self.current_dir)
            self.show_if_valid_link()
        except ValueError:
            self.link_type = LinkType.NONE
        self.enable_fields(self.link_type == LinkType.EXECUTABLE)

    def _set_link(self, path: str) -> None:
        self.txt_link.setText(self.relative(path))
        self.link_validated()

    def _link_dropped(self, path: str) -> None:
        self._set_link(path)

    def txt_icon_dropped(self, path: str) -> None:
        self.txt_icon.setText(self.relative(path))

    def browse_link(self, browse_folder: bool | None) -> None:
        """btnOpenExecutable_Click e le voci Cartelle/Documenti del suo menu."""
        if browse_folder is None:
            browse_folder = self.folder_mode
        if not browse_folder:
            link = self.txt_link.text()
            folder = ntpath.dirname(self.absolute(link)) if link else ''
            if not folder or not os.path.isdir(folder):
                folder = ProgramDialog.last_program_folder or self.ctx.layout.bin_dir
            path, _ = QFileDialog.getOpenFileName(self, self.windowTitle(), folder,
                                                  self.document_filter())
            if path:
                path = os.path.normpath(path)
                ProgramDialog.last_program_folder = ntpath.dirname(path)
                prefix = self.ctx.lang.string('DES_NEW_PROGRAM', 'New Program {0}')
                prefix = prefix.split('{0}')[0].strip()
                name = self.txt_name.text()
                if name.startswith('New Program') or (prefix and name.startswith(prefix)):
                    base = ntpath.basename(path)
                    self.txt_name.setText(base.rsplit('.', 1)[0] if '.' in base else base)
                self._set_link(path)
        else:
            link = self.txt_link.text()
            start = (self.current_dir if not link or self.check_valid_link()
                     else ntpath.splitdrive(link)[0] + '\\')
            path = QFileDialog.getExistingDirectory(self, self.windowTitle(), start)
            if path:
                self._set_link(os.path.normpath(path))

    def open_icon(self) -> None:
        path = self.choose_icon(self.txt_icon.text())
        if path is not None:
            self.txt_icon.setText(path)

    def open_working_folder(self) -> None:
        cur = self.txt_working_dir.text()
        start = self.absolute(cur) if cur else self.current_dir
        path = QFileDialog.getExistingDirectory(self, self.windowTitle(), start)
        if path:
            self.txt_working_dir.setText(self.relative(path))

    # --- OK ---------------------------------------------------------------
    def is_hotkey_used(self) -> bool:
        """IsHotKeyUsed: un'altra voce usa gia' la stessa combinazione."""
        code = self.cmb_hotkey_code.currentIndex()
        modifier = self.cmb_hotkey_modifier.currentIndex()
        for comp in self.root.walk():
            if (isinstance(comp, MenuItem) and comp.hotkey and comp.key != self.item.key
                    and comp.hotkey_code == code and comp.hotkey_modifier == modifier):
                return True
        return False

    def check_form(self) -> bool:
        """ChkForm."""
        if not self.txt_name.text():
            self.warn('MSG_NAME_NOT_INSERTED', 'Name not inserted')
            return False
        if self.chk_hotkey.isChecked() and self.is_hotkey_used():
            self.warn('MSG_UNABLE_USE_THIS_HOTKEY', 'Unable to use this hotkey')
            return False
        if not self.txt_link.text():
            self.warn('MSG_LINK_NOT_INSERTED', 'Link not inserted')
            return False
        if not self.check_valid_link():
            self.warn('MSG_INVALID_LINK', 'Invalid link!')
            return False
        return True

    def on_ok(self) -> None:
        """btnOK_Click."""
        if not self.check_form():
            return
        it = self.item
        self.icon_changed = (it.icon_source_path != self.txt_icon.text()
                             or it.link != self.txt_link.text())
        it.text = self.txt_name.text()
        it.icon_source_path = self.txt_icon.text()
        it.description = self.txt_description.toPlainText().replace('\n', '\r\n')
        it.link = self.txt_link.text()
        it.parameters = self.txt_parameters.text()
        it.working_dir = self.txt_working_dir.text()
        it.autorun_mode = self.cmb_autorun.currentIndex()
        it.window_state = self.cmb_window_state.currentIndex()
        it.hotkey = self.chk_hotkey.isChecked()
        it.hotkey_modifier = self.cmb_hotkey_modifier.currentIndex()
        it.hotkey_code = self.cmb_hotkey_code.currentIndex()
        it.action_on_exe = self.cmb_action_on_exe.currentIndex()
        it.as_admin = self.chk_as_admin.isChecked()
        it.is_not_on_mru = self.chk_not_on_mru.isChecked()
        it.shortcut_desktop = self.chk_shortcut_desktop.isChecked()
        it.send_to = self.chk_send_to.isChecked()
        it.hide_software_menu = self.chk_hide.isChecked()
        it.ignore_upgrades_alert = self.chk_ignore_upgrades.isChecked()
        it.associations_priority = self.chk_assoc_priority.isChecked()
        if it.link_type(self.current_dir) == LinkType.EXECUTABLE:
            kw = {'drive_dir': self.ctx.layout.drive_dir,
                  'shit_mode': self.ctx.options.shit_mode}
            item_info.set_official_web_site(it, self.current_dir, self.txt_web.text(), **kw)
            item_info.set_software_version(it, self.current_dir, self.txt_version.text(), **kw)
            item_info.set_wpp_url(it, self.current_dir, self.ctx.layout.upgrades_ini,
                                  self.txt_wpp_url.text(), **kw)
        else:
            it.icon_cache_path = ''     # solo gli eseguibili hanno l'icona in cache
            it.parameters = ''          # ... e i parametri
        if self.icon_changed or not it.icon_cache_path:
            self.update_icon(it)        # bRebuildIcon: IconCacher.UpdateIcon
        self.accept()


# ------------------------------------------------------------------------------
# frmCategory
# ------------------------------------------------------------------------------

class CategoryDialog(_BaseDialog):
    """Proprieta' di una categoria: nome, icona, descrizione."""

    FORM = 'frmCategory'

    def __init__(self, ctx: AppContext, node: MenuNode, parent=None):
        super().__init__(ctx, parent)
        self.node = node
        g = QGridLayout(self)
        self.txt_name = QLineEdit(node.text, objectName='txtCategoryName')
        self.txt_icon = DropLineEdit(lambda p: self.txt_icon.setText(self.relative(p)),
                                     ('.ico', '.exe'))
        self.txt_icon.setObjectName('txtCategoryIcon')
        self.txt_icon.setText(node.icon_source_path)
        self.txt_description = QPlainTextEdit(objectName='txtCategoryDescription')
        self.txt_description.setTabChangesFocus(True)
        self.txt_description.setPlainText(node.description.replace('\r\n', '\n'))
        g.addWidget(self.label('lblOfName', 'Name'), 0, 0, 1, 2)
        g.addWidget(self.txt_name, 1, 0, 1, 2)
        g.addWidget(self.label('lblOfIcon', 'Custom Icon path (optional)'), 2, 0, 1, 2)
        g.addWidget(self.txt_icon, 3, 0)
        g.addWidget(self.button('btnOpenIcon', 'Browse', self.open_icon), 3, 1)
        g.addWidget(self.label('lblOfDescription', 'Short description'), 4, 0, 1, 2)
        g.addWidget(self.txt_description, 5, 0, 1, 2)
        g.addWidget(self.buttons(), 6, 0, 1, 2)
        self.resize(400, 260)

    def open_icon(self) -> None:
        path = self.choose_icon(self.txt_icon.text())
        if path is not None:
            self.txt_icon.setText(path)

    def on_ok(self) -> None:
        if not self.txt_name.text():
            self.warn('MSG_NAME_NOT_INSERTED', 'Name not inserted')
            return
        n = self.node
        self.icon_changed = n.icon_source_path != self.txt_icon.text()
        n.text = self.txt_name.text()
        n.icon_source_path = self.txt_icon.text()
        n.description = self.txt_description.toPlainText().replace('\n', '\r\n')
        if self.icon_changed:
            self.update_icon(n)
        self.accept()


# ------------------------------------------------------------------------------
# frmGroupProgram
# ------------------------------------------------------------------------------

class GroupDialog(_BaseDialog):
    """Proprieta' di un gruppo di programmi: nome, link, opzioni, descrizione."""

    FORM = 'frmGroupProgram'
    last_program_folder = ''

    def __init__(self, ctx: AppContext, group: MenuGroupSoftware, parent=None):
        super().__init__(ctx, parent)
        self.group = group
        self.tabs = QTabWidget()
        self.tabs.setObjectName('TabProperty')
        style = QApplication.style()

        # Generale
        gen = QWidget()
        g = QGridLayout(gen)
        self.txt_name = QLineEdit(group.text, objectName='txtProgramName')
        self.txt_link = QLineEdit(objectName='txtProgramLink')
        self.txt_link.setValidator(QRegularExpressionValidator(LINK_VALIDATOR, self.txt_link))
        self.txt_link.textEdited.connect(lambda _t: self.btn_delete.setEnabled(False))
        self.txt_link.textChanged.connect(lambda t: self.btn_add.setEnabled(bool(t)))
        btn_file = QToolButton(objectName='btnOpenFile')
        btn_file.setIcon(style.standardIcon(QStyle.StandardPixmap.SP_FileIcon))
        btn_file.clicked.connect(self.open_file)
        btn_folder = QToolButton(objectName='btnOpenFolder')
        btn_folder.setIcon(style.standardIcon(QStyle.StandardPixmap.SP_DirIcon))
        btn_folder.clicked.connect(self.open_folder)
        self.lsv_links = QListWidget(objectName='lsvLinks')
        self.lsv_links.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.lsv_links.itemSelectionChanged.connect(self.links_selection_changed)
        self.btn_add = self.button('btnAddProgram', 'Add', self.add_link)
        self.btn_replace = self.button('btnReplaceProgram', 'Replace', self.replace_link)
        self.btn_delete = self.button('btnDeleteProgram', 'Delete', self.delete_link)
        self.btn_up = QToolButton(objectName='btnMoveUp')
        self.btn_up.setArrowType(Qt.ArrowType.UpArrow)
        self.btn_up.clicked.connect(lambda: self.move_link(-1))
        self.btn_down = QToolButton(objectName='btnMoveDown')
        self.btn_down.setArrowType(Qt.ArrowType.DownArrow)
        self.btn_down.clicked.connect(lambda: self.move_link(1))
        link_row = QHBoxLayout()
        link_row.addWidget(self.txt_link)
        link_row.addWidget(btn_file)
        link_row.addWidget(btn_folder)
        buttons = QHBoxLayout()
        for w in (self.btn_add, self.btn_replace, self.btn_delete):
            buttons.addWidget(w)
        buttons.addStretch(1)
        buttons.addWidget(self.btn_up)
        buttons.addWidget(self.btn_down)
        g.addWidget(self.label('lblOfName', 'Name'), 0, 0)
        g.addWidget(self.txt_name, 1, 0)
        g.addWidget(self.label('lblOftxtProgramLink', 'Executable/folder/web page path'), 2, 0)
        g.addLayout(link_row, 3, 0)
        g.addLayout(buttons, 4, 0)
        g.addWidget(self.lsv_links, 5, 0)
        self.tabs.addTab(gen, self.t('TabGeneral', 'General'))

        # Descrizione
        desc = QWidget()
        d = QVBoxLayout(desc)
        self.txt_description = QPlainTextEdit(objectName='txtProgramDescription')
        self.txt_description.setTabChangesFocus(True)
        self.txt_description.setPlainText(group.description.replace('\r\n', '\n'))
        d.addWidget(self.label('lblOfDescription', 'Short description'))
        d.addWidget(self.txt_description)
        self.tabs.addTab(desc, self.t('TabDescription', 'Description'))

        # Avanzate
        adv = QWidget()
        a = QGridLayout(adv)
        self.cmb_autorun = self.combo('cmbProgramAutorunMode', self.lang.list(
            'LST_AUTOEXECUTE', 'Never;On startup always;On startup if not running;On shutdown always'))
        self.cmb_window_state = self.combo('cmbProgramWindowState', self.lang.list(
            'LST_WINDOW_STATE', 'Normal;Minimized;Maximized'))
        self.cmb_action_on_exe = self.combo('cmbProgramActionOnExe', self.lang.list(
            'LST_ACTION_ON_EXE', 'Pre-defined;Execute file;Execute and hide;Execute and close'))
        self.chk_as_admin = self.check('chkProgramAsAdmin', 'Run As Admin if up to XP')
        self.chk_not_on_mru = self.check('chkProgramIsNotOnMRU', "Don't insert this software in MRU")
        self.chk_hide = self.check('chkProgramHideSoftwareMenu', 'Hide this software from menu')
        self.txt_icon = DropLineEdit(lambda p: self.txt_icon.setText(self.relative(p)),
                                     ('.ico', '.exe'))
        self.txt_icon.setObjectName('txtProgramIcon')
        self.txt_icon.setText(group.icon_source_path)
        a.addWidget(self.label('lblOfcmbProgramAutorunMode', 'AutoExecute'), 0, 0, 1, 2)
        a.addWidget(self.cmb_autorun, 1, 0, 1, 2)
        a.addWidget(self.label('lblOfcmbProgramWindowState', 'Window State'), 2, 0)
        a.addWidget(self.label('lblOfcmbProgramActionOnExe', 'On execution'), 2, 1)
        a.addWidget(self.cmb_window_state, 3, 0)
        a.addWidget(self.cmb_action_on_exe, 3, 1)
        a.addWidget(self.chk_as_admin, 4, 0, 1, 2)
        a.addWidget(self.chk_not_on_mru, 5, 0, 1, 2)
        a.addWidget(self.chk_hide, 6, 0, 1, 2)
        a.addWidget(self.label('lblOfIcon', 'Custom Icon path (optional)'), 7, 0, 1, 2)
        a.addWidget(self.txt_icon, 8, 0)
        a.addWidget(self.button('btnOpenIcon', 'Browse', self.open_icon), 8, 1)
        a.setRowStretch(9, 1)
        self.tabs.addTab(adv, self.t('TabAdvanced', 'Advanced'))

        box = QVBoxLayout(self)
        box.addWidget(self.tabs)
        box.addWidget(self.buttons())
        self.resize(460, 400)

        ProgramDialog._set_index(self.cmb_autorun, group.autorun_mode)
        ProgramDialog._set_index(self.cmb_window_state, group.window_state)
        ProgramDialog._set_index(self.cmb_action_on_exe, group.action_on_exe)
        self.chk_as_admin.setChecked(group.as_admin)
        self.chk_not_on_mru.setChecked(group.is_not_on_mru)
        self.chk_hide.setChecked(group.hide_software_menu)
        for link in group.links:
            self._add_row(link)
        self.btn_add.setEnabled(False)
        self.links_selection_changed()

    # --- elenco dei link ----------------------------------------------------
    def _link_icon(self, link: str):
        style = QApplication.style()
        try:
            kind = get_link_type(link, self.current_dir)
        except ValueError:
            kind = LinkType.NONE
        pix = {LinkType.EXECUTABLE: QStyle.StandardPixmap.SP_DesktopIcon,
               LinkType.FOLDER: QStyle.StandardPixmap.SP_DirIcon,
               LinkType.URL: QStyle.StandardPixmap.SP_DriveNetIcon}.get(
                   kind, QStyle.StandardPixmap.SP_FileIcon)
        return style.standardIcon(pix)

    def _add_row(self, link: str) -> None:
        self.lsv_links.addItem(QListWidgetItem(self._link_icon(link), link))

    def links(self) -> list[str]:
        return [self.lsv_links.item(i).text() for i in range(self.lsv_links.count())]

    def links_selection_changed(self) -> None:
        selected = bool(self.lsv_links.selectedItems())
        for btn in (self.btn_replace, self.btn_delete, self.btn_up, self.btn_down):
            btn.setEnabled(selected)
        if selected:
            self.txt_link.setText(self.lsv_links.selectedItems()[0].text())

    def add_link(self) -> None:
        if not self.txt_link.text():
            self.warn('MSG_LINK_NOT_INSERTED', 'Link not inserted')
            return
        self._add_row(self.txt_link.text())

    def replace_link(self) -> None:
        if not self.txt_link.text():
            self.warn('MSG_LINK_NOT_INSERTED', 'Link not inserted')
            return
        sel = self.lsv_links.selectedItems()
        if sel:
            # FEDELTA': cambia il testo ma non l'icona della riga.
            sel[0].setText(self.txt_link.text())

    def delete_link(self) -> None:
        sel = self.lsv_links.selectedItems()
        if sel:
            self.lsv_links.takeItem(self.lsv_links.row(sel[0]))

    def move_link(self, step: int) -> None:
        sel = self.lsv_links.selectedItems()
        if not sel:
            return
        row = self.lsv_links.row(sel[0])
        new = row + step
        if 0 <= new < self.lsv_links.count():
            item = self.lsv_links.takeItem(row)
            self.lsv_links.insertItem(new, item)
            self.lsv_links.setCurrentItem(item)

    # --- sfoglia -------------------------------------------------------------
    def _start_folder(self) -> str:
        link = self.txt_link.text()
        if os.path.isfile(link):
            return ntpath.dirname(link)
        if os.path.isdir(link):
            return link
        return ntpath.splitdrive(link)[0] + '\\'

    def open_file(self) -> None:
        start = (GroupDialog.last_program_folder or self.ctx.layout.bin_dir
                 if not self.txt_link.text() else self._start_folder())
        path, _ = QFileDialog.getOpenFileName(self, self.windowTitle(), start,
                                              self.document_filter())
        if path:
            path = os.path.normpath(path)
            GroupDialog.last_program_folder = ntpath.dirname(path)
            self.txt_link.setText(self.relative(path))

    def open_folder(self) -> None:
        start = self.current_dir if not self.txt_link.text() else self._start_folder()
        path = QFileDialog.getExistingDirectory(self, self.windowTitle(), start)
        if path:
            self.txt_link.setText(self.relative(path))

    def open_icon(self) -> None:
        path = self.choose_icon(self.txt_icon.text())
        if path is not None:
            self.txt_icon.setText(path)

    # --- OK ----------------------------------------------------------------
    def on_ok(self) -> None:
        if not self.txt_name.text():
            self.warn('MSG_NAME_NOT_INSERTED', 'Name not inserted')
            return
        g = self.group
        self.icon_changed = g.icon_source_path != self.txt_icon.text()
        g.text = self.txt_name.text()
        g.description = self.txt_description.toPlainText().replace('\n', '\r\n')
        g.icon_source_path = self.txt_icon.text()
        g.autorun_mode = self.cmb_autorun.currentIndex()
        g.window_state = self.cmb_window_state.currentIndex()
        g.action_on_exe = self.cmb_action_on_exe.currentIndex()
        g.as_admin = self.chk_as_admin.isChecked()
        g.is_not_on_mru = self.chk_not_on_mru.isChecked()
        g.hide_software_menu = self.chk_hide.isChecked()
        g.links = self.links()
        if self.icon_changed:
            self.update_icon(g)
        self.accept()
