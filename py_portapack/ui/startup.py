# -*- coding: utf-8 -*-
# ------------------------------------------------------------------------------
#
#        py-PortaPack - splash, scelta del primo menu, aggancio ai bordi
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
#  Deriva da:
#   - App/Forms/frmSplashScreen.vb: finestra senza bordi, al centro, sempre in
#     primo piano, fuori dalla barra delle applicazioni; appare sfumando
#     (+0.05 di opacita' a ogni tick) e si chiude sfumando (-0.05 ogni 70 ms)
#     quando la finestra principale si attiva (frmMain_Activated);
#   - App/Forms/frmFirstChoice.vb: elenco dei "winpenpack_??.xml" con il primo
#     selezionato, OK e Annulla; i testi sono quelli (in inglese) del designer;
#   - App/Utility/SnappedForm.vb (TryToDock): a fine spostamento la finestra si
#     attacca al bordo se ci arriva entro DockBorderPercentage (0-40) dell'area
#     di lavoro.
#
#  Differenze volute:
#   - lo splash non usa l'immagine IMG_SPLASH di winPenPack: mostra icona,
#     nome, versione e copyright di py-PortaPack, nelle stesse dimensioni;
#   - l'aggancio usa l'area di lavoro dello schermo su cui sta la finestra con
#     la sua origine (l'originale la considerava sempre in 0,0: con piu' schermi
#     o con la barra delle applicazioni in alto/a sinistra sbagliava bordo).
#
# ------------------------------------------------------------------------------
"""Splash, frmFirstChoice e calcolo dell'aggancio ai bordi (SnappedForm)."""

from __future__ import annotations

import os

from PySide6.QtCore import QLibraryInfo, QLocale, QRect, Qt, QTimer, QTranslator
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QGridLayout, QLabel, QListWidget,
                               QVBoxLayout, QWidget)

from .. import VERSION
from ..i18n import APP_NAME
from .icons import app_icon

SPLASH_SIZE = (457, 315)                # colonne 324+133, righe 268+47
FADE_STEP = 0.05
FADE_OUT_MS = 70
DOCK_MAX_PERCENT = 40


# ----------------------------------------------------------------------
# SnappedForm.TryToDock
# ----------------------------------------------------------------------
def dock_position(frame: QRect, area: QRect, percent: int) -> tuple[int, int] | None:
    """Nuova posizione (x, y) della finestra, o None se non tocca nessun bordo.

    frame: geometria della finestra con la cornice; area: area di lavoro dello
    schermo. Come l'originale: prima destra poi sinistra, prima alto poi basso
    (il secondo controllo vince); il basso non sale oltre il bordo alto.
    """
    percent = max(0, min(DOCK_MAX_PERCENT, percent))
    border_w = round(area.width() * percent / 100)
    border_h = round(area.height() * percent / 100)
    x, y = frame.x() - area.x(), frame.y() - area.y()
    w, h = frame.width(), frame.height()
    docked = False
    if x > area.width() - w - border_w:             # destra
        x = area.width() - w
        docked = True
    if x < border_w:                                # sinistra
        x = 0
        docked = True
    if y < border_h:                                # alto
        y = 0
        docked = True
    if y > area.height() - h - border_h:            # basso
        y = max(0, area.height() - h)
        docked = True
    if not docked:
        return None
    return x + area.x(), y + area.y()


