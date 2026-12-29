# -*- coding: utf-8 -*-
# ------------------------------------------------------------------------------
#  py-PortaPack (GPL v3 o successiva) - Daniele Lolli (UncleDan) feat. Claude Code
#
#  Menu di ricerca della tray (2.0b1, non c'e' nell'originale): si apre con il
#  clic destro sull'icona. In alto una casella di ricerca; mentre si scrive,
#  sotto compaiono solo i programmi il cui nome contiene il testo, senza
#  categorie, come il menu Start di Windows 10. A casella vuota compaiono i
#  recenti. Invio avvia il primo (o quello selezionato), le frecce scorrono la
#  lista, Esc chiude.
#
#  Larghezza: come il menu del clic sinistro, si allarga per i nomi lunghi fino
#  al 20% della larghezza dello schermo (MAX_SCREEN_FRACTION); oltre, i nomi
#  sono accorciati con "..." e il nome intero e' nel suggerimento.
#
#  2.0b2: in fondo, dopo un separatore, la voce Esci come nel menu completo.
#  2.0b3: il menu del clic sinistro prende la stessa grafica (tray_menu_style,
#  style_tray_menu) e lo stesso pulsante Esci grande e centrato
#  (make_exit_button), per uniformita'.
#  2.0b4: Esci non e' piu' un pulsante in fondo (era d'impiccio) ma il tasto
#  di accensione dei telecomandi, solo icona, in alto a destra in tutti e due
#  i menu, con il suggerimento nella lingua del menu. I due menu (e i
#  sottomenu) sono sempre larghi uguale: il 20% dello schermo (max_menu_width).
#  2.1: anche il menu di ricerca ha in cima la riga con il nome e Esci
#  (menu_header), uguale a quella del menu completo; la casella sta sotto.
#  Accanto a Esci, in tutti e due, la chiave inglese apre la configurazione e
#  i cursori le opzioni (nel menu completo sostituiscono le due voci).
# ------------------------------------------------------------------------------
"""SearchPopup: il menu con casella di ricerca del clic destro sulla tray, e la
grafica comune con il menu del clic sinistro."""

from __future__ import annotations

from typing import Callable, Iterable

from PySide6.QtCore import QPoint, QRect, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import (QColor, QCursor, QFontMetrics, QGuiApplication, QIcon, QKeyEvent, QPainter,
                           QPainterPath, QPalette, QPen, QPixmap)
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QMenu, QToolButton, QVBoxLayout, QWidget)

from ..model.menu import LeafType, MenuItem, MenuLeaf, MenuNode

# Il menu si allarga al massimo fino a questa frazione dello schermo.
MAX_SCREEN_FRACTION = 0.20
# Larghezza minima del menu di ricerca (pixel).
MIN_WIDTH = 260
# Righe visibili prima dello scorrimento.
MAX_ROWS = 18
# Spazio di icona, margini e barra di scorrimento oltre al testo (pixel).
EXTRA_WIDTH = 64
# Lato dei tasti in cima (configurazione, opzioni, Esci) nei due menu (pixel).
EXIT_SIZE = 28
# Il nome nella riga in cima ai due menu.
TRAY_TITLE = 'py-PortaPack'
# Rosso del simbolo di accensione, come sui telecomandi.
POWER_COLOR = '#E81123'


