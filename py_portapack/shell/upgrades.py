# -*- coding: utf-8 -*-
# ------------------------------------------------------------------------------
#
#        py-PortaPack - controllo degli aggiornamenti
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
#  Deriva da App/Controller/UpgradesController.vb (la finestra e' in
#  ui/upgrades_dialog.py).
#
#  Si scarica DownloadListURL (update.xml.zip, creato da tools/make_update.py
#  e caricato a mano in py-Software su SourceForge) in Cache\, se ne estrae la
#  prima voce in User\<launcher>\update.xml e si confronta ogni <item> con le
#  voci eseguibili del menu che non hanno "Ignora aggiornamenti":
#   1. prima per WppURL (l'indirizzo collegato alla voce in upgrades.ini):
#      l'identificativo e' "view.NNN" per gli indirizzi di winpenpack.com,
#      la cartella del pacchetto per quelli di SourceForge;
#   2. poi per nome: <name> uguale al testo della voce oppure (aggiunta) al
#      nome del launcher (py-Firefox per ...\py-Firefox.exe).
#  La voce e' da aggiornare se la versione ([Version] Local) o la revisione
#  ([Ini] Revision, confrontata come numero: "rev18" = "18") sono diverse.
#
#  L'originale segnalava anche una versione nuova del menu (voce con
#  "view.1303"); qui la voce del menu e' <name>py-PortaPack</name>, se c'e',
#  confrontata con la versione del programma.
#
# ------------------------------------------------------------------------------
"""UpgradesController: lista degli aggiornamenti e confronto con il menu."""

from __future__ import annotations

import datetime
import email.utils
import ntpath
import os
import re
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass, field

from ..model import item_info
from ..model.menu import LeafType, LinkType, MenuItem, MenuNode

XML_FILE_NAME = 'update.xml'
MENU_NAME = 'py-PortaPack'
USER_AGENT = 'py-PortaPack'


class DownloadError(Exception):
    """MSG_UNREACHABLE_DOWNLOAD_LIST_URL."""


class CorruptedListError(Exception):
    """MSG_CORRUPTED_ZIP_DOWNLOAD_LIST."""


@dataclass
class Upgrade:
    """MenuItemMached: una voce di update.xml (con la voce del menu trovata)."""
    name: str = ''
    version: str = ''
    revision: str = ''
    link: str = ''
    pub_date: datetime.datetime | None = None
    item: MenuItem | None = field(default=None, compare=False)

    @property
    def url_id(self) -> str:
        return url_id(self.link)


def url_id(url: str) -> str:
    """WppURLID: "view.NNN" (winpenpack.com) o la cartella del pacchetto (SourceForge)."""
    low = (url or '').strip().lower()
    if not low:
        return ''
    if 'view.' in low:
        return low[low.index('view.'):]
    m = re.search(r'/files/[^/]+/([^/]+)', low)
    return m.group(1) if m else low


def norm_revision(text: str) -> str:
    """"rev18", "18", " 18 " -> "18"; altrimenti il testo in minuscolo."""
    digits = re.sub(r'\D', '', text or '')
    return str(int(digits)) if digits else (text or '').strip().lower()


def download_list(url: str, cache_dir: str, user_dir: str, timeout: float = 30) -> str:
    """GetWebListUpdate + UnZipList: il percorso di update.xml."""
    xml_path = ntpath.join(user_dir, XML_FILE_NAME)
    zip_path = ntpath.join(cache_dir, XML_FILE_NAME + '.zip')
    for f in (xml_path, zip_path):
        if os.path.isfile(f):
            os.remove(f)
    os.makedirs(cache_dir, exist_ok=True)
    os.makedirs(user_dir, exist_ok=True)
    try:
        req = urllib.request.Request(url, headers={'User-Agent': USER_AGENT})
        with urllib.request.urlopen(req, timeout=timeout) as resp, open(zip_path, 'wb') as out:
            out.write(resp.read())
    except (OSError, ValueError) as exc:
        raise DownloadError(str(exc)) from exc
    try:
        with zipfile.ZipFile(zip_path) as zf:
            infos = [i for i in zf.infolist() if not i.is_dir()]
            if infos:
                with zf.open(infos[0]) as src, open(xml_path, 'wb') as dst:
                    dst.write(src.read())
    except zipfile.BadZipFile as exc:
        raise CorruptedListError(str(exc)) from exc
    finally:
        if os.path.isfile(zip_path):
            os.remove(zip_path)
    return xml_path


def _date(text: str) -> datetime.datetime | None:
    try:
        dt = email.utils.parsedate_to_datetime(text)
    except (TypeError, ValueError):
        return None
    return dt.replace(tzinfo=None) if dt.tzinfo else dt


def parse_list(xml_path: str) -> list[Upgrade]:
    """processItemElem per tutti gli <item>."""
    try:
        root = ET.parse(xml_path).getroot()
    except ET.ParseError as exc:
        raise CorruptedListError(str(exc)) from exc
    out = []
    for item in root.iter('item'):
        get = lambda tag: (item.findtext(tag) or '').strip()      # noqa: E731
        if get('name'):
            out.append(Upgrade(get('name'), get('version'), get('revision'), get('link'),
                               _date(get('pubDate'))))
    return out


def programs(root: MenuNode, current_dir: str) -> list[MenuItem]:
    """ListProgramsMaker: voci eseguibili senza "Ignora aggiornamenti"."""
    out = []
    for comp in root.walk():
        if (isinstance(comp, MenuItem) and comp.leaf_type == LeafType.ITEM
                and comp.link_type(current_dir) == LinkType.EXECUTABLE
                and not comp.ignore_upgrades_alert):
            out.append(comp)
    return out


def match(upgrades: list[Upgrade], items: list[MenuItem], current_dir: str,
          upgrades_ini: str) -> list[Upgrade]:
    """GetUpgradedPrograms."""
    linked: dict[str, MenuItem] = {}
    by_name: dict[str, MenuItem] = {}
    for it in items:
        url = item_info.wpp_url(it, current_dir, upgrades_ini)
        if url:
            linked.setdefault(url_id(url), it)
        else:
            by_name.setdefault(it.text.lower(), it)
            launcher = ntpath.splitext(ntpath.basename(it.link_absolute(current_dir)))[0]
            by_name.setdefault(launcher.lower(), it)
    out = []
    for up in upgrades:
        if up.name.lower() == MENU_NAME.lower():
            continue
        it = linked.get(up.url_id) if up.url_id else None
        if it is None:
            it = by_name.get(up.name.lower())
        if it is None:
            continue
        if (item_info.software_version(it, current_dir).strip() != up.version.strip()
                or norm_revision(item_info.x_revision(it, current_dir))
                != norm_revision(up.revision)):
            up.item = it
            out.append(up)
    return out


def _version_key(text: str) -> tuple:
    return tuple(int(n) if n.isdigit() else n for n in re.findall(r'\d+|[a-z]+', text.lower()))


def menu_upgrade(upgrades: list[Upgrade], current_version: str) -> Upgrade | None:
    """La voce del menu stesso, se la sua versione e' piu' recente."""
    for up in upgrades:
        if up.name.lower() == MENU_NAME.lower() and up.version:
            if _version_key(up.version) > _version_key(current_version):
                return up
    return None
