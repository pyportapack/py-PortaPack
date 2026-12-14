# -*- coding: utf-8 -*-
# ------------------------------------------------------------------------------
#
#            py-PortaPack - lettura e scrittura del menu (winpenpack.xml)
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
#  Deriva da App/Controller/DataProviderOldXML.vb (Load, Save, processFilesElem,
#  processSingleFileElem, processGroupFileElem, processSeparator,
#  processOptionNode, processMruNode, EntryOnNode, EntryOnLeaf, ExitOnNode,
#  EscapeXML).
#
#  Lettura. L'originale usa XmlTextReader, un lettore "a flusso": qui expat
#  produce gli stessi nodi (Element, EndElement, Text) e le funzioni process*
#  sono tradotte riga per riga. Per restare fedeli:
#   - il testo e gli attributi sono presi dai byte del file, quindi i CRLF
#     dentro una descrizione su piu' righe restano CRLF (XmlTextReader con
#     Normalization = False non li converte, expat si');
#   - un elemento vuoto (<x/>) non ha EndElement, come in XmlReader;
#   - il testo nelle sezioni CDATA e' ignorato (l'originale tratta solo i nodi
#     Text); un commento spezza il testo in due nodi Text;
#   - FEDELTA': un <file name="..."/> vuoto "inghiotte" gli elementi che lo
#     seguono fino al prossimo </file>, come nell'originale;
#   - se il file e' malformato si tiene la parte gia' letta e l'errore finisce
#     in MenuDocument.load_error (l'originale mostra MSG_LOAD_ERROR e prosegue
#     con il menu parziale).
#
#  Scrittura. Come Save: "<start>", la radice "<files>" senza nome, due spazi
#  per livello, solo i campi diversi dal valore predefinito, CRLF, UTF-8 senza
#  BOM, poi il vecchio file diventa ".bak".
#  Il blocco <Option> (e <MRU>) delle versioni precedenti alla 2.7 viene letto
#  e passato all'INI (apply_legacy_settings) e Save non lo riscrive. Per
#  il round-trip identico dei modelli winpenpack_<xx>.xml, che contengono
#  ancora <Option>, menu_to_text(keep_legacy=True) lo riscrive cosi' come era
#  nel file (in coda, dopo la radice <files>).
#
# ------------------------------------------------------------------------------
"""DataProviderOldXML: il menu nel file XML originale."""

from __future__ import annotations

import codecs
import ntpath
import os
import re
import tempfile
import xml.parsers.expat
from dataclasses import dataclass, field

from .inifile import IniFile
from .menu import (LinkType, MenuComponent, MenuGroupSoftware, MenuItem, MenuLeaf,
                   MenuNode, MenuSeparator, get_link_type)
from .options import SECTION_MRU, SECTION_SETTINGS
from .paths import is_in_dir, relative_to_absolute
from .vbcompat import net_change_extension, net_get_extension, net_trim, vb_cint

XML_TRUE = '1'
NEWLINE = '\r\n'            # TextWriter.WriteLine su Windows
ENCODING = 'utf-8'          # StreamWriter: UTF-8 senza BOM

# processOptionNode: chiavi passate all'INI come booleani e come stringhe.
LEGACY_BOOL_KEYS = ('StartOnWindowsStartup', 'StartUpShowPanel', 'HoldSize', 'MainOnTop',
                    'AutorunInf', 'HideSearch', 'HideStats', 'ActiveMRU', 'ActiveSubMenuMRU',
                    'ActiveBackup', 'ActiveHotKey', 'ActiveAutorun', 'ActiveTrayIcon')
LEGACY_STR_KEYS = ('ListFormWidth', 'ListFormHeight', 'TreeViewFontName', 'TreeViewFontSize',
                   'TreeViewFontColor', 'MRUNumber', 'BackupNumber', 'ActionClickLeft')


@dataclass
class MenuDocument:
    """Risultato di load_menu: l'albero e i dati vecchi da passare all'INI."""
    root: MenuNode
    file_exists: bool = True
    legacy_option: list[tuple[str, str]] = field(default_factory=list)
    legacy_mru: list[tuple[str, str]] = field(default_factory=list)
    # Blocchi <Option>/<MRU> cosi' come erano nel file: (nome, testo).
    legacy_blocks: list[tuple[str, str]] = field(default_factory=list)
    load_error: Exception | None = None


