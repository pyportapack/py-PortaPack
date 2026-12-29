# -*- coding: utf-8 -*-
# ------------------------------------------------------------------------------
#
#                   py-PortaPack - finestra principale e tray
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
#  Deriva da App/Forms/frmMain.vb e dai controller in App/Forms/frmMain/
#  (TreeController, TabSearchController, TabStatsController, TabAboutController,
#  NotifyIconController, AbstractMenuProcessor).
#  Schede: Lista (albero del menu), Cerca, Statistiche, About. I testi
#  vengono dai file della lingua ([frmMain]), con gli stessi nomi dei controlli
#  dell'originale.
#
#  Comportamento ripreso dall'originale:
#   - doppio clic o Invio su una voce la avvia; poi, secondo "Azione
#     all'esecuzione", la finestra si riduce a icona o il programma si chiude;
#   - con l'icona nella tray la X nasconde la finestra; il menu si salva
#     sempre all'uscita (e con "Salva lista");
#   - posizione, dimensione e carattere dell'albero vengono dall'INI;
#   - il menu della tray ha: Configurazione, Home, Salva lista, le voci del
#     menu (quelle nascoste con "Nascondi nel menu" restano fuori), i recenti
#     (in radice o nel sottomenu "Recenti"), Esci;
#   - la casella di ricerca si svuota quando prende il fuoco; con la ricerca
#     automatica il pulsante Cerca e' nascosto e si cerca mentre si scrive.
#
#  "Installa Software..." (tsmInstallSoftware) e gli
#  .zip trascinati: shell/installer.py estrae il pacchetto, poi le voci vanno
#  nella categoria (AddInstalledElementToTree: se c'e' gia' una voce con lo
#  stesso collegamento e parametri, o con lo stesso nome, si aggiorna solo
#  l'icona). La categoria e' quella di [Group] dell'INI del launcher se c'e'
#  (PIANO §8.10, creata in radice se manca), altrimenti quella scelta.
#  Differenza voluta: il comando e' sempre attivo (l'originale solo su una
#  categoria); su una voce o un separatore vale la sua categoria, senza
#  selezione la radice del menu.
#
#  Voci di informazione (2.0b2): Home page del programma, "Cerca su
#  py-PortaPack" (pagina di download, cartella py-Software su SourceForge o
#  ricerca nel repository py-Software al posto di winpenpack.com), X Credits
#  (ui/about_author.py) e, con la modalita' esperto, X Expert: Edit Ini, Edit
#  Log, Log attivo, Cartelle personali. "Associazioni e protocolli" c'e' ma e'
#  disattivata (sospese, PIANO §8.7). Differenza voluta: tsmExpandAll (il menu
#  che nasconde le voci meno usate) non c'e', il menu e' sempre completo;
#  tsmFindFile, tsmImportList e tsmExportList erano nascosti anche nell'originale.
#
#  Novita' della 2.0b2 (M4-M5): collegamenti sul Desktop e in "Invia a"
#  (shell/shortcuts.py), elevazione globale con la copia di supporto
#  (shell/elevation.py), procedura guidata dei portatili
#  (ui/wizard_import.py), Esporta / Rimuovi software (ui/files_list.py,
#  shell/repackage.py), controllo degli aggiornamenti anche all'avvio
#  (shell/upgrades.py, ui/upgrades_dialog.py) con l'avviso cliccabile.
#
#  Altre differenze:
#   - oltre alle finestre Proprieta' il nome si cambia anche con F2
#     direttamente nell'albero;
#   - "Sposta elementi" usa anche il trascinamento nell'albero;
#   - un file o una cartella trascinati da Esplora risorse su una categoria
#     diventano una voce (InstallThisElement: cartella -> InstallFolder,
#     .exe e .bat -> InstallPortable con la procedura guidata in
#     ui/wizard_import.py, altro -> InstallGenericFile); gli .zip si
#     installano (con Ctrl diventano una voce normale).
#
#  Aggancio ai bordi (SnappedForm): a fine spostamento o ridimensionamento
#  (WM_EXITSIZEMOVE, l'originale usava WM_NCLBUTTONDOWN + WM_NCMOUSEMOVE),
#  con DockEnabled e DockBorderPercentage dell'INI; il calcolo e' in
#  ui/startup.py (dock_position).
#
# ------------------------------------------------------------------------------
"""MainWindow: la finestra del menu con l'albero, la ricerca e l'icona nella tray."""

from __future__ import annotations

import ctypes
import ctypes.wintypes
import getpass
import ntpath
import os
import platform
import shutil
import tempfile
import threading
import urllib.parse
import zipfile
from typing import TYPE_CHECKING

from PySide6.QtCore import (QAbstractNativeEventFilter, QEvent, QObject, QPoint, QSize, Qt,
                            QTimer, Signal)
from PySide6.QtGui import QAction, QCursor, QDrag, QFont, QIcon, QKeySequence
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox,
                               QFileDialog, QFormLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel,
                               QLineEdit, QMainWindow, QMenu, QMessageBox, QProgressDialog, QPushButton,
                               QSystemTrayIcon, QTableWidget, QTableWidgetItem, QTabWidget,
                               QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget, QWidgetAction)

from .. import VERSION
from ..model import item_info
from ..model.menu import (ActionOnExe, LeafType, LinkType, MenuComponent, MenuGroupSoftware,
                          MenuItem, MenuLeaf, MenuNode, MenuSeparator)
from ..model.menu_xml import save_menu
from ..model.options import ACTION_CLICK_SHOW_MENU, ACTION_CLICK_SHOW_WINDOW, DEFAULT_HOME_PAGE
from ..model.search import search_items
from ..shell import winapi
from ..shell import installer
from ..shell import upgrades
from ..shell.hotkeys import WM_HOTKEY, HotKeyManager
from ..shell.launch import ShellError
from ..shell.shortcuts import ShortcutManager
from .about_author import XCredits, XCreditsDialog
from .icons import IconProvider, app_icon
from .properties import CategoryDialog, GroupDialog, ProgramDialog
from .startup import dock_position
from .tray_search import (EXTRA_WIDTH, TRAY_TITLE, SearchPopup, fit_text, make_config_buttons,
                          make_exit_button, max_menu_width, menu_header, popup_position,
                          style_tray_menu)

if TYPE_CHECKING:                       # pragma: no cover
    from ..app import AppContext

FORM = 'frmMain'
ROLE = Qt.ItemDataRole.UserRole
SEPARATOR_TEXT = '─' * 12
WM_EXITSIZEMOVE = 0x0232
PACKAGE_EXTENSIONS = ('.zip', '.7z')
PORTABLE_EXTENSIONS = ('.exe', '.bat')
HOME_URL = DEFAULT_HOME_PAGE
QWIDGETSIZE_MAX = (1 << 24) - 1
TAGLINE = 'Your portable software suite, powered by Python.'
SF_PY_SOFTWARE_URL = 'https://sourceforge.net/projects/py-portapack/files/py-Software/'
# Controllo automatico degli aggiornamenti all'avvio (i test lo spengono).
AUTO_UPGRADE_CHECK = True
AUTO_UPGRADE_DELAY_MS = 5000


class _UpgradeSignals(QObject):
    """Risultato del controllo aggiornamenti, dal thread all'interfaccia."""
    done = Signal(object)


class HotKeyFilter(QAbstractNativeEventFilter):
    """frmMain.WndProc: WM_HOTKEY -> la voce registrata con quell'id.

    Le HotKey sono registrate senza finestra (hwnd NULL, vedi shell.hotkeys):
    il messaggio arriva alla coda del thread e Qt lo passa ai filtri.
    """

    def __init__(self, window: 'MainWindow'):
        super().__init__()
        self.window = window

    def nativeEventFilter(self, event_type, message):
        if bytes(event_type) in (b'windows_generic_MSG', b'windows_dispatcher_MSG'):
            msg = ctypes.wintypes.MSG.from_address(int(message))
            if msg.message == WM_HOTKEY:
                hotkey_id = int(msg.wParam)
                QTimer.singleShot(0, lambda: self.window.on_hotkey(hotkey_id))
                return True, 0
        return False, 0


def count_components(root: MenuNode) -> tuple[int, int]:
    """TabStatsController: (programmi, categorie); i separatori non contano."""
    programs = categories = 0
    for comp in root.walk():
        if isinstance(comp, MenuNode):
            categories += 1
        elif isinstance(comp, MenuLeaf) and comp.leaf_type != LeafType.SEPARATOR:
            programs += 1
    return programs, categories


