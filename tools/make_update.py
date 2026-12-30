# -*- coding: utf-8 -*-
# Parte di py-PortaPack (GPL v3 o successiva): lista degli aggiornamenti.
"""Crea update.xml e update.xml.zip, la lista degli aggiornamenti letta dal
menu ("Controlla aggiornamenti"), dai pacchetti di py-Software su SourceForge.

Uso:

    python tools\\make_update.py [--rss FILE|URL] [--out DIR] [--lang it|en]

Il formato e' quello di winpenpack.com/update/update.xml.zip letto da
UpgradesController.vb: un RSS 2.0 con un <item> per pacchetto, con <name>,
<version>, <revision>, <link> e <pubDate> (usati dal menu) piu' <title>,
<description>, <group>, <category>, <subcategory> (come l'originale). Per ogni
pacchetto si prende la revisione piu' alta tra i file di
py-portapack/files/py-Software/ (feed RSS di SourceForge), senza i .source.zip.

Il feed di SourceForge si ferma ai 100 file piu' recenti: i pacchetti che ne
sono usciti (quelli della lista gia' pubblicata e le cartelle di cui il feed
mostra solo altri file) si leggono dal feed della loro cartella. Se una di
queste letture non riesce lo script si ferma, senza scrivere una lista
incompleta. Con --rss FILE si usa solo quel file.

Il menu confronta <name> con il testo della voce (py-<Nome>) e segnala la voce
se <version> o <revision> sono diversi da quelli del launcher installato.

Lo zip contiene solo update.xml (il menu estrae la prima voce). Il caricamento
su SourceForge (py-Software/update.xml.zip) si fa a mano.
"""
from __future__ import annotations

import argparse
import email.utils
import io
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from xml.sax.saxutils import escape

PROJECT = 'py-portapack'
FOLDER = 'py-Software'
RSS_URL = f'https://sourceforge.net/projects/{PROJECT}/rss?path=/{FOLDER}'
FILE_URL = f'https://sourceforge.net/projects/{PROJECT}/files/{FOLDER}/{{name}}/{{file}}/download'
FOLDER_URL = f'https://sourceforge.net/projects/{PROJECT}/files/{FOLDER}/'
LIST_URL = f'https://sourceforge.net/projects/{PROJECT}/files/{FOLDER}/update.xml.zip/download'
GROUP = 'PY-SOFTWARE'               # l'originale usa X-SOFTWARE

# La voce del menu stesso (2.1): "Controlla aggiornamenti" la confronta con la
# propria versione. Solo versioni stabili gia' pubblicate.
MENU_NAME = 'py-PortaPack'
MENU_RSS_URL = f'https://sourceforge.net/projects/{PROJECT}/rss?path=/{MENU_NAME}'
MENU_RE = re.compile(r'^py-PortaPack_Menu_(\d+(?:\.\d+)*)_win64\.zip$', re.I)

PACKAGE_RE = re.compile(r'^(py-.+?)_(.+)_win(?:64|32)_rev(\d+)(_launcher)?\.zip$', re.I)

