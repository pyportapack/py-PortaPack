# -*- coding: utf-8 -*-
# ------------------------------------------------------------------------------
#
#           py-PortaPack - opzioni del menu (winPenPack.ini / py-PortaPack.ini)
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
#  Deriva da App/Data/Config/COptions.vb. Ogni proprieta' usa la stessa
#  sezione, la stessa chiave, lo stesso valore predefinito e lo stesso metodo
#  di IniFile dell'originale (Key, KeyEx, KeyInt, KeyBool, KeyDate): KeyEx
#  scrive il valore predefinito quando la chiave manca, gli altri no.
#
#  Non sono qui (arriveranno con l'interfaccia e con shell/):
#   - StartOnWindowsStartup / StartOnWindowsStartupAllowed, che non stanno
#     nell'INI ma nella chiave Run di HKCU;
#   - il controllo dei limiti dello schermo di TreeView_Location e
#     RestoreLayout (qui si leggono e scrivono solo i numeri).
#
#  Differenze volute (PIANO.md, tabella della sezione 4, "Web"): i valori
#  predefiniti di wppHomePage e DownloadListURL puntano a py-PortaPack; quelli
#  originali restano qui sotto, commentati. Un valore gia' scritto nell'INI
#  (anche quello vecchio di winpenpack.com) viene letto cosi' com'e'.
#
# ------------------------------------------------------------------------------
"""COptions (COptions.vb): opzioni del menu nel file INI."""

from __future__ import annotations

import ctypes
import datetime
import sys

from .inifile import DATE_MIN, IniFile
from .paths import absolute_to_relative, relative_to_absolute
from .vbcompat import vb_cint

# COptions: nomi delle sezioni.
SECTION_SETTINGS = 'Option'     # "Erano i settings del file XML"
SECTION_MRU = 'MRU'
SECTION_OPTION = 'Option'
SECTION_DEBUG = 'Debug'
SECTION_GLOBALIZATION = 'Globalization'
SECTION_MAILTO = 'mailto'
SECTION_HTTP = 'http'
SECTION_FTP = 'ftp'
SECTION_SUBST_OPTION = 'Subst Option'
SECTION_SUBST_DRIVES = 'Subst Drives'
SECTION_DONT_ASK_AGAIN = 'DontAskAgain'

# Valori predefiniti originali, sostituiti (PIANO.md, sezione 4):
# ORIGINAL_HOME_PAGE = 'http://www.winpenpack.com'
# ORIGINAL_DOWNLOAD_LIST_URL = 'http://www.winpenpack.com/update/update.xml.zip'
# Sito del progetto (pagine GitHub dell'organizzazione pyportapack, 12/12/2026).
DEFAULT_HOME_PAGE = 'https://pyportapack.github.io/'
# Lista degli aggiornamenti nella cartella py-Software/ dei file del progetto
# su SourceForge (deciso il 10/12/2026; progetto rinominato in py-portapack).
DEFAULT_DOWNLOAD_LIST_URL = ('https://sourceforge.net/projects/py-portapack/files/'
                             'py-Software/update.xml.zip/download')

# COptions.TreeView_Font / TreeView_Location / TreeView_Size.
DEFAULT_FONT = ('MS Sans Serif', 8)
DEFAULT_LOCATION = (10, 10)
DEFAULT_SIZE = (242, 521)

# COptions.enuActionClickLeft
ACTION_CLICK_NONE = 0
ACTION_CLICK_SHOW_WINDOW = 1
ACTION_CLICK_SHOW_MENU = 2