# ------------------------------------------------------------------------------
# Lettore a nodi, come XmlTextReader
# ------------------------------------------------------------------------------

@dataclass
class _Node:
    kind: str                       # 'start', 'end', 'text', 'other'
    name: str = ''
    attrs: dict | None = None
    empty: bool = False             # XmlReader.IsEmptyElement
    value: str = ''
    pos: int = 0                    # inizio del tag nei byte
    end: int = 0                    # fine del tag nei byte


_ENTITY_RE = re.compile(r'&(#[xX][0-9a-fA-F]+|#[0-9]+|amp|lt|gt|quot|apos);')
_ENTITIES = {'amp': '&', 'lt': '<', 'gt': '>', 'quot': '"', 'apos': "'"}
_ATTR_RE = re.compile(r'([^\s=/>]+)\s*=\s*(?:"([^"]*)"|\'([^\']*)\')', re.S)


def _unescape(text: str) -> str:
    def repl(m):
        ref = m.group(1)
        if ref[0] == '#':
            return chr(int(ref[2:], 16) if ref[1] in 'xX' else int(ref[1:]))
        return _ENTITIES[ref]
    return _ENTITY_RE.sub(repl, text)


def _tag_end(data: bytes, start: int) -> int:
    """Posizione dopo il '>' che chiude il tag che inizia in start."""
    quote = None
    i = start
    n = len(data)
    while i < n:
        c = data[i]
        if quote is not None:
            if c == quote:
                quote = None
        elif c in (0x22, 0x27):         # " e '
            quote = c
        elif c == 0x3E:                 # >
            return i + 1
        i += 1
    return n


def _tokenize(data: bytes) -> tuple[list[_Node], Exception | None, bytes, str]:
    """Divide il file in nodi come XmlTextReader.

    Restituisce (nodi, errore o None, byte effettivamente letti, codifica).
    """
    override = None
    if data[:2] in (codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE):
        # Il controllo sugli elementi vuoti lavora sui byte: si passa a UTF-8.
        data = data.decode('utf-16').encode('utf-8')
        override = 'UTF-8'
    parser = xml.parsers.expat.ParserCreate(override)
    parser.buffer_text = False
    nodes: list[_Node] = []
    encoding = ['utf-8']
    state = {'text': None, 'cdata': False}

    def flush(pos):
        start = state['text']
        if start is not None:
            raw = data[start:pos].decode(encoding[0], errors='replace')
            nodes.append(_Node('text', value=_unescape(raw), pos=start, end=pos))
            state['text'] = None

    def on_decl(version, enc, standalone):
        if enc and override is None:
            try:
                encoding[0] = codecs.lookup(enc).name
            except LookupError:
                pass

    def on_start(name, attrs):
        pos = parser.CurrentByteIndex
        flush(pos)
        end = _tag_end(data, pos)
        raw = data[pos:end].decode(encoding[0], errors='replace')
        raw_attrs = {}
        for m in _ATTR_RE.finditer(raw[1 + len(name):]):
            value = m.group(2) if m.group(2) is not None else m.group(3)
            raw_attrs.setdefault(m.group(1), _unescape(value))
        for k, v in attrs.items():      # per sicurezza, se la regex non basta
            raw_attrs.setdefault(k, v)
        nodes.append(_Node('start', name=name, attrs=raw_attrs,
                           empty=raw.endswith('/>'), pos=pos, end=end))

    def on_end(name):
        pos = parser.CurrentByteIndex
        flush(pos)
        last = nodes[-1] if nodes else None
        if last is not None and last.kind == 'start' and last.empty and last.name == name \
                and last.end == pos:
            return                      # <x/>: nessun EndElement
        nodes.append(_Node('end', name=name, pos=pos, end=_tag_end(data, pos)))

    def on_chars(text):
        if state['cdata']:
            return
        if state['text'] is None:
            state['text'] = parser.CurrentByteIndex

    def on_other(*args):
        flush(parser.CurrentByteIndex)
        nodes.append(_Node('other'))

    def on_cdata_start():
        on_other()
        state['cdata'] = True

    def on_cdata_end():
        state['cdata'] = False

    parser.XmlDeclHandler = on_decl
    parser.StartElementHandler = on_start
    parser.EndElementHandler = on_end
    parser.CharacterDataHandler = on_chars
    parser.CommentHandler = on_other
    parser.ProcessingInstructionHandler = on_other
    parser.StartCdataSectionHandler = on_cdata_start
    parser.EndCdataSectionHandler = on_cdata_end
    error = None
    try:
        parser.Parse(data, True)
        flush(len(data))
    except xml.parsers.expat.ExpatError as exc:
        error = exc
    return nodes, error, data, encoding[0]


