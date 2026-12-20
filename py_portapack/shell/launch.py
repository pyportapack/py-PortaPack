# -*- coding: utf-8 -*-
# ------------------------------------------------------------------------------
#
#                 py-PortaPack - avvio delle voci del menu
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
#  Deriva da App/Controller/ItemShell.vb e App/Controller/ProcessStarter.vb.
#  Ordine dei tentativi per un documento (estensione diversa da .exe):
#    AssociationsPriority = No:  associazione primaria, il file stesso,
#                                associazione alternativa, cafe;
#    AssociationsPriority = Yes: primaria, alternativa, cafe, il file stesso.
#  Gli indirizzi web si aprono con il browser della suite (DefaultSuiteBrowser),
#  poi con il launcher di Firefox in py-Drive\/XDrive\ se il protocollo http
#  non e' assegnato, altrimenti con il browser di Windows.
#
#  FEDELTA':
#   - i file .com e .bat passano dalle associazioni come i documenti (solo
#     .exe e' confrontato) e non ricevono i parametri;
#   - un errore di avvio mostra un messaggio ma conta comunque come eseguito
#     per l'elenco dei recenti;
#   - "cafe" usa la cartella Bin\cafe\ come cartella corrente; il secondo
#     confronto con "host" distingue le maiuscole, il primo no.
#  Differenza: l'originale cerca X-Firefox.exe; qui py-Firefox.exe, poi
#  X-Firefox.exe (paths.find_launcher).
#
# ------------------------------------------------------------------------------
"""ItemShell: avvio di voci, gruppi e indirizzi web; autorun (ProcessStarter)."""

from __future__ import annotations

import ntpath
import os
import sys
from typing import Callable

from ..model.inifile import IniFile
from ..model.menu import (AutorunMode, LeafType, LinkType, MenuGroupSoftware, MenuItem,
                          MenuLeaf, MenuNode, WindowState)
from ..model.options import SECTION_HTTP, Options
from ..model.paths import Layout, find_launcher
from ..model.vbcompat import net_get_extension
from . import winapi


class ShellError(Exception):
    """ApplicationException dell'originale: messaggio da mostrare all'utente.

    key e' la chiave del messaggio in [Global.Resources] (es. MSG_FOLDER_NOT_EXIST).
    """

    def __init__(self, key: str, *args):
        super().__init__(key, *args)
        self.key = key
        self.args_ = args


Executor = Callable[[str, str, str, int, bool], bool]


def _os_major() -> int:
    return sys.getwindowsversion().major if sys.platform == 'win32' else 10