# ----------------------------------------------------------------------
# frmSplashScreen
# ----------------------------------------------------------------------
class SplashScreen(QWidget):
    """frmSplashScreen: appare e scompare sfumando.

    In un pack mostra la sua icona, senza pack quella di py-PortaPack; l'icona
    scelta dall'utente per la tray (TrayIconPath) qui non conta."""

    def __init__(self, pack_name: str = ''):
        super().__init__(None, Qt.WindowType.SplashScreen | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint)
        self.setObjectName('frmSplashScreen')
        self.setFixedSize(*SPLASH_SIZE)
        self.setAutoFillBackground(True)
        grid = QGridLayout(self)
        grid.setColumnStretch(0, 324)
        grid.setColumnStretch(1, 133)
        grid.setRowStretch(0, 268)
        grid.setRowStretch(1, 47)
        icon = QLabel()
        icon.setPixmap(app_icon(pack_name).pixmap(192, 192))
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        grid.addWidget(icon, 0, 0)
        title = QLabel(APP_NAME, objectName='ApplicationTitle')
        title.setFont(QFont('Microsoft Sans Serif', 18))
        title.setAlignment(Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignLeft)
        grid.addWidget(title, 0, 1)
        details = QVBoxLayout()
        small = QFont('Microsoft Sans Serif', 9)
        for name, text in (('Version', f'Version {VERSION}'),
                           ('Copyright', '© 2026 Daniele Lolli (UncleDan) feat. Claude Code')):
            label = QLabel(text, objectName=name)
            label.setFont(small)
            details.addWidget(label)
        grid.addLayout(details, 1, 0, 1, 2)
        self.setWindowOpacity(0.0)
        self._fade_in = QTimer(self, interval=1)
        self._fade_in.timeout.connect(self._step_in)
        self._fade_out = QTimer(self, interval=FADE_OUT_MS)
        self._fade_out.timeout.connect(self._step_out)

    def start(self) -> None:
        """Show con Timer1 attivo."""
        self.show()
        self._fade_in.start()

    def _step_in(self) -> None:
        value = min(1.0, self.windowOpacity() + FADE_STEP)
        self.setWindowOpacity(value)
        if value >= 1.0:
            self._fade_in.stop()

    def close_fading(self) -> None:
        """CloseFading."""
        self._fade_in.stop()
        self._fade_out.start()

    def _step_out(self) -> None:
        value = self.windowOpacity() - FADE_STEP
        if value > 0:
            self.setWindowOpacity(value)
            return
        self._fade_out.stop()
        self.close()
        self.deleteLater()


# ----------------------------------------------------------------------
# frmFirstChoice
# ----------------------------------------------------------------------
class FirstChoiceDialog(QDialog):
    """frmFirstChoice: sceglie il modello del menu per lingua."""

    def __init__(self, templates: dict[str, str], parent=None):
        super().__init__(parent)
        self.setObjectName('frmFirstChoice')
        self.setWindowTitle(' First Install Choice')
        self.setWindowIcon(app_icon())
        self._codes = sorted(templates, key=lambda c: os.path.basename(templates[c]).lower())
        box = QVBoxLayout(self)
        box.addWidget(QLabel('Select the menù language file...', objectName='Label1'))
        self.lsb_menu_files = QListWidget(objectName='lsbMenuFiles')
        self.lsb_menu_files.addItems([os.path.basename(templates[c]) for c in self._codes])
        if self._codes:
            self.lsb_menu_files.setCurrentRow(0)
        self.lsb_menu_files.itemDoubleClicked.connect(lambda _i: self.accept())
        box.addWidget(self.lsb_menu_files)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel
                                   | QDialogButtonBox.StandardButton.Ok)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        box.addWidget(buttons)
        self.resize(248, 225)

    def selected_code(self) -> str | None:
        row = self.lsb_menu_files.currentRow()
        return self._codes[row] if 0 <= row < len(self._codes) else None


# ----------------------------------------------------------------------
# Traduzioni di Qt (pulsanti Si'/No, OK/Annulla, finestre di sistema)
# ----------------------------------------------------------------------
_translators: list[QTranslator] = []


def install_qt_translator(app, culture: str) -> bool:
    """Testi standard di Qt nella lingua del menu (qtbase_<xx>.qm di PySide6).

    L'originale usava i testi di Windows nella lingua del sistema; qui
    seguono la lingua scelta nel menu.
    """
    for old in _translators:
        app.removeTranslator(old)
    _translators.clear()
    QLocale.setDefault(QLocale(culture))
    folder = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
    translator = QTranslator(app)
    if not translator.load(f'qtbase_{culture}', folder):
        return False
    app.installTranslator(translator)
    _translators.append(translator)
    return True


def choose_template(templates: dict[str, str]) -> str | None:
    """Per build_context: None se non ci sono modelli o con Annulla."""
    if not templates:                   # frmFirstChoice_Load: nessun file, si chiude
        return None
    dialog = FirstChoiceDialog(templates)
    if dialog.exec() != QDialog.DialogCode.Accepted:
        return None
    return dialog.selected_code()
