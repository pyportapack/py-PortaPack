# -*- coding: utf-8 -*-
# Parte di py-PortaPack (GPL v3 o successiva): build dei pack della suite.
"""Crea un pack di py-PortaPack (la suite pronta da estrarre), come i pack di
winPenPack: la struttura delle cartelle, il menu e, se il pack li prevede, i
pacchetti dei launcher di py-Software.

Uso (di solito tramite build_pack.bat):

    python packs\\build_pack.py <Nome | cartella del pack | pack.ini> [opzioni]

Ogni pack ha una cartella in packs\\ con il suo pack.ini (impostazioni di
build, non distribuite), come i progetti di py-Software con build.ini:

    packs\\Personal\\pack.ini    il menu e la struttura, senza programmi
    packs\\Essentials\\pack.ini  i programmi essenziali
    packs\\Standard\\pack.ini    i programmi di winPenPack 4.5.1
    packs\\Giga\\pack.ini        Standard con altri programmi
    packs\\Forge\\pack.ini       gli strumenti per creare i py-Software

Il pacchetto del solo menu (dalla 2.0b3, senza struttura delle cartelle) non
e' un pack: si crea con --menu-package:

    py-PortaPack_Menu_<Version>[_onedir]_win64.zip
        py-PortaPack.exe (e py-PortaPack-runtime\\ con la build onedir)
        ReadMe\\

pack.ini:

    [Pack]
    Name=Standard           nome del pack (predefinito: la cartella)
    Version=0.1             versione del pack (predefinita: quella del menu)
    Description=...         riga mostrata da --list

    [Software]
    ; py-<Nome>=Categoria del menu (vuota: voce in cima al menu)
    py-VideoLAN=Multimedia

    [Portable]
    ; <Nome>=Categoria|exe: programmi gia' portatili, senza launcher
    ; (exe relativo a Bin\\<Nome>, anche con * se il nome ha la versione)
    SumatraPDF=Ufficio|SumatraPDF*.exe

Cartella del progetto: le build stanno fuori dal repository, in
N:\\py-PortaPack Project (o nella cartella della variabile d'ambiente
PYPORTAPACK_PROJECT), divise come su SourceForge:

    py-Software\\py-<Nome>\\      i pacchetti dei launcher (--packages)
    py-PortaPack\\build\\onefile\\  il menu di build.bat (--menu)
    py-PortaPack\\              i pack (--out)

Se quella cartella non c'e' valgono le dist\\ del repository e di py-Launch,
come prima.

Il risultato, nella cartella dei pack (o --out):

    py-PortaPack_<Nome>_<Version>_win64\\      la cartella del pack
        py-PortaPack.exe                       il menu (se c'e', vedi --menu)
        ReadMe\\                               le note del pack (packs\\ReadMe\\)
        py-PortaPack\\                          Bin, User, Lib, Documents, ...
            py-Drive\\py-Launch.cfg             come lo crea il menu
            py-Drive\\py-<Nome>.exe / .ini      i launcher dei pacchetti
            ReadMe\\<pacchetto>\\               le note di ogni pacchetto
            User\\py-portapack_launcher\\py-portapack.xml   menu con i programmi
    py-PortaPack_<Nome>_<Version>_win64.zip    lo stesso, compresso

Con la build onedir del menu (--menu dist\\onedir\\py-PortaPack.exe) il nome
diventa py-PortaPack_<Nome>_<Version>_onedir_win64. Personal si costruisce solo
con il menu onefile (dalla 2.1).

Dalla 2.1 uno zip piu' grande di 475 MiB si divide da solo anche in volumi, in
<out>\\split\\ (--no-split per non farlo).

I pacchetti sono gli zip di build_custom di py-Launch
(py-<Nome>_<versione>_win64|win32_rev<N>[_launcher].zip, senza i .source.zip):
si cercano in --packages, predefinita py-Software\\ della cartella del
progetto (senza progetto: dist\\py-Software accanto a py-Launch, ..\\py-Launch o
..\\py-Launcher). Se ce n'e' piu' d'uno si prende il piu' recente.

I programmi di [Portable] non hanno un launcher: il loro zip (o exe) ufficiale
sta in <packages>\\portable\\<Nome>\\, viene estratto in Bin\\<Nome>\\ (senza la
cartella principale dello zip, se ce n'e' una sola) e la voce del menu avvia
direttamente Bin\\<Nome>\\<exe>.

Opzioni:
  --list           elenca i pack di packs\\ ed esce
  --menu-package   crea il pacchetto del solo menu (senza pack)
  --packages DIR   cartella con i pacchetti (sottocartelle py-<Nome>\\ ammesse)
  --menu FILE      py-PortaPack.exe da mettere nel pack (predefinito
                   py-PortaPack\\build\\onefile\\py-PortaPack.exe del progetto,
                   senza progetto dist\\onefile del repository, se esiste);
                   con una build onedir si copia anche py-PortaPack-runtime\\
  --skip-missing   salta i pacchetti che non trova invece di fermarsi
  --no-zip         crea solo la cartella
  --out DIR        cartella di uscita (predefinita py-PortaPack\\ del progetto,
                   senza progetto dist\\packs del repository)
  --no-split       non dividere gli zip oltre 475 MiB
  --split [MIB]    zip diviso in volumi di al massimo MIB MiB (predefiniti
                   475, sotto il limite di 476,8 MiB del caricamento web di
                   SourceForge), in <out>\\split\\: <nome>.z01, .z02, ...,
                   <nome>.zip. Se lo zip intero del pack c'e' gia' in <out>
                   lo verifica e, se e' integro, lo divide senza ricostruire
                   il pack; se non c'e' costruisce il pack e lo comprime
                   direttamente in volumi (senza lo zip intero). I volumi si
                   aprono con 7-Zip, WinRAR o WinZip (non con Esplora file).
"""
from __future__ import annotations