# Categoria e sottocategoria come in update.xml di winPenPack 4.5.1 (in
# italiano, come la lista originale); i programmi nuovi hanno una voce simile.
CATEGORIES = {
    'py-7Zip': ('Sistema', 'Compressione/Decompressione'),
    'py-AstroGrep': ('Utility', 'Ricerca file'),
    'py-Audacity': ('Multimedia', 'Editor audio'),
    'py-Avidemux': ('Multimedia', 'Editor video'),
    'py-Cafe': ('Utility', 'Software vari'),
    'py-CamStudio': ('Utility', 'Cattura screenshot/Attività desktop'),
    'py-CdrTfe': ('Multimedia', 'Masterizzazione CD/DVD'),
    'py-Chrome': ('Internet', 'Browser'),
    'py-Chromium': ('Internet', 'Browser'),
    'py-DiskCleaner': ('Sicurezza', 'Privacy/Pulizia'),
    'py-FileZilla': ('Internet', 'Client FTP'),
    'py-FreeFileSync': ('Utility', 'Backup/Sincronizzazione'),
    'py-Firefox': ('Internet', 'Browser'),
    'py-Gajim': ('Internet', 'Instant messaging'),
    'py-Gimp': ('Grafica', 'Editor di immagini'),
    'py-Git': ('Sviluppo/Web', 'Controllo versione'),
    'py-Greenshot': ('Utility', 'Cattura screenshot/Attività desktop'),
    'py-HeidiSQL': ('Sviluppo/Web', 'Database'),
    'py-Inkscape': ('Grafica', 'Grafica vettoriale'),
    'py-IrfanView': ('Grafica', 'Visualizzatori di immagini'),
    'py-JPEGView': ('Grafica', 'Visualizzatori di immagini'),
    'py-KeePass-1': ('Sicurezza', 'Gestione password'),
    'py-Kdenlive': ('Multimedia', 'Editor video'),
    'py-LAMP': ('Sviluppo/Web', 'Server web'),
    'py-Lazarus': ('Sviluppo/Web', 'Ambienti di sviluppo'),
    'py-LibreOffice': ('Ufficio', 'Suite per ufficio'),
    'py-Lightscreen': ('Utility', 'Cattura screenshot/Attività desktop'),
    'py-Livelet': ('Internet', 'Controllo remoto'),
    'py-MagicMailMonitor': ('Internet', 'E-mail client/E-mail monitor'),
    'py-MameCommander': ('Giochi', 'Emulatori'),
    'py-MPC-HC': ('Multimedia', 'Lettori multimediali'),
    'py-NodeJS': ('Sviluppo/Web', 'Ambienti di sviluppo'),
    'py-Notepad++': ('Sviluppo/Web', 'Editor testuali/esadecimali'),
    'py-OBS-Studio': ('Multimedia', 'Registrazione video'),
    'py-PuTTY': ('Internet', 'Controllo remoto'),
    'py-Python': ('Sviluppo/Web', 'Ambienti di sviluppo'),
    'py-RegShot': ('Utility', 'Monitoraggio di sistema'),
    'py-SciTE': ('Sviluppo/Web', 'Editor testuali/esadecimali'),
    'py-Supremo': ('Internet', 'Controllo remoto'),
    'py-Terminals': ('Internet', 'Controllo remoto'),
    'py-Thunderbird': ('Internet', 'E-mail client/E-mail monitor'),
    'py-VSCodium': ('Sviluppo/Web', 'Editor testuali/esadecimali'),
    'py-VideoLAN': ('Multimedia', 'Lettori multimediali'),
    'py-WinDirStat': ('Sistema', 'Controllo spazio hard disk'),
    'py-WinHTTrack': ('Internet', 'Browser offline'),
    'py-WinMerge': ('Sviluppo/Web', 'Diff/Merge'),
    'py-WinSCP': ('Internet', 'Client FTP'),
    'py-Zen': ('Internet', 'Browser'),
}

TEXTS = {
    'it': ('py-PortaPack Update', 'Aggiornamento programmi'),
    'en': ('py-PortaPack Update', 'Program updates'),
}


class Package:
    def __init__(self, name, version, revision, file, pub_date):
        self.name = name
        self.version = version
        self.revision = revision
        self.file = file
        self.pub_date = pub_date            # stringa RFC 822 del feed

    @property
    def link(self) -> str:
        return FILE_URL.format(name=self.name, file=self.file)


def read_rss(source: str) -> bytes:
    if re.match(r'https?://', source):
        req = urllib.request.Request(source, headers={'User-Agent': 'py-PortaPack make_update'})
        with urllib.request.urlopen(req, timeout=60) as resp:
            return resp.read()
    with open(source, 'rb') as f:
        return f.read()