class _Reader:
    """Cursore sui nodi con la semantica di XmlReader.Read()."""

    def __init__(self, nodes, error):
        self.nodes = nodes
        self.error = error
        self.i = -1
        self.node: _Node | None = None

    def read(self) -> bool:
        self.i += 1
        if self.i < len(self.nodes):
            self.node = self.nodes[self.i]
            return True
        self.node = None
        if self.error is not None:
            # XmlException nel punto in cui il file smette di essere valido.
            raise self.error
        return False

    def get_attribute(self, name: str) -> str:
        value = (self.node.attrs or {}).get(name)
        if value is None:
            # GetAttribute restituisce Nothing e .Trim() solleva
            # NullReferenceException, che interrompe il caricamento.
            raise ValueError(f'missing attribute "{name}" in <{self.node.name}>')
        return value


# ------------------------------------------------------------------------------
# Load
# ------------------------------------------------------------------------------

def load_menu(file_name: str, current_dir: str | None = None) -> MenuDocument:
    """DataProviderOldXML.Load.

    current_dir (la cartella dell'exe) serve solo per AssociationsPriority,
    che l'originale accetta solo se la voce e' un documento (MenuItem
    .AssociationsPriority); con None il valore letto si tiene sempre.
    Se il file non esiste il menu ha una sola categoria "Default Category".
    Non scrive nulla: i blocchi <Option>/<MRU> vanno passati all'INI con
    apply_legacy_settings.
    """
    if not os.path.isfile(file_name):
        doc = MenuDocument(root=MenuNode('Root'), file_exists=False)
        doc.root.add(MenuNode('Default Category'))
        return doc
    with open(file_name, 'rb') as f:
        data = f.read()
    return parse_menu(data, current_dir)


def parse_menu(data: bytes, current_dir: str | None = None) -> MenuDocument:
    """Come load_menu, ma dai byte del file."""
    doc = MenuDocument(root=MenuNode('Root'))
    nodes, error, raw, encoding = _tokenize(data)
    loader = _Loader(doc, _Reader(nodes, error), raw, encoding, current_dir)
    try:
        loader.run()
    except Exception as exc:    # noqa: BLE001 - come il Try/Catch di Load
        doc.load_error = exc
    return doc