import argparse
import configparser
import glob
import ntpath
import os
import re
import shutil
import sys
import zipfile

PACKS = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(PACKS)
sys.path.insert(0, REPO)
sys.path.insert(0, PACKS)

import zip_split  # noqa: E402

from py_portapack import VERSION  # noqa: E402
from py_portapack.model.menu import MenuItem, MenuNode, MenuSeparator  # noqa: E402
from py_portapack.model.menu_xml import save_menu  # noqa: E402
from py_portapack.model.options import (  # noqa: E402, F401 (PACK_ICONS: per i test)
    PACK_ICON_DEFAULT, PACK_ICONS, Options, pack_icon_file)
from py_portapack.model.paths import (  # noqa: E402
    detect_layout, initialize_environment)

PACK_INI = 'pack.ini'
MENU_EXE = 'py-PortaPack.exe'
MENU_RUNTIME = 'py-PortaPack-runtime'     # build onedir (build.bat)
# Cartelle di un pacchetto di build_custom che vanno nella cartella dati
# della suite (Home, Bin e Lib del cfg dei launcher puntano li').
PACKAGE_DIRS = ('Bin', 'User', 'Lib')
README_DIR = 'ReadMe'
PACKAGE_RE = re.compile(r'_win(64|32)_rev\d+(_launcher)?\.zip$', re.I)
PORTABLE_DIR = 'portable'               # <packages>\\portable\\<Nome>\\
# Note del pack (packs\\ReadMe\\), copiate in ReadMe\\ accanto al menu come
# ReadMe\\ di wpp_menu_net_2.9.71.zip; %VERSION% diventa la versione del pack.
PACK_README = os.path.join(PACKS, 'ReadMe')
# Cartella del progetto, fuori dal repository (come SourceForge).
PROJECT_ENV = 'PYPORTAPACK_PROJECT'
PROJECT_DEFAULT = r'N:\py-PortaPack Project'
SPLIT_DIR = 'split'                     # <out>\\split\\: i volumi di --split
MIB = 1024 * 1024


class PackError(Exception):
    """Errore che ferma il build, con un messaggio per l'utente."""


# ------------------------------------------------------------------------------
# pack.ini
# ------------------------------------------------------------------------------