# 2.0b3 (19/12/2026): ogni pack ha la sua icona, con la lettera e un colore
# ispirato al nome; viola_pack e' l'icona generale, per un pack senza la sua.
# 2.0.1 (21/12/2026): la stessa icona e' anche l'icona della finestra e,
# se l'utente non ne ha scelta una (TrayIconPath), quella della tray.
PACK_ICONS = {
    'personal': 'rosa_pack_Personal.ico',
    'essentials': 'menta_pack_Essentials.ico',
    'standard': 'kraft_pack_Standard.ico',
    'giga': 'lime_pack_Giga.ico',
    'forge': 'antracite_pack_Forge.ico',
    'web': 'petrolio_pack_Web.ico',
}
PACK_ICON_DEFAULT = 'viola_pack.ico'


def pack_icon_file(pack_name: str) -> str:
    """Nome del file dell'icona del pack (in FolderIcons); vuoto senza pack."""
    if not pack_name:
        return ''
    return PACK_ICONS.get(pack_name.casefold(), PACK_ICON_DEFAULT)


def ui_language() -> str:
    """CurrentUICulture.TwoLetterISOLanguageName (lingua dell'interfaccia di Windows)."""
    if sys.platform == 'win32':
        try:
            k32 = ctypes.WinDLL('kernel32')
            langid = k32.GetUserDefaultUILanguage()
            buf = ctypes.create_unicode_buffer(85)
            if k32.LCIDToLocaleName(langid, buf, 85, 0):
                return buf.value.split('-')[0].lower()
        except (OSError, AttributeError):
            pass
    return 'en'


def _bool(value: bool) -> str:
    return 'Yes' if value else 'No'