class _Loader:
    def __init__(self, doc, reader, raw, encoding, current_dir):
        self.doc = doc
        self.xml = reader
        self.raw = raw
        self.encoding = encoding
        self.current_dir = current_dir

    def run(self):
        xml_ = self.xml
        while xml_.read():
            node = xml_.node
            if node.kind == 'start' and not node.empty:
                if node.name == 'files':
                    self.process_files_elem(self.doc.root, is_root=True)
                elif node.name == 'Option':
                    self.process_legacy('Option', self.doc.legacy_option)
                elif node.name == 'MRU':
                    self.process_legacy('MRU', self.doc.legacy_mru)

    # --- processFilesElem -------------------------------------------------
    def process_files_elem(self, mnu: MenuNode, is_root: bool = False):
        xml_ = self.xml
        name_xml_element = ''
        if not is_root:
            node = MenuNode(net_trim(xml_.get_attribute('name')))
            mnu.add(node)
        else:
            node = mnu
            node.child_clear()          # l'albero potrebbe essere gia' caricato
        if xml_.node.empty:
            return
        while xml_.read():
            n = xml_.node
            if n.kind == 'end' and n.name == 'files':
                break
            if n.kind == 'text':
                value = net_trim(n.value)
                if name_xml_element and value:
                    if name_xml_element == 'PathCache':
                        node.icon_cache_path = value
                    elif name_xml_element == 'icon':
                        node.icon_source_path = value
                    elif name_xml_element == 'description':
                        node.description = value
            elif n.kind == 'start':
                if n.name == 'files':
                    self.process_files_elem(node)
                elif n.name == 'file':
                    self.process_single_file_elem(node)
                elif n.name == 'GroupSoftware':
                    self.process_group_file_elem(node)
                elif n.name == 'Separator':
                    node.add(MenuSeparator())
                else:
                    name_xml_element = n.name
            elif n.kind == 'end':
                name_xml_element = ''
        # Il controllo delle icone (IconCacher) e' in check_icons.

    # --- processSingleFileElem --------------------------------------------
    def process_single_file_elem(self, mnu: MenuNode):
        xml_ = self.xml
        item = MenuItem(net_trim(xml_.get_attribute('name')))
        name_xml_element = ''
        mnu.add(item)
        # FEDELTA': nessun controllo su IsEmptyElement, come nell'originale.
        while xml_.read():
            n = xml_.node
            if n.kind == 'end' and n.name == 'file':
                break
            if n.kind == 'text':
                value = net_trim(n.value)
                if name_xml_element and value:
                    self._set_item_field(item, name_xml_element, value)
            elif n.kind == 'start':
                name_xml_element = n.name
            elif n.kind == 'end':
                name_xml_element = ''

    def _set_item_field(self, item: MenuItem, name: str, value: str):
        if name == 'PathCache':
            item.icon_cache_path = value
        elif name == 'icon':
            item.icon_source_path = value
        elif name == 'description':
            item.description = value
        elif name == 'path':
            # MenuItem.Link: RelativeToAbsolute solleva per i caratteri non validi.
            if self.current_dir is not None:
                relative_to_absolute(value, self.current_dir)
            item.link = value
        elif name == 'parameters':
            item.parameters = value
        elif name == 'WorkingDir':
            item.working_dir = value
        elif name == 'ShortcutDesktop':
            item.shortcut_desktop = value == XML_TRUE
        elif name == 'Autorun':
            item.autorun_mode = vb_cint(value)
        elif name == 'HotKey':
            item.hotkey = value == XML_TRUE
        elif name == 'HotKeyModifier':
            item.hotkey_modifier = vb_cint(value)
        elif name == 'HotKeyCode':
            item.hotkey_code = vb_cint(value)
        elif name == 'WindowState':
            item.window_state = vb_cint(value)
        elif name == 'ActionOnExe':
            item.action_on_exe = vb_cint(value)
        elif name == 'SendTo':
            item.send_to = value == XML_TRUE
        elif name == 'AsAdmin':
            item.as_admin = value == XML_TRUE
        elif name == 'DontInsertMRU':
            item.is_not_on_mru = value == XML_TRUE
        elif name == 'HideSoftwareMenu':
            item.hide_software_menu = value == XML_TRUE
        elif name == 'IgnoreUpgradesAlert':
            item.ignore_upgrades_alert = value == XML_TRUE
        elif name == 'AssociationsPriority':
            # MenuItem.AssociationsPriority cambia solo se la voce e' un
            # documento (tipo calcolato dal disco quando si legge <path>).
            if (self.current_dir is None
                    or get_link_type(item.link, self.current_dir) == LinkType.DOCUMENT):
                item.associations_priority = value == XML_TRUE

    # --- processGroupFileElem ---------------------------------------------
    def process_group_file_elem(self, mnu: MenuNode):
        xml_ = self.xml
        group = MenuGroupSoftware(net_trim(xml_.get_attribute('name')))
        name_xml_element = ''
        mnu.add(group)
        while xml_.read():
            n = xml_.node
            if n.kind == 'end' and n.name == 'GroupSoftware':
                break
            if n.kind == 'text':
                value = net_trim(n.value)
                if name_xml_element and value:
                    name = name_xml_element
                    if name == 'icon':
                        group.icon_source_path = value
                    elif name == 'description':
                        group.description = value
                    elif name == 'Autorun':
                        group.autorun_mode = vb_cint(value)
                    elif name == 'WindowState':
                        group.window_state = vb_cint(value)
                    elif name == 'ActionOnExe':
                        group.action_on_exe = vb_cint(value)
                    elif name == 'AsAdmin':
                        group.as_admin = value == XML_TRUE
                    elif name == 'DontInsertMRU':
                        group.is_not_on_mru = value == XML_TRUE
                    elif name == 'HideSoftwareMenu':
                        group.hide_software_menu = value == XML_TRUE
                    elif name.startswith('path'):
                        group.links.append(value)
            elif n.kind == 'start':
                name_xml_element = n.name
            elif n.kind == 'end':
                name_xml_element = ''

    # --- processOptionNode / processMruNode -------------------------------
    def process_legacy(self, tag: str, target: list):
        xml_ = self.xml
        start = xml_.node.pos
        name_xml_element = ''
        while xml_.read():
            n = xml_.node
            if n.kind == 'end' and n.name == tag:
                raw = self.raw[start:n.end].decode(self.encoding, errors='replace')
                self.doc.legacy_blocks.append((tag, raw))
                break
            if n.kind == 'text':
                value = net_trim(n.value)
                if name_xml_element and value:
                    target.append((name_xml_element, value))
            elif n.kind == 'start':
                name_xml_element = n.name
            elif n.kind == 'end':
                name_xml_element = ''


