# -*- coding: utf-8 -*-
# ------------------------------------------------------------------------------
#
#                     py-PortaPack - testi nelle varie lingue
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
#  Deriva da App/Utility/ResourceManagerLite.vb e App/Controller/CultureController.vb.
#  I testi stanno in Lang\winPenPack.<xx>.ini (o py-PortaPack.<xx>.ini):
#    [<form>]            <controllo>.Text / .ToolTipText / .HeaderText,
#                        $<form>.Text per il titolo della finestra;
#    [Global.Resources]  messaggi (MSG_*), descrizioni (DES_*), liste (LST_*).
#  "\§" nei messaggi vale "a capo" (Message.ExpandCtrlChars).
#  La lingua e' [Globalization] Culture se Automatic=No, altrimenti quella
#  dell'interfaccia di Windows.
#
#  Differenze volute:
#   - se il file della lingua non c'e' nella cartella Lang\ si usano i file
#     originali inclusi nel pacchetto (py_portapack/lang), poi l'inglese;
#   - rebranding: nei testi mostrati "winPenPack" diventa "py-PortaPack" e
#     "wPP Launcher" diventa "py-PortaPack", tranne indirizzi e crediti.
#
# ------------------------------------------------------------------------------
"""Language: testi dell'interfaccia letti dai file INI della lingua."""

from __future__ import annotations

import os
import re

from .model.inifile import IniFile
from .model.options import Options, ui_language
from .model.paths import Layout

APP_NAME = 'py-PortaPack'
GLOBAL = 'Global.Resources'
BUNDLED_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'lang')

# Testi da non toccare con il rebranding (indirizzi e crediti dell'originale).
_KEEP = ('URL_', 'lnkWppSite.', 'lblDeveloperCredits.', 'lblOfPayPal.')


_WPP_LAUNCHER = re.compile(r'wPP launcher', re.IGNORECASE)


def rebrand(text: str) -> str:
    """"wPP Launcher" (anche "wPP launcher") e "winPenPack" diventano py-PortaPack."""
    return _WPP_LAUNCHER.sub(APP_NAME, text).replace('winPenPack', APP_NAME)


def expand_ctrl_chars(text: str) -> str:
    """Message.ExpandCtrlChars."""
    return text.replace('\\§', '\n')


def current_culture(options: Options | None) -> str:
    """CultureController.GetCurrentCulture."""
    if options is not None and not options.automatic_culture:
        return (options.culture or 'en').split('-')[0].lower()
    return ui_language()


def bundled_file(culture: str) -> str:
    return os.path.join(BUNDLED_DIR, f'py-PortaPack.{culture}.ini')


def language_file(layout: Layout | None, culture: str) -> str:
    """File della lingua da usare: Lang\\ della suite, poi quelli inclusi, poi l'inglese."""
    if layout is not None:
        own = layout.language_file(culture)
        if os.path.isfile(own):
            return own
    for c in (culture, 'en'):
        if os.path.isfile(bundled_file(c)):
            return bundled_file(c)
    return ''


class Language:
    """Testi di una lingua; senza file restituisce i valori predefiniti."""

    def __init__(self, file_name: str = '', culture: str = 'en'):
        self.file_name = file_name
        self.culture = culture
        self._ini = IniFile(file_name) if file_name else None
        self._cache: dict[tuple[str, str], str | None] = {}

    @classmethod
    def for_layout(cls, layout: Layout | None, options: Options | None) -> Language:
        culture = current_culture(options)
        return cls(language_file(layout, culture), culture)

    def _raw(self, section: str, key: str) -> str | None:
        ck = (section, key)
        if ck not in self._cache:
            value = None
            if self._ini is not None and os.path.isfile(self.file_name):
                if key in self._keys(section):
                    value = self._ini.key(section, key, '')
            self._cache[ck] = value
        return self._cache[ck]

    def _keys(self, section: str) -> set[str]:
        ck = ('\0keys', section)
        if ck not in self._cache:
            self._cache[ck] = set(self._ini.get_keys(section)) if self._ini else set()
        return self._cache[ck]          # type: ignore[return-value]

    def _show(self, key: str, value: str) -> str:
        return value if key.startswith(_KEEP) else rebrand(value)

    def text(self, form: str, control: str, default: str = '', prop: str = 'Text') -> str:
        """Proprieta' di un controllo (ManageResource)."""
        key = f'{control}.{prop}'
        value = self._raw(form, key)
        return default if value is None else self._show(key, value)

    def title(self, form: str, default: str = '') -> str:
        """$<form>.Text: titolo della finestra."""
        return self.text(form, '$' + form, default)

    def string(self, name: str, default: str = '') -> str:
        """ResourceManagerLite.GetString: testo di [Global.Resources]."""
        value = self._raw(GLOBAL, name)
        return default if value is None else self._show(name, value)

    def message(self, name: str, default: str, *args) -> str:
        """Messaggio con argomenti {0}, {1}... e a capo "\\§" espansi."""
        text = self.string(name, default)
        try:
            text = text.format(*args)
        except (IndexError, KeyError, ValueError):
            pass
        return expand_ctrl_chars(text)

    def list(self, name: str, default: str) -> list[str]:
        """Liste separate da ";" (LST_*)."""
        return self.string(name, default).split(';')


def lang_dir_files(layout: Layout) -> list[str]:
    """Codici delle lingue disponibili (Lang\\ della suite piu' quelle incluse)."""
    codes = set()
    for folder in (layout.lang_dir, BUNDLED_DIR):
        try:
            names = os.listdir(folder)
        except OSError:
            continue
        for n in names:
            parts = n.split('.')
            if len(parts) == 3 and parts[2].lower() == 'ini' and len(parts[1]) == 2:
                codes.add(parts[1].lower())
    return sorted(codes)


__all__ = ['APP_NAME', 'Language', 'bundled_file', 'current_culture', 'expand_ctrl_chars',
           'language_file', 'lang_dir_files', 'rebrand']
