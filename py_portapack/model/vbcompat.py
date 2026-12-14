# -*- coding: utf-8 -*-
# ------------------------------------------------------------------------------
#
#        py-PortaPack - funzioni di compatibilita' con VB.NET / .NET 2.0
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
#  Piccole funzioni che riproducono il comportamento delle funzioni .NET usate
#  dall'originale (CInt, String.Trim, Path.GetExtension, Path.GetFullPath...),
#  cosi' il resto del modello puo' restare una traduzione riga per riga.
#
# ------------------------------------------------------------------------------
"""Equivalenti Python delle funzioni VB.NET/.NET usate dal modello dati."""

from __future__ import annotations

import ntpath
import re
import sys

# Caratteri che .NET 2.0 considera non validi in un percorso
# (Path.InvalidPathChars: virgolette, <, >, | e i caratteri di controllo).
_INVALID_PATH_CHARS = frozenset('"<>|' + ''.join(chr(c) for c in range(32)))

# Spazi rimossi da String.Trim() di .NET 2.0 (Char.IsWhiteSpace).
_NET_WHITESPACE = (
    '\t\n\x0b\x0c\r \x85\xa0\u1680\u180e\u2000\u2001\u2002\u2003\u2004'
    '\u2005\u2006\u2007\u2008\u2009\u200a\u200b\u2028\u2029\u3000\ufeff'
)


def net_trim(value: str) -> str:
    """String.Trim() di .NET 2.0."""
    return value.strip(_NET_WHITESPACE)


def vb_cint(value) -> int:
    """CInt(String) / CType(String, Enum) di VB.NET.

    Accetta interi, prefissi &H (esadecimale) e &O (ottale) e numeri decimali,
    arrotondati come Math.Round (arrotondamento bancario, "al pari").
    Una stringa vuota o non numerica solleva ValueError, come
    l'InvalidCastException dell'originale; fuori dall'intervallo a 32 bit
    solleva OverflowError (OverflowException).

    Differenza nota: l'originale interpreta i decimali con la cultura corrente
    (in italiano "1,5" e' 1.5); qui il separatore decimale e' sempre il punto.
    Nei file del menu e nell'INI i valori sono sempre interi, quindi la
    differenza non si vede.
    """
    if isinstance(value, bool):
        return -1 if value else 0           # CInt(True) = -1 in VB
    if isinstance(value, int):
        number = value
    else:
        text = net_trim(str(value))
        low = text.lower()
        try:
            if low.startswith('&h'):
                number = int(text[2:], 16)
                if number > 0x7FFFFFFF:      # &HFFFFFFFF = -1 in VB
                    number -= 0x100000000
            elif low.startswith('&o'):
                number = int(text[2:], 8)
                if number > 0x7FFFFFFF:
                    number -= 0x100000000
            else:
                try:
                    number = int(text)
                except ValueError:
                    number = round(float(text))   # round() e' bancario
        except (ValueError, OverflowError):
            raise ValueError(f'Conversion from string "{value}" to type '
                             f"'Integer' is not valid.") from None
    if not -0x80000000 <= number <= 0x7FFFFFFF:
        raise OverflowError('Arithmetic operation resulted in an overflow.')
    return number


def is_valid_uri(uri: str) -> bool:
    """Utility.Validation.IsValidUri (Validation.vb)."""
    uri = (uri or '').lower()
    return uri.startswith('http://') or uri.startswith('https://') or uri.startswith('www.')


_VALID_PATH_RE = re.compile(r'^(([a-zA-Z]\:)|(\\))(\\{1}|((\\{1})[^\\]([^/:*?<>"|]*))+)$')


def is_valid_path(path: str) -> bool:
    """Utility.Validation.IsValidPath: percorso assoluto con caratteri validi."""
    return bool(_VALID_PATH_RE.match(path or ''))


def check_path_chars(path: str) -> None:
    """Solleva ValueError come .NET 2.0 se il percorso ha caratteri non validi."""
    if any(c in _INVALID_PATH_CHARS for c in path):
        raise ValueError('Illegal characters in path.')


def net_get_extension(path: str) -> str:
    """Path.GetExtension di .NET 2.0.

    Diversa da os.path.splitext: ".bashrc" ha estensione ".bashrc" e un
    punto finale ("nome.") da' estensione vuota.
    """
    check_path_chars(path)
    i = len(path) - 1
    while i >= 0:
        c = path[i]
        if c == '.':
            return path[i:] if i != len(path) - 1 else ''
        if c in '\\/:':
            break
        i -= 1
    return ''


def net_change_extension(path: str, extension: str) -> str:
    """Path.ChangeExtension di .NET 2.0 (extension con il punto, es. '.bak')."""
    check_path_chars(path)
    s = path
    i = len(path) - 1
    while i >= 0:
        c = path[i]
        if c == '.':
            s = path[:i]
            break
        if c in '\\/:':
            break
        i -= 1
    if extension:
        if not extension.startswith('.'):
            s += '.'
        s += extension
    return s


def net_is_path_rooted(path: str) -> bool:
    """Path.IsPathRooted di .NET 2.0."""
    check_path_chars(path)
    return (len(path) >= 1 and path[0] in '\\/') or (len(path) >= 2 and path[1] == ':')


def net_get_path_root(path: str) -> str:
    """Path.GetPathRoot di .NET 2.0 (per i casi usati: 'C:\\...' e UNC)."""
    check_path_chars(path)
    drive, rest = ntpath.splitdrive(path)
    if drive.startswith('\\\\') or drive.startswith('//'):
        return drive + (rest[:1] if rest[:1] in ('\\', '/') else '')
    if drive:
        return drive + ('\\' if rest[:1] in ('\\', '/') else '')
    return '\\' if path[:1] in ('\\', '/') else ''


def net_get_full_path(path: str) -> str:
    """Path.GetFullPath di .NET 2.0 per un percorso gia' assoluto.

    Su Windows usa GetFullPathNameW, come .NET; altrove ntpath.normpath
    (solo per poter eseguire i test su altri sistemi).
    """
    check_path_chars(path)
    if not path:
        raise ValueError('The path is not of a legal form.')
    if sys.platform == 'win32':
        # Non ntpath.abspath, che normalizza prima e toglie la "\" finale
        # ("C:\Pack\./" deve diventare "C:\Pack\", come in .NET).
        import ctypes
        get_full = ctypes.windll.kernel32.GetFullPathNameW
        get_full.argtypes = [ctypes.c_wchar_p, ctypes.c_ulong, ctypes.c_wchar_p,
                             ctypes.c_void_p]
        get_full.restype = ctypes.c_ulong
        size = get_full(path, 0, None, None)
        if size:
            buf = ctypes.create_unicode_buffer(size)
            if get_full(path, size, buf, None):
                return buf.value
        return ntpath.abspath(path)
    full = ntpath.normpath(path)
    if path.endswith(('\\', '/')) and not full.endswith('\\'):
        full += '\\'
    return full


def net_path_combine(path1: str, path2: str) -> str:
    """Path.Combine di .NET 2.0."""
    if not path2:
        return path1
    if not path1 or net_is_path_rooted(path2):
        return path2
    if path1[-1] in '\\/:':
        return path1 + path2
    return path1 + '\\' + path2