class Pack:
    """Impostazioni di un pack lette da pack.ini."""

    def __init__(self, ini_path: str):
        self.ini_path = ini_path
        parser = configparser.ConfigParser(interpolation=None, delimiters=('=',),
                                           comment_prefixes=(';', '#'),
                                           inline_comment_prefixes=None)
        parser.optionxform = str            # chiavi con le maiuscole (py-VideoLAN)
        with open(ini_path, encoding='utf-8-sig') as f:
            parser.read_file(f)
        folder = os.path.basename(os.path.dirname(ini_path))
        sec = parser['Pack'] if parser.has_section('Pack') else {}
        self.name = sec.get('Name', '').strip() or folder
        self.version = sec.get('Version', '').strip() or VERSION
        self.description = sec.get('Description', '').strip()
        self.software: list[tuple[str, str]] = []
        if parser.has_section('Software'):
            for key, value in parser.items('Software'):
                name = key.strip()
                if not name.lower().startswith('py-'):
                    raise PackError(f"{ini_path}: '{name}' non e' un pacchetto py-<Nome>")
                self.software.append((name, value.strip()))
        # [Portable]: (Nome, categoria, exe relativo a Bin\\<Nome>); un terzo
        # campo facoltativo e' l'<Autorun> della voce (3 = alla chiusura del
        # menu, come EjectUSB in wPP 4.5.1).
        self.portable: list[tuple[str, str, str]] = []
        self.autorun: dict[str, int] = {}
        if parser.has_section('Portable'):
            for key, value in parser.items('Portable'):
                name = key.strip()
                category, sep, exe = value.partition('|')
                exe, _, autorun = exe.partition('|')
                if (not sep or not exe.strip() or not re.fullmatch(r'[\w.+-]+', name)
                        or autorun.strip() not in ('', '0', '1', '2', '3')):
                    raise PackError(f"{ini_path}: [Portable] {name}={value}: serve Categoria|exe[|autorun]")
                self.portable.append((name, category.strip(), exe.strip()))
                if autorun.strip() not in ('', '0'):
                    self.autorun[name] = int(autorun)
        # [Entries]: voci al posto di quella predefinita di un pacchetto di
        # [Software], nella sua categoria (X-Cafe avvio / chiusura in wPP):
        # Testo=py-<Nome>|parametri|autorun
        self.entries: dict[str, list[tuple[str, str, int]]] = {}
        if parser.has_section('Entries'):
            packages = {n.casefold(): n for n, _ in self.software}
            for key, value in parser.items('Entries'):
                text = key.strip()
                fields = [f.strip() for f in value.split('|')]
                fields += [''] * (3 - len(fields))
                package, params, autorun = fields[:3]
                if (len(fields) > 3 or package.casefold() not in packages
                        or autorun not in ('', '0', '1', '2', '3')):
                    raise PackError(f"{ini_path}: [Entries] {text}={value}: "
                                    "serve py-<Nome di [Software]>|parametri|autorun")
                self.entries.setdefault(packages[package.casefold()], []).append(
                    (text, params, int(autorun or 0)))

    @property
    def base_name(self) -> str:
        return self.file_name()

    def file_name(self, onedir: bool = False) -> str:
        """Nome della cartella e dello zip; con la build onedir del menu
        (pacchetto a parte, per chi ha problemi di velocita') c'e' _onedir."""
        variant = '_onedir' if onedir else ''
        return f'py-PortaPack_{self.name}_{self.version}{variant}_win64'


def find_pack(spec: str) -> Pack:
    """Nome di un pack di packs\\, cartella che contiene pack.ini, o pack.ini."""
    candidates = [spec, os.path.join(spec, PACK_INI), os.path.join(PACKS, spec, PACK_INI)]
    for path in candidates:
        if os.path.isfile(path):
            return Pack(os.path.abspath(path))
    raise PackError(f"Pack '{spec}' non trovato (manca {PACK_INI})")


def list_packs() -> list[Pack]:
    return [Pack(p) for p in sorted(glob.glob(os.path.join(PACKS, '*', PACK_INI)))]


# ------------------------------------------------------------------------------
# Pacchetti dei launcher
# ------------------------------------------------------------------------------

