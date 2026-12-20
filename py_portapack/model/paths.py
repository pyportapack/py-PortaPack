# -*- coding: utf-8 -*-
# ------------------------------------------------------------------------------
#
#              py-PortaPack - cartelle, nomi dei file e percorsi relativi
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
#  Deriva da App/Globals.vb (costanti PATH_*/FILE_*, RelativeToAbsolute,
#  AbsoluteToRelative, AbsoluteToMetaRelative, IsWppPath, InitializeEnvironment)
#  e da MenuItem.IsXSoftware / ConfigFileName (App/Data/Mnu/MenuItem.vb).
#
#  Differenza voluta (PIANO.md, decisione 8.2): accanto all'exe si usa
#    1. py-PortaPack\  se esiste  (nomi py-PortaPack: User\py-portapack_launcher\
#                                py-portapack.xml, py-PortaPack.ini, py-Drive\);
#    2. winPenPack\  se esiste  (nomi originali: User\winpenpack_launcher\
#                                winpenpack.xml, winPenPack.ini);
#    3. altrimenti si crea py-PortaPack\.
#  Cartella dei launcher (tabella del piano, sezione 4), in entrambi i casi:
#  py-Drive\ se esiste, altrimenti XDrive\ se esiste, altrimenti si crea
#  py-Drive\ (anche dentro winPenPack\: confermato dall'utente il 10/12/2026).
#  I file dei singoli programmi (wppConfig.ini, wpp_property.ini,
#  wpp_description.txt) e upgrades.ini mantengono i nomi originali in entrambi
#  i casi: sono formati condivisi con i pacchetti X-Software.
#
#  Dalla 1.0b3 (decisa dall'utente il 14/12/2026): le icone alternative di
#  py-PortaPack (FolderIcons) stanno sempre in User\py-portapack_launcher\
#  della cartella dati in uso (py-PortaPack\ o winPenPack\), separate da
#  User\winpenpack_launcher\, da cui si tolgono quelle finite li' con la 1.0b2.
#
# ------------------------------------------------------------------------------
"""Cartelle e file di py-PortaPack (Globals.vb) e conversione dei percorsi."""

from __future__ import annotations

import hashlib
import ntpath
import os
from dataclasses import dataclass

from .vbcompat import (is_valid_uri, net_change_extension, net_get_full_path,
                       net_get_path_root, net_is_path_rooted, net_path_combine)

# ------------------------------------------------------------------------------
# Nomi delle due disposizioni
# ------------------------------------------------------------------------------

KIND_PY = 'py'      # py-PortaPack\ (nomi nuovi)
KIND_WPP = 'wpp'    # winPenPack\ (nomi originali, Globals.vb)


@dataclass(frozen=True)
class Names:
    """Nomi di cartelle e file di una disposizione."""
    data_dir: str           # cartella dati accanto all'exe
    launcher_dir: str       # sottocartella di User\, Cache\, Backups\
    menu_file: str          # menu XML
    menu_ini: str           # opzioni
    menu_template: str      # modello del menu per lingua ({0} = codice lingua)
    language_file: str      # file della lingua in Lang\ ({0} = codice lingua)
    backup_prefix: str      # prefisso dei backup con data e ora


PY_NAMES = Names(
    data_dir='py-PortaPack',
    launcher_dir='py-portapack_launcher',
    menu_file='py-portapack.xml',
    menu_ini='py-PortaPack.ini',
    menu_template='py-portapack_{0}.xml',
    language_file='py-PortaPack.{0}.ini',
    backup_prefix='py-PortaPackLauncher_',
)

# Globals.vb: PATH_ROOT = "winpenpack\" (minuscolo nel sorgente; il file system
# di Windows non distingue maiuscole e minuscole, lo zip usa "winPenPack").
WPP_NAMES = Names(
    data_dir='winPenPack',
    launcher_dir='winpenpack_launcher',
    menu_file='winpenpack.xml',
    menu_ini='winPenPack.ini',
    menu_template='winpenpack_{0}.xml',
    language_file='winPenPack.{0}.ini',
    backup_prefix='winPenPackLauncher_',
)

# Cartelle dei launcher riconosciute, in ordine di priorita'; la prima e'
# quella creata quando non ce n'e' nessuna.
DRIVE_DIRS = ('py-Drive', 'XDrive')
# Prefissi dei launcher riconosciuti, in ordine di priorita'.
LAUNCHER_PREFIXES = ('py-', 'X-')
# cfg dei launcher riconosciuti: py-Launch (ex py-Launcher, rebranding del
# 10/12/2026), il vecchio nome py-Launcher.cfg e X-Launcher.cfg dell'originale.
LAUNCHER_CFGS = ('py-Launch.cfg', 'py-Launcher.cfg', 'X-Launcher.cfg')