class ItemShell:
    """Avvia le voci del menu.

    executor(file, parametri, cartella, stato finestra, amministratore) -> bool
    e process_running(nome) -> bool si possono sostituire nei test.
    message(chiave, *argomenti) mostra un messaggio (MessageBox dell'originale);
    notify(chiave, *argomenti) un avviso nell'area di notifica (NotifyQueuer);
    executed(leaf) avvisa che una voce e' stata eseguita (ChangesMediator.ShellExecuted,
    usato per i recenti).
    """

    def __init__(self, layout: Layout, options: Options,
                 executor: Executor | None = None,
                 process_running: Callable[[str], bool] | None = None,
                 message: Callable[..., None] | None = None,
                 notify: Callable[..., None] | None = None,
                 executed: Callable[[MenuLeaf], None] | None = None,
                 os_major: int | None = None):
        self.layout = layout
        self.options = options
        self.executor = executor or winapi.shell_execute
        self.process_running = process_running or winapi.is_process_running
        self.message = message or (lambda key, *args: None)
        self.notify = notify or (lambda key, *args: None)
        self.executed = executed or (lambda leaf: None)
        self.os_major = _os_major() if os_major is None else os_major
        # ElevatedOperations.Istance (elevazione globale, shell/elevation.py):
        # None = ogni avvio come amministratore chiede il suo UAC.
        self.elevated = None

    @property
    def current_dir(self) -> str:
        return self.layout.root_dir

    # ------------------------------------------------------------------
    def execute(self, leaf: MenuLeaf, notify: bool = True, as_admin: bool = False,
                if_no_instances: bool = False) -> None:
        """ItemShell.Execute(MenuLeaf)."""
        if leaf.leaf_type == LeafType.ITEM:
            self.execute_item(leaf, notify, as_admin, if_no_instances)
        elif leaf.leaf_type == LeafType.GROUP:
            assert isinstance(leaf, MenuGroupSoftware)
            for link in leaf.links:
                item = MenuItem(leaf.text)
                item.window_state = leaf.window_state
                item.as_admin = leaf.as_admin
                item.link = link
                self.execute_item(item, False, as_admin)
            if notify:
                self.executed(leaf)
        else:
            raise ValueError('Unable to run a Separator Item ')

    def execute_item(self, item: MenuItem, notify: bool = True, as_admin: bool = False,
                     if_no_instances: bool = False) -> None:
        """ItemShell.Execute(MenuItem)."""
        cur = self.current_dir
        link_abs = item.link_absolute(cur)
        link_type = item.link_type(cur)
        if link_type == LinkType.URL:
            self.execute_explorer(item.link)
        elif link_type == LinkType.FOLDER:
            if os.path.isdir(link_abs):
                self.run(link_abs, item.parameters, '', item.window_state)
            else:
                raise ShellError('MSG_FOLDER_NOT_EXIST')
        elif link_type in (LinkType.EXECUTABLE, LinkType.DOCUMENT):
            work_dir = item.working_dir_absolute(cur)
            exe = link_abs
            if (link_type == LinkType.DOCUMENT or not if_no_instances
                    or not self.process_running(link_abs)):
                if not work_dir:
                    work_dir = ntpath.dirname(exe)
                admin = as_admin or (self.os_major > 5 and item.as_admin)
                ext = net_get_extension(exe)
                if not ext:
                    # FEDELTA': GetExtension("").Substring(1) solleva un'eccezione.
                    raise ValueError('startIndex cannot be larger than length of string.')
                ext = ext[1:]
                started = True
                ws = item.window_state
                if ext.lower() == 'exe':
                    started = self.run(exe, item.parameters, work_dir, ws, admin)
                elif not item.associations_priority:
                    started = (self._primary(exe, work_dir, ws, admin)
                               or self.run(exe, '', work_dir, ws, admin)
                               or self._alternative(exe, work_dir, ws, admin)
                               or self._cafe(exe, work_dir, ws, admin))
                else:
                    started = (self._primary(exe, work_dir, ws, admin)
                               or self._alternative(exe, work_dir, ws, admin)
                               or self._cafe(exe, work_dir, ws, admin)
                               or self.run(exe, '', work_dir, ws, admin))
                if not started:
                    self.message('MSG_UNABLE_START_APPLICATION', item.text)
                if admin and started:
                    self.notify('MSG_PGM_EXECUTED_ASADMIN', item.text)
        else:
            notify = False
            self.message('MSG_UNABLE_START_APPLICATION', item.text)
        if notify:
            self.executed(item)

    # ------------------------------------------------------------------
    def run(self, file: str, parameters: str, work_dir: str,
            window_state: int = WindowState.NORMAL, as_admin: bool = False) -> bool:
        """ItemShell.ExecuteProcess: come amministratore passa dalla copia
        elevata del menu (ElevatedOperations), altrimenti ShellExecute."""
        if as_admin and self.elevated is not None:
            return self.elevated.execute_process(file, parameters, work_dir, int(window_state))
        return self.executor(file, parameters, work_dir, int(window_state), as_admin)

    def _with_program(self, program: str, file: str, work_dir, ws, admin) -> bool:
        if not program:
            return False
        if not file.startswith('"'):
            file = '"' + file + '"'
        return self.run(program, file, work_dir, ws, admin)

    def _primary(self, file, work_dir, ws, admin) -> bool:
        """ExecutePrimaryAssociation."""
        ext = net_get_extension(file)[1:]
        return self._with_program(self.options.associated_program(ext), file, work_dir, ws, admin)

    def _alternative(self, file, work_dir, ws, admin) -> bool:
        """ExecuteAlternativeAssociation."""
        ext = net_get_extension(file)[1:]
        return self._with_program(self.options.associated_program_alt(ext),
                                  file, work_dir, ws, admin)

    def _cafe(self, file, work_dir, ws, admin) -> bool:
        """ExecuteCafe: programmi indicati in Bin\\cafe\\cafe.ini."""
        cafe_dir = ntpath.join(self.layout.bin_dir, 'cafe')
        ini_file = ntpath.join(cafe_dir, 'cafe.ini')
        if not os.path.isfile(ini_file):
            return False
        param = file if file.startswith('"') else '"' + file + '"'
        ini = IniFile(ini_file)
        ext = net_get_extension(file)[1:]
        old = os.getcwd()
        try:
            result = False
            exe = ini.key('associations', ext, 'host')
            if exe.lower() != 'host':
                os.chdir(cafe_dir)
                result = self.run(exe, param, work_dir, ws, admin)
                os.chdir(old)
            if not result:
                exe = ini.key('alternative', ext, 'host')
                if exe != 'host':
                    os.chdir(cafe_dir)
                    result = self.run(exe, param, work_dir, ws, admin)
                    os.chdir(old)
            return result
        finally:
            os.chdir(old)

    def execute_explorer(self, link: str) -> bool:
        """ItemShell.ExecuteExplorer: apre un indirizzo web."""
        cur = self.current_dir
        ok = False
        browser = self.options.default_suite_browser
        if browser:
            cmd = self.options.protocol_command(SECTION_HTTP, browser)
            cmd = cmd.replace('"', '').replace('%1', '')
            ok = self.run(cmd, link, cur)
        if not ok:
            if not self.options.protocol_application(SECTION_HTTP):
                firefox = find_launcher(self.layout.drive_dir, 'Firefox')
                if firefox:
                    ok = self.run(firefox, link, cur)
                else:
                    ok = self.run(link, '', cur)
            else:
                ok = self.run(link, '', cur)
        return ok

    def open_program_folder(self, item: MenuItem) -> bool:
        """ItemShell.OpenProgramFolder.

        Per i launcher si apre la cartella del programma vero (XRealExePath:
        [FileToRun] PathToExe dell'INI con $Bin$, $Lib$ e le chiavi di
        [Setup]); se l'INI manca o non ha PathToExe, quella del launcher.
        """
        real = ''
        if item.is_launcher_software(self.current_dir):
            from ..model.item_info import x_real_exe_path
            real = x_real_exe_path(item, self.current_dir, self.layout.bin_dir,
                                   self.layout.lib_dir)
        folder = ntpath.dirname(real or item.link_absolute(self.current_dir))
        if os.path.isdir(folder):
            return self.run(folder, '', '')
        raise ShellError('MSG_FOLDER_NOT_EXIST')

    # ------------------------------------------------------------------
    # ProcessStarter: autorun all'avvio e alla chiusura
    # ------------------------------------------------------------------
    def autorun(self, root: MenuNode, on_start: bool) -> None:
        """ProcessStarter.OnStart / OnStop (l'originale usa un thread a bassa priorita'
        all'avvio; qui il chiamante decide)."""
        for comp in root.walk():
            if not isinstance(comp, MenuLeaf) or comp.leaf_type == LeafType.SEPARATOR:
                continue
            try:
                if on_start:
                    if comp.autorun_mode == AutorunMode.ON_STARTUP_ALWAYS:
                        self.execute(comp, False)
                    elif comp.autorun_mode == AutorunMode.IF_NO_INSTANCES:
                        self.execute(comp, notify=False, if_no_instances=True)
                elif comp.autorun_mode == AutorunMode.ON_SHUTDOWN:
                    self.execute(comp, False)
            except (ShellError, ValueError, OSError):
                # Differenza voluta: nel thread dell'originale un'eccezione non
                # gestita chiude il programma; qui si passa alla voce successiva.
                continue