def project_dir() -> str | None:
    """Cartella del progetto (PYPORTAPACK_PROJECT o N:\\py-PortaPack Project),
    se esiste."""
    path = os.environ.get(PROJECT_ENV) or PROJECT_DEFAULT
    return path if os.path.isdir(path) else None


def default_out_dir() -> str:
    project = project_dir()
    return os.path.join(project, 'py-PortaPack') if project else os.path.join(REPO, 'dist', 'packs')


def default_menu_exe() -> str:
    project = project_dir()
    if project:
        return os.path.join(project, 'py-PortaPack', 'build', 'onefile', MENU_EXE)
    return os.path.join(REPO, 'dist', 'onefile', MENU_EXE)


def default_packages_dir() -> str | None:
    project = project_dir()
    if project and os.path.isdir(os.path.join(project, 'py-Software')):
        return os.path.join(project, 'py-Software')
    parent = os.path.dirname(REPO)
    for launch in ('py-Launch', 'py-Launcher'):
        path = os.path.join(parent, launch, 'dist', 'py-Software')
        if os.path.isdir(path):
            return path
    return None


def find_package(packages_dir: str, name: str) -> str | None:
    """Zip piu' recente di py-<Nome> in packages_dir o in packages_dir\\py-<Nome>."""
    found = []
    for folder in (packages_dir, os.path.join(packages_dir, name)):
        for path in glob.glob(os.path.join(folder, glob.escape(name) + '_*.zip')):
            if PACKAGE_RE.search(os.path.basename(path)):
                found.append(path)
    if not found:
        return None
    return max(found, key=lambda p: (os.path.getmtime(p), p))


def install_package(zip_path: str, name: str, data_dir: str, drive_dir: str) -> str:
    """Estrae un pacchetto nella suite e restituisce il launcher (relativo).

    py-<Nome>.exe e .ini vanno nella cartella dei launcher, Bin\\ User\\ Lib\\
    nella cartella dati, ReadMe\\ in ReadMe\\<pacchetto>\\.
    """
    exe = None
    with zipfile.ZipFile(zip_path) as zf:
        for info in zf.infolist():
            parts = [p for p in info.filename.replace('\\', '/').split('/') if p]
            if not parts or '..' in parts or ':' in parts[0]:
                raise PackError(f'{zip_path}: percorso non valido {info.filename!r}')
            if len(parts) == 1 and not info.is_dir():
                target = os.path.join(drive_dir, parts[0])
                if parts[0].lower().endswith('.exe'):
                    exe = parts[0]
            elif parts[0] in PACKAGE_DIRS:
                target = os.path.join(data_dir, *parts)
            elif parts[0] == README_DIR:
                target = os.path.join(data_dir, README_DIR, name, *parts[1:])
            else:
                raise PackError(f'{zip_path}: elemento inatteso {info.filename!r}')
            if info.is_dir():
                os.makedirs(target, exist_ok=True)
                continue
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with zf.open(info) as src, open(target, 'wb') as dst:
                shutil.copyfileobj(src, dst)
    if exe is None:
        raise PackError(f'{zip_path}: manca il launcher {name}.exe')
    return exe


def find_portable(packages_dir: str, name: str) -> str | None:
    """Zip (o exe) piu' recente di un programma portatile in <packages>\\portable\\<Nome>."""
    folder = os.path.join(packages_dir, PORTABLE_DIR, name)
    found = [p for p in glob.glob(os.path.join(folder, '*'))
             if os.path.isfile(p) and p.lower().endswith(('.zip', '.exe'))]
    if not found:
        return None
    return max(found, key=lambda p: (os.path.getmtime(p), p))