# Globals.vb: file con lo stesso nome nelle due disposizioni.
# Cartella delle icone estratte (PIANO §8.11): dentro la cartella dati,
# al posto di Cache\winpenpack_launcher\ dell'originale.
ICONS_DIR_NAME = 'py-PortaPack Icons'
# Modelli del menu inclusi nel programma (py-portapack_<xx>.xml), offerti da
# frmFirstChoice quando User\ non ne ha: solo per la cartella py-PortaPack\,
# perche' i percorsi delle voci la contengono.
BUNDLED_TEMPLATES_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                     'templates')

FILE_INI_UPGRADES = 'upgrades.ini'
FILE_INI_PORTABLE = 'wppConfig.ini'
FILE_INI_DESCRIPTION = 'wpp_description.txt'
FILE_INI_PROPERTY = 'wpp_property.ini'

# Globals.InitializeEnvironment: contenuto di X-Launcher.cfg (StreamWriter,
# UTF-8 senza BOM, righe terminate da CRLF).
LAUNCHER_CFG_LINES = (
    '[Setup]',
    'UserName=User',
    'Lang=it',
    '[FileSystem]',
    'Root=..',
    'Temp=@TempDir@\\$ScriptName$',
    'Cache=@TempDir@\\$ScriptName$\\Cache',
    'Home=.\\$UserName$',
    'Bin=.\\Bin',
    'Lib=.\\Lib',
    'Doc=.\\Documents',
    'Backup=.\\Backups',
    'Download=.\\Downloads',
)


def _existing_name(parent: str, name: str) -> str | None:
    """Nome reale (con le maiuscole su disco) della cartella name in parent."""
    try:
        entries = os.listdir(parent)
    except OSError:
        return None
    wanted = name.casefold()
    for entry in entries:
        if entry.casefold() == wanted and os.path.isdir(os.path.join(parent, entry)):
            return entry
    return None


