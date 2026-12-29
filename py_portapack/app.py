# -*- coding: utf-8 -*-
# ------------------------------------------------------------------------------
#
#                     py-PortaPack - avvio del programma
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
#  Deriva da ApplicationEvents.vb (MyApplication_Startup) e frmMain_Load /
#  frmMain_FormClosed:
#   1. la cartella corrente diventa quella dell'exe;
#   2. mutex "WPP_ISTANCED": solo la prima istanza esegue l'autorun;
#   3. mutex della cartella ("WPP!<percorso>"): se un menu e' gia' aperto
#      dalla stessa cartella lo si porta in primo piano e si esce;
#   4. cartelle della suite (InitializeEnvironment); se il menu non esiste si
#      sceglie un modello per lingua (frmFirstChoice); poi lo splash;
#   5. lingua, caricamento del menu, dati del vecchio XML nell'INI, backup;
#   6. finestra, tray, recenti, autorun.
#  All'uscita: recenti e menu salvati, autorun "alla chiusura".
#
#  Uso:  python -m py_portapack [--root CARTELLA]
#  Senza --root la cartella e' quella dell'eseguibile (build) oppure quella
#  che contiene il package (sviluppo).
#
# ------------------------------------------------------------------------------
"""Avvio di py-PortaPack: contesto dell'applicazione e main()."""

from __future__ import annotations

import argparse
import os
import shutil
import sys
from dataclasses import dataclass, field

from .i18n import Language
from .model.backup import make_backup
from .model.menu_xml import MenuDocument, apply_legacy_settings, check_icons, load_menu, save_menu
from .model.options import Options
from .model.paths import (Layout, create_autorun_inf, detect_layout, duplicate_wpp_folder_icons,
                          initialize_environment,
                          install_folder_icons, remove_files, retarget_icons)
from .shell import winapi
from .shell.launch import ItemShell
from .shell.mru import MruQueue


@dataclass
class AppContext:
    """Tutto quello che la finestra principale usa."""
    layout: Layout
    options: Options
    lang: Language
    doc: MenuDocument
    shell: ItemShell
    mru: MruQueue
    first_instance: bool = True
    errors: list[str] = field(default_factory=list)
    icons: object = None                # ui.icon_cache.IconCacher (None senza PySide6)
    _stopped: bool = False

    def startup(self) -> None:
        """Dopo aver mostrato la finestra: recenti e autorun."""
        self.mru.load(self.doc.root, self.options)
        if self.icons is not None:      # frmMain_Load: ClearUnusedIcons
            self.icons.clear_unused_icons(self.doc.root, self.options.tray_icon_path)
        if self.options.active_autorun and self.first_instance:
            self.shell.autorun(self.doc.root, on_start=True)

    def shutdown(self) -> None:
        """frmMain_FormClosed: salva e lancia l'autorun di chiusura."""
        if self._stopped:
            return
        self._stopped = True
        self.mru.save(self.options)
        from .model.menu_xml import save_menu
        try:
            save_menu(self.doc, self.layout.menu_file)
        except OSError as exc:
            self.errors.append(str(exc))
        if self.options.active_autorun:
            # FEDELTA': ProcessStarter.OnStop parte anche nella seconda istanza.
            self.shell.autorun(self.doc.root, on_start=False)
        # ElevatedOperations.Terminate: chiude la copia elevata di supporto.
        if self.shell.elevated is not None:
            self.shell.elevated.terminate()
        # MyApplication_Shutdown: SubstController.OnStop.
        from .shell import subst
        try:
            subst.on_stop(self.options, self.layout.user_dir)
        except OSError as exc:
            self.errors.append(str(exc))

    def start_subst(self) -> list[str]:
        """MyApplication_Startup: SubstController.OnStart (unita' da segnalare)."""
        from .shell import subst
        try:
            return subst.on_start(self.options, self.layout.user_dir, self.layout.root_dir)
        except OSError as exc:
            self.errors.append(str(exc))
            return []


