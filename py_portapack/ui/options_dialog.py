# -*- coding: utf-8 -*-
# ------------------------------------------------------------------------------
#
#           py-PortaPack - finestra Opzioni (frmOption)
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
#  Deriva da App/Forms/frmOption.vb e frmOption.Designer.vb: stesse quattro
#  linguette (Generale, Avanzate, Varie, Drive virtuali), stessi riquadri,
#  stessi controlli con gli stessi nomi (quindi gli stessi testi nei file
#  della lingua) e stessi limiti dei cursori.
#
#  FEDELTA':
#   - OK scrive le opzioni nell'INI e le applica subito (OptionChangesExecuted);
#     Annulla non scrive niente;
#   - il cursore dell'opacita' cambia subito la trasparenza della finestra;
#   - l'icona della tray va scelta sul drive della suite (IsWppDrivePath),
#     altrimenti MSG_SELECT_INTO_WPP_DRIVE;
#   - "Elimina MRU", "Rimuovi tutti i backup" e "Reset 'Non domandare piu''"
#     agiscono subito, come nell'originale (non aspettano OK);
#   - "Esegui all'avvio di Windows" usa la chiave Run di HKCU; e' disattivato
#     (con il pulsante di reset) se la chiave punta a un'altra copia del menu.
#
#  Differenze volute:
#   - "wpp Home Page" diventa "Home Page" (il rebranding tocca solo
#     "winPenPack" e "wPP launcher");
#   - nella lista delle lingue ci sono solo quelle con un file della lingua
#     (come COptions.ShowAllCulture = False), col nome nella loro lingua;
#   - i drive virtuali si modificano in una tabella (lettera, cartella)
#     invece del controllo SubstDrivesList; vengono salvati nell'INI come
#     nell'originale e, se l'elenco cambia, OK smonta i vecchi e monta i nuovi
#     (SubstVerify: SubstController.OnStop(True), 1,5 s, OnStart).
#
# ------------------------------------------------------------------------------
"""OptionsDialog (frmOption): le opzioni del menu."""

from __future__ import annotations

import ntpath
import os
import string
import time
from typing import TYPE_CHECKING

from PySide6.QtCore import QLocale, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDialog,
                               QDialogButtonBox, QFileDialog, QGridLayout, QGroupBox,
                               QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMessageBox,
                               QPushButton, QSlider, QTableWidget, QTableWidgetItem,
                               QTabWidget, QToolButton, QVBoxLayout, QWidget)

from ..i18n import lang_dir_files
from ..model.backup import clear_backup
from ..model.paths import absolute_to_meta_relative, absolute_to_relative, relative_to_absolute
from ..shell import autostart, subst
from .icons import app_icon

if TYPE_CHECKING:                       # pragma: no cover
    from ..app import AppContext

FORM = 'frmOption'