@dataclass(frozen=True)
class Layout:
    """Cartelle e file usati dal menu, calcolati da detect_layout.

    root_dir e' la cartella dell'exe (Globals.CurrentDir: l'originale vi
    imposta la cartella corrente all'avvio, ApplicationEvents.vb).
    """
    root_dir: str
    kind: str
    names: Names
    data_name: str          # nome reale della cartella dati
    drive_name: str         # nome reale (o da creare) della cartella dei launcher

    # --- Globals.PATH_* -----------------------------------------------------
    @property
    def data_dir(self) -> str:          # PATH_ROOT
        return ntpath.join(self.root_dir, self.data_name)

    def _sub(self, *parts: str) -> str:
        return ntpath.join(self.data_dir, *parts)

    @property
    def backup_root(self) -> str:       # PATH_BACKUP
        return self._sub('Backups')

    @property
    def backup_dir(self) -> str:        # PATH_BACKUP_WPP
        return self._sub('Backups', self.names.launcher_dir)

    @property
    def bin_dir(self) -> str:           # PATH_BIN
        return self._sub('Bin')

    @property
    def cache_root(self) -> str:        # PATH_CACHE
        return self._sub('Cache')

    @property
    def cache_dir(self) -> str:         # PATH_CACHE_WPP
        return self._sub('Cache', self.names.launcher_dir)

    @property
    def icons_dir(self) -> str:
        """Icone estratte (IconCacher); nell'originale erano in PATH_CACHE_WPP."""
        return ntpath.join(self.data_dir, ICONS_DIR_NAME)

    @property
    def documents_dir(self) -> str:     # PATH_DOCUMENTS
        return self._sub('Documents')

    @property
    def downloads_dir(self) -> str:     # PATH_DOWNLOADS
        return self._sub('Downloads')

    @property
    def lib_dir(self) -> str:           # PATH_LIB
        return self._sub('Lib')

    @property
    def user_root(self) -> str:         # PATH_USER
        return self._sub('User')

    @property
    def user_dir(self) -> str:          # PATH_USER_WPP
        return self._sub('User', self.names.launcher_dir)

    @property
    def folder_icons_dir(self) -> str:
        """Icone alternative di py-PortaPack (1.0b3): User\\py-portapack_launcher\\FolderIcons.

        Sempre nella sottocartella py-portapack_launcher della cartella dati in
        uso, anche con winPenPack\\ (accanto a winpenpack_launcher). Con
        py-PortaPack\\ coincide con PATH_USER_WPP_FOLDERICON.
        """
        return self._sub('User', PY_NAMES.launcher_dir, 'FolderIcons')

    @property
    def wpp_folder_icons_dir(self) -> str | None:
        """PATH_USER_WPP_FOLDERICON con winPenPack\\: dove la 1.0b2 copiava le icone."""
        if self.kind != KIND_WPP:
            return None
        return self._sub('User', WPP_NAMES.launcher_dir, 'FolderIcons')

    @property
    def lang_dir(self) -> str:          # PATH_LANG
        return ntpath.join(self.user_dir, 'Lang')

    @property
    def drive_dir(self) -> str:         # PATH_XDRIVE
        return self._sub(self.drive_name)

    # --- Globals.FILE_* -----------------------------------------------------
    @property
    def menu_file(self) -> str:         # FILE_MENU
        return ntpath.join(self.user_dir, self.names.menu_file)

    @property
    def menu_ini(self) -> str:          # FILE_INI_MENU
        return ntpath.join(self.user_dir, self.names.menu_ini)

    @property
    def upgrades_ini(self) -> str:      # FILE_INI_UPGRADES
        return ntpath.join(self.user_dir, FILE_INI_UPGRADES)

    @property
    def menu_bak(self) -> str:
        """DataProviderOldXML.Save: Path.ChangeExtension(FileName, ".bak")."""
        return net_change_extension(self.menu_file, '.bak')

    def language_file(self, culture: str) -> str:
        """FILE_INI_LANGUAGE; con py-PortaPack\\ accetta anche winPenPack.<xx>.ini."""
        own = ntpath.join(self.lang_dir, self.names.language_file.format(culture))
        if self.kind == KIND_PY and not os.path.isfile(own):
            old = ntpath.join(self.lang_dir, WPP_NAMES.language_file.format(culture))
            if os.path.isfile(old):
                return old
        return own

    def menu_templates(self) -> dict[str, str]:
        """Modelli del menu per lingua (frmFirstChoice: "winpenpack_??.xml").

        Con py-PortaPack\\ valgono sia py-portapack_??.xml (prioritari) sia
        winpenpack_??.xml; se User\\ non ne ha, quelli inclusi nel programma.
        Restituisce {codice lingua: percorso}.
        """
        patterns = [self.names.menu_template]
        if self.kind == KIND_PY:
            patterns.append(WPP_NAMES.menu_template)
        found: dict[str, str] = {}
        try:
            entries = sorted(os.listdir(self.user_dir), key=str.casefold)
        except OSError:
            return found
        for pattern in patterns:
            head, tail = pattern.split('{0}')
            for entry in entries:
                low = entry.casefold()
                if (len(entry) == len(head) + 2 + len(tail)
                        and low.startswith(head.casefold()) and low.endswith(tail.casefold())):
                    lang = entry[len(head):len(head) + 2]
                    found.setdefault(lang.lower(), ntpath.join(self.user_dir, entry))
        if self.kind == KIND_PY and not found:
            head, tail = PY_NAMES.menu_template.split('{0}')
            try:
                bundled = sorted(os.listdir(BUNDLED_TEMPLATES_DIR), key=str.casefold)
            except OSError:
                bundled = []
            for entry in bundled:
                low = entry.casefold()
                if (len(entry) == len(head) + 2 + len(tail)
                        and low.startswith(head) and low.endswith(tail)):
                    found[entry[len(head):len(head) + 2].lower()] = os.path.join(
                        BUNDLED_TEMPLATES_DIR, entry)
        return found

    # --- Globals.RelativeToAbsolute & co. -----------------------------------
    def relative_to_absolute(self, file_name: str) -> str:
        return relative_to_absolute(file_name, self.root_dir)

    def absolute_to_relative(self, file_name: str) -> str:
        return absolute_to_relative(file_name, self.root_dir)