def install_portable(path: str, name: str, data_dir: str) -> str:
    """Copia un programma portatile in Bin\\<Nome>\\ e restituisce la cartella."""
    bin_dir = os.path.join(data_dir, 'Bin', name)
    os.makedirs(bin_dir, exist_ok=True)
    if path.lower().endswith('.exe'):
        shutil.copy2(path, bin_dir)
        return bin_dir
    with zipfile.ZipFile(path) as zf:
        infos = [i for i in zf.infolist() if i.filename.strip('/\\')]
        tops = {i.filename.replace('\\', '/').split('/')[0] for i in infos}
        strip = len(tops) == 1 and any('/' in i.filename.replace('\\', '/').strip('/') for i in infos)
        for info in infos:
            parts = [p for p in info.filename.replace('\\', '/').split('/') if p]
            if '..' in parts or ':' in parts[0]:
                raise PackError(f'{path}: percorso non valido {info.filename!r}')
            if strip:
                parts = parts[1:]
                if not parts:
                    continue
            target = os.path.join(bin_dir, *parts)
            if info.is_dir():
                os.makedirs(target, exist_ok=True)
                continue
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with zf.open(info) as src, open(target, 'wb') as dst:
                shutil.copyfileobj(src, dst)
    return bin_dir


# ------------------------------------------------------------------------------
# Menu
# ------------------------------------------------------------------------------

def build_menu(entries: list[tuple]) -> MenuNode:
    """Menu con una voce per programma: (categoria, testo, percorso[, autorun[, parametri]])."""
    root = MenuNode('')
    categories: dict[str, MenuNode] = {}
    for category, text, link, *extra in entries:
        parent = root
        if category:
            parent = categories.get(category.casefold())
            if parent is None:
                parent = categories[category.casefold()] = MenuNode(category)
                root.add(parent)
        item = MenuItem(text)
        item.link = link
        if extra and extra[0]:
            item.autorun_mode = extra[0]
        if len(extra) > 1 and extra[1]:
            item.parameters = extra[1]
        parent.add(item)
    return root


# Link della suite in fondo al menu, come "winPenPack v4.5.1" in winpenpack_it.xml.
SUITE_LINKS = (
    ('Elenco applicazioni', 'https://github.com/pyportapack/py-Software'),
    ('Licenza', 'https://github.com/pyportapack/py-PortaPack/blob/main/LICENSE'),
    ('Scarica altri programmi', 'https://sourceforge.net/projects/py-portapack/files/py-Software/'),
    ('Segnala bug', 'https://github.com/pyportapack/py-PortaPack/issues'),
)
# Icone delle voci dopo il separatore (2.0b1, deciso il 18/12/2026): i 4
# colori non usati ne' dai componenti (azzurro, verde_O, arancio_B, rosso_D,
# blu_S) ne' dai README e dal sito (ciano, grigio_E, magenta, argento, giallo,
# bronzo). In wPP solo Download aveva un'icona, la 23.ico di FolderIcons.
SUITE_FOLDER_ICONS = {
    'documents': 'beige_O.ico',
    'downloads': 'rosso_R.ico',
    'folders': 'oro.ico',
}
# 2.0b3 (19/12/2026): la voce "py-PortaPack <Pack> v<versione>" (informazioni
# e aggiornamento del pack) ha l'icona del pack: PACK_ICONS e PACK_ICON_DEFAULT
# stanno in py_portapack.model.options, perche' dalla 2.0.1 il menu usa la
# stessa icona per la finestra e la tray (PackName nell'INI del menu).


def add_suite_folders(root: MenuNode, layout, version: str, pack_name: str = '') -> None:
    """Dopo i programmi, come in wpp_4.5.1 (winpenpack_it.xml): separatore,
    Documenti, Download, "Cartelle di py-PortaPack" e "py-PortaPack v<versione>";
    dalla 2.0.1 con il nome del pack: "py-PortaPack Essentials v<versione>"."""
    data = layout.data_name

    def icon(key: str) -> str:
        if key == 'links':
            name = pack_icon_file(pack_name) or PACK_ICON_DEFAULT
        else:
            name = SUITE_FOLDER_ICONS[key]
        return ntpath.join(data, 'User', layout.names.launcher_dir, 'FolderIcons', name)

    def item(text: str, link: str, no_mru: bool = False) -> MenuItem:
        it = MenuItem(text)
        it.link = link
        it.is_not_on_mru = no_mru
        return it

    root.add(MenuSeparator())
    documents = item('Documenti', ntpath.join(data, 'Documents'), True)
    documents.icon_source_path = icon('documents')
    root.add(documents)
    download = item('Download', ntpath.join(data, 'Downloads'), True)
    download.icon_source_path = icon('downloads')
    root.add(download)
    folders = MenuNode(f'Cartelle di {data}')
    folders.icon_source_path = icon('folders')
    folders.add(item('Root', '$ASuite'))
    for name in ('Backups', 'Bin', 'Documents', 'Downloads', 'Lib', 'User', layout.drive_name):
        folders.add(item(name, ntpath.join(data, name)))
    root.add(folders)
    title = f'{data} {pack_name}' if pack_name else data
    links = MenuNode(f'{title} v{version}')
    links.icon_source_path = icon('links')
    for text, url in SUITE_LINKS:
        links.add(item(text, url))
    root.add(links)