def power_icon(color: str = POWER_COLOR, size: int = 64) -> QIcon:
    """Il simbolo di accensione (IEC 5009): cerchio aperto in alto e trattino."""
    pix = QPixmap(size, size)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor(color), size * 0.11, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    m = size * 0.18
    rect = QRectF(m, m + size * 0.04, size - 2 * m, size - 2 * m)
    p.drawArc(rect, 120 * 16, 300 * 16)           # arco aperto in alto (da 120 a 60 gradi)
    p.drawLine(QPoint(size // 2, int(size * 0.12)), QPoint(size // 2, int(size * 0.5)))
    p.end()
    return QIcon(pix)


def wrench_icon(color: QColor, size: int = 64) -> QIcon:
    """La chiave inglese della configurazione, inclinata, con l'apertura in alto a destra."""
    pix = QPixmap(size, size)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.translate(size / 2, size / 2)
    p.rotate(45)
    p.scale(size, size)
    head, notch, handle, hole = (QPainterPath() for _ in range(4))
    head.addEllipse(QRectF(-0.24, -0.52, 0.48, 0.48))
    notch.addRect(QRectF(-0.10, -0.60, 0.20, 0.34))
    handle.addRoundedRect(QRectF(-0.10, -0.16, 0.20, 0.66), 0.10, 0.10)
    hole.addEllipse(QRectF(-0.04, 0.36, 0.08, 0.08))
    p.fillPath(head.subtracted(notch).united(handle).subtracted(hole), color)
    p.end()
    return QIcon(pix)


def sliders_icon(color: QColor, size: int = 64) -> QIcon:
    """I tre cursori delle opzioni."""
    pix = QPixmap(size, size)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    for y, knob in ((0.24, 0.66), (0.50, 0.34), (0.76, 0.58)):
        p.setPen(QPen(color, size * 0.08, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPoint(int(size * 0.14), int(size * y)), QPoint(int(size * 0.86), int(size * y)))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color)
        r = size * 0.11
        p.drawEllipse(QRectF(size * knob - r, size * y - r, 2 * r, 2 * r))
    p.end()
    return QIcon(pix)


def make_exit_button(parent: QWidget, tooltip: str, on_click: Callable[[], None]) -> QToolButton:
    """Il tasto Esci dei due menu della tray: solo l'icona di accensione, in
    alto a destra, con il suggerimento nella lingua del menu."""
    return make_header_button(parent, power_icon(), tooltip, on_click)


def make_config_buttons(parent: QWidget, close: Callable[[], object],
                        config: tuple[str, Callable[[], None]],
                        options: tuple[str, Callable[[], None]]) -> list[QToolButton]:
    """2.1: la chiave inglese (configurazione) e i cursori (opzioni), dati come
    (suggerimento, azione). Prima si chiude il menu, poi parte l'azione."""
    color = parent.palette().color(QPalette.ColorRole.Text)

    def after_close(action: Callable[[], None]) -> Callable[[], None]:
        def run() -> None:
            close()
            QTimer.singleShot(0, action)
        return run
    return [make_header_button(parent, icon, tip, after_close(action))
            for icon, (tip, action) in ((wrench_icon(color), config),
                                        (sliders_icon(color), options))]


def make_header_button(parent: QWidget, icon: QIcon, tooltip: str,
                       on_click: Callable[[], None]) -> QToolButton:
    """Un tasto della riga in cima ai due menu: solo icona, con il suggerimento."""
    button = QToolButton(parent)
    button.setIcon(icon)
    button.setIconSize(QSize(18, 18))
    button.setFixedSize(EXIT_SIZE, EXIT_SIZE)
    button.setAutoRaise(True)
    button.setToolTip(tooltip)
    button.setAccessibleName(tooltip)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    button.clicked.connect(on_click)
    return button


def menu_header(parent: QWidget, title: str, *buttons: QToolButton) -> QWidget:
    """La riga in cima ai due menu: il nome a sinistra, i tasti a destra."""
    header = QWidget(parent)
    row = QHBoxLayout(header)
    row.setContentsMargins(10, 2, 2, 2)
    row.setSpacing(2)
    label = QLabel(title, header)
    label.setObjectName('lblTrayTitle')
    label.setEnabled(False)                       # testo attenuato, come un titolo
    row.addWidget(label)
    row.addStretch(1)
    for button in buttons:
        row.addWidget(button)
    return header


def tray_menu_style(palette: QPalette) -> str:
    """Foglio di stile del menu del clic sinistro, come il menu di ricerca:
    fondo e bordo arrotondato del pannello, righe alte come quelle della lista
    e selezione appena piu' chiara (o scura) del fondo, chiaro o scuro che sia
    il tema di Windows."""
    text = palette.color(QPalette.ColorRole.Text)
    hover = f'rgba({text.red()}, {text.green()}, {text.blue()}, 22)'
    line = f'rgba({text.red()}, {text.green()}, {text.blue()}, 40)'
    return (
        'QMenu { background-color: palette(base); color: palette(text);'
        f' border: 1px solid {line}; border-radius: 8px; padding: 4px; }}'
        ' QMenu::item { background: transparent; border-radius: 4px;'
        ' padding: 7px 28px 7px 8px; margin: 0px; }'
        f' QMenu::item:selected {{ background-color: {hover}; }}'
        ' QMenu::item:disabled { color: palette(mid); }'
        ' QMenu::icon { padding-left: 8px; }'
        f' QMenu::separator {{ height: 1px; background: {line}; margin: 4px 2px; }}'
    )


def style_tray_menu(menu: QMenu, palette: QPalette | None = None) -> None:
    """Applica la grafica del menu di ricerca a menu (e ai sottomenu, che
    ereditano il foglio di stile; ognuno pero' chiama questa funzione per il
    fondo trasparente degli angoli arrotondati)."""
    menu.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
    menu.setWindowFlag(Qt.WindowType.FramelessWindowHint, True)
    menu.setWindowFlag(Qt.WindowType.NoDropShadowWindowHint, True)
    # 2.0b4: sempre largo come il menu di ricerca (il 20% dello schermo).
    menu.aboutToShow.connect(
        lambda: menu.setMinimumWidth(max_menu_width(menu, QCursor.pos())))
    if palette is not None:
        menu.setStyleSheet(tray_menu_style(palette))


def max_menu_width(widget: QWidget | None = None, pos: QPoint | None = None) -> int:
    """Il 20% della larghezza dello schermo (quello del punto pos, se c'e')."""
    screen = None
    if pos is not None:
        screen = QGuiApplication.screenAt(pos)
    if screen is None and widget is not None:
        screen = widget.screen()
    if screen is None:
        screen = QGuiApplication.primaryScreen()
    width = screen.availableGeometry().width() if screen is not None else 1280
    return max(MIN_WIDTH, int(width * MAX_SCREEN_FRACTION))


def popup_position(anchor: QPoint, size: QSize) -> QPoint:
    """Come un menu: sopra/sinistra del cursore se in basso a destra non c'e'
    posto. Resta nell'area libera dello schermo, senza finire sotto la barra
    delle applicazioni."""
    screen = QGuiApplication.screenAt(anchor) or QGuiApplication.primaryScreen()
    area = screen.availableGeometry() if screen is not None else QRect(0, 0, 1920, 1080)
    x, y = anchor.x(), anchor.y()
    if x + size.width() > area.right():
        x = max(area.left(), x - size.width())
    if y + size.height() > area.bottom():
        y = max(area.top(), min(y, area.bottom() + 1) - size.height())
    return QPoint(x, y)


def fit_text(text: str, metrics: QFontMetrics, max_text_width: int) -> str:
    """Il testo intero se ci sta, altrimenti accorciato con '...' in fondo."""
    if metrics.horizontalAdvance(text) <= max_text_width:
        return text
    return metrics.elidedText(text, Qt.TextElideMode.ElideRight, max_text_width)


def match_items(root: MenuNode, text: str) -> list[MenuItem]:
    """I programmi visibili il cui nome contiene text (maiuscole indifferenti),
    nell'ordine del menu e senza doppioni."""
    needle = text.strip().casefold()
    found: list[MenuItem] = []
    seen: set[int] = set()

    def visit(node: MenuNode) -> None:
        for comp in node.children:
            if isinstance(comp, MenuNode):
                visit(comp)
            elif (isinstance(comp, MenuItem) and comp.leaf_type != LeafType.SEPARATOR
                  and not comp.hide_software_menu and needle in comp.text.casefold()
                  and id(comp) not in seen):
                seen.add(id(comp))
                found.append(comp)

    if needle:
        visit(root)
    return found


class _SearchBox(QLineEdit):
    """La casella: frecce e Invio passano alla lista."""

    def __init__(self, popup: 'SearchPopup'):
        super().__init__(popup)
        self.popup = popup

    def keyPressEvent(self, event: QKeyEvent) -> None:
        key = event.key()
        if key in (Qt.Key.Key_Down, Qt.Key.Key_Up, Qt.Key.Key_PageDown, Qt.Key.Key_PageUp):
            self.popup.move_selection(key)
            return
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.popup.run_selected()
            return
        if key == Qt.Key.Key_Escape:
            self.popup.close()
            return
        super().keyPressEvent(event)


class SearchPopup(QFrame):
    """Finestra a comparsa (Qt.Popup) con casella di ricerca e risultati."""

    def __init__(self, root_getter: Callable[[], MenuNode],
                 recent_getter: Callable[[], Iterable[MenuLeaf]],
                 icon_for: Callable[[MenuLeaf], QIcon],
                 run: Callable[[MenuLeaf], None],
                 placeholder: str = 'Search', parent: QWidget | None = None,
                 exit_text: str = 'Exit', on_exit: Callable[[], None] | None = None,
                 config: tuple[str, Callable[[], None]] | None = None,
                 options: tuple[str, Callable[[], None]] | None = None):
        super().__init__(parent, Qt.WindowType.Popup)
        self.setObjectName('traySearchPopup')
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.root_getter = root_getter
        self.recent_getter = recent_getter
        self.icon_for = icon_for
        self.run = run
        self.anchor = QPoint()
        box = QVBoxLayout(self)
        box.setContentsMargins(4, 4, 4, 4)
        box.setSpacing(4)
        self.search = _SearchBox(self)
        self.search.setObjectName('txtTraySearch')
        self.search.setPlaceholderText(placeholder)
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.refresh)
        # 2.1: in cima la stessa riga del menu completo, poi la casella.
        self.on_exit = on_exit
        self.exit_button = make_exit_button(self, exit_text, self._exit)
        self.exit_button.setObjectName('tsmSearchExit')
        self.exit_button.setVisible(on_exit is not None)
        buttons = []
        if config is not None and options is not None:
            buttons = make_config_buttons(self, self.close, config, options)
            self.config_button, self.options_button = buttons
            self.config_button.setObjectName('tsmSearchConfig')
            self.options_button.setObjectName('tsmSearchOptions')
        self.header = menu_header(self, TRAY_TITLE, *buttons, self.exit_button)
        box.addWidget(self.header)
        self.header_line = QFrame(self)
        self.header_line.setFixedHeight(1)
        text = self.palette().color(QPalette.ColorRole.Text)
        self.header_line.setStyleSheet(
            f'background: rgba({text.red()}, {text.green()}, {text.blue()}, 40);')
        box.addWidget(self.header_line)
        box.addWidget(self.search)
        self.list = QListWidget(self)
        self.list.setObjectName('lstTraySearch')
        self.list.setFrameShape(QFrame.Shape.NoFrame)
        self.list.setIconSize(QSize(16, 16))
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.itemActivated.connect(self._activated)
        self.list.itemClicked.connect(self._activated)
        box.addWidget(self.list)
        self.leaves: list[MenuLeaf] = []

    # --------------------------------------------------------------
    def open_at(self, pos: QPoint) -> None:
        """Apre il menu vuoto (con i recenti) vicino al punto pos."""
        self.anchor = QPoint(pos)
        self.search.blockSignals(True)
        self.search.clear()
        self.search.blockSignals(False)
        self.refresh()
        self.show()
        self.raise_()
        self.activateWindow()
        self.search.setFocus(Qt.FocusReason.PopupFocusReason)

    def refresh(self, *_args) -> None:
        text = self.search.text()
        if text.strip():
            self.leaves = list(match_items(self.root_getter(), text))
        else:
            self.leaves = [l for l in self.recent_getter() if isinstance(l, MenuLeaf)]
        limit = max_menu_width(self, self.anchor if not self.anchor.isNull() else None)
        metrics = self.list.fontMetrics()
        max_text = limit - EXTRA_WIDTH
        self.list.clear()
        for leaf in self.leaves:
            shown = fit_text(leaf.text, metrics, max_text)
            item = QListWidgetItem(self.icon_for(leaf), shown)
            item.setToolTip(leaf.text if shown != leaf.text else leaf.description)
            self.list.addItem(item)
        if self.list.count():
            self.list.setCurrentRow(0)
        self.list.setVisible(self.list.count() > 0)
        self._resize(limit)                       # 2.0b4: sempre la stessa larghezza

    def _resize(self, width: int) -> None:
        rows = min(self.list.count(), MAX_ROWS)
        row_h = max(self.list.sizeHintForRow(0), 18) if rows else 0
        # Riga del nome, separatore e casella, con gli spazi tra loro.
        height = (self.header.sizeHint().height() + 4 + 1 + 4
                  + self.search.sizeHint().height() + 12)
        if rows:
            height += rows * row_h + 2 * self.list.frameWidth() + 4
        self.setFixedSize(width, height)
        if self.isVisible() or not self.anchor.isNull():
            self.move(self._position(QSize(width, height)))

    def _position(self, size: QSize) -> QPoint:
        return popup_position(self.anchor, size)

    # --------------------------------------------------------------
    def move_selection(self, key) -> None:
        n = self.list.count()
        if not n:
            return
        row = self.list.currentRow()
        step = {Qt.Key.Key_Down: 1, Qt.Key.Key_Up: -1,
                Qt.Key.Key_PageDown: MAX_ROWS, Qt.Key.Key_PageUp: -MAX_ROWS}[key]
        self.list.setCurrentRow(max(0, min(n - 1, row + step)))

    def run_selected(self) -> None:
        row = self.list.currentRow()
        if 0 <= row < len(self.leaves):
            leaf = self.leaves[row]
            self.close()
            self.run(leaf)

    def _exit(self) -> None:
        self.close()
        if self.on_exit is not None:
            self.on_exit()

    def _activated(self, item: QListWidgetItem) -> None:
        self.list.setCurrentItem(item)
        self.run_selected()