def detect_layout(root_dir: str) -> Layout:
    """Sceglie la disposizione delle cartelle accanto all'exe (decisione 8.2).

    Non crea nulla: per creare le cartelle mancanti usare
    initialize_environment.
    """
    root_dir = net_get_full_path(root_dir)
    name = _existing_name(root_dir, PY_NAMES.data_dir)
    if name is not None:
        kind, names = KIND_PY, PY_NAMES
    else:
        name = _existing_name(root_dir, WPP_NAMES.data_dir)
        if name is not None:
            kind, names = KIND_WPP, WPP_NAMES
        else:
            kind, names, name = KIND_PY, PY_NAMES, PY_NAMES.data_dir
    data_dir = ntpath.join(root_dir, name)
    drive = None
    for candidate in DRIVE_DIRS:
        drive = _existing_name(data_dir, candidate)
        if drive is not None:
            break
    if drive is None:
        drive = DRIVE_DIRS[0]           # nessuna delle due: si crea py-Drive\
    return Layout(root_dir=root_dir, kind=kind, names=names,
                  data_name=name, drive_name=drive)


def ensure_launcher_cfg(drive_dir: str, name: str) -> bool:
    """Crea <drive_dir>\\<name> (py-Launch.cfg o X-Launcher.cfg) se manca.

    Stesso contenuto di InitializeEnvironment; restituisce True se l'ha creato.
    """
    target = ntpath.join(drive_dir, name)
    if os.path.isfile(target):
        return False
    os.makedirs(drive_dir, exist_ok=True)
    with open(target, 'w', encoding='utf-8', newline='') as f:
        f.write(''.join(line + '\r\n' for line in LAUNCHER_CFG_LINES))
    return True


def initialize_environment(layout: Layout) -> list[str]:
    """Globals.InitializeEnvironment: crea le cartelle e il cfg dei launcher.

    Restituisce l'elenco degli errori (l'originale mostra un messaggio per
    ogni cartella che non riesce a creare e prosegue).
    Il cfg viene creato solo se nella cartella dei launcher non c'e' ne'
    py-Launch.cfg, ne' py-Launcher.cfg, ne' X-Launcher.cfg; il nome dipende dalla cartella
    (py-Drive\\ -> py-Launch.cfg, XDrive\\ -> X-Launcher.cfg).
    """
    errors: list[str] = []
    for path in (layout.data_dir, layout.backup_dir, layout.bin_dir, layout.cache_dir,
                 layout.documents_dir, layout.downloads_dir, layout.lib_dir,
                 layout.user_dir, layout.lang_dir, layout.drive_dir):
        try:
            os.makedirs(path, exist_ok=True)
        except OSError as exc:
            errors.append(f"Unable to Create '{path}' folder : {exc}")
    if not any(os.path.isfile(ntpath.join(layout.drive_dir, n)) for n in LAUNCHER_CFGS):
        cfg_name = 'X-Launcher.cfg' if layout.drive_name.casefold() == 'xdrive' else 'py-Launch.cfg'
        try:
            with open(ntpath.join(layout.drive_dir, cfg_name), 'w', encoding='utf-8',
                      newline='') as f:
                f.write(''.join(line + '\r\n' for line in LAUNCHER_CFG_LINES))
        except OSError as exc:
            errors.append(str(exc))
    return errors


def install_folder_icons(layout: Layout, source_dir: str) -> list[str]:
    """Copia in layout.folder_icons_dir le icone .ico di source_dir che mancano.

    Aggiunta di py-PortaPack (dalla 1.0b2): le icone alternative (normali e
    _pieno) sono dentro l'exe e si scrivono al primo avvio; quelle cancellate
    tornano all'avvio successivo, quelle gia' presenti non si toccano.
    Dalla 1.0b3 la cartella e' sempre User\\py-portapack_launcher\\FolderIcons
    della cartella dati in uso (vedi Layout.folder_icons_dir).
    Restituisce l'elenco degli errori, come initialize_environment.
    """
    errors: list[str] = []
    try:
        names = sorted(n for n in os.listdir(source_dir) if n.lower().endswith('.ico'))
    except OSError:
        return errors
    target = layout.folder_icons_dir
    for name in names:
        dest = ntpath.join(target, name)
        if os.path.isfile(dest):
            continue
        try:
            os.makedirs(target, exist_ok=True)
            with open(os.path.join(source_dir, name), 'rb') as src, open(dest, 'wb') as out:
                out.write(src.read())
        except OSError as exc:
            errors.append(f"Unable to Create '{dest}' : {exc}")
    return errors


def _file_hash(path: str) -> str | None:
    try:
        with open(path, 'rb') as f:
            return hashlib.sha256(f.read()).hexdigest()
    except OSError:
        return None