class MenuTree(QTreeWidget):
    """TreeViewEx: spostamenti interni piu' i file trascinati da Esplora risorse.

    m_DragOverFromExplorer: si accetta solo sopra una categoria, che viene
    selezionata; m_Tree_DragDrop: un solo file o cartella esistente, Ctrl
    (KeyState 8) = modalita' alternativa.
    """

    def __init__(self, on_files_dropped, on_moved=None, parent=None):
        super().__init__(parent)
        self.on_files_dropped = on_files_dropped
        self.on_moved = on_moved or (lambda item: None)

    # --- spostamenti interni (m_DragOverFromNodeEx / MoveNode) ----------
    def _container(self, item: QTreeWidgetItem | None) -> QTreeWidgetItem:
        return item if item is not None else self.invisibleRootItem()

    def drop_target(self, target: QTreeWidgetItem | None, position
                    ) -> tuple[QTreeWidgetItem, int] | None:
        """(contenitore, indice) per un rilascio, o None se non e' permesso."""
        Pos = QAbstractItemView.DropIndicatorPosition
        if target is None or position == Pos.OnViewport:
            root = self.invisibleRootItem()
            return root, root.childCount()
        if position == Pos.OnItem:
            # 1) non si entra sotto una voce: solo nelle categorie
            if not isinstance(target.data(0, ROLE), MenuNode):
                return None
            return target, target.childCount()
        parent = self._container(target.parent())
        index = parent.indexOfChild(target)
        return parent, index + (1 if position == Pos.BelowItem else 0)

    def can_move(self, item: QTreeWidgetItem, container: QTreeWidgetItem) -> bool:
        """Non dentro se stessa o un suo discendente."""
        node = container
        while node is not None:
            if node is item:
                return False
            node = node.parent()
        return True

    def move_item(self, item: QTreeWidgetItem, target: QTreeWidgetItem | None, position) -> bool:
        """MoveNode: sposta la voce; restituisce False se non e' permesso."""
        found = self.drop_target(target, position)
        if found is None or not self.can_move(item, found[0]):
            return False
        container, index = found
        old_parent = self._container(item.parent())
        old_index = old_parent.indexOfChild(item)
        if old_parent is container and old_index < index:
            index -= 1
        if old_parent is container and old_index == index:
            return False
        expanded = item.isExpanded()
        old_parent.takeChild(old_index)
        container.insertChild(index, item)
        item.setExpanded(expanded)
        if container is not self.invisibleRootItem():
            container.setExpanded(True)
        self.setCurrentItem(item)
        self.on_moved(item)
        return True

    def _external(self, event) -> bool:
        return event.source() is not self and event.mimeData().hasUrls()

    def _category_at(self, event) -> QTreeWidgetItem | None:
        item = self.itemAt(event.position().toPoint())
        if item is not None and isinstance(item.data(0, ROLE), MenuNode):
            return item
        return None

    def dragEnterEvent(self, event) -> None:
        if self._external(event):
            event.acceptProposedAction()
            return
        super().dragEnterEvent(event)

    def startDrag(self, supported_actions) -> None:
        """Trascinamento interno: lo spostamento lo fa move_item nel dropEvent.

        Con QAbstractItemView.startDrag, su Windows il risultato del drag torna
        come MoveAction e la vista toglieva di nuovo la voce gia' spostata
        (spariva dall'albero ma restava nel menu salvato).
        """
        items = self.selectedItems()
        if not items:
            return
        drag = QDrag(self)
        drag.setMimeData(self.mimeData(items))
        rect = self.visualItemRect(items[0])
        drag.setPixmap(self.viewport().grab(rect))
        drag.setHotSpot(self.viewport().mapFromGlobal(QCursor.pos()) - rect.topLeft())
        drag.exec(Qt.DropAction.MoveAction)

    def _internal_target(self, event):
        item = self.currentItem()
        if item is None:
            return None, None, None
        return item, self.itemAt(event.position().toPoint()), self.dropIndicatorPosition()

    def dragMoveEvent(self, event) -> None:
        if event.source() is self:
            super().dragMoveEvent(event)        # indicatore di inserimento
            item, target, position = self._internal_target(event)
            found = None if item is None else self.drop_target(target, position)
            if found is None or not self.can_move(item, found[0]):
                event.ignore()
            else:
                event.setDropAction(Qt.DropAction.MoveAction)
                event.accept()
            return
        if self._external(event):
            item = self._category_at(event)
            if item is None:
                event.ignore()
                return
            self.setCurrentItem(item)
            event.setDropAction(Qt.DropAction.CopyAction)
            event.accept()
            return
        super().dragMoveEvent(event)

    def dropEvent(self, event) -> None:
        if event.source() is self:
            item, target, position = self._internal_target(event)
            moved = item is not None and self.move_item(item, target, position)
            # CopyAction: la vista non deve togliere di nuovo la voce (startDrag).
            event.setDropAction(Qt.DropAction.CopyAction)
            event.accept() if moved else event.ignore()
            self.setState(QAbstractItemView.State.NoState)
            self.viewport().update()
            return
        if self._external(event):
            item = self._category_at(event)
            if item is None:
                event.ignore()
                return
            self.setCurrentItem(item)
            paths = [u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()]
            ctrl = bool(event.modifiers() & Qt.KeyboardModifier.ControlModifier)
            event.setDropAction(Qt.DropAction.CopyAction)
            event.accept()
            # BeginInvoke: Esplora risorse non resta bloccato durante la finestra.
            QTimer.singleShot(0, lambda: self.on_files_dropped(paths, ctrl))
            return
        super().dropEvent(event)