# ------------------------------------------------------------------------------
# Build
# ------------------------------------------------------------------------------

def build(pack: Pack, out_dir: str, packages_dir: str | None = None,
          menu_exe: str | None = None, skip_missing: bool = False,
          make_zip: bool = True, log=print, split: int | None = None,
          auto_split: int | None = None) -> str:
    """Crea il pack e restituisce la cartella (o lo zip, se make_zip).

    split: dimensione massima dei volumi in byte; restituisce l'ultimo
    volume (<out>\\split\\<nome>.zip). Se <out>\\<nome>.zip esiste gia' lo
    verifica e lo divide senza ricostruire il pack.
    auto_split (2.1): crea lo zip intero e, se supera questa dimensione, anche
    i volumi; restituisce l'ultimo volume, oppure lo zip se basta."""
    runtime = None
    if menu_exe:
        runtime = os.path.join(os.path.dirname(os.path.abspath(menu_exe)), MENU_RUNTIME)
        if not os.path.isdir(runtime):
            runtime = None
    if runtime and pack.name == 'Personal':
        raise PackError('Personal si costruisce solo con il menu onefile (dalla 2.1); '
                        'la forma onedir e\' solo per --menu-package')
    target = os.path.join(out_dir, pack.file_name(onedir=runtime is not None))
    if split:
        split_base = os.path.join(out_dir, SPLIT_DIR, os.path.basename(target))
        os.makedirs(os.path.dirname(split_base), exist_ok=True)
        if os.path.isfile(target + '.zip'):
            log(f'Verifica di {os.path.basename(target)}.zip')
            try:
                with zipfile.ZipFile(target + '.zip') as zf:
                    bad = zf.testzip()
            except zipfile.BadZipFile as exc:
                raise PackError(f'{target}.zip non valido: {exc}') from exc
            if bad:
                raise PackError(f'{target}.zip: CRC errato su {bad}')
            log('Zip integro: divisione in volumi')
            volumes = zip_split.split_zip(target + '.zip', split_base, split)
            return _check_volumes(volumes, log)
    if os.path.exists(target):
        shutil.rmtree(target)
    os.makedirs(target)

    layout = detect_layout(target)          # nessuna cartella: py-PortaPack\ e py-Drive\
    errors = initialize_environment(layout)
    if errors:
        raise PackError('; '.join(errors))

    if menu_exe:
        shutil.copy2(menu_exe, os.path.join(target, MENU_EXE))
        # Build onedir: il runtime accanto all'exe va copiato con lui.
        if runtime:
            shutil.copytree(runtime, os.path.join(target, MENU_RUNTIME))
    else:
        log(f'[AVVISO] {MENU_EXE} non trovato: il pack non contiene il menu.')
    copy_readme(pack, target)

    entries = []
    if (pack.software or pack.portable) and (not packages_dir or not os.path.isdir(packages_dir)):
        raise PackError('Cartella dei pacchetti non trovata: usa --packages')
    if pack.software:
        for name, category in pack.software:
            zip_path = find_package(packages_dir, name)
            if zip_path is None:
                if skip_missing:
                    log(f'[AVVISO] {name}: pacchetto non trovato, saltato.')
                    continue
                raise PackError(f'{name}: pacchetto non trovato in {packages_dir}')
            log(f'{name}: {os.path.basename(zip_path)}')
            exe = install_package(zip_path, name, layout.data_dir, layout.drive_dir)
            link = ntpath.join(layout.data_name, layout.drive_name, exe)
            # Testo della voce = nome del pacchetto, come X-<Nome> in wPP: la
            # ricerca degli aggiornamenti confronta il testo con <name> di update.xml.
            for text, params, autorun in pack.entries.get(name, [(name, '', 0)]):
                entries.append((category, text, link, autorun, params))
    for name, category, exe in pack.portable:
        path = find_portable(packages_dir, name)
        if path is None:
            if skip_missing:
                log(f'[AVVISO] {name}: programma portatile non trovato, saltato.')
                continue
            raise PackError(f'{name}: niente in {os.path.join(packages_dir, PORTABLE_DIR, name)}')
        log(f'{name} (portatile): {os.path.basename(path)}')
        bin_dir = install_portable(path, name, layout.data_dir)
        if any(c in exe for c in '*?'):     # es. SumatraPDF*.exe: nome con la versione
            matches = sorted(glob.glob(os.path.join(bin_dir, exe)))
            exe = os.path.relpath(matches[-1], bin_dir) if matches else exe
        if not os.path.isfile(os.path.join(bin_dir, exe)):
            raise PackError(f'{name}: {exe} non trovato in {bin_dir}')
        entries.append((category, name, ntpath.join(layout.data_name, 'Bin', name, exe),
                        pack.autorun.get(name, 0)))
    # 2.0.1: il nome del pack nell'INI del menu, per l'icona della finestra e
    # della tray (anche nel Personal, che il menu lo crea al primo avvio).
    Options(layout.menu_ini, target).pack_name = pack.name
    if entries:
        root = build_menu(entries)
        add_suite_folders(root, layout, pack.version, pack.name)
        save_menu(root, layout.menu_file)
    # Senza programmi il menu resta da creare: al primo avvio chiede la lingua
    # e copia il modello, come l'originale.

    if split:
        log('Compressione in volumi')
        volumes = zip_split.write_split_zip(target, out_dir, split_base, split)
        return _check_volumes(volumes, log)
    if not make_zip:
        return target
    zip_path = target + '.zip'
    if os.path.exists(zip_path):
        os.remove(zip_path)
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
        for folder, dirs, files in os.walk(target):
            dirs.sort()
            rel = os.path.relpath(folder, out_dir)
            if not dirs and not files:
                zf.write(folder, rel + '/')          # cartelle vuote della struttura
            for f in sorted(files):
                zf.write(os.path.join(folder, f), os.path.join(rel, f))
    if auto_split:
        split_base = os.path.join(out_dir, SPLIT_DIR, os.path.basename(target))
        if os.path.getsize(zip_path) > auto_split:
            log('Divisione in volumi')
            os.makedirs(os.path.dirname(split_base), exist_ok=True)
            return _check_volumes(zip_split.split_zip(zip_path, split_base, auto_split), log)
        zip_split.remove_volumes(split_base)        # di una build precedente piu' grande
    return zip_path