class Options:
    """COptions: le opzioni lette e scritte al volo nel file INI del menu.

    current_dir e' la cartella dell'exe, usata per i percorsi relativi
    (TrayIconPath, comandi dei protocolli con $ASuite).
    """

    def __init__(self, ini_file: str, current_dir: str):
        self.ini = IniFile(ini_file)
        self.current_dir = current_dir
        self._automatic_search_min_character = 0    # cache come nell'originale
        self._mru: list[tuple[str, str]] | None = None

    # Helper per le proprieta' booleane: KeyBool(section, key[, default]).
    def _get_bool(self, section, key, default=None):
        return self.ini.key_bool(section, key, default)

    def _set_bool(self, section, key, value):
        self.ini.set_key_bool(section, key, value)

    # ---------------- Option General - Avvio -----------------------------
    @property
    def start_up_show_panel(self) -> bool:
        return self._get_bool(SECTION_SETTINGS, 'StartUpShowPanel', True)

    @start_up_show_panel.setter
    def start_up_show_panel(self, value: bool):
        self._set_bool(SECTION_SETTINGS, 'StartUpShowPanel', value)

    @property
    def active_autorun(self) -> bool:
        return self._get_bool(SECTION_SETTINGS, 'ActiveAutorun', True)

    @active_autorun.setter
    def active_autorun(self, value: bool):
        self._set_bool(SECTION_SETTINGS, 'ActiveAutorun', value)

    @property
    def autorun_inf(self) -> bool:
        return self._get_bool(SECTION_SETTINGS, 'AutorunInf')

    @autorun_inf.setter
    def autorun_inf(self, value: bool):
        self._set_bool(SECTION_SETTINGS, 'AutorunInf', value)

    # ---------------- Option General - Finestra --------------------------
    @property
    def hold_size(self) -> bool:
        return self._get_bool(SECTION_SETTINGS, 'HoldSize')

    @hold_size.setter
    def hold_size(self, value: bool):
        self._set_bool(SECTION_SETTINGS, 'HoldSize', value)

    @property
    def main_on_top(self) -> bool:
        return self._get_bool(SECTION_SETTINGS, 'MainOnTop')

    @main_on_top.setter
    def main_on_top(self, value: bool):
        self._set_bool(SECTION_SETTINGS, 'MainOnTop', value)

    @property
    def opacity(self) -> float:
        """Opacity: percentuale nell'INI, frazione (0..1) nel programma."""
        return self.ini.key_int(SECTION_OPTION, 'Opacity', 100) / 100

    @opacity.setter
    def opacity(self, value: float):
        # CInt(value * 100): arrotondamento bancario come in VB.
        self.ini.set_key_int(SECTION_OPTION, 'Opacity', round(value * 100))

    @property
    def window_title_small(self) -> bool:
        return self._get_bool(SECTION_OPTION, 'WindowTitleSmall', False)

    @window_title_small.setter
    def window_title_small(self, value: bool):
        self._set_bool(SECTION_OPTION, 'WindowTitleSmall', value)

    @property
    def dock_enabled(self) -> bool:
        return self._get_bool(SECTION_OPTION, 'DockEnabled', True)

    @dock_enabled.setter
    def dock_enabled(self, value: bool):
        self._set_bool(SECTION_OPTION, 'DockEnabled', value)

    @property
    def dock_border_percentage(self) -> int:
        return self.ini.key_int(SECTION_OPTION, 'DockBorderPercentage', 5)

    @dock_border_percentage.setter
    def dock_border_percentage(self, value: int):
        self.ini.set_key_int(SECTION_OPTION, 'DockBorderPercentage', value)

    # ---------------- Option General - Linguette -------------------------
    @property
    def hide_search(self) -> bool:
        return self._get_bool(SECTION_SETTINGS, 'HideSearch')

    @hide_search.setter
    def hide_search(self, value: bool):
        self._set_bool(SECTION_SETTINGS, 'HideSearch', value)

    @property
    def hide_stats(self) -> bool:
        return self._get_bool(SECTION_SETTINGS, 'HideStats')

    @hide_stats.setter
    def hide_stats(self, value: bool):
        self._set_bool(SECTION_SETTINGS, 'HideStats', value)

    # ---------------- Option Avanzate - Recenti --------------------------
    @property
    def active_mru(self) -> bool:
        return self._get_bool(SECTION_SETTINGS, 'ActiveMRU', True)

    @active_mru.setter
    def active_mru(self, value: bool):
        self._set_bool(SECTION_SETTINGS, 'ActiveMRU', value)

    @property
    def active_sub_menu_mru(self) -> bool:
        return self._get_bool(SECTION_SETTINGS, 'ActiveSubMenuMRU', False)

    @active_sub_menu_mru.setter
    def active_sub_menu_mru(self, value: bool):
        self._set_bool(SECTION_SETTINGS, 'ActiveSubMenuMRU', value)

    @property
    def mru_number(self) -> int:
        return self.ini.key_int(SECTION_SETTINGS, 'MRUNumber', 5)

    @mru_number.setter
    def mru_number(self, value: int):
        self.ini.set_key_int(SECTION_SETTINGS, 'MRUNumber', value)

    # ---------------- Option Avanzate - Backup ---------------------------
    @property
    def active_backup(self) -> bool:
        return self._get_bool(SECTION_SETTINGS, 'ActiveBackup', False)

    @active_backup.setter
    def active_backup(self, value: bool):
        self._set_bool(SECTION_SETTINGS, 'ActiveBackup', value)

    @property
    def backup_number(self) -> int:
        return self.ini.key_int(SECTION_SETTINGS, 'BackupNumber', 5)

    @backup_number.setter
    def backup_number(self, value: int):
        self.ini.set_key_int(SECTION_SETTINGS, 'BackupNumber', value)

    # ---------------- Option Avanzate - Altre funzioni -------------------
    @property
    def active_hotkey(self) -> bool:
        return self._get_bool(SECTION_SETTINGS, 'ActiveHotKey', False)

    @active_hotkey.setter
    def active_hotkey(self, value: bool):
        self._set_bool(SECTION_SETTINGS, 'ActiveHotKey', value)

    @property
    def expert_mode(self) -> bool:
        return self._get_bool(SECTION_OPTION, 'ExpertMode', False)

    @expert_mode.setter
    def expert_mode(self, value: bool):
        self._set_bool(SECTION_OPTION, 'ExpertMode', value)

    @property
    def automatic_search(self) -> bool:
        return self._get_bool(SECTION_OPTION, 'AutomaticSearch', False)

    @automatic_search.setter
    def automatic_search(self, value: bool):
        self._set_bool(SECTION_OPTION, 'AutomaticSearch', value)

    @property
    def automatic_search_min_character(self) -> int:
        """Letto con KeyEx (scrive "3" se manca) e tenuto in cache."""
        if self._automatic_search_min_character == 0:
            self._automatic_search_min_character = vb_cint(
                self.ini.key_ex(SECTION_OPTION, 'AutomaticSearchMinCharacter', '3'))
        return self._automatic_search_min_character

    @automatic_search_min_character.setter
    def automatic_search_min_character(self, value: int):
        self.ini.set_key_int(SECTION_OPTION, 'AutomaticSearchMinCharacter', value)
        self._automatic_search_min_character = value

    # ---------------- Option Varie - URL e Web Upgrade -------------------
    @property
    def wpp_home_page(self) -> str:
        return self.ini.key(SECTION_OPTION, 'wppHomePage', DEFAULT_HOME_PAGE)

    @wpp_home_page.setter
    def wpp_home_page(self, value: str):
        self.ini.set_key(SECTION_OPTION, 'wppHomePage', value)

    @property
    def download_url(self) -> str:
        return self.ini.key(SECTION_OPTION, 'DownloadListURL', DEFAULT_DOWNLOAD_LIST_URL)

    @download_url.setter
    def download_url(self, value: str):
        self.ini.set_key(SECTION_OPTION, 'DownloadListURL', value)

    @property
    def auto_web_check(self) -> bool:
        return self._get_bool(SECTION_OPTION, 'AutoWebCheck', True)

    @auto_web_check.setter
    def auto_web_check(self, value: bool):
        self._set_bool(SECTION_OPTION, 'AutoWebCheck', value)

    # ---------------- Option Varie - TrayIcon ----------------------------
    @property
    def active_tray_icon(self) -> bool:
        return self._get_bool(SECTION_SETTINGS, 'ActiveTrayIcon', True)

    @active_tray_icon.setter
    def active_tray_icon(self, value: bool):
        self._set_bool(SECTION_SETTINGS, 'ActiveTrayIcon', value)

    @property
    def swap_tray_clicks(self) -> bool:
        """SwapTrayClicks (2.0b2, non c'e' nell'originale): Yes scambia i clic
        sull'icona della tray, il sinistro apre la ricerca e il destro fa
        l'azione di ActionClickLeft. Predefinito No."""
        return self._get_bool(SECTION_SETTINGS, 'SwapTrayClicks', False)

    @swap_tray_clicks.setter
    def swap_tray_clicks(self, value: bool):
        self._set_bool(SECTION_SETTINGS, 'SwapTrayClicks', value)

    @property
    def action_click_left(self) -> int:
        """ActionClickLeft: 0 nessuna azione, 1 mostra la finestra, 2 mostra il menu.
        Predefinito 2 dalla 2.0b1 (nell'originale 0): il clic sinistro apre il menu."""
        return self.ini.key_int(SECTION_SETTINGS, 'ActionClickLeft', ACTION_CLICK_SHOW_MENU)

    @action_click_left.setter
    def action_click_left(self, value: int):
        self.ini.set_key_int(SECTION_SETTINGS, 'ActionClickLeft', value)

    @property
    def tray_icon_path(self) -> str:
        """Percorso assoluto; nell'INI e' relativo alla cartella dell'exe."""
        return relative_to_absolute(self.ini.key(SECTION_SETTINGS, 'TrayIconPath', ''),
                                    self.current_dir)

    @tray_icon_path.setter
    def tray_icon_path(self, value: str):
        self.ini.set_key(SECTION_SETTINGS, 'TrayIconPath',
                         absolute_to_relative(value, self.current_dir))

    @property
    def pack_name(self) -> str:
        """2.0.1: nome del pack (Personal, Essentials...), scritto da build_pack;
        vuoto per il menu da solo. Sceglie l'icona della finestra e della tray."""
        return self.ini.key(SECTION_SETTINGS, 'PackName', '')

    @pack_name.setter
    def pack_name(self, value: str):
        self.ini.set_key(SECTION_SETTINGS, 'PackName', value)

    # ---------------- Option Varie - Lingua ------------------------------
    @property
    def culture(self) -> str:
        return self.ini.key(SECTION_GLOBALIZATION, 'Culture', ui_language())

    @culture.setter
    def culture(self, value: str):
        # L'originale avvisa anche ChangesMediator (OptionChange Language):
        # lo fara' l'interfaccia.
        self.ini.set_key(SECTION_GLOBALIZATION, 'Culture', value)

    @property
    def previous_culture(self) -> str:
        return self.ini.key(SECTION_GLOBALIZATION, 'PreviousCulture', '')

    @previous_culture.setter
    def previous_culture(self, value: str):
        self.ini.set_key(SECTION_GLOBALIZATION, 'PreviousCulture', value)

    @property
    def automatic_culture(self) -> bool:
        return self._get_bool(SECTION_GLOBALIZATION, 'Automatic', True)

    @automatic_culture.setter
    def automatic_culture(self, value: bool):
        self._set_bool(SECTION_GLOBALIZATION, 'Automatic', value)

    @property
    def create_default_language_file(self) -> bool:
        return self.ini.key_ex(SECTION_GLOBALIZATION, 'CreateDefaultLanguageFile',
                               'No').upper() == 'YES'

    @create_default_language_file.setter
    def create_default_language_file(self, value: bool):
        self._set_bool(SECTION_GLOBALIZATION, 'CreateDefaultLanguageFile', value)

    @property
    def show_all_culture(self) -> bool:
        return self.ini.key_ex(SECTION_GLOBALIZATION, 'ShowAllCulture', 'No').upper() == 'YES'

    @show_all_culture.setter
    def show_all_culture(self, value: bool):
        self.ini.set_key(SECTION_GLOBALIZATION, 'ShowAllCulture', _bool(value))

    # ---------------- Tipi Documento -------------------------------------
    def document_wildcard(self, document_type: str, default_wildcards: str) -> str:
        """GetDocumentWildCard: sezione [DocumentTypes], scritta se manca."""
        return self.ini.key_ex('DocumentTypes', document_type, default_wildcards)

    def custom_document_types(self) -> list[str]:
        return self.ini.get_keys('CustomDocumentTypes')

    def custom_document_wildcard(self, document_type: str, default_wildcards: str) -> str:
        return self.ini.key_ex('CustomDocumentTypes', document_type, default_wildcards)

    # ---------------- Subst Drives ---------------------------------------
    @property
    def leave_drives_on_exit(self) -> bool:
        return self.ini.key_ex(SECTION_SUBST_OPTION, 'LeaveDrivesOnExit', 'Yes').upper() == 'YES'

    @leave_drives_on_exit.setter
    def leave_drives_on_exit(self, value: bool):
        self._set_bool(SECTION_SUBST_OPTION, 'LeaveDrivesOnExit', value)

    @property
    def subst_also_as_admin(self) -> bool:
        return self.ini.key_ex(SECTION_SUBST_OPTION, 'SubstAlsoAsAdmin', 'No').upper() == 'YES'

    @subst_also_as_admin.setter
    def subst_also_as_admin(self, value: bool):
        self._set_bool(SECTION_SUBST_OPTION, 'SubstAlsoAsAdmin', value)

    def subst_drives(self) -> list[str]:
        return self.ini.get_keys(SECTION_SUBST_DRIVES)

    def subst_path(self, drive: str) -> str:
        """Solo la prima lettera del drive e' la chiave (Drive.Substring(0, 1))."""
        return self.ini.key(SECTION_SUBST_DRIVES, drive[0])

    def set_subst_path(self, drive: str, path: str) -> None:
        self.ini.set_key(SECTION_SUBST_DRIVES, drive[0], path)

    def subst_clear(self) -> None:
        self.ini.remove_section(SECTION_SUBST_DRIVES)

    # ---------------- Associazioni (funzione disattivata, PIANO 8.7) -----
    # Lettura e scrittura restano, per non perdere i dati di un INI originale.
    def associated_extensions(self) -> list[str]:
        return self.ini.get_keys('Associations')

    def associated_program(self, ext: str) -> str:
        return self.ini.key('Associations', ext)

    def set_associated_program(self, ext: str, value: str) -> None:
        if not value:
            self.ini.remove_key('Associations', ext)
        else:
            self.ini.set_key('Associations', ext, value)

    def associated_extensions_alt(self) -> list[str]:
        return self.ini.get_keys('alternative')

    def associated_program_alt(self, ext: str) -> str:
        return self.ini.key('alternative', ext)

    def set_associated_program_alt(self, ext: str, value: str) -> None:
        if not value:
            self.ini.remove_key('alternative', ext)
        else:
            self.ini.set_key('alternative', ext, value)

    # ---------------- Protocolli mailto / http / ftp (disattivati) -------
    def protocol_application(self, section: str) -> str:
        """Mailto / HTTP / FTP: chiave Application della sezione."""
        return self.ini.key(section, 'Application', '')

    def set_protocol_application(self, section: str, value: str) -> None:
        self.ini.set_key(section, 'Application', value)

    def protocol_command(self, section: str, program: str) -> str:
        """MailtoCommand / HTTPCommand / FTPCommand: $ASuite -> cartella dell'exe."""
        return self.ini.key(section, program, '').replace('$ASuite', self.current_dir)

    def set_protocol_command(self, section: str, program: str, value: str) -> None:
        """Scrive il comando tra virgolette (GetPrivateProfileString le toglie)."""
        value = value.replace(self.current_dir, '$ASuite')
        self.ini.set_key(section, program, '"' + value + '"')

    def protocol_current_command(self, section: str) -> str:
        return self.protocol_command(section, self.protocol_application(section))

    def set_protocol_current_command(self, section: str, value: str) -> None:
        self.set_protocol_command(section, self.protocol_application(section), value)

    @property
    def default_suite_browser(self) -> str:
        return self.ini.key(SECTION_HTTP, 'DefaultSuiteBrowser', '')

    @default_suite_browser.setter
    def default_suite_browser(self, value: str):
        self.ini.set_key(SECTION_HTTP, 'DefaultSuiteBrowser', value)

    # ---------------- TreeView -------------------------------------------
    @property
    def tree_view_font(self) -> tuple[str, int]:
        """(nome, dimensione); con un valore non valido torna MS Sans Serif 8."""
        try:
            name = self.ini.key(SECTION_SETTINGS, 'TreeViewFontName', DEFAULT_FONT[0])
            size = self.ini.key_int(SECTION_SETTINGS, 'TreeViewFontSize', DEFAULT_FONT[1])
            return name, size
        except (ValueError, OverflowError):
            return DEFAULT_FONT

    @tree_view_font.setter
    def tree_view_font(self, value: tuple[str, float]):
        name, size = value
        self.ini.set_key(SECTION_SETTINGS, 'TreeViewFontName', name)
        self.ini.set_key_int(SECTION_SETTINGS, 'TreeViewFontSize', round(size))

    @property
    def tree_view_location(self) -> tuple[int, int]:
        """(left, top) senza il controllo sui limiti dello schermo (lo fa la GUI)."""
        try:
            return (self.ini.key_int(SECTION_SETTINGS, 'ListFormLeft', DEFAULT_LOCATION[0]),
                    self.ini.key_int(SECTION_SETTINGS, 'ListFormTop', DEFAULT_LOCATION[1]))
        except (ValueError, OverflowError):
            return DEFAULT_LOCATION

    @tree_view_location.setter
    def tree_view_location(self, value: tuple[int, int]):
        self.ini.set_key_int(SECTION_SETTINGS, 'ListFormLeft', max(0, value[0]))
        self.ini.set_key_int(SECTION_SETTINGS, 'ListFormTop', max(0, value[1]))

    @property
    def tree_view_size(self) -> tuple[int, int]:
        try:
            return (self.ini.key_int(SECTION_SETTINGS, 'ListFormWidth', DEFAULT_SIZE[0]),
                    self.ini.key_int(SECTION_SETTINGS, 'ListFormHeight', DEFAULT_SIZE[1]))
        except (ValueError, OverflowError):
            return DEFAULT_SIZE

    @tree_view_size.setter
    def tree_view_size(self, value: tuple[int, int]):
        self.ini.set_key_int(SECTION_SETTINGS, 'ListFormWidth', max(256, value[0]))
        self.ini.set_key_int(SECTION_SETTINGS, 'ListFormHeight', max(410, value[1]))

    # ---------------- Save Layouts ---------------------------------------
    def grid_column_widths(self, form: str, grid: str, defaults: list[int]) -> list[int]:
        """RestoreLayout(DataGridView): sezione "<form>:<griglia>", chiavi H0, H1..."""
        section = f'{form}:{grid}'
        return [self.ini.key_int(section, f'H{i}', w) for i, w in enumerate(defaults)]

    def save_grid_column_widths(self, form: str, grid: str, widths: list[int]) -> None:
        section = f'{form}:{grid}'
        for i, w in enumerate(widths):
            self.ini.set_key_int(section, f'H{i}', w)

    def form_layout(self, form: str, min_size: tuple[int, int]) -> tuple[int, int, int, int]:
        """RestoreLayout(Form): (width, height, left, top) da "<form>:$Layout".

        La larghezza e l'altezza non scendono sotto la dimensione minima; il
        riposizionamento dentro lo schermo lo fa la GUI.
        """
        section = f'{form}:$Layout'
        width = max(self.ini.key_int(section, 'Width', min_size[0]), min_size[0])
        height = max(self.ini.key_int(section, 'Height', min_size[1]), min_size[1])
        return (width, height, self.ini.key_int(section, 'Left', 0),
                self.ini.key_int(section, 'Top', 0))

    def save_form_layout(self, form: str, client_size: tuple[int, int],
                         location: tuple[int, int]) -> None:
        """SaveLayout(Form), da chiamare solo con la finestra in stato normale."""
        section = f'{form}:$Layout'
        if client_size[1] != 0:
            self.ini.set_key_int(section, 'Width', client_size[0])
            self.ini.set_key_int(section, 'Height', client_size[1])
        self.ini.set_key_int(section, 'Top', location[1])
        self.ini.set_key_int(section, 'Left', location[0])

    # ---------------- Varie ----------------------------------------------
    @property
    def menu_expanded(self) -> bool:
        return self.ini.key(SECTION_OPTION, 'MenuExpanded', 'Yes').upper() == 'YES'

    @menu_expanded.setter
    def menu_expanded(self, value: bool):
        self.ini.set_key(SECTION_OPTION, 'MenuExpanded', _bool(value))

    @property
    def shit_mode(self) -> bool:
        """ShitMode (nome originale della chiave): aggiorna anche gli INI EN\\ e IT\\."""
        return self._get_bool(SECTION_OPTION, 'ShitMode', True)

    @shit_mode.setter
    def shit_mode(self, value: bool):
        self._set_bool(SECTION_OPTION, 'ShitMode', value)

    @property
    def last_good_web_update(self) -> datetime.datetime:
        return self.ini.key_date(SECTION_OPTION, 'LastGoodWebUpdate', DATE_MIN)

    @last_good_web_update.setter
    def last_good_web_update(self, value: datetime.datetime):
        self.ini.set_key_date(SECTION_OPTION, 'LastGoodWebUpdate', value)

    @property
    def splitter_opened(self) -> bool:
        return self.ini.key_ex(SECTION_OPTION, 'SplitterOpened', 'No').upper() == 'YES'

    @splitter_opened.setter
    def splitter_opened(self, value: bool):
        self.ini.set_key(SECTION_OPTION, 'SplitterOpened', _bool(value))

    @property
    def association_active_notify(self) -> bool:
        return self.ini.key_ex(SECTION_OPTION, 'AssociationActiveNotify', 'No').upper() == 'YES'

    @association_active_notify.setter
    def association_active_notify(self, value: bool):
        self.ini.set_key(SECTION_OPTION, 'AssociationActiveNotify', _bool(value))

    @property
    def gradient_background(self) -> bool:
        """Solo lettura, come nell'originale."""
        return self.ini.key(SECTION_OPTION, 'GradientBackGround', 'No').upper() == 'YES'

    # ---------------- MRU ------------------------------------------------
    def get_mru(self) -> list[tuple[str, str]]:
        """GetMru: coppie (chiave, titolo) in ordine di file, lette una volta sola.

        La lista restituita e' quella in memoria: modificarla e poi chiamare
        save_mru, come CSettingsList nell'originale.
        """
        if self._mru is None:
            self._mru = []
            seen: dict[str, int] = {}
            for key in self.ini.get_keys(SECTION_MRU):
                value = self.ini.key(SECTION_MRU, key)
                if key in seen:                 # ValueAsString aggiorna la chiave
                    self._mru[seen[key]] = (key, value)
                else:
                    seen[key] = len(self._mru)
                    self._mru.append((key, value))
        return self._mru

    def save_mru(self) -> None:
        """SaveMru: cancella la sezione [MRU] e la riscrive."""
        self.ini.remove_section(SECTION_MRU)
        if self._mru is not None:
            for key, value in self._mru:
                self.ini.set_key(SECTION_MRU, key, value)

    def set_mru_titles(self, titles_newest_first: list[str]) -> None:
        """NotifyIconController.MRURefreshSettings.

        La coda dell'originale ha il piu' recente in fondo e viene scritta
        dal fondo: MRUItem0 e' il piu' recente. Qui si passa la lista dal piu'
        recente al piu' vecchio; get_mru la restituisce nello stesso ordine.
        """
        mru = self.get_mru()
        mru.clear()
        for i, title in enumerate(titles_newest_first):
            mru.append((f'MRUItem{i}', title))
        self.save_mru()

    # ---------------- DEBUG ----------------------------------------------
    @property
    def debug_association_off(self) -> bool:
        return self._get_bool(SECTION_DEBUG, 'AssociationOff', False)

    @debug_association_off.setter
    def debug_association_off(self, value: bool):
        self._set_bool(SECTION_DEBUG, 'AssociationOff', value)

    @property
    def debug_send_to_off(self) -> bool:
        return self._get_bool(SECTION_DEBUG, 'SendToOff', False)

    @debug_send_to_off.setter
    def debug_send_to_off(self, value: bool):
        self._set_bool(SECTION_DEBUG, 'SendToOff', value)

    # ---------------- "Non domandare piu'" (Globals.Message) -------------
    def dont_ask_again(self, key: str) -> bool:
        """True se l'utente ha scelto "Non domandare piu'" (valore diverso da "no")."""
        return self.ini.key(SECTION_DONT_ASK_AGAIN, key, 'no') != 'no'

    def set_dont_ask_again(self, key: str) -> None:
        self.ini.set_key(SECTION_DONT_ASK_AGAIN, key, 'yes')

    def reset_dont_ask_again(self) -> None:
        """Globals.Message.ResetDontAskAgain."""
        self.ini.remove_section(SECTION_DONT_ASK_AGAIN)