class MainWindow(QMainWindow):
    """frmMain."""

    def __init__(self, ctx: AppContext):
        super().__init__()
        self.ctx = ctx
        self.lang = ctx.lang
        self.options = ctx.options
        self.root = ctx.doc.root
        self.icons = IconProvider(ctx.layout.root_dir)
        self.clipboard: tuple[str, MenuComponent] | None = None
        self.quitting = False
        self.last_install_folder = ''
        self.splash = None                  # Globals.SplashForm
        self.dock_enabled = False
        self.dock_border_percentage = 10

        ctx.shell.message = self.show_message
        ctx.shell.notify = self.show_notice
        ctx.shell.executed = self.on_executed
        ctx.mru.changed = self.rebuild_tray_mru

        self.setWindowTitle(self.lang.title(FORM, 'py-PortaPack'))
        self.setWindowIcon(app_icon(self.options.pack_name))
        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)
        self._build_tree_tab()
        self._build_search_tab()
        self._build_stats_tab()
        self._build_about_tab()
        self._build_tray()
        self.load_tree()
        self.restore_layout()
        self.apply_options(startup=True)
        # ProcessGlobalHotKey: RegisterAll dopo il caricamento dell'albero.
        self.hotkeys = HotKeyManager()
        self._hotkey_signature = None
        self.hotkey_filter = HotKeyFilter(self)
        QApplication.instance().installNativeEventFilter(self.hotkey_filter)
        self.register_hotkeys()
        # ProcessShortCuts.OnStart: collegamenti sul Desktop e in "Invia a".
        self.shortcuts = ShortcutManager(self.ctx.layout.root_dir, self.ctx.first_instance,
                                         lambda: self.options.debug_send_to_off)
        self.sync_shortcuts()
        # Controllo degli aggiornamenti: avviso cliccabile e avvio automatico
        # (frmMain_Load: AutoWebCheck e DownloadListURL).
        self.upgrade_pending = False
        self.upgrade_list: list = []
        self.notice_action = None
        self.upgrade_signals = _UpgradeSignals(self)
        self.upgrade_signals.done.connect(self.upgrades_checked)
        self.tray.messageClicked.connect(self.notice_clicked)
        self.act_tray_check_upgrades.setEnabled(bool(self.options.download_url))
        if self.options.auto_web_check and self.options.download_url and AUTO_UPGRADE_CHECK:
            QTimer.singleShot(AUTO_UPGRADE_DELAY_MS, self.check_upgrades)

    # ------------------------------------------------------------------
    # Testi
    # ------------------------------------------------------------------
    def t(self, control: str, default: str, prop: str = 'Text') -> str:
        return self.lang.text(FORM, control, default, prop)

    def action(self, control: str, default: str, slot, menu: QMenu | None = None,
               shortcut=None) -> QAction:
        act = QAction(self.t(control, default), self)
        act.setObjectName(control)
        act.triggered.connect(slot)
        if shortcut is not None:
            act.setShortcut(QKeySequence(shortcut))
            act.setShortcutContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        if menu is not None:
            menu.addAction(act)
        return act

    # ------------------------------------------------------------------
    # Scheda Lista
    # ------------------------------------------------------------------
    def _build_tree_tab(self) -> None:
        self.tree = MenuTree(self.files_dropped, lambda item: self.tree_changed())
        self.tree.setHeaderHidden(True)
        self.tree.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.tree.setAcceptDrops(True)
        self.tree.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.setEditTriggers(QAbstractItemView.EditTrigger.EditKeyPressed)
        self.tree.customContextMenuRequested.connect(self.show_tree_menu)
        self.tree.itemActivated.connect(lambda item, col: self.run_selected(False))
        self.tree.itemChanged.connect(self.on_item_renamed)
        self.tree.currentItemChanged.connect(lambda *a: self.update_actions())
        self.tabs.addTab(self.tree, self.t('TabPageList', 'List'))

        m = self.tree_menu = QMenu(self)
        self.act_run = self.action('tsmAvvio', 'Run', lambda: self.run_selected(False), m)
        self.act_admin = self.action('tsmAsAdmin', 'Run as Administrator',
                                     lambda: self.run_selected(True), m)
        self.act_folder = self.action('tsmOpenProgramFolder', 'Open program folder',
                                      self.open_selected_folder, m)
        m.addSeparator()
        self.action('tsmSaveList', 'Save list', self.save_list_clicked, m)
        self.action('tsmOptions', 'Option', self.show_options, m)
        self.act_install = self.action('tsmInstallSoftware', 'Install Software...',
                                       self.install_software, m)
        # 2.1: qui e non piu' in X Expert, per averla senza la modalita' esperto.
        self.act_remove_sw = self.action('tsmRemoveSwFiles', 'Remove this software',
                                         lambda: self.show_files_list(self.selected(), 'remove'), m)
        self.act_export_sw = self.action('tsmExportXSoftware', 'Export Software',
                                         lambda: self.show_files_list(self.selected(), 'export'), m)
        self.sep_info = m.addSeparator()            # tsmInfoSeparator
        self.act_web_site = self.action('tsmWebSite', 'Program home page',
                                        lambda: self.go_to_web_site(self.selected()), m)
        self.act_wpp_site = self.action('tsmWppWebSite', 'Search on py-PortaPack',
                                        lambda: self.search_on_site(self.selected()), m)
        self.act_x_credits = self.action('tsmXCredits', 'X Credits',
                                         lambda: self.show_x_credits(self.selected()), m)
        self.act_check_upgrades = self.action('tsmCheckUpgrades', 'Check Upgrades',
                                              lambda: self.check_upgrades(manual=True), m)
        self.x_expert = self._build_x_expert(m)
        m.addSeparator()
        edit = m.addMenu(self.t('tsmEditSubMenu', 'Edit'))
        self.act_copy = self.action('tsmCopyElement', 'Copy', self.copy_selected, edit,
                                    QKeySequence.StandardKey.Copy)
        self.act_cut = self.action('tsmCutElement', 'Cut', self.cut_selected, edit,
                                   QKeySequence.StandardKey.Cut)
        self.act_paste = self.action('tsmPasteElement', 'Paste', self.paste, edit,
                                     QKeySequence.StandardKey.Paste)
        self.act_sort = self.action('tsmSortCategoryItems', 'Sort category items',
                                    self.sort_selected, m)
        move = m.addMenu(self.t('tsmTreeFunctions', 'Move items'))
        self.act_up_level = self.action('tsmTreeBranchUp', 'Upper level',
                                        self.move_up_level, move)
        self.act_before = self.action('tsmTreeBranchBefore', 'Before',
                                      lambda: self.move_sibling(-1), move)
        self.act_after = self.action('tsmTreeBranchAfter', 'After',
                                     lambda: self.move_sibling(1), move)
        m.addSeparator()
        self.action('tsmAddCategory', 'Add category', self.add_category, m)
        self.action('tsmAddProgram', 'Add program', self.add_program, m)
        self.act_add_group = self.action('tsmAddProgramsGroup', 'Add programs group',
                                         self.add_group, m)
        self.action('tsmAddFolder', 'Add folder', self.add_folder, m)
        self.act_add_sep = self.action('tsmAddSeparator', 'Add separator', self.add_separator, m)
        self.act_delete = self.action('tsmDeleteItem', 'Delete', self.delete_selected, m,
                                      QKeySequence.StandardKey.Delete)
        m.addSeparator()
        self.act_property = self.action('tsmProperty', 'Properties', self.edit_selected, m)
        for act in (self.act_copy, self.act_cut, self.act_paste, self.act_delete):
            self.tree.addAction(act)

    def _build_x_expert(self, menu: QMenu) -> QMenu:
        """tsmXExpert: visibile solo con la modalita' esperto (COptions.ExpertMode)."""
        x = menu.addMenu(self.t('tsmXExpert', 'X Expert'))
        x.menuAction().setObjectName('tsmXExpert')
        self.act_edit_x_ini = self.action('tsmEditXIni', 'Edit Ini',
                                          lambda: self.edit_x_ini(self.selected()), x)
        self.act_edit_x_log = self.action('tsmEditXLog', 'Edit Log',
                                          lambda: self.edit_x_log(self.selected()), x)
        self.act_toggle_x_log = self.action('tsmToggleXLog', 'Log active',
                                            lambda on: self.toggle_x_log(self.selected(), on), x)
        self.act_toggle_x_log.setCheckable(True)
        self.personal_folders = x.addMenu(self.t('tsmPersonalFolders', 'Personal folders'))
        self.personal_folders.menuAction().setObjectName('tsmPersonalFolders')
        lay = self.ctx.layout
        for control, default, folder in (('tsmUserFolder', 'User', lambda: lay.user_root),
                                         ('tsmBinFolder', 'Bin', lambda: lay.bin_dir),
                                         ('tsmDocumentsFolder', 'Documents', lambda: lay.documents_dir),
                                         ('tsmBackupsFolder', 'Backups', lambda: lay.backup_root),
                                         ('tsmDownloadsFolder', 'Downloads', lambda: lay.downloads_dir)):
            self.action(control, default,
                        lambda _c=False, f=folder, c=control, d=default:
                        self.open_personal_folder(self.selected(), f(), self.t(c, d)),
                        self.personal_folders)
        x.addSeparator()
        # tsmFileAssociation: le associazioni dei file e i protocolli sono
        # sospesi (PIANO §8.7, confermato il 18/12/2026 per la 2.0b2): la voce
        # c'e' come nell'originale ma resta disattivata.
        self.act_file_association = self.action('tsmFileAssociation',
                                                'Associations and Protocols enabled',
                                                lambda: None, x)
        self.act_file_association.setCheckable(True)
        self.act_file_association.setEnabled(False)
        return x

    # --- informazioni e X Expert ----------------------------------------
    def go_to_web_site(self, comp) -> None:
        """frmMain.GoToWebSite: la home page del programma ([Version] Web)."""
        if isinstance(comp, MenuItem):
            url = item_info.official_web_site(comp, self.ctx.layout.root_dir)
            if url.lower().startswith(('http://', 'https://')):
                self.ctx.shell.execute_explorer(url)

    def site_search_url(self, item: MenuItem) -> str:
        """frmMain.SearchOnWppWebSite, con gli indirizzi di py-PortaPack.

        Se la voce ha la pagina di download (Wpp URL) si apre quella; per un
        launcher py-<Nome> la sua cartella di py-Software su SourceForge;
        altrimenti la ricerca del nome nel repository py-Software (l'originale
        cercava su winpenpack.com, che non c'e' piu').
        """
        cur = self.ctx.layout.root_dir
        url = item_info.wpp_url(item, cur, self.ctx.layout.upgrades_ini)
        if url:
            return url
        if item.is_launcher_software(cur):
            base = ntpath.basename(item.link_absolute(cur)).rsplit('.', 1)[0]
            if base.lower().startswith('py-'):
                return SF_PY_SOFTWARE_URL + base + '/'
        query = urllib.parse.quote_plus(f'repo:pyportapack/py-Software {item.text}')
        return f'https://github.com/search?q={query}&type=code'

    def search_on_site(self, comp) -> None:
        if isinstance(comp, MenuItem):
            self.ctx.shell.execute_explorer(self.site_search_url(comp))

    def show_x_credits(self, comp) -> None:
        """frmMain.ShowXCredits."""
        if isinstance(comp, MenuItem):
            XCreditsDialog(self.lang, XCredits.of(comp, self.ctx.layout.root_dir), self).exec()

    # --- esporta / rimuovi software (frmFilesList) -----------------------
    def show_files_list(self, comp, mode: str) -> bool:
        """tsmExportXSoftware_Click / tsmRemoveSwFiles_Click; True se la voce e' stata tolta."""
        from ..shell import repackage
        from .files_list import FilesListDialog
        if not isinstance(comp, MenuItem):
            return False
        title = (self.act_export_sw if mode == repackage.EXPORT else self.act_remove_sw).text()
        lay = self.ctx.layout
        try:
            name = repackage.app_name(comp, lay)
            if not name and comp.is_launcher_software(lay.root_dir):
                # XfilesException: si chiede la cartella del programma in Bin\.
                self.warn(self.lang.message('MSG_XFILE_INI_NOT_FOUND', 'X-File.INI Not Exist!')
                          + '\n' + self.lang.message('MSG_SELECT_BIN_FOLDER',
                                                      "Please select the 'Bin' folder of {0}",
                                                      comp.text), title)
                folder = QFileDialog.getExistingDirectory(self, title, lay.bin_dir)
                rel = repackage._rel(folder.replace('/', '\\'), lay.bin_dir) if folder else ''
                if not rel or '\\' in rel:
                    return False
                name = rel
            entries = repackage.collect(comp, lay, mode, name)
        except repackage.NotSoftwareError:
            self.warn(self.lang.message('MSG_NOT_XSOFTWARE', '{0} is not a X-Software!',
                                        comp.text), title)
            return False
        except OSError as exc:
            self.warn(str(exc), title)
            return False
        if not entries:
            self.warn(self.lang.message('MSG_USE_STANDARD_REMOVE',
                                        "Software don't exist, please use standard remove "
                                        'function'), title)
            return False
        dialog = FilesListDialog(self.ctx, self.lang, comp, mode, entries, self, name=name)
        dialog.exec()
        if dialog.removed:
            self.silent_delete(comp)
            return True
        return False

    def silent_delete(self, comp) -> None:
        """frmMain.SilentDelete: toglie la voce senza chiedere."""
        node = self.tree.currentItem()
        if node is None or self.comp_of(node) is not comp:
            return
        self.remove_from_mru(comp)
        self.take_item(node)
        self.tree_changed()

    # --- aggiornamenti (UpgradesController) ------------------------------
    def check_upgrades(self, manual: bool = False) -> bool:
        """UpgradesController.OnStart: scarica e confronta in un thread a parte."""
        url = self.ctx.options.download_url
        if not url:
            return False
        if self.upgrade_pending:
            self.show_notice('MSG_UPGRADE_CHECK_ALREADY_IN_PROGRESS')
            return False
        self.upgrade_pending = True
        if manual:
            self.show_notice('MSG_STARTING_NEW_CHECK_UPGRADE')
        lay = self.ctx.layout
        items = upgrades.programs(self.root, lay.root_dir)

        def work():
            try:
                xml_path = upgrades.download_list(url, lay.cache_dir, lay.user_dir)
                found = upgrades.parse_list(xml_path)
                result = (upgrades.match(found, items, lay.root_dir, lay.upgrades_ini),
                          upgrades.menu_upgrade(found, VERSION), None)
            except upgrades.CorruptedListError:
                result = ([], None, 'MSG_CORRUPTED_ZIP_DOWNLOAD_LIST')
            except upgrades.DownloadError:
                result = ([], None, 'MSG_UNREACHABLE_DOWNLOAD_LIST_URL')
            except Exception:              # noqa: BLE001 - MSG_UNABLE_TO_CHECK_UPGRADES
                result = ([], None, 'MSG_UNABLE_TO_CHECK_UPGRADES')
            self.upgrade_signals.done.emit((manual,) + result)
        threading.Thread(target=work, daemon=True, name='py-PortaPack upgrades').start()
        return True

    def upgrades_checked(self, data) -> None:
        """thChekUpdate (nel thread dell'interfaccia): avvisi e lista."""
        manual, found, menu_new, error = data
        self.upgrade_pending = False
        self.upgrade_list = found
        if error:
            self.show_notice(error)
            return
        if menu_new is not None:
            self.notice_action = lambda: self.ctx.shell.execute_explorer(menu_new.link)
            self.show_notice('MSG_MENU_UPGRADE_AVAILABLE', 'py-PortaPack', VERSION,
                             menu_new.version)
        if found:
            self.notice_action = self.show_upgrades
            if len(found) == 1:
                self.show_notice('MSG_ONE_UPGRADE_AVAILABLE')
            else:
                self.show_notice('MSG_NEW_UPGRADES_AVAILABLE', len(found))
        elif manual:
            self.show_notice('MSG_NO_UPGRADE_AVAILABLE')

    def notice_clicked(self) -> None:
        """NotifyWindow.TextClicked."""
        action, self.notice_action = self.notice_action, None
        if action is not None:
            action()

    def show_upgrades(self) -> None:
        """frmUpgrades.DoShow."""
        from .upgrades_dialog import UpgradesDialog
        if not self.upgrade_list:
            return
        dialog = UpgradesDialog(self.ctx, self.lang, self.upgrade_list, self.icons.icon,
                                self.ctx.shell.execute_explorer, self)
        dialog.exec()

    def _open_file(self, path: str) -> None:
        """Una voce temporanea fuori dai recenti (oTempItem dell'originale)."""
        temp = MenuItem('XIniFile')
        temp.link = path
        temp.is_not_on_mru = True
        try:
            self.ctx.shell.execute(temp, False)
        except ShellError as exc:
            self.warn(self.lang.message(exc.key, exc.key, *exc.args_))

    def edit_x_ini(self, comp) -> None:
        """tsmEditXIni_Click: apre l'INI del launcher (o wppConfig.ini)."""
        if not isinstance(comp, MenuItem):
            return
        ini = comp.config_file_name(self.ctx.layout.root_dir)
        if os.path.isfile(ini):
            self._open_file(ini)
        else:
            self.warn(self.lang.message('MSG_XFILE_INI_NOT_FOUND', 'The X-File.INI does not exist!'))

    def edit_x_log(self, comp) -> None:
        """tsmEditXLog_Click: il .log accanto all'INI (come l'originale, anche se manca)."""
        if isinstance(comp, MenuItem):
            self._open_file(item_info.x_log_file(comp, self.ctx.layout.root_dir))

    def toggle_x_log(self, comp, on: bool) -> None:
        """tsmToggleXLog_Click: [Options] WriteLog dell'INI del launcher."""
        if isinstance(comp, MenuItem):
            try:
                item_info.set_x_write_log(comp, self.ctx.layout.root_dir, on)
            except OSError as exc:
                QMessageBox.critical(self, self.windowTitle(), str(exc))

    def open_personal_folder(self, comp, base: str, caption: str) -> None:
        """tsmXFolder_Click: <cartella>\\<AppName> del launcher."""
        if not isinstance(comp, MenuItem):
            return
        cur = self.ctx.layout.root_dir
        ini = comp.config_file_name(cur)
        if not os.path.isfile(ini):
            self.warn(self.lang.message('MSG_XFILE_INI_NOT_FOUND', 'The X-File.INI does not exist!'))
            return
        app_name = item_info.x_app_name(comp, cur)
        folder = ntpath.join(base, app_name) if app_name else ''
        if folder and os.path.isdir(folder):
            self.ctx.shell.run(folder, '', '')
        else:
            self.warn(self.lang.message('MSG_FOLDER_NOT_EXIST', 'Folder does not exist')
                      + f'\n{caption}')

    def make_item(self, comp: MenuComponent) -> QTreeWidgetItem:
        """TreeNodeComponent."""
        item = QTreeWidgetItem()
        item.setData(0, ROLE, comp)
        flags = (Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
                 | Qt.ItemFlag.ItemIsDragEnabled)
        if isinstance(comp, MenuNode):
            flags |= Qt.ItemFlag.ItemIsDropEnabled | Qt.ItemFlag.ItemIsEditable
        elif isinstance(comp, MenuSeparator):
            item.setForeground(0, self.palette().mid())
        else:
            flags |= Qt.ItemFlag.ItemIsEditable
        item.setFlags(flags)
        self.refresh_item(item)
        if isinstance(comp, MenuNode):
            for child in comp.children:
                item.addChild(self.make_item(child))
        return item

    def refresh_item(self, item: QTreeWidgetItem) -> None:
        comp = item.data(0, ROLE)
        blocked = self.tree.blockSignals(True)
        if isinstance(comp, MenuSeparator):
            item.setText(0, SEPARATOR_TEXT)
        else:
            item.setText(0, comp.text)
            item.setToolTip(0, comp.description.replace('\r\n', '\n'))
            item.setIcon(0, self.icons.icon(comp))
        self.tree.blockSignals(blocked)

    def load_tree(self) -> None:
        """TreeController.Load: le categorie partono chiuse."""
        self.tree.clear()
        for comp in self.root.children:
            self.tree.addTopLevelItem(self.make_item(comp))
        self.tree.collapseAll()
        self.tree_changed(rebuild_model=False)

    def comp_of(self, item: QTreeWidgetItem | None) -> MenuComponent | None:
        return None if item is None else item.data(0, ROLE)

    def selected(self) -> MenuComponent | None:
        return self.comp_of(self.tree.currentItem())

    def rebuild_model(self) -> None:
        """TreeController.RebuildXMLNodes per tutto l'albero."""
        def collect(parent_item, node: MenuNode):
            count = (parent_item.childCount() if parent_item is not None
                     else self.tree.topLevelItemCount())
            children = []
            for i in range(count):
                it = (parent_item.child(i) if parent_item is not None
                      else self.tree.topLevelItem(i))
                comp = it.data(0, ROLE)
                children.append(comp)
                if isinstance(comp, MenuNode):
                    collect(it, comp)
            node.children[:] = children
        collect(None, self.root)

    def tree_changed(self, rebuild_model: bool = True) -> None:
        """Dopo ogni modifica: modello, menu della tray e statistiche."""
        if rebuild_model:
            self.rebuild_model()
        self.rebuild_tray_items()
        self.update_stats()
        self.update_actions()
        self.refresh_hotkeys()
        self.sync_shortcuts()

    def sync_shortcuts(self) -> None:
        """ProcessShortCuts.Add/Remove (TreeNodeComponent) per tutte le voci."""
        if getattr(self, 'shortcuts', None) is not None and not self.quitting:
            self.shortcuts.sync(self.root)

    # ------------------------------------------------------------------
    # HotKey globali (ProcessGlobalHotKey)
    # ------------------------------------------------------------------
    def hotkey_signature(self) -> tuple:
        """Le voci con HotKey e i loro tasti: se cambiano si registra di nuovo."""
        return tuple((id(c), c.hotkey_modifier, c.hotkey_code) for c in self.root.walk()
                     if isinstance(c, MenuItem) and c.leaf_type == LeafType.ITEM and c.hotkey)

    def register_hotkeys(self) -> None:
        """RegisterAll; gli errori in un solo messaggio (MSG_ErrorOnRegisterHotKey)."""
        if getattr(self, 'hotkeys', None) is None:
            return
        errors: list[str] = []
        self.hotkeys.register_all(self.root, self.options.active_hotkey, self.ctx.first_instance,
                                  lambda item, exc: errors.append(f'{item.text}: {exc}'))
        self._hotkey_signature = self.hotkey_signature()
        if errors:
            QMessageBox.critical(self, self.windowTitle(),
                                 self.lang.message('MSG_ErrorOnRegisterHotKey',
                                                   'Error on register HotKey')
                                 + '\n\n' + '\n'.join(errors))

    def refresh_hotkeys(self) -> None:
        """TreeNodeComponent: cambiano HotKey, HotKeyModifier o HotKeyCode."""
        if getattr(self, 'hotkeys', None) is None:
            return
        if self.hotkey_signature() != self._hotkey_signature:
            self.register_hotkeys()

    def on_hotkey(self, hotkey_id: int) -> None:
        """WndProc: WM_HOTKEY -> ExecuteItem(voce, False)."""
        if self.quitting:
            return
        item = self.hotkeys.retrieve_item(hotkey_id)
        if item is not None:
            self.execute_item(item)

    def update_actions(self) -> None:
        """ConcreteXxxProcessor.JustEnableItems."""
        comp = self.selected()
        is_leaf = isinstance(comp, MenuLeaf) and comp.leaf_type != LeafType.SEPARATOR
        is_item = isinstance(comp, MenuItem)
        self.act_run.setEnabled(is_leaf)
        self.act_admin.setEnabled(is_leaf)
        self.act_folder.setEnabled(is_item)
        self.act_copy.setEnabled(is_leaf)
        self.act_cut.setEnabled(comp is not None)
        self.act_paste.setEnabled(self.clipboard is not None)
        self.act_sort.setEnabled(isinstance(comp, MenuNode))
        self.act_up_level.setEnabled(comp is not None and self.tree.currentItem().parent() is not None)
        self.act_before.setEnabled(comp is not None)
        self.act_after.setEnabled(comp is not None)
        self.act_add_sep.setEnabled(comp is not None)
        self.act_delete.setEnabled(comp is not None)
        self.act_add_group.setEnabled(isinstance(comp, MenuNode))
        self.act_install.setEnabled(True)  # vedi install_software
        self.act_property.setEnabled(comp is not None and not isinstance(comp, MenuSeparator))
        self.update_info_actions(comp)

    def update_info_actions(self, comp) -> None:
        """AbstractMenuProcessor: voci di informazione e X Expert (solo sulle voci)."""
        cur = self.ctx.layout.root_dir
        is_item = isinstance(comp, MenuItem)
        is_launcher = is_item and comp.is_launcher_software(cur)
        is_exe = is_item and comp.link_type(cur) == LinkType.EXECUTABLE
        self.act_web_site.setEnabled(is_item and bool(item_info.official_web_site(comp, cur)))
        self.act_wpp_site.setEnabled(is_item)
        self.act_x_credits.setEnabled(is_launcher)
        expert = self.ctx.options.expert_mode
        self.x_expert.menuAction().setVisible(expert)
        self.x_expert.setEnabled(is_item)
        self.act_edit_x_ini.setEnabled(is_exe)
        self.act_edit_x_log.setEnabled(is_launcher)
        self.act_toggle_x_log.setEnabled(is_launcher)
        self.act_toggle_x_log.setChecked(is_launcher and item_info.x_write_log(comp, cur))
        self.personal_folders.setEnabled(is_launcher)
        # tsmExportXSoftware e tsmRemoveSwFiles: eseguibili in Bin\ o tra i launcher.
        exportable = False
        if is_exe:
            link = ntpath.normcase(comp.link_absolute(cur))
            lay = self.ctx.layout
            exportable = any(link.startswith(ntpath.normcase(d) + '\\')
                             for d in (lay.bin_dir, lay.drive_dir))
        self.act_export_sw.setEnabled(exportable)
        self.act_remove_sw.setEnabled(exportable)
        self.act_check_upgrades.setEnabled(bool(self.ctx.options.download_url))

    def show_tree_menu(self, pos: QPoint) -> None:
        self.update_actions()
        self.tree_menu.exec(self.tree.viewport().mapToGlobal(pos))

    # --- avvio ---------------------------------------------------------
    def run_selected(self, as_admin: bool) -> None:
        comp = self.selected()
        if isinstance(comp, MenuLeaf) and comp.leaf_type != LeafType.SEPARATOR:
            self.execute_item(comp, as_admin)

    def execute_item(self, leaf: MenuLeaf, as_admin: bool = False) -> None:
        """frmMain.ExecuteItem."""
        try:
            self.ctx.shell.execute(leaf, True, as_admin)
            if leaf.action_on_exe == ActionOnExe.EXECUTE_AND_HIDE_WPP:
                self.showMinimized()
            elif leaf.action_on_exe == ActionOnExe.EXECUTE_AND_CLOSE_WPP:
                self.quit_app()
        except ShellError as exc:
            self.warn(self.lang.message(exc.key, exc.key, *exc.args_))
        except Exception as exc:          # Message.MsgBoxError
            QMessageBox.critical(self, self.windowTitle(), str(exc))

    def open_selected_folder(self) -> None:
        comp = self.selected()
        if isinstance(comp, MenuItem):
            self.open_program_folder(comp)

    def open_program_folder(self, item: MenuItem) -> None:
        try:
            self.ctx.shell.open_program_folder(item)
        except ShellError as exc:
            self.warn(self.lang.message(exc.key, exc.key))

    def on_executed(self, leaf: MenuLeaf) -> None:
        """ChangesMediator.ShellExecuted -> NotifyIconController (recenti)."""
        if not leaf.is_not_on_mru:
            self.ctx.mru.add(leaf)

    # --- modifica ------------------------------------------------------
    def on_item_renamed(self, item: QTreeWidgetItem, column: int) -> None:
        comp = item.data(0, ROLE)
        text = item.text(0).strip()
        if not text or isinstance(comp, MenuSeparator):
            self.refresh_item(item)
            return
        if text != comp.text:
            comp.text = text
            self.rebuild_tray_items()

    def insertion_point(self) -> tuple[QTreeWidgetItem | None, int]:
        """Dove aggiungere: dentro la categoria scelta, altrimenti dopo la voce."""
        cur = self.tree.currentItem()
        if cur is None:
            return None, self.tree.topLevelItemCount()
        if isinstance(self.comp_of(cur), MenuNode):
            return cur, cur.childCount()
        parent = cur.parent()
        index = (parent.indexOfChild(cur) if parent is not None
                 else self.tree.indexOfTopLevelItem(cur))
        return parent, index + 1

    def insert_component(self, comp: MenuComponent, parent=None, index=None,
                         edit: bool = False) -> QTreeWidgetItem:
        if index is None:
            parent, index = self.insertion_point()
        item = self.make_item(comp)
        if parent is None:
            self.tree.insertTopLevelItem(index, item)
        else:
            parent.insertChild(index, item)
            parent.setExpanded(True)
        self.tree.setCurrentItem(item)
        self.tree_changed()
        if edit:
            self.tree.editItem(item, 0)
        return item

    def new_name(self, key: str, default: str, categories: bool) -> str:
        """Nome di una nuova voce nella lingua scelta, col primo numero libero.

        Differenza voluta: l'originale scriveva sempre in inglese "New Category
        <categorie + 1>" (TreeController.vb), quindi con una categoria gia'
        presente la prima nuova era "New Category 2".
        """
        pattern = self.lang.string(key, default)
        used = {c.text.casefold() for c in self.root.walk()
                if c is not self.root and isinstance(c, MenuNode) == categories}
        n = 1
        while pattern.replace('{0}', str(n)).casefold() in used:
            n += 1
        return pattern.replace('{0}', str(n))

    def add_category(self) -> None:
        """AddCategory: "Nuova categoria n", poi la finestra Proprieta'."""
        node = MenuNode(self.new_name('DES_NEW_CATEGORY', 'New Category {0}', True))
        if CategoryDialog(self.ctx, node, self).exec():
            self.insert_component(node)

    def _add_leaf(self, leaf: MenuLeaf, dialog) -> None:
        if dialog.exec():
            self.insert_component(leaf)

    def add_program(self) -> None:
        """AddProgram: "Nuovo programma n" e la finestra Proprieta' (file)."""
        item = MenuItem(self.new_name('DES_NEW_PROGRAM', 'New Program {0}', False))
        self._add_leaf(item, ProgramDialog(self.ctx, item, self.root, False, self))

    def add_folder(self) -> None:
        """AddFolder: "Nuova cartella n" e la finestra Proprieta' (cartella)."""
        item = MenuItem(self.new_name('DES_NEW_FOLDER', 'New Folder {0}', False))
        self._add_leaf(item, ProgramDialog(self.ctx, item, self.root, True, self))

    def add_group(self) -> None:
        """AddGroupProgram: "Nuovo gruppo n" e la finestra del gruppo."""
        group = MenuGroupSoftware(self.new_name('DES_NEW_GROUP', 'New Group {0}', False))
        self._add_leaf(group, GroupDialog(self.ctx, group, self))

    # ------------------------------------------------------------------
    # File trascinati da Esplora risorse (InstallThisElement)
    # ------------------------------------------------------------------
    def files_dropped(self, paths: list[str], alternate: bool) -> None:
        """m_Tree_DragDrop."""
        if len(paths) == 1 and os.path.exists(paths[0]):
            self.activateWindow()
            self.install_this_element(os.path.normpath(paths[0]), alternate)
        else:
            self.show_notice('MSG_MULTI_DRAG_NOT_ALLOWED')

    def install_this_element(self, path: str, alternate: bool = False) -> None:
        """InstallThisElement: cartella, pacchetto, portatile o file qualsiasi."""
        if os.path.isdir(path):
            self.install_link(path, folder_mode=True)
            return
        ext = os.path.splitext(path)[1].lower()
        if not alternate and ext == '.7z':
            self.install_7z(path)
            return
        if not alternate and ext in PACKAGE_EXTENSIONS:
            try:
                same = installer.same_package_exists(path, self.ctx.layout)
            except (OSError, zipfile.BadZipFile):
                same = False            # l'errore lo da' l'installazione
            if same and QMessageBox.question(
                    self, self.act_install.text(),
                    self.lang.message('MSG_SW_WITH_SAME_VERSION',
                                      'This version of the software is already installed.'
                                      '\nContinue?'),
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
                return
            self.install_package(path)
            return
        if ext in PORTABLE_EXTENSIONS:
            self.install_portable(path)
            return
        self.install_link(path, folder_mode=False)

    def install_7z(self, path: str) -> None:
        """2.1: il .7z diventa uno zip temporaneo con lo stesso nome, poi si installa."""
        from ..shell import sevenzip
        from .seven_zip import ask_download, no_seven_zip_text
        name = os.path.basename(path)
        title = self.act_install.text()
        try:
            exe = sevenzip.find(self.ctx.layout, lambda: ask_download(self, self.lang, title),
                                QApplication.processEvents)
        except sevenzip.SevenZipError as exc:
            self.warn(no_seven_zip_text(self.lang, exc), title)
            return
        temp = tempfile.mkdtemp(prefix='py-PortaPack_')
        wait = QProgressDialog(self.lang.message('MSG_INSTALLATION_PENDING',
                                                 'Software installation in progress...'),
                               '', 0, 0, self)
        wait.setWindowTitle(title)
        wait.setCancelButton(None)
        wait.setWindowModality(Qt.WindowModality.WindowModal)
        wait.setMinimumDuration(300)
        try:
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
            try:
                wait.show()
                target = sevenzip.to_zip(exe, path, temp, QApplication.processEvents)
            except (OSError, ValueError) as exc:
                wait.close()
                self.warn(self.lang.message('MSG_INVALID_ZIP_ARCHIVE',
                                            'The file {0} may be corrupted or not a ZIP archive',
                                            name) + f'\n\n{exc}', title)
                return
            finally:
                QApplication.restoreOverrideCursor()
                wait.close()
            self.install_this_element(target)
        finally:
            shutil.rmtree(temp, ignore_errors=True)

    def install_portable(self, path: str) -> MenuItem | None:
        """InstallPortable: procedura guidata, copia (o sposta) in Bin\\ e voce nuova."""
        from .wizard_import import WizardImportDialog, can_import, import_portable
        title = self.act_install.text()
        layout = self.ctx.layout
        if not can_import(path, layout.bin_dir):
            self.warn(self.lang.message('MSG_INVALID_FOLDER', 'Invalid folder!'), title)
            return None
        dialog = WizardImportDialog(self.lang, path, layout.bin_dir, self)
        if not dialog.exec():
            return None
        choice = dialog.choice
        if not choice.only_selected_file and QMessageBox.question(
                self, title,
                self.lang.message('MSG_WARNING_COPY_FOLDER',
                                  "Attention, this operation will copy (or it will move) all "
                                  "the files and folders existing in '{0}' into your suite."
                                  "\nContinue?", os.path.dirname(path)),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            return None
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            target = import_portable(choice, layout.bin_dir, layout.documents_dir,
                                     layout.downloads_dir)
        except (OSError, ValueError) as exc:
            self.warn(self.lang.message('MSG_UNABLE_TO_INSTALL_APPLICATION',
                                        "Error installing '{0}'", choice.app_name)
                      + f'\n\n{exc}', title)
            return None
        finally:
            QApplication.restoreOverrideCursor()
        # m_oXInstaller_Notify(PortableSoftware): la voce nuova nella categoria scelta.
        result = installer.InstallResult(choice.app_name, installer.PackageType.PORTABLE_SOFTWARE,
                                         [installer.InstalledItem(
                                             choice.app_name,
                                             layout.absolute_to_relative(target))])
        added = self.add_installed_items(result)
        return added[0] if added else None

    def install_software(self) -> None:
        """tsmInstallSoftware_Click: sceglie uno .zip o .7z (o .exe) e lo installa."""
        supported = self.lang.message('DES_FILES_SUPPORTED', 'Supported files')
        path, _flt = QFileDialog.getOpenFileName(
            self, self.act_install.text(), self.last_install_folder,
            f'{supported} (*.zip;*.7z;*.exe)')
        if not path:
            return
        path = os.path.normpath(path)
        self.last_install_folder = os.path.dirname(path)
        self.install_this_element(path)

    def install_package(self, path: str) -> list[MenuItem]:
        """InstallPackage + m_oXInstaller_Notify: estrae lo zip e aggiunge le voci."""
        name = os.path.basename(path)
        try:
            _kind, count = installer.detect_package_type(path)
        except (OSError, zipfile.BadZipFile) as exc:
            self.warn(self.lang.message('MSG_INVALID_ZIP_ARCHIVE',
                                        'The file {0} may be corrupted or not a ZIP archive',
                                        name) + f'\n\n{exc}')
            return []
        title = self.act_install.text()
        wait = QProgressDialog(self.lang.message('MSG_INSTALLATION_PENDING',
                                                 'Software installation in progress...'),
                               '', 0, max(1, count), self)
        wait.setWindowTitle(title)
        wait.setCancelButton(None)
        wait.setWindowModality(Qt.WindowModality.WindowModal)
        wait.setMinimumDuration(300)
        done = [0]

        def step() -> None:
            done[0] += 1
            if done[0] % 20 == 0:
                wait.setValue(min(done[0], count))
                QApplication.processEvents()

        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            result = installer.install(path, self.ctx.layout, self.lang.culture, step)
        except installer.InvalidPackageError:
            result = None
            error = self.lang.message('MSG_INVALID_X_SOFTWARE_PACKAGE', 'X-File not found')
        except zipfile.BadZipFile as exc:
            result = None
            error = self.lang.message('MSG_INVALID_ZIP_ARCHIVE',
                                      'The file {0} may be corrupted or not a ZIP archive',
                                      name) + f'\n\n{exc}'
        except OSError as exc:
            result = None
            error = self.lang.message('MSG_UNABLE_TO_INSTALL_APPLICATION',
                                      "Error installing '{0}'", name) + f'\n\n{exc}'
        finally:
            QApplication.restoreOverrideCursor()
            wait.close()
        if result is None:
            self.warn(error)
            return []
        try:
            return self.add_installed_items(result)
        finally:
            if result.property_file and os.path.isfile(result.property_file):
                os.remove(result.property_file)

    def target_category(self, entry: installer.InstalledItem) -> QTreeWidgetItem | None:
        """Categoria della voce: [Group] dell'INI (PIANO §8.10), altrimenti quella scelta."""
        current = self.tree.currentItem()
        if current is not None and not isinstance(self.comp_of(current), MenuNode):
            current = current.parent()
        if not entry.category:
            return current
        parent = None
        for name in (entry.category, entry.sub_category):
            if not name:
                continue
            count = parent.childCount() if parent else self.tree.topLevelItemCount()
            children = [parent.child(i) if parent else self.tree.topLevelItem(i)
                        for i in range(count)]
            found = next((c for c in children if isinstance(self.comp_of(c), MenuNode)
                          and c.text(0).lower() == name.lower()), None)
            if found is None:
                found = self.insert_component(MenuNode(name), parent, count)
            parent = found
        return parent

    def add_installed_items(self, result: installer.InstallResult) -> list[MenuItem]:
        """AddInstalledElementToTree."""
        added = []
        for entry in result.items:
            parent = self.target_category(entry)
            count = parent.childCount() if parent else self.tree.topLevelItemCount()
            children = [parent.child(i) if parent else self.tree.topLevelItem(i)
                        for i in range(count)]
            new = MenuItem(entry.text)
            new.link = entry.link
            new.description = entry.description
            if result.property_file:
                installer.read_from_ini(new, result.property_file)
            # prima per WppURLID (il "link forte"), poi per collegamento e parametri,
            # infine per nome.
            existing = None
            cur_dir, up_ini = self.ctx.layout.root_dir, self.ctx.layout.upgrades_ini
            new_id = upgrades.url_id(item_info.wpp_url(new, cur_dir, up_ini))
            if new_id:
                existing = next((c for c in children if isinstance(self.comp_of(c), MenuItem)
                                 and upgrades.url_id(item_info.wpp_url(
                                     self.comp_of(c), cur_dir, up_ini)) == new_id), None)
            if existing is None:
                existing = next((c for c in children if isinstance(self.comp_of(c), MenuItem)
                             and self.comp_of(c).link.lower() == new.link.lower()
                             and self.comp_of(c).parameters.lower() == new.parameters.lower()),
                            None)
            if existing is None:
                existing = next((c for c in children
                                 if c.text(0).lower() == new.text.lower()), None)
            if existing is not None:
                comp = self.comp_of(existing)
                if self.ctx.icons is not None:
                    self.ctx.icons.try_update_icon(comp)
                    self.icons.forget(comp)
                    self.refresh_item(existing)
                self.tree.setCurrentItem(existing)
                if isinstance(comp, MenuItem):
                    added.append(comp)
                continue
            if result.package_type == installer.PackageType.NATIVE_PORTABLE:
                # Portatile nativo: l'exe scelto si conferma nella finestra Proprieta'.
                self.tree.setCurrentItem(parent)
                dialog = ProgramDialog(self.ctx, new, self.root, False, self)
                if not dialog.exec():
                    continue
            elif self.ctx.icons is not None:
                self.ctx.icons.try_update_icon(new)
            self.insert_component(new, parent, count)
            added.append(new)
        if added:
            self.save_all()
        return added

    def install_link(self, path: str, folder_mode: bool) -> None:
        """InstallFolder / InstallGenericFile: nome = nome del file, collegamento relativo."""
        item = MenuItem(ntpath.basename(path))
        item.link = self.ctx.layout.absolute_to_relative(path)
        self._add_leaf(item, ProgramDialog(self.ctx, item, self.root, folder_mode, self))

    def edit_properties(self, comp: MenuComponent) -> bool:
        """EditProperty: la finestra lavora su una copia, OK la riporta nella voce."""
        copy = comp.clone()
        if isinstance(comp, MenuNode):
            dialog = CategoryDialog(self.ctx, copy, self)
        elif isinstance(comp, MenuGroupSoftware):
            dialog = GroupDialog(self.ctx, copy, self)
        elif isinstance(comp, MenuItem):
            dialog = ProgramDialog(self.ctx, copy, self.root, parent=self)
        else:
            return False
        if not dialog.exec():
            return False
        self.icons.forget(comp)
        comp.copy_from(copy)
        item = self.find_item(comp)
        if item is not None:
            self.refresh_item(item)
        self.tree_changed(rebuild_model=False)
        return True

    def edit_selected(self) -> None:
        comp = self.selected()
        if comp is not None:
            self.edit_properties(comp)

    def add_separator(self) -> None:
        """AbstractMenuProcessor.AddSeparator: dopo l'elemento scelto."""
        cur = self.tree.currentItem()
        if cur is None:
            return
        parent = cur.parent()
        index = (parent.indexOfChild(cur) if parent is not None
                 else self.tree.indexOfTopLevelItem(cur))
        self.insert_component(MenuSeparator(), parent, index + 1)

    def take_item(self, item: QTreeWidgetItem) -> None:
        parent = item.parent()
        if parent is None:
            self.tree.takeTopLevelItem(self.tree.indexOfTopLevelItem(item))
        else:
            parent.removeChild(item)

    def delete_selected(self) -> None:
        cur = self.tree.currentItem()
        if cur is None:
            return
        text = self.lang.message('MSG_ARE_YOU_SURE_TO_DELETE_ITEM',
                                 "This function doesn't delete files, only the menu "
                                 'item.\\§Are you sure?')
        if QMessageBox.question(self, self.windowTitle(), text) != QMessageBox.StandardButton.Yes:
            return
        self.remove_from_mru(cur.data(0, ROLE))
        self.take_item(cur)
        self.tree_changed()

    def remove_from_mru(self, comp: MenuComponent) -> None:
        """NodeRemovedNotify: le voci tolte escono anche dai recenti."""
        comps = [comp] + (list(comp.walk()) if isinstance(comp, MenuNode) else [])
        for c in comps:
            if c in self.ctx.mru:
                self.ctx.mru.remove(c)

    def copy_selected(self) -> None:
        comp = self.selected()
        if isinstance(comp, MenuLeaf) and comp.leaf_type != LeafType.SEPARATOR:
            self.clipboard = ('copy', comp)
            self.update_actions()

    def cut_selected(self) -> None:
        comp = self.selected()
        if comp is not None:
            self.clipboard = ('cut', comp)
            self.update_actions()

    def paste(self) -> None:
        if self.clipboard is None:
            return
        mode, comp = self.clipboard
        if mode == 'copy':
            new = comp.clone()
            new.key = MenuComponent().key       # una copia e' un elemento nuovo
            self.insert_component(new)
            return
        source = self.find_item(comp)
        if source is None:
            self.clipboard = None
            return
        parent, index = self.insertion_point()
        p = parent
        while p is not None:                    # non dentro se stessa
            if p is source:
                return
            p = p.parent()
        if parent is source.parent() and index > self._index(source):
            index -= 1
        self.take_item(source)
        self.clipboard = None
        if parent is None:
            self.tree.insertTopLevelItem(index, source)
        else:
            parent.insertChild(index, source)
        self.tree.setCurrentItem(source)
        self.tree_changed()

    def _index(self, item: QTreeWidgetItem) -> int:
        parent = item.parent()
        return (parent.indexOfChild(item) if parent is not None
                else self.tree.indexOfTopLevelItem(item))

    def find_item(self, comp: MenuComponent) -> QTreeWidgetItem | None:
        def visit(item):
            if item.data(0, ROLE) is comp:
                return item
            for i in range(item.childCount()):
                got = visit(item.child(i))
                if got is not None:
                    return got
            return None
        for i in range(self.tree.topLevelItemCount()):
            got = visit(self.tree.topLevelItem(i))
            if got is not None:
                return got
        return None

    def sort_selected(self) -> None:
        """ConcreteCategoryProcessor.SortCategories: per testo (String.CompareTo)."""
        cur = self.tree.currentItem()
        if cur is None or not isinstance(self.comp_of(cur), MenuNode):
            return
        items = cur.takeChildren()
        items.sort(key=lambda it: (it.text(0) if not isinstance(self.comp_of(it), MenuSeparator)
                                   else '').casefold())
        cur.addChildren(items)
        self.tree_changed()

    def move_up_level(self) -> None:
        """Livello superiore: la voce va dopo la sua categoria."""
        cur = self.tree.currentItem()
        if cur is None or cur.parent() is None:
            return
        parent = cur.parent()
        grand = parent.parent()
        index = self._index(parent) + 1
        parent.removeChild(cur)
        if grand is None:
            self.tree.insertTopLevelItem(index, cur)
        else:
            grand.insertChild(index, cur)
        self.tree.setCurrentItem(cur)
        self.tree_changed()

    def move_sibling(self, step: int) -> None:
        """Prima / Dopo: scambia la voce con quella vicina."""
        cur = self.tree.currentItem()
        if cur is None:
            return
        parent = cur.parent()
        index = self._index(cur)
        count = parent.childCount() if parent is not None else self.tree.topLevelItemCount()
        new = index + step
        if not 0 <= new < count:
            return
        expanded = cur.isExpanded()
        self.take_item(cur)
        if parent is None:
            self.tree.insertTopLevelItem(new, cur)
        else:
            parent.insertChild(new, cur)
        cur.setExpanded(expanded)
        self.tree.setCurrentItem(cur)
        self.tree_changed()

    def go_tree(self, comp: MenuComponent) -> None:
        """frmMain.GoTree: mostra la voce nell'albero."""
        item = self.find_item(comp)
        if item is not None:
            self.tabs.setCurrentWidget(self.tree)
            self.tree.setCurrentItem(item)
            self.tree.scrollToItem(item)

    # ------------------------------------------------------------------
    # Scheda Cerca
    # ------------------------------------------------------------------
    def _build_search_tab(self) -> None:
        page = QWidget()
        box = QVBoxLayout(page)
        row = QHBoxLayout()
        self.txt_search = QLineEdit()
        self.txt_search.installEventFilter(self)
        self.txt_search.returnPressed.connect(self.search_return)
        self.txt_search.textChanged.connect(self.search_text_changed)
        self.automatic_search = False
        self.btn_search = QPushButton(self.t('btnSearch', 'Search'))
        self.btn_search.clicked.connect(self.do_search)
        self.chk_extended = QCheckBox()
        self.chk_extended.setToolTip(self.t('chkExtendedSearch', 'Extend the search to the '
                                            'description', 'ToolTipText'))
        row.addWidget(self.txt_search, 1)
        row.addWidget(self.chk_extended)
        row.addWidget(self.btn_search)
        box.addLayout(row)
        self.grid = QTableWidget(0, 4)
        self.grid.setHorizontalHeaderLabels([
            self.t('Column2', 'Name', 'HeaderText'), self.t('Column3', 'Category', 'HeaderText'),
            self.t('Column4', 'Version', 'HeaderText'), self.t('Column5', 'Revision', 'HeaderText')])
        self.grid.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.grid.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.grid.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.grid.verticalHeader().setVisible(False)
        self.grid.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.grid.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.grid.customContextMenuRequested.connect(self.show_grid_menu)
        self.grid.cellDoubleClicked.connect(lambda r, c: self.run_found(False))
        box.addWidget(self.grid, 1)
        self.found: list[tuple[MenuItem, str]] = []
        self.search_page = page
        self.tabs.addTab(page, self.t('TabPageSearch', 'Search'))

        m = self.grid_menu = QMenu(self)
        self.action('tsmLsvAvvio', 'Run', lambda: self.run_found(False), m)
        self.action('tsmLsvAsAdmin', 'Run as Administrator', lambda: self.run_found(True), m)
        self.action('tsmLsvOpenProgramFolder', 'Open program folder', self.open_found_folder, m)
        m.addSeparator()
        self.action('tsmLsvSaveList', 'Save list', self.save_list_clicked, m)
        self.action('tsmLsvOptions', 'Option', self.show_options, m)
        m.addSeparator()
        self.act_lsv_web_site = self.action('tsmLsvWebSite', 'Program home page',
                                            lambda: self.go_to_web_site(self.found_item()), m)
        self.action('tsmLsvWppWebSite', 'Search on py-PortaPack',
                    lambda: self.search_on_site(self.found_item()), m)
        self.act_lsv_x_credits = self.action('tsmLsvXCredits', 'X Credits',
                                             lambda: self.show_x_credits(self.found_item()), m)
        m.addSeparator()
        self.action('tsmLsvProperty', 'Properties', self.edit_found, m)
        self.action('tsmLsvGoTree', 'Locate in menu', self.goto_found, m)

    def eventFilter(self, obj, event) -> bool:
        if obj is self.txt_search and event.type() == QEvent.Type.FocusIn:
            # FEDELTA': m_TxtSearch_Enter svuota la casella.
            self.txt_search.clear()
        return super().eventFilter(obj, event)

    def search_text_changed(self, text: str) -> None:
        """Ricerca automatica (pulsante nascosto) dopo il numero minimo di caratteri."""
        if (self.automatic_search
                and len(text) >= self.options.automatic_search_min_character):
            self.do_search()

    def search_return(self) -> None:
        if not self.automatic_search:
            self.do_search()
        else:
            self.run_found(False)

    def do_search(self) -> None:
        self.found = search_items(self.root, self.txt_search.text(), self.chk_extended.isChecked())
        self.grid.setRowCount(len(self.found))
        for row, (item, category) in enumerate(self.found):
            cell = QTableWidgetItem(self.icons.icon(item), item.text)
            cell.setToolTip(item.description.replace('\r\n', '\n'))
            self.grid.setItem(row, 0, cell)
            self.grid.setItem(row, 1, QTableWidgetItem(category))
            # Versione e revisione vengono dall'INI del launcher (M3/M5).
            self.grid.setItem(row, 2, QTableWidgetItem(''))
            self.grid.setItem(row, 3, QTableWidgetItem(''))
        if self.found:
            self.grid.selectRow(0)

    def found_item(self) -> MenuItem | None:
        row = self.grid.currentRow()
        return self.found[row][0] if 0 <= row < len(self.found) else None

    def run_found(self, as_admin: bool) -> None:
        item = self.found_item()
        if item is not None:
            self.execute_item(item, as_admin)

    def open_found_folder(self) -> None:
        item = self.found_item()
        if item is not None:
            self.open_program_folder(item)

    def edit_found(self) -> None:
        """tsmLsvProperty_Click."""
        item = self.found_item()
        if item is not None and self.edit_properties(item):
            row = self.grid.currentRow()
            self.do_search()
            if 0 <= row < self.grid.rowCount():
                self.grid.selectRow(row)

    def goto_found(self) -> None:
        item = self.found_item()
        if item is not None:
            self.go_tree(item)

    def show_grid_menu(self, pos: QPoint) -> None:
        index = self.grid.indexAt(pos)
        if index.isValid():
            self.grid.selectRow(index.row())
        item = self.found_item()
        if item is not None:
            cur = self.ctx.layout.root_dir
            self.act_lsv_web_site.setEnabled(bool(item_info.official_web_site(item, cur)))
            self.act_lsv_x_credits.setEnabled(item.is_launcher_software(cur))
            self.grid_menu.exec(self.grid.viewport().mapToGlobal(pos))

    # ------------------------------------------------------------------
    # Scheda Statistiche
    # ------------------------------------------------------------------
    def _build_stats_tab(self) -> None:
        page = QWidget()
        box = QVBoxLayout(page)
        system = QGroupBox()
        f1 = QFormLayout(system)
        f1.addRow(self.t('lblOfPcName', 'Computer name:'), QLabel(platform.node()))
        try:
            user = getpass.getuser()
        except Exception:                     # pragma: no cover
            user = ''
        f1.addRow(self.t('lblOfCurrentUser', 'Current user:'), QLabel(user))
        drive = QGroupBox(ntpath.splitdrive(self.ctx.layout.root_dir)[0])
        f2 = QFormLayout(drive)
        self.lbl_size, self.lbl_used, self.lbl_free = QLabel(), QLabel(), QLabel()
        f2.addRow(self.t('lblOfDriveSize', 'Size:'), self.lbl_size)
        f2.addRow(self.t('lblOfUsedSpace', 'Used space:'), self.lbl_used)
        f2.addRow(self.t('lblOfFreeSpace', 'Free space:'), self.lbl_free)
        counts = QGroupBox()
        f3 = QFormLayout(counts)
        self.lbl_programs, self.lbl_categories, self.lbl_total = QLabel(), QLabel(), QLabel()
        f3.addRow(self.t('lblOfSwInserted', 'Programs:'), self.lbl_programs)
        f3.addRow(self.t('lblOfCatInserted', 'Categories:'), self.lbl_categories)
        f3.addRow(self.t('lblOfTotal', 'Total:'), self.lbl_total)
        for g in (system, drive, counts):
            box.addWidget(g)
        box.addStretch(1)
        self.stats_page = page
        self.tabs.addTab(page, self.t('TabPageStats', 'Statistics'))

    def free_space_percent(self) -> int:
        total, free = winapi.disk_space(self.ctx.layout.root_dir)
        return round(free * 100 / total) if total else 0

    def update_stats(self) -> None:
        programs, categories = count_components(self.root)
        self.lbl_programs.setText(str(programs))
        self.lbl_categories.setText(str(categories))
        self.lbl_total.setText(str(programs + categories))
        total, free = winapi.disk_space(self.ctx.layout.root_dir)
        mb = lambda n: f'{n / 1048576:,.0f} MB'.replace(',', '.')   # noqa: E731
        self.lbl_size.setText(mb(total))
        self.lbl_used.setText(mb(total - free))
        self.lbl_free.setText(mb(free))
        if hasattr(self, 'tray'):
            self.tray.setToolTip(self.lang.message(
                'DES_NOTIFY_ICON', 'py-PortaPack\\§Programs: {0}\\§Free space: {1}%',
                programs, self.free_space_percent()))

    # ------------------------------------------------------------------
    # Scheda About
    # ------------------------------------------------------------------
    def _build_about_tab(self) -> None:
        """TabAboutController: blocchi di testo separati, centrati."""
        page = QWidget()
        box = QVBoxLayout(page)
        box.setContentsMargins(12, 16, 12, 12)
        box.setSpacing(0)

        def block(text: str, gap: int = 14, link: bool = False) -> QLabel:
            label = QLabel(text)
            label.setWordWrap(True)
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            label.setOpenExternalLinks(link)
            label.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction
                                          if link else Qt.TextInteractionFlag.NoTextInteraction)
            if box.count():
                box.addSpacing(gap)
            box.addWidget(label)
            return label

        title = block(f'py-PortaPack {VERSION}')
        font = title.font()
        font.setBold(True)
        font.setPointSizeF(font.pointSizeF() * 1.4)
        title.setFont(font)
        block(f'<i>{TAGLINE}</i>', 6)
        block(f'<a href="{HOME_URL}">{HOME_URL.rstrip("/").split("//")[-1]}</a>', 14, link=True)
        block('© 2026 Daniele Lolli (UncleDan) feat. Claude Code<br>GNU General Public License v3+', 26)
        # I crediti espliciti all'originale stanno nella documentazione e
        # nelle intestazioni dei sorgenti; qui solo il ringraziamento.
        block(self.lang.string('DES_ABOUT_THANKS', 'Thanks to those who had the original idea.'),
              26)
        box.addStretch(1)
        self.tabs.addTab(page, self.t('TabPageAbout', 'About'))

    # ------------------------------------------------------------------
    # Tray (NotifyIconController)
    # ------------------------------------------------------------------
    def _build_tray(self) -> None:
        self.tray = QSystemTrayIcon(self)
        self.change_tray_icon()
        self.tray.activated.connect(self.tray_activated)
        m = self.tray_menu = QMenu(self)
        # 2.0b4: in cima il nome e Esci, il tasto di accensione a destra (come
        # nel menu di ricerca), con il suggerimento nella lingua del menu.
        exit_act = self.tray_exit_action = QWidgetAction(m)
        exit_act.setObjectName('tsmNotifyExit')
        exit_act.setText(self.t('tsmNotifyExit', 'Exit'))
        exit_act.triggered.connect(self.quit_app)
        self.tray_exit_button = make_exit_button(
            m, exit_act.text(), lambda: (m.hide(), exit_act.trigger()))
        self.tray_exit_button.setObjectName('tsmNotifyExitButton')
        # 2.1: configurazione e opzioni sono due tasti accanto a Esci, qui e nel
        # menu di ricerca, al posto delle voci tsmNotifyConfig e tsmNotifyOptions.
        config = (self.t('tsmNotifyConfig', 'Configuration'), lambda: self.do_show())
        options = (self.t('tsmNotifyOptions', 'Options'), lambda: self.show_options())
        self.tray_config_button, self.tray_options_button = make_config_buttons(
            m, m.hide, config, options)
        self.tray_config_button.setObjectName('tsmNotifyConfig')
        self.tray_options_button.setObjectName('tsmNotifyOptions')
        exit_act.setDefaultWidget(menu_header(m, TRAY_TITLE, self.tray_config_button,
                                              self.tray_options_button, self.tray_exit_button))
        m.addAction(exit_act)
        m.addSeparator()
        self.act_tray_check_upgrades = self.action(
            'tsmNotifyCheckUpgrades', self.t('tsmCheckUpgrades', 'Check Upgrades'),
            lambda: self.check_upgrades(manual=True), m)
        self.action('tsmNotifyGoWppSite', 'py-PortaPack Home',
                    lambda: self.ctx.shell.execute_explorer(self.options.wpp_home_page), m)
        m.addSeparator()
        self.action('tsmNotifySaveList', 'Save list', self.save_list_clicked, m)
        self.tray_items_start = m.addSeparator()          # tsmStartItemsPlaceHolder
        self.tray_mru_start = m.addSeparator()            # tsmStartMRUPlaceHolder
        self.tray_recents = QMenu(self.t('tsmMRURecents', 'Recents'), m)
        self.tray_recents_action = m.addMenu(self.tray_recents)
        self.tray_mru_end = m.addSeparator()              # tsmEndMRUPlaceHolder
        # 2.0b3: il menu ha la grafica del menu di ricerca (style_tray_menu).
        m.setToolTipsVisible(True)
        style_tray_menu(m, self.palette())
        style_tray_menu(self.tray_recents)
        self.tray_item_actions: list[QAction] = []
        self.tray_mru_actions: list[QAction] = []
        # 2.0b1: niente setContextMenu, il clic destro apre il menu di ricerca
        # (ActivationReason.Context in tray_activated).
        self.tray_search = SearchPopup(lambda: self.root, self.ctx.mru.newest_first,
                                       self.icons.icon, self.execute_item,
                                       self.t('TabPageSearch', 'Search'),
                                       exit_text=self.t('tsmNotifyExit', 'Exit'),
                                       on_exit=self.quit_app, config=config,
                                       options=options)

    def change_tray_icon(self) -> None:
        """NotifyIconController.ChangeIcon: TrayIconPath o l'icona del menu
        (2.0.1: quella del pack, se il menu e' in un pack)."""
        path = self.options.tray_icon_path
        icon = app_icon(self.options.pack_name)
        if path and os.path.isfile(path):
            custom = QIcon(path)
            if not custom.isNull():
                icon = custom
        self.tray.setIcon(icon)

    def show_options(self) -> None:
        """tsmOptions_Click: frmOption, poi OptionChangesExecuted."""
        if getattr(self, 'options_dialog', None) is not None:
            self.options_dialog.raise_()
            self.options_dialog.activateWindow()
            return
        from .options_dialog import OptionsDialog
        self.options_dialog = dialog = OptionsDialog(self.ctx, self)
        try:
            accepted = dialog.exec()
        finally:
            self.options_dialog = None
        if accepted:
            self.apply_options()
            if dialog.hotkey_changed:           # Recalc All HotKeys
                self.register_hotkeys()
            if dialog.subst_skipped:
                self.show_unable_subst(dialog.subst_skipped)
        if not self.isActiveWindow() and self.options.main_on_top:
            self.setWindowOpacity(self.options.opacity)
        else:
            self.setWindowOpacity(1.0)

    def _menu_text(self, text: str) -> str:
        """2.0b1: il menu della tray si allarga per i nomi lunghi fino al 20%
        dello schermo; oltre, il nome e' accorciato con '...'."""
        limit = max_menu_width(self, QCursor.pos()) - EXTRA_WIDTH
        return fit_text(text, self.tray_menu.fontMetrics(), limit).replace('&', '&&')

    def _leaf_action(self, leaf: MenuLeaf, parent) -> QAction:
        act = QAction(self.icons.icon(leaf), self._menu_text(leaf.text), parent)
        act.setToolTip(leaf.text if self._menu_text(leaf.text) != leaf.text.replace('&', '&&')
                       else leaf.description)
        act.triggered.connect(lambda checked=False, l=leaf: self.execute_item(l))
        return act

    def _fill_tray_menu(self, menu: QMenu, node: MenuNode, before: QAction | None) -> list[QAction]:
        added = []
        for comp in node.children:
            if isinstance(comp, MenuNode):
                sub = QMenu(self._menu_text(comp.text), menu)
                sub.setToolTipsVisible(True)
                style_tray_menu(sub)
                sub.setIcon(self.icons.icon(comp))
                self._fill_tray_menu(sub, comp, None)
                act = sub.menuAction()
            elif isinstance(comp, MenuSeparator):
                act = QAction(menu)
                act.setSeparator(True)
            else:
                act = self._leaf_action(comp, menu)
                act.setVisible(not comp.hide_software_menu)
            if before is None:
                menu.addAction(act)
            else:
                menu.insertAction(before, act)
            added.append(act)
        return added

    def rebuild_tray_items(self) -> None:
        if not hasattr(self, 'tray_menu'):
            return
        for act in self.tray_item_actions:
            self.tray_menu.removeAction(act)
        self.tray_item_actions = self._fill_tray_menu(self.tray_menu, self.root,
                                                      self.tray_mru_start)

    def rebuild_tray_mru(self) -> None:
        """m_MRUQueue_Changed: recenti in radice, nel sottomenu o nascosti."""
        for act in self.tray_mru_actions:
            self.tray_menu.removeAction(act)
        self.tray_mru_actions = []
        self.tray_recents.clear()
        recent = self.ctx.mru.newest_first()
        show = self.options.active_mru and bool(recent)
        sub = self.options.active_sub_menu_mru
        self.tray_recents_action.setVisible(show and sub)
        self.tray_mru_end.setVisible(show)
        if not show:
            return
        for leaf in recent:
            if sub:
                self.tray_recents.addAction(self._leaf_action(leaf, self.tray_recents))
            else:
                act = self._leaf_action(leaf, self.tray_menu)
                self.tray_menu.insertAction(self.tray_mru_end, act)
                self.tray_mru_actions.append(act)

    def tray_activated(self, reason) -> None:
        """2.0b1: clic sinistro il menu (ActionClickLeft, ora 2 come
        predefinito), clic destro il menu di ricerca; agiscono subito.

        2.1: la configurazione si apre dalla chiave inglese in cima ai due
        menu; il secondo di due clic ravvicinati (ActivationReason.DoubleClick) non fa nulla.
        Con SwapTrayClicks il sinistro apre la ricerca e il destro il menu."""
        R = QSystemTrayIcon.ActivationReason
        if reason not in (R.Trigger, R.Context):
            return
        left = reason == R.Trigger
        if left != self.options.swap_tray_clicks:
            self.tray_search.close()
            self.tray_left_click()
        else:
            self.tray_menu.hide()
            self.tray_search.open_at(QCursor.pos())

    def tray_left_click(self) -> None:
        action = self.options.action_click_left
        if action == ACTION_CLICK_SHOW_MENU:
            # 2.1: QMenu da solo puo' finire sotto la barra delle applicazioni.
            self.tray_menu.popup(popup_position(QCursor.pos(), self.tray_menu.sizeHint()))
        elif action == ACTION_CLICK_SHOW_WINDOW:
            self.do_show()

    # ------------------------------------------------------------------
    # Finestra
    # ------------------------------------------------------------------
    def apply_options(self, startup: bool = False) -> None:
        """m_Changes_OptionChangesNotify (la parte che riguarda la finestra)."""
        o = self.options
        self.tabs.setTabVisible(self.tabs.indexOf(self.search_page), not o.hide_search)
        self.tabs.setTabVisible(self.tabs.indexOf(self.stats_page), not o.hide_stats)
        self.automatic_search = o.automatic_search
        self.btn_search.setVisible(not o.automatic_search)
        self.ctx.mru.max_size = o.mru_number
        self.rebuild_tray_mru()
        self.tray.setVisible(o.active_tray_icon)
        self.dock_enabled = o.dock_enabled
        self.dock_border_percentage = max(0, min(40, o.dock_border_percentage))
        self.change_tray_icon()
        self.apply_window_style()
        if not o.active_tray_icon:
            # Senza tray la finestra e' l'unico modo di usare il menu.
            o.start_up_show_panel = True
            if not startup:
                self.do_show()

    def apply_window_style(self) -> None:
        """FormBorderStyle da HoldSize e WindowTitleSmall (finestra fissa, ToolWindow)."""
        o = self.options
        visible = self.isVisible()
        tool = self.windowType() == Qt.WindowType.Tool
        if tool != o.window_title_small:
            self.setWindowFlag(Qt.WindowType.Tool, o.window_title_small)
        on_top = bool(self.windowFlags() & Qt.WindowType.WindowStaysOnTopHint)
        if on_top != o.main_on_top:
            self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, o.main_on_top)
        if o.hold_size:
            self.setFixedSize(self.size())
        else:
            self.setMinimumSize(0, 0)
            self.setMaximumSize(QWIDGETSIZE_MAX, QWIDGETSIZE_MAX)
        if visible and not self.isVisible():
            self.show()

    def restore_layout(self) -> None:
        """COptions.RestoreLayout: posizione, dimensione dell'area interna, carattere."""
        x, y = self.options.tree_view_location
        w, h = self.options.tree_view_size
        screen = QApplication.screenAt(QPoint(x + 20, y + 20)) or QApplication.primaryScreen()
        area = screen.availableGeometry()
        w, h = min(w, area.width()), min(h, area.height())
        x = max(area.left(), min(x, area.right() - w))
        y = max(area.top(), min(y, area.bottom() - h))
        self.move(x, y)
        self.resize(QSize(w, h))
        name, size = self.options.tree_view_font
        if name.lower() == 'ms sans serif':
            name = 'Microsoft Sans Serif'
        font = QFont(name)
        font.setPointSizeF(float(size) if size > 0 else 8.0)
        self.tree.setFont(font)

    def save_layout(self) -> None:
        if self.isMinimized() or not self.isVisible():
            return
        pos = self.pos()
        self.options.tree_view_location = (pos.x(), pos.y())
        self.options.tree_view_size = (self.width(), self.height())

    def do_show(self) -> None:
        """frmMain.doShow."""
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def close_splash(self) -> None:
        """frmMain_Activated: lo splash si chiude sfumando."""
        if self.splash is not None:
            self.splash.close_fading()
            self.splash = None

    def try_to_dock(self) -> None:
        """SnappedForm.TryToDock."""
        if not self.dock_enabled or self.isMaximized():
            return
        screen = self.screen() or QApplication.primaryScreen()
        pos = dock_position(self.frameGeometry(), screen.availableGeometry(),
                            self.dock_border_percentage)
        if pos is not None:
            self.move(*pos)

    def nativeEvent(self, event_type, message):
        if event_type == b'windows_generic_MSG' and self.dock_enabled:
            msg = ctypes.wintypes.MSG.from_address(int(message))
            if msg.message == WM_EXITSIZEMOVE:
                QTimer.singleShot(0, self.try_to_dock)
        return super().nativeEvent(event_type, message)

    def changeEvent(self, event) -> None:
        if event.type() == QEvent.Type.ActivationChange:
            if self.isActiveWindow():
                self.close_splash()
            # frmMain_Activated / Deactivate: trasparenza solo se sempre in primo piano.
            if self.isActiveWindow() or not self.options.main_on_top:
                self.setWindowOpacity(1.0)
            else:
                self.setWindowOpacity(self.options.opacity)
        super().changeEvent(event)

    def closeEvent(self, event) -> None:
        """frmMain_FormClosing: con la tray la X nasconde la finestra."""
        if not self.quitting and self.options.active_tray_icon and self.tray.isVisible():
            self.save_layout()
            event.ignore()
            self.hide()
            return
        self.save_layout()
        event.accept()
        if not self.quitting:
            self.quit_app()

    def quit_app(self) -> None:
        if self.quitting:
            return
        self.quitting = True
        self.save_layout()
        if getattr(self, 'hotkeys', None) is not None:
            self.hotkeys.unregister_all()       # frmMain_FormClosed
        if getattr(self, 'shortcuts', None) is not None:
            self.shortcuts.on_stop()            # ProcessShortCuts.OnStop
        self.ctx.shutdown()
        self.tray.hide()
        QApplication.quit()

    # ------------------------------------------------------------------
    # Salvataggio e messaggi
    # ------------------------------------------------------------------
    def save_all(self) -> None:
        """MRURefreshSettings + Provider.Save."""
        self.ctx.mru.save(self.options)
        save_menu(self.ctx.doc, self.ctx.layout.menu_file)

    def save_list_clicked(self) -> None:
        try:
            self.save_all()
            QMessageBox.information(self, self.windowTitle(),
                                    self.lang.message('MSG_SAVE_COMPLETED', 'Save completed'))
        except OSError as exc:
            QMessageBox.critical(self, self.windowTitle(),
                                 self.lang.message('MSG_SAVE_ERROR', 'Save error') + '\n' + str(exc))

    def warn(self, text: str, title: str = '') -> None:
        QMessageBox.warning(self, title or self.windowTitle(), text)

    def show_message(self, key: str, *args) -> None:
        defaults = {'MSG_UNABLE_START_APPLICATION': 'Unable to start {0}'}
        QMessageBox.information(self, self.windowTitle(),
                                self.lang.message(key, defaults.get(key, key), *args))

    def show_unable_subst(self, drives: list[str]) -> None:
        """SubstController: MSG_UNABLE_SUBST_DRIVES & " " & "X: Y: "."""
        text = self.lang.message('MSG_UNABLE_SUBST_DRIVES', 'Unable to subst this drive/s:')
        self.show_notice_text(text + ' ' + ''.join(d + ': ' for d in drives))

    def show_notice(self, key: str, *args) -> None:
        """NotifyQueuer.Notify: fumetto dall'icona nella tray."""
        self.show_notice_text(self.lang.message(key, key, *args))

    def show_notice_text(self, text: str) -> None:
        if self.tray.isVisible():
            self.tray.showMessage(self.windowTitle(), text, QSystemTrayIcon.MessageIcon.Information)