def parse_rss(data: bytes) -> list[Package]:
    """Pacchetti del feed di SourceForge (titolo = percorso del file)."""
    import xml.etree.ElementTree as ET
    root = ET.fromstring(data)
    found = []
    for item in root.iter('item'):
        path = (item.findtext('title') or '').strip()
        parts = [p for p in path.split('/') if p]
        if len(parts) != 3 or parts[0] != FOLDER:
            continue
        m = PACKAGE_RE.match(parts[2])
        if not m or m.group(1) != parts[1]:
            continue
        found.append(Package(m.group(1), m.group(2), int(m.group(3)), parts[2],
                             (item.findtext('pubDate') or '').strip()))
    return found


class MenuPackage(Package):
    """Il menu: il collegamento porta alla cartella della versione."""

    def __init__(self, version, folder, file, pub_date):
        super().__init__(MENU_NAME, version, 0, file, pub_date)
        self.folder = folder

    @property
    def link(self) -> str:
        return f'https://sourceforge.net/projects/{PROJECT}/files/{self.folder}/'


def latest_menu(data: bytes) -> MenuPackage | None:
    """La versione stabile piu' alta del menu nel feed di py-PortaPack/."""
    import xml.etree.ElementTree as ET
    best, best_key = None, ()
    for item in ET.fromstring(data).iter('item'):
        path = (item.findtext('title') or '').strip().strip('/')
        folder, _, file = path.rpartition('/')
        m = MENU_RE.match(file)
        if not m or folder.split('/')[0] != MENU_NAME:
            continue
        key = tuple(int(n) for n in m.group(1).split('.'))
        if key > best_key:
            best_key = key
            best = MenuPackage(m.group(1), folder, file, (item.findtext('pubDate') or '').strip())
    return best


def feed_folders(data: bytes) -> set[str]:
    """Cartelle py-<Nome> viste nel feed, anche solo con file non pacchetto."""
    import xml.etree.ElementTree as ET
    names = set()
    for item in ET.fromstring(data).iter('item'):
        parts = [p for p in (item.findtext('title') or '').strip().split('/') if p]
        if len(parts) == 3 and parts[0] == FOLDER and parts[1].startswith('py-'):
            names.add(parts[1])
    return names


def published_names(data: bytes) -> set[str]:
    """Nomi dei pacchetti nella lista gia' pubblicata (update.xml.zip)."""
    import xml.etree.ElementTree as ET
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        root = ET.fromstring(zf.read('update.xml'))
    return {n for n in ((i.findtext('name') or '').strip() for i in root.iter('item')) if n}


def complete(packages: list[Package], names: set[str], read=read_rss) -> list[Package]:
    """Aggiunge i pacchetti di names che mancano, dal feed della loro cartella."""
    found = {p.name.casefold() for p in packages} | {MENU_NAME.casefold()}
    result = list(packages)
    for name in sorted(names, key=str.casefold):
        if name.casefold() in found:
            continue
        try:
            extra = parse_rss(read(f'{RSS_URL}/{urllib.parse.quote(name)}'))
        except urllib.error.HTTPError as exc:
            if exc.code != 404:                       # 404: cartella tolta
                raise
            extra = []
        if extra:
            print(f'{name}: fuori dal feed generale, letto dalla sua cartella')
        else:
            print(f'[AVVISO] {name}: nessun pacchetto su SourceForge, escluso dalla lista',
                  file=sys.stderr)
        result += extra
    return result


def latest(packages: list[Package]) -> list[Package]:
    """La revisione piu' alta di ogni pacchetto, in ordine di nome."""
    best: dict[str, Package] = {}
    for p in packages:
        cur = best.get(p.name.casefold())
        if cur is None or p.revision > cur.revision:
            best[p.name.casefold()] = p
    return sorted(best.values(), key=lambda p: p.name.casefold())


def _rfc822(value: str) -> str:
    """Data nel formato dell'originale ('Wed, 13 Nov 2019 10:34:11 GMT')."""
    try:
        dt = email.utils.parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return value
    return email.utils.format_datetime(dt, usegmt=True) if dt.tzinfo else value