class OptionsDialog(QDialog):
    """frmOption."""

    def __init__(self, ctx: AppContext, window=None):
        super().__init__(window)
        self.ctx = ctx
        self.lang = ctx.lang
        self.options = ctx.options
        self.window_ref = window
        self.current_dir = ctx.layout.root_dir
        self.setObjectName(FORM)
        self.setWindowTitle(self.lang.title(FORM, 'Options'))
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self.tray_icon = self.options.tray_icon_path      # m_sTrayIcon (assoluto)
        self.subst_changed = False
        self.subst_skipped: list[str] = []                # unita' da segnalare dopo OK
        self.hotkey_changed = False

        self.tabs = QTabWidget()
        self.tabs.setObjectName('TabControl')
        self.tabs.addTab(self._tab_general(), self.t('TabGeneral', 'General'))
        self.tabs.addTab(self._tab_advanced(), self.t('TabAvanzate', 'Advanced'))
        self.tabs.addTab(self._tab_misc(), self.t('TabVarie', 'Misc'))
        self.tabs.addTab(self._tab_drives(), self.t('TabVirtualDrives', 'Virtual Drives').strip())

        box = QDialogButtonBox()
        ok = box.addButton(self.t('btnOk', 'OK'), QDialogButtonBox.ButtonRole.AcceptRole)
        ok.setObjectName('btnOk')
        cancel = box.addButton(self.t('btnCancel', 'Cancel'),
                               QDialogButtonBox.ButtonRole.RejectRole)
        cancel.setObjectName('btnCancel')
        box.accepted.connect(self.on_ok)
        box.rejected.connect(self.reject)

        lay = QVBoxLayout(self)
        lay.addWidget(self.tabs)
        lay.addWidget(box)
        self.load()

    # ------------------------------------------------------------------
    # Costruzione
    # ------------------------------------------------------------------
    def t(self, control: str, default: str) -> str:
        return self.lang.text(FORM, control, default)

    def _check(self, name: str, default: str) -> QCheckBox:
        chk = QCheckBox(self.t(name, default))
        chk.setObjectName(name)
        setattr(self, name, chk)
        return chk

    def _button(self, name: str, default: str, slot) -> QPushButton:
        btn = QPushButton(self.t(name, default))
        btn.setObjectName(name)
        btn.clicked.connect(slot)
        setattr(self, name, btn)
        return btn

    def _group(self, name: str, default: str) -> tuple[QGroupBox, QGridLayout]:
        grp = QGroupBox(self.t(name, default))
        grp.setObjectName(name)
        grid = QGridLayout(grp)
        return grp, grid

    def _slider(self, name: str, minimum: int, maximum: int, tick: int = 1,
                value_label: str = '') -> QWidget:
        sld = QSlider(Qt.Orientation.Horizontal)
        sld.setObjectName(name)
        sld.setRange(minimum, maximum)
        sld.setTickPosition(QSlider.TickPosition.TicksBelow)
        sld.setTickInterval(tick)
        sld.setPageStep(tick)
        sld.setMinimumWidth(110)
        setattr(self, name, sld)
        holder = QWidget()
        h = QHBoxLayout(holder)
        h.setContentsMargins(0, 0, 0, 0)
        h.addWidget(sld)
        if value_label:
            lbl = QLabel()
            lbl.setObjectName(value_label)
            lbl.setMinimumWidth(18)
            setattr(self, value_label, lbl)
            sld.valueChanged.connect(lambda v, l=lbl: l.setText(str(v)))
            h.addWidget(lbl)
        return holder

    @staticmethod
    def _page(*groups) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        for g in groups:
            lay.addWidget(g)
        lay.addStretch(1)
        return page

    def _tab_general(self) -> QWidget:
        start, g = self._group('fraGeneralStart', 'Startup')
        self.btnResetSystemStartup = QToolButton()
        self.btnResetSystemStartup.setObjectName('btnResetSystemStartup')
        self.btnResetSystemStartup.setText('!')
        self.btnResetSystemStartup.clicked.connect(self.reset_system_startup)
        row = QHBoxLayout()
        row.addWidget(self.btnResetSystemStartup)
        row.addWidget(self._check('chkStartOnWindowsStartup',
                                  'Run py-PortaPack on Windows startup'), 1)
        g.addLayout(row, 0, 0)
        g.addWidget(self._check('chkStartUpShowPanel', 'Show window on startup'), 1, 0)
        g.addWidget(self._check('chkActiveAutorun', 'Enable autorun'), 2, 0)
        g.addWidget(self._check('chkAutorunInf', 'Create Autorun.inf'), 3, 0)

        win, g = self._group('fraGeneralWindow', 'Window')
        g.addWidget(self._check('chkHoldSize', 'Lock window size'), 0, 0)
        g.addWidget(self._check('chkMainOnTop', 'Always on top'), 1, 0)
        g.addWidget(self._check('chkWindowTitleSmall', 'ToolWindow style'), 2, 0)
        lbl = QLabel(self.t('lblOfOpacity', 'Window opacity'))
        lbl.setObjectName('lblOfOpacity')
        g.addWidget(lbl, 3, 0)
        g.addWidget(self._slider('trkOpacity', 0, 100, 10), 3, 1)
        self.trkOpacity.valueChanged.connect(self.opacity_changed)
        g.addWidget(self._check('chkDockEnabled', 'Dock'), 4, 0)
        g.addWidget(self._slider('trkDockBorderPercentage', 0, 40, 10), 4, 1)

        tabs, g = self._group('fraGeneralTabs', 'Tabs')
        g.addWidget(self._check('chkHideSearch', 'Hide search tab'), 0, 0)
        g.addWidget(self._check('chkHideStats', 'Hide statistics tab'), 1, 0)
        return self._page(start, win, tabs)

    def _tab_advanced(self) -> QWidget:
        rec, g = self._group('fraAdvancedRecents', 'Recents')
        g.addWidget(self._check('chkActiveMRU', 'Enable MRU'), 0, 0, 1, 2)
        g.addWidget(self._check('chkActiveSubMenuMRU', 'MRU in a submenu'), 1, 0, 1, 2)
        lbl = QLabel(self.t('lblOfMRUNumber', 'MRU max number'))
        lbl.setObjectName('lblOfMRUNumber')
        g.addWidget(lbl, 2, 0)
        g.addWidget(self._slider('trkMRUNumber', 0, 10, 1, 'lblValueOfTrkMRU'), 2, 1)
        g.addWidget(self._button('btnClearMRU', 'Clear MRU', self.clear_mru), 3, 0, 1, 2,
                    Qt.AlignmentFlag.AlignHCenter)

        bak, g = self._group('fraAdvancedBackup', 'Backup')
        g.addWidget(self._check('chkActiveBackup', 'Enable backup'), 0, 0, 1, 2)
        lbl = QLabel(self.t('lblOfBackupNumber', 'Backup max number'))
        lbl.setObjectName('lblOfBackupNumber')
        g.addWidget(lbl, 1, 0)
        g.addWidget(self._slider('trkBackupNumber', 0, 10, 1, 'lblValueOfTrkBackupNumber'), 1, 1)
        g.addWidget(self._button('btnClearBackup', 'Remove all backups', self.clear_backups),
                    2, 0, 1, 2, Qt.AlignmentFlag.AlignHCenter)

        oth, g = self._group('fraAdvancedOtherFuntions', 'Other functions')
        g.addWidget(self._check('chkActiveHotKey', 'Enable HotKey'), 0, 0, 1, 2)
        g.addWidget(self._check('chkExpertMode', 'Expert Mode'), 1, 0, 1, 2)
        g.addWidget(self._check('chkAutomaticSearch', 'Automatic search'), 2, 0, 1, 2)
        lbl = QLabel(self.t('lblOfSearchCharNumber', 'Minimum Characters'))
        lbl.setObjectName('lblOfSearchCharNumber')
        g.addWidget(lbl, 3, 0)
        g.addWidget(self._slider('trkSearchCharNumber', 1, 8, 1,
                                 'lblValueOftrkSearchCharNumber'), 3, 1)
        g.addWidget(self._button('btnClearDontAskAgain', "Reset 'Don't ask again'",
                                 self.clear_dont_ask_again), 4, 0, 1, 2,
                    Qt.AlignmentFlag.AlignLeft)
        return self._page(rec, bak, oth)

    def _tab_misc(self) -> QWidget:
        url, g = self._group('fraURL', 'URL')
        lbl = QLabel(self.t('lblOfwppHomePage', 'Home Page').replace('wpp ', ''))
        lbl.setObjectName('lblOfwppHomePage')
        self.txtwppHomePage = QLineEdit()
        self.txtwppHomePage.setObjectName('txtwppHomePage')
        g.addWidget(lbl, 0, 0)
        g.addWidget(self.txtwppHomePage, 0, 1)

        web, g = self._group('fraWebUpgrades', 'Web Upgrades')
        g.addWidget(self._check('chkAutoWebCheck', 'Automatic'), 0, 0, 1, 2)
        lbl = QLabel(self.t('lblOfDownloadURL', 'Download List'))
        lbl.setObjectName('lblOfDownloadURL')
        self.txtDownloadURL = QLineEdit()
        self.txtDownloadURL.setObjectName('txtDownloadURL')
        g.addWidget(lbl, 1, 0)
        g.addWidget(self.txtDownloadURL, 1, 1)

        cul, g = self._group('fraMiscCulture', 'Language (restart required)')
        g.addWidget(self._check('chkAutomaticCulture', 'Automatic'), 0, 0)
        self.cmbLanguage = QComboBox()
        self.cmbLanguage.setObjectName('cmbLanguage')
        for code in lang_dir_files(self.ctx.layout):
            name = QLocale(code).nativeLanguageName() or code
            self.cmbLanguage.addItem(name[:1].upper() + name[1:], code)
        g.addWidget(self.cmbLanguage, 0, 1)
        self.chkAutomaticCulture.toggled.connect(
            lambda on: self.cmbLanguage.setEnabled(not on))

        tray, g = self._group('fraMiscTrayIcon', 'TrayIcon')
        g.addWidget(self._check('chkActiveTrayIcon', 'Enable TrayIcon'), 0, 0, 1, 2)
        lbl = QLabel(self.t('lblOfLeftClick', 'Left click'))
        lbl.setObjectName('lblOfLeftClick')
        self.cmbLeftClick = QComboBox()
        self.cmbLeftClick.setObjectName('cmbLeftClick')
        self.cmbLeftClick.addItems(self.lang.list('LST_ACTION_TRAYICON',
                                                  'No action;Show window;Show menu'))
        g.addWidget(lbl, 1, 0)
        g.addWidget(self.cmbLeftClick, 1, 1)
        g.addWidget(self._check('chkSwapTrayClicks',
                                'Swap left and right click (left search, right menu)'), 2, 0, 1, 2)
        self.picTrayIcon = QLabel()
        self.picTrayIcon.setObjectName('picTrayIcon')
        self.picTrayIcon.setFixedSize(36, 36)
        self.picTrayIcon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        row = QHBoxLayout()
        row.addWidget(self.picTrayIcon)
        row.addWidget(self._button('btnOpenIcon', 'Choose icon', self.open_icon))
        row.addWidget(self._button('btnResetIcon', 'Reset icon', self.reset_icon))
        row.addStretch(1)
        g.addLayout(row, 3, 0, 1, 2)
        return self._page(url, web, cul, tray)

    def _tab_drives(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        self.ctlSubstDrivesList = QTableWidget(0, 2)
        self.ctlSubstDrivesList.setObjectName('ctlSubstDrivesList')
        self.ctlSubstDrivesList.setHorizontalHeaderLabels(
            [self.lang.text(FORM, 'ctlSubstDrivesList', 'Virtual Drive',
                            'VirtualDriveDescription').strip(),
             self.lang.text(FORM, 'ctlSubstDrivesList', 'Folder',
                            'BrowseFolderDescription').strip()])
        self.ctlSubstDrivesList.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.Stretch)
        self.ctlSubstDrivesList.verticalHeader().setVisible(False)
        self.ctlSubstDrivesList.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.ctlSubstDrivesList.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.ctlSubstDrivesList.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.ctlSubstDrivesList.cellDoubleClicked.connect(lambda r, _c: self.browse_drive(r))
        lay.addWidget(self.ctlSubstDrivesList)

        row = QHBoxLayout()
        self.cmbDrive = QComboBox()
        self.cmbDrive.setObjectName('cmbDrive')
        self.cmbDrive.addItems([f'{c}:' for c in string.ascii_uppercase[3:]])
        add = QPushButton('+')
        add.setObjectName('btnAddDrive')
        add.setToolTip(self.lang.text(FORM, 'ctlSubstDrivesList', 'Add a new virtual drive',
                                      'ToolTipTextOfAdd'))
        add.clicked.connect(self.add_drive)
        browse = QPushButton('...')
        browse.setObjectName('btnFindFolder')
        browse.setToolTip(self.lang.text(FORM, 'ctlSubstDrivesList', 'Select the folder',
                                         'ToolTipTextOfFindFolder'))
        browse.clicked.connect(lambda: self.browse_drive(self.ctlSubstDrivesList.currentRow()))
        remove = QPushButton('-')
        remove.setObjectName('btnRemoveDrive')
        remove.setToolTip(self.lang.text(FORM, 'ctlSubstDrivesList',
                                         'Remove the selected virtual drive',
                                         'ToolTipTextOfRemove'))
        remove.clicked.connect(self.remove_drive)
        row.addWidget(self.cmbDrive)
        row.addWidget(add)
        row.addWidget(browse)
        row.addWidget(remove)
        row.addStretch(1)
        lay.addLayout(row)
        lay.addWidget(self._check('chkSubstAlsoAsAdmin', 'Apply also as Administrator'))
        lay.addWidget(self._check('chkLeaveDrivesOnExit', 'Leave drives mounted on exit'))
        return page

    # ------------------------------------------------------------------
    # frmOption_Load / btnOk_Click
    # ------------------------------------------------------------------
    def load(self) -> None:
        o = self.options
        allowed = autostart.allowed()
        self.chkStartOnWindowsStartup.setChecked(allowed and autostart.enabled())
        self.chkStartOnWindowsStartup.setEnabled(allowed)
        self.btnResetSystemStartup.setVisible(not allowed)
        self.chkStartUpShowPanel.setChecked(o.start_up_show_panel)
        self.chkActiveAutorun.setChecked(o.active_autorun)
        self.chkAutorunInf.setChecked(o.autorun_inf)
        self.chkHoldSize.setChecked(o.hold_size)
        self.chkMainOnTop.setChecked(o.main_on_top)
        self.chkWindowTitleSmall.setChecked(o.window_title_small)
        self.trkOpacity.blockSignals(True)
        self.trkOpacity.setValue(int(round(o.opacity * 100)))
        self.trkOpacity.blockSignals(False)
        self.chkDockEnabled.setChecked(o.dock_enabled)
        self.trkDockBorderPercentage.setValue(max(0, min(40, o.dock_border_percentage)))
        self.chkHideSearch.setChecked(o.hide_search)
        self.chkHideStats.setChecked(o.hide_stats)
        self.chkActiveMRU.setChecked(o.active_mru)
        self.chkActiveSubMenuMRU.setChecked(o.active_sub_menu_mru)
        self.trkMRUNumber.setValue(o.mru_number)
        self.lblValueOfTrkMRU.setText(str(self.trkMRUNumber.value()))
        self.chkActiveBackup.setChecked(o.active_backup)
        self.trkBackupNumber.setValue(o.backup_number)
        self.lblValueOfTrkBackupNumber.setText(str(self.trkBackupNumber.value()))
        self.chkActiveHotKey.setChecked(o.active_hotkey)
        self.chkExpertMode.setChecked(o.expert_mode)
        self.chkAutomaticSearch.setChecked(o.automatic_search)
        self.trkSearchCharNumber.setValue(o.automatic_search_min_character)
        self.lblValueOftrkSearchCharNumber.setText(str(self.trkSearchCharNumber.value()))
        self.chkActiveTrayIcon.setChecked(o.active_tray_icon)
        self.cmbLeftClick.setCurrentIndex(max(0, min(self.cmbLeftClick.count() - 1,
                                                     o.action_click_left)))
        self.chkSwapTrayClicks.setChecked(o.swap_tray_clicks)
        self.change_icon()
        self.txtwppHomePage.setText(o.wpp_home_page)
        self.txtDownloadURL.setText(o.download_url)
        self.chkAutoWebCheck.setChecked(o.auto_web_check)
        index = self.cmbLanguage.findData((o.culture or '').split('-')[0].lower())
        if index >= 0:
            self.cmbLanguage.setCurrentIndex(index)
        self.chkAutomaticCulture.setChecked(o.automatic_culture)
        self.cmbLanguage.setEnabled(not o.automatic_culture)
        for drive in o.subst_drives():
            self._add_drive_row(drive[:1].upper() + ':',
                                relative_to_absolute(o.subst_path(drive), self.current_dir))
        self.chkSubstAlsoAsAdmin.setChecked(o.subst_also_as_admin)
        self.chkLeaveDrivesOnExit.setChecked(o.leave_drives_on_exit)
        self.subst_changed = False

    def on_ok(self) -> None:
        o = self.options
        if self.chkStartOnWindowsStartup.isEnabled():
            autostart.set_enabled(self.chkStartOnWindowsStartup.isChecked())
        o.start_up_show_panel = self.chkStartUpShowPanel.isChecked()
        o.active_autorun = self.chkActiveAutorun.isChecked()
        o.autorun_inf = self.chkAutorunInf.isChecked()
        o.hold_size = self.chkHoldSize.isChecked()
        o.main_on_top = self.chkMainOnTop.isChecked()
        o.window_title_small = self.chkWindowTitleSmall.isChecked()
        o.opacity = self.trkOpacity.value() / 100
        o.dock_enabled = self.chkDockEnabled.isChecked()
        o.dock_border_percentage = self.trkDockBorderPercentage.value()
        o.hide_search = self.chkHideSearch.isChecked()
        o.hide_stats = self.chkHideStats.isChecked()
        o.active_mru = self.chkActiveMRU.isChecked()
        o.active_sub_menu_mru = self.chkActiveSubMenuMRU.isChecked()
        o.mru_number = self.trkMRUNumber.value()
        o.active_backup = self.chkActiveBackup.isChecked()
        o.backup_number = self.trkBackupNumber.value()
        self.hotkey_changed = o.active_hotkey != self.chkActiveHotKey.isChecked()
        o.active_hotkey = self.chkActiveHotKey.isChecked()
        o.expert_mode = self.chkExpertMode.isChecked()
        o.automatic_search = self.chkAutomaticSearch.isChecked()
        o.automatic_search_min_character = self.trkSearchCharNumber.value()
        o.action_click_left = self.cmbLeftClick.currentIndex()
        o.swap_tray_clicks = self.chkSwapTrayClicks.isChecked()
        o.active_tray_icon = self.chkActiveTrayIcon.isChecked()
        o.tray_icon_path = self.tray_icon
        o.wpp_home_page = self.txtwppHomePage.text()
        o.download_url = self.txtDownloadURL.text()
        o.auto_web_check = self.chkAutoWebCheck.isChecked()
        o.automatic_culture = self.chkAutomaticCulture.isChecked()
        if self.cmbLanguage.currentData():
            o.culture = self.cmbLanguage.currentData()
        o.subst_also_as_admin = self.chkSubstAlsoAsAdmin.isChecked()
        o.leave_drives_on_exit = self.chkLeaveDrivesOnExit.isChecked()
        if self.subst_changed:                          # SubstVerify
            user_dir = self.ctx.layout.user_dir
            subst.on_stop(o, user_dir, execute_anyway=True)
            time.sleep(1.5)                             # Thread.Sleep(1500)
            o.subst_clear()
            for drive, path in self.drive_rows():
                o.set_subst_path(drive, absolute_to_meta_relative(path, self.current_dir))
            self.subst_skipped = subst.on_start(o, user_dir, self.current_dir)
            self.subst_changed = False
        self.accept()

    # ------------------------------------------------------------------
    # Pulsanti
    # ------------------------------------------------------------------
    def opacity_changed(self, value: int) -> None:
        """trkOpacity_ValueChanged: frmMain.Opacity cambia subito."""
        if self.window_ref is not None:
            self.window_ref.setWindowOpacity(value / 100)

    def reset_system_startup(self) -> None:
        """btnResetSystemStartup_Click: toglie la voce di un'altra copia."""
        autostart.remove()
        self.chkStartOnWindowsStartup.setEnabled(True)
        self.btnResetSystemStartup.setVisible(False)

    def clear_mru(self) -> None:
        """btnClearMRU_Click."""
        self.ctx.mru.clear()
        self.ctx.mru.save(self.options)

    def clear_backups(self) -> None:
        """btnClearBackup_Click: Provider.ClearBackUp."""
        layout = self.ctx.layout
        clear_backup(layout.backup_dir, layout.names.backup_prefix)

    def clear_dont_ask_again(self) -> None:
        """btnClearDontAskAgain_Click: ConfirmNoYes(MSG_ARE_YOU_SURE)."""
        answer = QMessageBox.question(self, self.windowTitle(),
                                      self.lang.message('MSG_ARE_YOU_SURE', 'Are you sure?'),
                                      QMessageBox.StandardButton.Yes
                                      | QMessageBox.StandardButton.No,
                                      QMessageBox.StandardButton.No)
        if answer == QMessageBox.StandardButton.Yes:
            self.options.reset_dont_ask_again()

    def open_icon(self) -> None:
        """btnOpenIcon_Click: un .ico sul drive della suite."""
        if self.tray_icon:
            start = ntpath.dirname(self.tray_icon)
        else:
            start = self.ctx.layout.icons_dir
            if not os.path.isdir(start):
                start = self.ctx.layout.cache_dir
        flt = self.lang.string('DES_FILES_SUPPORTED', 'Supported files') + ' (*.ico)'
        path, _ = QFileDialog.getOpenFileName(self, self.windowTitle(), start, flt)
        if not path:
            return
        path = os.path.normpath(path)
        if ':' in absolute_to_relative(path, self.current_dir):     # IsWppDrivePath
            QMessageBox.warning(self, self.windowTitle(),
                                self.lang.message('MSG_SELECT_INTO_WPP_DRIVE',
                                                  'You must select a path in the wpp drive'))
            return
        self.tray_icon = path
        self.change_icon()

    def reset_icon(self) -> None:
        self.tray_icon = ''
        self.change_icon()

    def change_icon(self) -> None:
        """ChangeIcon: l'icona scelta o quella del menu se non si legge."""
        icon = QIcon(self.tray_icon) if self.tray_icon and os.path.isfile(self.tray_icon) else None
        if icon is None or icon.isNull():
            self.tray_icon = ''
            icon = app_icon(self.options.pack_name)
        self.picTrayIcon.setPixmap(icon.pixmap(32, 32))

    # ------------------------------------------------------------------
    # Drive virtuali
    # ------------------------------------------------------------------
    def _add_drive_row(self, drive: str, path: str) -> int:
        table = self.ctlSubstDrivesList
        row = table.rowCount()
        table.insertRow(row)
        table.setItem(row, 0, QTableWidgetItem(drive))
        table.setItem(row, 1, QTableWidgetItem(path))
        return row

    def drive_rows(self) -> list[tuple[str, str]]:
        table = self.ctlSubstDrivesList
        return [(table.item(r, 0).text(), table.item(r, 1).text())
                for r in range(table.rowCount())]

    def add_drive(self) -> None:
        drive = self.cmbDrive.currentText()
        if any(d.upper() == drive.upper() for d, _p in self.drive_rows()):
            QMessageBox.warning(self, self.windowTitle(),
                                self.lang.message('MSG_DRIVE_ALREADY_USED',
                                                  'Drive already used'))
            return
        folder = QFileDialog.getExistingDirectory(
            self, self.lang.text(FORM, 'ctlSubstDrivesList', 'Select the folder',
                                 'BrowseFolderDescription'), self.current_dir)
        if not folder:
            return
        row = self._add_drive_row(drive, os.path.normpath(folder))
        self.ctlSubstDrivesList.selectRow(row)
        self.subst_changed = True

    def browse_drive(self, row: int) -> None:
        if row < 0:
            return
        item = self.ctlSubstDrivesList.item(row, 1)
        folder = QFileDialog.getExistingDirectory(
            self, self.lang.text(FORM, 'ctlSubstDrivesList', 'Select the folder',
                                 'BrowseFolderDescription'), item.text() or self.current_dir)
        if folder:
            item.setText(os.path.normpath(folder))
            self.subst_changed = True

    def remove_drive(self) -> None:
        row = self.ctlSubstDrivesList.currentRow()
        if row >= 0:
            self.ctlSubstDrivesList.removeRow(row)
            self.subst_changed = True


__all__ = ['OptionsDialog']