def apply_legacy_settings(doc: MenuDocument, ini: IniFile) -> None:
    """processOptionNode/processMruNode: scrive nell'INI i dati del vecchio XML.

    Nell'originale avviene durante Load; qui va chiamata subito dopo
    load_menu. I booleani diventano Yes/No ("yes" o "1" = vero, maiuscole
    indifferenti, come InStr(",yes,1,", "," & valore & ",")).
    """
    for name, value in doc.legacy_option:
        if name in LEGACY_BOOL_KEYS:
            ini.set_key_bool(SECTION_SETTINGS, name,
                             (',' + value + ',').lower() in ',yes,1,')
        elif name in LEGACY_STR_KEYS:
            ini.set_key(SECTION_SETTINGS, name, value)
    for name, value in doc.legacy_mru:
        ini.set_key(SECTION_MRU, name, value)


# ------------------------------------------------------------------------------
# Controllo delle icone dopo il caricamento (parte di processFilesElem e
# processSingleFileElem che dipende dal disco)
# ------------------------------------------------------------------------------

def _icon_exists(path: str, current_dir: str) -> bool:
    if not ntpath.isabs(path):
        path = ntpath.join(current_dir, path)
    return os.path.isfile(path)


def check_icons(root: MenuNode, current_dir: str, cache_dir: str, cacher=None) -> None:
    """Ripulisce o ricrea le icone mancanti, come Load dopo ogni elemento.

    cacher (IconCacher, arrivera' in M2 con py-IconExtract) deve avere
    rebuild_icon(sorgente, icona) e update_icon(componente). Senza cacher le
    ricostruzioni si considerano riuscite, cosi' i dati del menu cambiano come
    nell'originale. Le categorie che hanno bisogno di una nuova icona vengono
    passate a update_icon alla fine, come m_ElemToCreateIcon.
    """
    to_create: list[MenuComponent] = []

    def rebuild(source, icon):
        if cacher is not None:
            cacher.rebuild_icon(source, icon)

    def visit_node(node: MenuNode):
        for child in node.children:
            if isinstance(child, MenuNode):
                visit_node(child)
            elif isinstance(child, MenuItem):
                visit_item(child)
        if node is root:
            return
        icon = node.icon_path(current_dir)
        if not icon:
            return
        try:
            # FEDELTA': confronto dell'estensione sensibile alle maiuscole.
            if not _icon_exists(icon, current_dir) or net_get_extension(icon) != '.ico':
                if node.icon_source_path:
                    if net_get_extension(node.icon_source_path).lower() == '.ico':
                        node.icon_source_path = ''
                        node.icon_cache_path = ''
                    elif node.icon_cache_path:
                        rebuild(node.icon_source_path, node.icon_cache_path)
                    else:
                        to_create.append(node)
                else:
                    node.icon_cache_path = ''   # dato sporco
        except Exception:                       # noqa: BLE001 - come l'originale
            pass

    def visit_item(item: MenuItem):
        icon = item.icon_path(current_dir)
        if not icon:
            return
        try:
            if not _icon_exists(icon, current_dir):
                if item.icon_cache_path:
                    link_type = item.link_type(current_dir)
                    if link_type == LinkType.EXECUTABLE:
                        source = item.icon_source_path or item.link_absolute(current_dir)
                        rebuild(source, item.icon_cache_path)
                    elif link_type == LinkType.DOCUMENT:
                        rebuild(item.link, item.icon_cache_path)
                        item.icon_source_path = item.icon_cache_path
                        item.icon_cache_path = ''
                elif item.icon_source_path and is_in_dir(item.icon_source_path, cache_dir,
                                                         current_dir):
                    rebuild(item.link, item.icon_source_path)
        except Exception:                       # noqa: BLE001 - come l'originale
            pass

    visit_node(root)
    if cacher is not None:
        for component in to_create:
            try:
                cacher.update_icon(component)
            except Exception:                   # noqa: BLE001
                pass