def build_menu_package(out_dir: str, menu_exe: str, version: str = VERSION,
                       make_zip: bool = True) -> str:
    """Pacchetto del solo menu (2.0b3): py-PortaPack.exe (con il runtime della
    build onedir) e ReadMe\\, senza la struttura delle cartelle, che e' nel pack
    Personal. Il menu la crea comunque al primo avvio."""
    if not menu_exe or not os.path.isfile(menu_exe):
        raise PackError(f'{menu_exe or MENU_EXE}: menu non trovato (usa --menu)')
    runtime = os.path.join(os.path.dirname(os.path.abspath(menu_exe)), MENU_RUNTIME)
    onedir = os.path.isdir(runtime)
    variant = '_onedir' if onedir else ''
    target = os.path.join(out_dir, f'py-PortaPack_Menu_{version}{variant}_win64')
    if os.path.exists(target):
        shutil.rmtree(target)
    os.makedirs(target)
    shutil.copy2(menu_exe, os.path.join(target, MENU_EXE))
    if onedir:
        shutil.copytree(runtime, os.path.join(target, MENU_RUNTIME))
    readme = Pack.__new__(Pack)
    readme.version = version
    copy_readme(readme, target)
    if not make_zip:
        return target
    zip_path = target + '.zip'
    if os.path.exists(zip_path):
        os.remove(zip_path)
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
        for folder, dirs, files in os.walk(target):
            dirs.sort()
            for f in sorted(files):
                path = os.path.join(folder, f)
                zf.write(path, os.path.relpath(path, out_dir))
    return zip_path