def duplicate_wpp_folder_icons(layout: Layout, source_dir: str) -> dict[str, str]:
    """Icone lasciate dalla 1.0b2 in winPenPack\\User\\winpenpack_launcher\\FolderIcons.

    Solo con winPenPack\\. Restituisce {copia in winpenpack_launcher: stessa
    icona in py-portapack_launcher} per i file .ico con hash uguale a
    un'icona inclusa nell'exe, purche' l'icona in py-portapack_launcher
    esista ed abbia lo stesso hash. Le icone diverse o modificate
    dall'utente non compaiono. Non cancella nulla.
    """
    wpp_dir = layout.wpp_folder_icons_dir
    if wpp_dir is None:
        return {}
    try:
        sources = [n for n in os.listdir(source_dir) if n.lower().endswith('.ico')]
        found = [n for n in os.listdir(wpp_dir) if n.lower().endswith('.ico')]
    except OSError:
        return {}
    py_dir = layout.folder_icons_dir
    if ntpath.normcase(wpp_dir) == ntpath.normcase(py_dir):
        return {}
    by_hash: dict[str, str] = {}
    for name in sorted(sources):
        digest = _file_hash(os.path.join(source_dir, name))
        target = ntpath.join(py_dir, name)
        if digest is not None and _file_hash(target) == digest:
            by_hash.setdefault(digest, target)
    result: dict[str, str] = {}
    for name in sorted(found):
        path = ntpath.join(wpp_dir, name)
        digest = _file_hash(path)
        if digest in by_hash:
            result[path] = by_hash[digest]
    return result


def retarget_icons(root, moved: dict[str, str], current_dir: str) -> bool:
    """Sposta sulle icone di py-portapack_launcher le voci che usano le copie in moved.

    root e' il nodo radice del menu; restituisce True se qualcosa e' cambiato.
    I percorsi nuovi sono relativi alla cartella dell'exe, come quelli scelti
    dalla finestra Proprieta'.
    """
    if not moved:
        return False
    keys = {ntpath.normcase(net_get_full_path(k)): v for k, v in moved.items()}
    changed = False
    for node in root.walk():
        source = node.icon_source_path
        if not source:
            continue
        try:
            absolute = net_get_full_path(relative_to_absolute(source, current_dir))
        except (ValueError, OSError):
            continue
        new = keys.get(ntpath.normcase(absolute))
        if new is not None:
            node.icon_source_path = absolute_to_relative(new, current_dir)
            changed = True
    return changed


def remove_files(paths) -> list[str]:
    """Cancella i file indicati; restituisce gli errori."""
    errors: list[str] = []
    for path in paths:
        try:
            os.remove(path)
        except FileNotFoundError:
            pass
        except OSError as exc:
            errors.append(f"Unable to Delete '{path}' : {exc}")
    return errors


# ------------------------------------------------------------------------------
# Globals.RelativeToAbsolute / AbsoluteToRelative / AbsoluteToMetaRelative
# ------------------------------------------------------------------------------

def relative_to_absolute(file_name: str, current_dir: str) -> str:
    """Globals.RelativeToAbsolute.

    Percorsi relativi alla cartella dell'exe; "$Drive\\..." = radice del disco;
    "$ASuite" = cartella dell'exe; "$nome" (es. "$cmd.exe") = nome senza "$",
    da cercare nel PATH. Gli URL restano invariati. Come l'originale, solleva
    ValueError per i caratteri non validi in un percorso.
    """
    s = '' + (file_name or '')
    if not s or is_valid_uri(file_name):
        return s
    try:
        if s[0:6].upper() == '$DRIVE' and len(s) >= 6:
            s = net_get_path_root(current_dir)
            if len(file_name) < 7:
                raise IndexError        # Substring(7) fuori dai limiti
            s = net_path_combine(s, file_name[7:])
        if len(file_name) < 6:
            raise IndexError            # Substring(0, 6) fuori dai limiti
        s = s.replace('$ASuite', current_dir)
    except IndexError:
        # FEDELTA': nell'originale l'eccezione salta anche la sostituzione di
        # $ASuite (irrilevante: "$ASuite" e' lungo 7 caratteri).
        pass
    if not net_is_path_rooted(s):
        if not s.startswith('$'):
            return net_get_full_path(current_dir + '\\' + s)
        return s[1:]
    return net_get_full_path(s)


def absolute_to_relative(file_name: str, current_dir: str) -> str:
    """Globals.AbsoluteToRelative."""
    s = file_name
    try:
        cur = (current_dir + '\\').replace('\\\\', '\\')
        if s.upper() == current_dir.upper():
            s = '$ASuite'
        elif s.casefold().startswith(cur.casefold()):
            s = s[len(cur):]
        else:
            root = net_get_path_root(cur)
            if s.casefold().startswith(root.casefold()):
                s = '$Drive\\' + s[len(root):]
    except (ValueError, AttributeError):
        pass
    return s