def make_xml(packages: list[Package], lang: str = 'it', now: str | None = None) -> str:
    title, description = TEXTS.get(lang, TEXTS['en'])
    now = now or email.utils.formatdate(usegmt=True)
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<rss version="2.0"><channel>'
           f'<title>{escape(title)}</title><link>{escape(FOLDER_URL)}</link>'
           f'<description>{escape(description)}</description><language>{lang}</language>'
           f'<pubDate>{now}</pubDate><generator>py-PortaPack make_update</generator>']
    for p in sorted(packages, key=lambda p: _sort_date(p), reverse=True):
        cat, sub = CATEGORIES.get(p.name, ('', ''))
        desc = escape(f'Name: {p.name}<br>Version: {p.version}<br>Revision: {p.revision}')
        out.append(
            f'<item><title>{escape(p.name)} {escape(p.version)} [rev{p.revision}]</title>'
            f'<link>{escape(p.link)}</link><description>{desc}</description>'
            f'<pubDate>{_rfc822(p.pub_date)}</pubDate><name>{escape(p.name)}</name>'
            f'<version>{escape(p.version)}</version><revision>{p.revision}</revision>'
            f'<group>{GROUP}</group><category>{escape(cat)}</category>'
            f'<subcategory>{escape(sub)}</subcategory></item>')
    out.append('</channel></rss>')
    # Come l'originale: dichiarazione su una riga, resto su una sola riga.
    return out[0] + '\n' + ''.join(out[1:])


def _sort_date(p: Package):
    try:
        return email.utils.parsedate_to_datetime(p.pub_date).timestamp()
    except (TypeError, ValueError):
        return 0.0


def write(xml_text: str, out_dir: str) -> tuple[str, str]:
    os.makedirs(out_dir, exist_ok=True)
    xml_path = os.path.join(out_dir, 'update.xml')
    with open(xml_path, 'wb') as f:
        f.write(xml_text.encode('utf-8'))
    zip_path = xml_path + '.zip'
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
        zf.write(xml_path, 'update.xml')
    return xml_path, zip_path


def default_out_dir() -> str:
    """py-PortaPack\\update\\ della cartella del progetto (PYPORTAPACK_PROJECT o
    N:\\py-PortaPack Project), se esiste; altrimenti dist\\update del repository."""
    project = os.environ.get('PYPORTAPACK_PROJECT') or r'N:\py-PortaPack Project'
    if os.path.isdir(project):
        return os.path.join(project, 'py-PortaPack', 'update')
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        'dist', 'update')


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog='make_update', description=__doc__.split('\n\n')[0])
    ap.add_argument('--rss', default=RSS_URL, help='feed RSS di SourceForge (URL o file)')
    ap.add_argument('--out', default=default_out_dir())
    ap.add_argument('--lang', default='it', choices=sorted(TEXTS))
    args = ap.parse_args(argv)
    try:
        data = read_rss(args.rss)
        packages = parse_rss(data)
        if re.match(r'https?://', args.rss):
            packages = complete(packages, feed_folders(data) | published_names(read_rss(LIST_URL)))
        packages = latest(packages)
        menu = latest_menu(read_rss(MENU_RSS_URL) if re.match(r'https?://', args.rss) else data)
    except Exception as exc:                          # rete, XML
        print(f'[ERRORE] {exc}', file=sys.stderr)
        return 1
    if not packages:
        print('[ERRORE] nessun pacchetto trovato nel feed', file=sys.stderr)
        return 1
    if menu:
        packages.append(menu)
    else:
        print('[AVVISO] nessuna versione stabile del menu nel feed', file=sys.stderr)
    for p in packages:
        print(f'{p.name:<20} {p.version:<18} rev{p.revision:<4} {p.file}')
    xml_path, zip_path = write(make_xml(packages, args.lang), args.out)
    print(f'Creati {xml_path} e {zip_path}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