# ------------------------------------------------------------------------------
# Save (IMenuExplorer)
# ------------------------------------------------------------------------------

def escape_xml(value: str) -> str:
    """DataProviderOldXML.EscapeXML."""
    return (value.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
            .replace('"', '&quot;').replace("'", '&apos;'))


class _Writer:
    """EntryOnNode / EntryOnLeaf / ExitOnNode."""

    def __init__(self):
        self.lines: list[str] = []

    def write_line(self, text: str):
        self.lines.append(text)

    def entry_on_node(self, depth: int, item: MenuNode):
        tabs = ' ' * (depth * 2)
        if depth == 1:
            self.write_line(f'{tabs}<files>')
        else:
            self.write_line(f'{tabs}<files name="{escape_xml(item.text)}">')
        tabs = ' ' * ((depth + 1) * 2)
        if item.icon_source_path:
            self.write_line(f'{tabs}<icon>{escape_xml(item.icon_source_path)}</icon>')
        if item.icon_cache_path:
            self.write_line(f'{tabs}<PathCache>{escape_xml(item.icon_cache_path)}</PathCache>')
        if item.description:
            self.write_line(f'{tabs}<description>{escape_xml(item.description)}</description>')

    def _tag(self, tabs: str, name: str, value) -> None:
        self.write_line(f'{tabs}  <{name}>{value}</{name}>')

    def entry_on_leaf(self, depth: int, leaf: MenuLeaf):
        tabs = ' ' * (depth * 2)
        if isinstance(leaf, MenuItem):
            item = leaf
            self.write_line(f'{tabs}<file name="{escape_xml(item.text)}">')
            if item.icon_source_path:
                self._tag(tabs, 'icon', escape_xml(item.icon_source_path))
            if item.icon_cache_path:
                self._tag(tabs, 'PathCache', escape_xml(item.icon_cache_path))
            if item.description:
                self._tag(tabs, 'description', escape_xml(item.description))
            if item.link:
                self._tag(tabs, 'path', escape_xml(item.link))
            if item.parameters:
                self._tag(tabs, 'parameters', escape_xml(item.parameters))
            if item.send_to:
                self._tag(tabs, 'SendTo', XML_TRUE)
            if item.shortcut_desktop:
                self._tag(tabs, 'ShortcutDesktop', XML_TRUE)
            if item.autorun_mode != 0:
                self._tag(tabs, 'Autorun', int(item.autorun_mode))
            if item.hotkey:
                self._tag(tabs, 'HotKey', XML_TRUE)
                self._tag(tabs, 'HotKeyModifier', int(item.hotkey_modifier))
                self._tag(tabs, 'HotKeyCode', int(item.hotkey_code))
            if item.window_state != 0:
                self._tag(tabs, 'WindowState', int(item.window_state))
            if item.working_dir:
                self._tag(tabs, 'WorkingDir', escape_xml(item.working_dir))
            if item.as_admin:
                self._tag(tabs, 'AsAdmin', XML_TRUE)
            if item.action_on_exe != 0:
                self._tag(tabs, 'ActionOnExe', int(item.action_on_exe))
            if item.is_not_on_mru:
                self._tag(tabs, 'DontInsertMRU', XML_TRUE)
            if item.hide_software_menu:
                self._tag(tabs, 'HideSoftwareMenu', XML_TRUE)
            if item.ignore_upgrades_alert:
                self._tag(tabs, 'IgnoreUpgradesAlert', XML_TRUE)
            if item.associations_priority:
                self._tag(tabs, 'AssociationsPriority', XML_TRUE)
            self.write_line(f'{tabs}</file>')
        elif isinstance(leaf, MenuGroupSoftware):
            group = leaf
            self.write_line(f'{tabs}<GroupSoftware name="{escape_xml(group.text)}">')
            if group.icon_source_path:
                self._tag(tabs, 'icon', escape_xml(group.icon_source_path))
            for i, link in enumerate(group.links):
                self._tag(tabs, f'path{i}', escape_xml(link))
            if group.description:
                self._tag(tabs, 'description', escape_xml(group.description))
            if group.autorun_mode != 0:
                self._tag(tabs, 'Autorun', int(group.autorun_mode))
            if group.window_state != 0:
                self._tag(tabs, 'WindowState', int(group.window_state))
            if group.action_on_exe != 0:
                self._tag(tabs, 'ActionOnExe', int(group.action_on_exe))
            if group.as_admin:
                self._tag(tabs, 'AsAdmin', XML_TRUE)
            if group.is_not_on_mru:
                self._tag(tabs, 'DontInsertMRU', XML_TRUE)
            if group.hide_software_menu:
                self._tag(tabs, 'HideSoftwareMenu', XML_TRUE)
            self.write_line(f'{tabs}</GroupSoftware>')
        elif isinstance(leaf, MenuSeparator):
            self.write_line(f'{tabs}<Separator/>')

    def exit_on_node(self, depth: int, item: MenuNode):
        self.write_line(f'{" " * (depth * 2)}</files>')