def absolute_to_meta_relative(file_name: str, current_dir: str) -> str:
    """Globals.AbsoluteToMetaRelative: come sopra ma con "$ASuite\\" esplicito."""
    s = file_name
    try:
        cur = (current_dir + '\\').replace('\\\\', '\\')
        if file_name[1:2] != ':':
            raise ValueError('Without Drive')
        if s.upper() == current_dir.upper():
            s = '$ASuite'
        elif s.casefold().startswith(cur.casefold()):
            s = '$ASuite\\' + s[len(cur):]
        else:
            root = net_get_path_root(cur)
            if s.casefold().startswith(root.casefold()):
                s = '$Drive\\' + s[len(root):]
    except ValueError:
        pass
    return s


def is_in_dir(path: str, folder: str, current_dir: str) -> bool:
    """Globals.IsWppPath: il percorso sta dentro la cartella indicata?"""
    target = folder if folder.endswith('\\') else folder + '\\'
    return relative_to_absolute(path, current_dir).casefold().startswith(target.casefold())


def is_same_drive(path: str, current_dir: str) -> bool:
    """Globals.IsWppDrivePath."""
    return ':' not in absolute_to_relative(path, current_dir)


# ------------------------------------------------------------------------------
# Launcher py-* e X-*
# ------------------------------------------------------------------------------

def is_launcher_path(link_absolute: str) -> bool:
    """Parte di MenuItem.IsXSoftware sul percorso.

    L'originale controlla che il percorso contenga "\\xdrive\\x-"; qui valgono
    entrambe le cartelle (py-Drive, XDrive) ed entrambi i prefissi (py-, X-).
    """
    low = link_absolute.lower()
    return any(f'\\{d.lower()}\\{p.lower()}' in low
               for d in DRIVE_DIRS for p in LAUNCHER_PREFIXES)


def launcher_ini(exe_path: str) -> str:
    """MenuItem.ConfigFileName per un launcher: stesso nome con estensione .ini."""
    return net_change_extension(exe_path, '.ini')


def find_launcher(drive_dir: str, name: str) -> str | None:
    """Cerca py-<name>.exe, poi X-<name>.exe nella cartella dei launcher."""
    for prefix in LAUNCHER_PREFIXES:
        path = ntpath.join(drive_dir, prefix + name + '.exe')
        if os.path.isfile(path):
            return path
    return None


def launcher_base_name(file_name: str) -> str | None:
    """Nome del programma senza prefisso: "py-Firefox.exe" -> "Firefox".

    None se il file non e' un launcher py-* o X-*.
    """
    base = ntpath.basename(file_name)
    stem = base.rsplit('.', 1)[0] if '.' in base else base
    for prefix in LAUNCHER_PREFIXES:
        if stem.lower().startswith(prefix.lower()) and len(stem) > len(prefix):
            return stem[len(prefix):]
    return None


AUTORUN_INF = 'autorun.inf'
AUTORUN_LABEL = 'py-PortaPack'


def create_autorun_inf(root_dir: str, exe_name: str, enabled: bool,
                       removable: bool) -> str | None:
    """Globals.CreateAutoInf: autorun.inf nella radice della chiavetta.

    Solo se l'opzione e' attiva e il menu sta su un disco rimovibile; se c'e'
    una cartella "autorun.inf" la si toglie (se vuota) e un file esistente non
    si tocca, come l'originale. Differenza voluta (PIANO §4, 10/12/2026): si
    scrivono solo icon= e label=, senza open= e action= che da Windows 7
    vengono ignorati e che alcuni antivirus segnalano. Gli errori sono
    ignorati come nell'originale. Restituisce il file scritto, o None.
    """
    if not (enabled and removable):
        return None
    root_dir = net_get_full_path(root_dir)
    drive = ntpath.splitdrive(root_dir)[0]
    if not drive:
        return None
    target = drive + '\\' + AUTORUN_INF
    try:
        if os.path.isdir(target):
            os.rmdir(target)
        if os.path.exists(target):
            return None
        exe = ntpath.join(root_dir, exe_name)
        icon = exe[len(drive) + 1:]
        with open(target, 'w', encoding='mbcs', errors='replace', newline='\r\n') as f:
            f.write('[autorun]\n')
            f.write(f'icon={icon},0\n')
            f.write(f'label={AUTORUN_LABEL}\n')
        return target
    except OSError:
        return None