def default_root() -> str:
    if getattr(sys, 'frozen', False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def exe_name() -> str:
    """Nome dell'exe del menu (per autorun.inf)."""
    if getattr(sys, 'frozen', False):
        return os.path.basename(sys.executable)
    return 'py-PortaPack.exe'


def folder_icons_source() -> str:
    """Icone alternative incluse nell'exe (build.bat: resources\\FolderIcons);
    avviando dai sorgenti, la cartella alternative-icons del repository."""
    package = os.path.dirname(os.path.abspath(__file__))
    packed = os.path.join(package, 'resources', 'FolderIcons')
    if os.path.isdir(packed):
        return packed
    return os.path.join(os.path.dirname(package), 'alternative-icons')


def cleanup_wpp_folder_icons(layout: Layout, doc: MenuDocument, root_dir: str) -> list[str]:
    """1.0b3: toglie da User\\winpenpack_launcher\\FolderIcons le icone native.

    Solo con winPenPack\\ e solo i file con hash uguale a un'icona inclusa
    nell'exe, gia' presente in User\\py-portapack_launcher\\FolderIcons. Le
    voci del menu che le usavano passano prima a quell'icona e il menu si
    salva subito; se il salvataggio non riesce, non si cancella niente.
    """
    moved = duplicate_wpp_folder_icons(layout, folder_icons_source())
    if not moved:
        return []
    if retarget_icons(doc.root, moved, root_dir):
        try:
            save_menu(doc, layout.menu_file)
        except OSError as exc:
            return [str(exc)]
    return remove_files(moved)


def build_context(root_dir: str, first_instance: bool = True, choose_template=None,
                  before_load=None) -> AppContext:
    """Passi 4 e 5 dell'avvio, senza interfaccia (usato anche dai test).

    choose_template(modelli) -> codice lingua o None: frmFirstChoice.
    before_load(): dopo la scelta del modello e prima del caricamento (splash).
    """
    layout = detect_layout(root_dir)
    errors = initialize_environment(layout)
    errors += install_folder_icons(layout, folder_icons_source())
    options = Options(layout.menu_ini, root_dir)
    # Globals.CreateAutoInf (solo su un disco rimovibile e con l'opzione attiva).
    try:
        removable = winapi.drive_type(root_dir) == winapi.DRIVE_REMOVABLE
    except (AttributeError, OSError):    # pragma: no cover - fuori da Windows
        removable = False
    create_autorun_inf(root_dir, exe_name(), options.autorun_inf, removable)
    if not os.path.isfile(layout.menu_file):
        templates = layout.menu_templates()
        if templates and choose_template is not None:
            code = choose_template(templates)
            if code:
                shutil.copyfile(templates[code], layout.menu_file)
                options.culture = code
                options.automatic_culture = False
    if before_load is not None:
        before_load()
    lang = Language.for_layout(layout, options)
    options.previous_culture = lang.culture
    doc = load_menu(layout.menu_file, root_dir)
    apply_legacy_settings(doc, options.ini)
    try:
        from .ui.icon_cache import IconCacher
        icons = IconCacher(layout)
    except ImportError:                 # pragma: no cover - senza PySide6
        icons = None
    # DataProviderOldXML.Load: ricrea le icone sparite dalla cache.
    check_icons(doc.root, root_dir, layout.icons_dir, icons)
    if doc.load_error is not None:
        errors.append(lang.message('MSG_LOAD_ERROR', 'Error loading the xml file')
                      + '\n' + str(doc.load_error))
    if doc.file_exists:
        errors += make_backup(layout.menu_file, layout.backup_dir, layout.names.backup_prefix,
                              options.active_backup, options.backup_number)
    errors += cleanup_wpp_folder_icons(layout, doc, root_dir)
    shell = ItemShell(layout, options)
    if sys.platform == 'win32':
        from .shell import elevation
        if not elevation.is_elevated():     # Globals.AppHaveElevatedPrivilege
            shell.elevated = elevation.ElevatedOperations(
                layout.menu_file, root_dir, notify=lambda key: shell.notify(key))
    mru = MruQueue(options.mru_number)
    return AppContext(layout, options, lang, doc, shell, mru, first_instance, errors, icons)


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    from .shell import elevation
    if argv[:1] == [elevation.HELPER_ARG]:
        # Copia elevata di supporto (RemoteOperations): niente interfaccia.
        return elevation.helper_main(argv[1:])
    parser = argparse.ArgumentParser(prog='py-PortaPack')
    parser.add_argument('--root', help='cartella della suite (predefinita: quella del programma)')
    args = parser.parse_args(argv)
    root = os.path.abspath(args.root or default_root())
    os.chdir(root)

    first = winapi.acquire_mutex(winapi.FIRST_INSTANCE_MUTEX)
    if not winapi.acquire_mutex(winapi.path_lock_name(root)):
        winapi.activate_window('py-PortaPack')
        return 0

    from PySide6.QtWidgets import QApplication, QMessageBox
    app = QApplication(sys.argv[:1])
    app.setApplicationName('py-PortaPack')
    app.setQuitOnLastWindowClosed(False)

    from .ui.startup import SplashScreen, choose_template
    splash = SplashScreen(Options(detect_layout(root).menu_ini, root).pack_name)

    def show_splash() -> None:
        # Il caricamento blocca il ciclo degli eventi: la dissolvenza si fa qui.
        import time
        splash.start()
        for _step in range(40):
            app.processEvents()
            if splash.windowOpacity() >= 1.0:
                break
            time.sleep(0.015)

    ctx = build_context(root, first, choose_template, show_splash)
    unable_subst = ctx.start_subst()
    from .ui.startup import install_qt_translator
    install_qt_translator(app, ctx.lang.culture)
    from .ui.main_window import MainWindow
    window = MainWindow(ctx)
    window.splash = splash
    app.commitDataRequest.connect(lambda manager: ctx.shutdown())
    for err in ctx.errors:
        QMessageBox.warning(window, window.windowTitle(), err)
    o = ctx.options
    if o.start_up_show_panel or not o.active_tray_icon:
        window.show()
    ctx.startup()
    if not window.isVisible():          # avvio nella tray: frmMain_Activated non arriva
        window.close_splash()
    if not first:
        window.show_notice('MSG_SECOND_ISTANCE')
    if unable_subst:
        window.show_unable_subst(unable_subst)
    code = app.exec()
    ctx.shutdown()
    return code
