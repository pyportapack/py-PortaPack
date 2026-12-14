# -*- coding: utf-8 -*-
# ------------------------------------------------------------------------------
#
#                 py-PortaPack - lettura e scrittura dei file INI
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
#  Deriva da App/Utility/IniFile.vb. Come l'originale (e come py-Launch)
#  usa le funzioni di Windows GetPrivateProfileStringW e
#  WritePrivateProfileStringW, quindi il file risultante e' identico byte per
#  byte: stessa codifica (ANSI se il file non ha BOM), stesso ordine di
#  sezioni e chiavi, stesse righe "chiave=valore" senza spazi, virgolette
#  esterne tolte in lettura.
#
# ------------------------------------------------------------------------------
"""Utility.IniFile (IniFile.vb) sopra le API di Windows."""

from __future__ import annotations

import ctypes
import datetime
import sys

from .vbcompat import vb_cint

if sys.platform == 'win32':
    import ctypes.wintypes as wt
    _k32 = ctypes.WinDLL('kernel32', use_last_error=True)
    _k32.GetPrivateProfileStringW.argtypes = [wt.LPCWSTR, wt.LPCWSTR, wt.LPCWSTR,
                                              wt.LPWSTR, wt.DWORD, wt.LPCWSTR]
    _k32.GetPrivateProfileStringW.restype = wt.DWORD
    _k32.WritePrivateProfileStringW.argtypes = [wt.LPCWSTR, wt.LPCWSTR, wt.LPCWSTR,
                                                wt.LPCWSTR]
    _k32.WritePrivateProfileStringW.restype = wt.BOOL
else:                                   # pragma: no cover - solo Windows
    _k32 = None

# IniFile.GetKey: buffer di 255 caratteri. FEDELTA': i valori piu' lunghi di
# 254 caratteri vengono troncati, come nell'originale.
GET_KEY_BUFFER = 255
# IniFile.GetKeys: buffer di 20000 caratteri per l'elenco delle chiavi.
GET_KEYS_BUFFER = 20000

# Date.MinValue di .NET.
DATE_MIN = datetime.datetime(1, 1, 1)


def _api():
    if _k32 is None:                    # pragma: no cover - solo Windows
        raise OSError('py-PortaPack richiede Windows (GetPrivateProfileString)')
    return _k32


class IniFile:
    """Utility.IniFile: accesso a un file INI per sezione ("Application") e chiave."""

    def __init__(self, file_name: str):
        self.file_name = file_name

    # --- primitive --------------------------------------------------------
    def get_key(self, section: str, key: str, default: str = '') -> str:
        """IniFile.GetKey (privata nell'originale)."""
        buf = ctypes.create_unicode_buffer(GET_KEY_BUFFER)
        n = _api().GetPrivateProfileStringW(section, key, default, buf, GET_KEY_BUFFER,
                                            self.file_name)
        return buf.value[:n]

    def set_key(self, section: str, key: str, value: str) -> None:
        """IniFile.SetKey. Non segnala errori, come l'originale."""
        _api().WritePrivateProfileStringW(section, key, value, self.file_name)

    def remove_key(self, section: str, key: str) -> None:
        """IniFile.RemoveKey."""
        _api().WritePrivateProfileStringW(section, key, None, self.file_name)

    def remove_section(self, section: str) -> None:
        """IniFile.RemoveApplication."""
        _api().WritePrivateProfileStringW(section, None, None, self.file_name)

    def get_keys(self, section: str) -> list[str]:
        """IniFile.GetKeys: nomi delle chiavi di una sezione, in ordine di file."""
        buf = ctypes.create_unicode_buffer(GET_KEYS_BUFFER)
        n = _api().GetPrivateProfileStringW(section, None, '', buf, GET_KEYS_BUFFER,
                                            self.file_name)
        raw = ctypes.wstring_at(ctypes.addressof(buf), n)
        return [k for k in raw.split('\0') if k != '']

    # --- stringhe ---------------------------------------------------------
    def key(self, section: str, key: str, default: str = '') -> str:
        """Key(sApplication, sKey[, sDefault])."""
        return self.get_key(section, key, default)

    def key_ex(self, section: str, key: str, default: str) -> str:
        """KeyEx: se la chiave manca la scrive con il valore predefinito."""
        incredible = '§*§*§*§*'   # INCREDIBLE_VALUE
        value = self.get_key(section, key, incredible)
        if value == incredible:
            self.set_key(section, key, default)
            value = default
        return value

    # --- interi -----------------------------------------------------------
    def key_int(self, section: str, key: str, default: int | None = None) -> int:
        """KeyInt: CInt del valore; solleva ValueError se non e' un numero."""
        if default is None:
            return vb_cint(self.get_key(section, key))
        return vb_cint(self.get_key(section, key, str(default)))

    def set_key_int(self, section: str, key: str, value: int) -> None:
        self.set_key(section, key, str(int(value)))

    # --- booleani ("Yes"/"No") -------------------------------------------
    def key_bool(self, section: str, key: str, default: bool | None = None) -> bool:
        """KeyBool: vero solo se il valore e' "yes" (maiuscole indifferenti)."""
        if default is None:
            return self.get_key(section, key).lower() == 'yes'
        return self.get_key(section, key, 'Yes' if default else 'No').lower() == 'yes'

    def set_key_bool(self, section: str, key: str, value: bool) -> None:
        self.set_key(section, key, 'Yes' if value else 'No')

    # --- date ("yyyy,MM,dd,HH,mm,ss") -------------------------------------
    @staticmethod
    def format_date(value: datetime.datetime) -> str:
        return (f'{value.year:04d},{value.month:02d},{value.day:02d},'
                f'{value.hour:02d},{value.minute:02d},{value.second:02d}')

    @staticmethod
    def _parse_date(text: str) -> datetime.datetime:
        try:
            parts = [vb_cint(p) for p in text.split(',')]
            return datetime.datetime(*parts[:6])
        except (ValueError, OverflowError, TypeError):
            return DATE_MIN                 # New Date()

    def key_date(self, section: str, key: str,
                 default: datetime.datetime | None = None) -> datetime.datetime:
        """KeyDate; un valore non valido diventa Date.MinValue."""
        if default is None:
            return self._parse_date(self.get_key(section, key))
        return self._parse_date(self.get_key(section, key, self.format_date(default)))

    def set_key_date(self, section: str, key: str, value: datetime.datetime) -> None:
        self.set_key(section, key, self.format_date(value))