def _check_volumes(volumes: list[str], log=print) -> str:
    """Rilegge i volumi appena scritti e li elenca; restituisce il .zip."""
    try:
        entries = zip_split.verify_split(volumes[-1])
    except zip_split.SplitError as exc:
        raise PackError(str(exc)) from exc
    for path in volumes:
        log(f'  {os.path.basename(path)}  {os.path.getsize(path)} byte')
    log(f'{len(volumes)} volumi verificati, {entries} voci')
    return volumes[-1]


def copy_readme(pack: Pack, target: str, source: str = PACK_README) -> None:
    """Note del pack in ReadMe\\ accanto al menu (come wpp_menu_net)."""
    if not os.path.isdir(source):
        return
    dest = os.path.join(target, README_DIR)
    os.makedirs(dest, exist_ok=True)
    for name in sorted(os.listdir(source)):
        src = os.path.join(source, name)
        if not os.path.isfile(src):
            continue
        with open(src, 'rb') as f:
            data = f.read()
        if name.lower().endswith(('.txt', '.html')):
            data = data.replace(b'%VERSION%', pack.version.encode('ascii'))
        with open(os.path.join(dest, name), 'wb') as f:
            f.write(data)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog='build_pack', description=__doc__.split('\n\n')[0])
    ap.add_argument('pack', nargs='?', help='nome del pack, cartella o pack.ini')
    ap.add_argument('--list', action='store_true')
    ap.add_argument('--menu-package', action='store_true')
    ap.add_argument('--packages')
    ap.add_argument('--menu')
    ap.add_argument('--skip-missing', action='store_true')
    ap.add_argument('--no-zip', action='store_true')
    ap.add_argument('--out', default=None)
    ap.add_argument('--split', '-split', nargs='?', type=float, metavar='MIB',
                    const=zip_split.DEFAULT_VOLUME_SIZE / MIB)
    ap.add_argument('--no-split', action='store_true')
    args = ap.parse_args(argv)
    try:
        if args.split is not None and args.no_zip:
            raise PackError('--split e --no-zip insieme non hanno senso')
        if args.split is not None and args.no_split:
            raise PackError('--split e --no-split insieme non hanno senso')
        if args.split is not None and args.split <= 0:
            raise PackError('--split: la dimensione deve essere positiva')
        split = int(args.split * MIB) if args.split is not None else None
        if args.list or not (args.pack or args.menu_package):
            for p in list_packs():
                print(f'{p.name:<10} {len(p.software):>3} programmi  {p.description}')
            return 0 if args.list else 1
        menu = args.menu
        if args.menu_package:
            if menu is None:
                menu = default_menu_exe()
            result = build_menu_package(os.path.abspath(args.out or default_out_dir()),
                                        menu, make_zip=not args.no_zip)
            print(f'Creato {result}')
            return 0
        pack = find_pack(args.pack)
        if menu is None:
            default = default_menu_exe()
            menu = default if os.path.isfile(default) else None
        elif not os.path.isfile(menu):
            raise PackError(f'{menu} non trovato')
        result = build(pack, os.path.abspath(args.out or default_out_dir()),
                       args.packages or default_packages_dir(), menu,
                       args.skip_missing, not args.no_zip, split=split,
                       auto_split=None if args.no_split else zip_split.DEFAULT_VOLUME_SIZE)
    except (PackError, OSError, configparser.Error, zipfile.BadZipFile,
            zip_split.SplitError) as exc:
        print(f'[ERRORE] {exc}', file=sys.stderr)
        return 1
    print(f'Creato {result}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