def menu_to_text(doc: MenuDocument | MenuNode, keep_legacy: bool = False) -> str:
    """Testo del file come lo scrive Save (righe terminate da CRLF).

    keep_legacy=True riscrive anche i blocchi <Option>/<MRU> letti dal file
    (Save non lo fa: serve per il round-trip dei modelli).
    """
    root = doc.root if isinstance(doc, MenuDocument) else doc
    writer = _Writer()
    writer.write_line('<start>')
    root.explore(1, writer)
    if keep_legacy and isinstance(doc, MenuDocument):
        for _name, raw in doc.legacy_blocks:
            writer.write_line('  ' + raw)
    writer.write_line('</start>')
    return ''.join(line + NEWLINE for line in writer.lines)


def menu_to_bytes(doc: MenuDocument | MenuNode, keep_legacy: bool = False) -> bytes:
    """menu_to_text codificato come StreamWriter (UTF-8 senza BOM)."""
    return menu_to_text(doc, keep_legacy).encode(ENCODING, errors='replace')


def save_menu(doc: MenuDocument | MenuNode, file_name: str, keep_legacy: bool = False) -> None:
    """DataProviderOldXML.Save.

    Cancella il vecchio ".bak", scrive il menu in un file temporaneo, rinomina
    il file attuale in ".bak" e il temporaneo nel nome del menu.
    Differenza voluta: il temporaneo sta nella stessa cartella del menu e non
    in %TEMP% (stesso risultato, ma la rinomina non attraversa dischi diversi,
    utile su una chiavetta). Se qualcosa va storto il temporaneo viene tolto.
    """
    bak = net_change_extension(file_name, '.bak')
    try:
        if os.path.exists(bak):
            os.remove(bak)
    except OSError:
        pass                            # l'originale scrive l'errore nel log
    folder = ntpath.dirname(file_name) or '.'
    fd, temp = tempfile.mkstemp(prefix='~py-portapack', suffix='.tmp', dir=folder)
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(menu_to_bytes(doc, keep_legacy))
        if os.path.exists(file_name):   # al primo avvio il file puo' mancare
            os.rename(file_name, bak)
        os.rename(temp, file_name)
    except BaseException:
        try:
            os.remove(temp)
        except OSError:
            pass
        raise
