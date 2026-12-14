# -*- coding: utf-8 -*-
# ------------------------------------------------------------------------------
#
#              py-PortaPack - lettura delle icone dagli eseguibili
#
# ------------------------------------------------------------------------------
#
#  Parte di py-PortaPack, clone Python del winPenPack Net Menu 2.9.71.2372.
#  Clone Python (c) 2026 Daniele Lolli (UncleDan) feat. Claude Code, modifiche dal dicembre 2026.
#  Licenza GNU General Public License v3 o successiva: vedi il file LICENSE o
#  https://www.gnu.org/licenses/.
#
#  Stessa tecnica di py_iconextract.py di py-Launch (stessi autori, riscritto
#  qui per il menu): le risorse RT_GROUP_ICON/RT_ICON dell'exe vengono
#  rimesse insieme in un file .ico completo, con tutte le dimensioni.
#
#  L'originale (Utility/IconExtractor.vb) salvava solo l'icona piccola che
#  Windows mostra per il file (SHGetFileInfo, 16x16): qui l'icona e' la
#  stessa (il primo gruppo, nell'ordine di Esplora risorse), ma con tutte le
#  dimensioni, cosi' resta nitida anche con lo schermo ingrandito.
#
#  Solo libreria standard (ctypes).
#
# ------------------------------------------------------------------------------
"""Icone dagli eseguibili (RT_GROUP_ICON) e file .ico fatti di immagini PNG."""

from __future__ import annotations

import ctypes
import struct
from ctypes import wintypes as wt

RT_ICON = 3
RT_GROUP_ICON = 14
LOAD_LIBRARY_AS_DATAFILE = 0x00000002
LOAD_LIBRARY_AS_IMAGE_RESOURCE = 0x00000020

_k32 = None
ENUMRESNAMEPROCW = ctypes.WINFUNCTYPE(wt.BOOL, wt.HMODULE, ctypes.c_void_p, ctypes.c_void_p,
                                      ctypes.c_void_p)


def _api():
    global _k32
    if _k32 is None:
        k = ctypes.WinDLL('kernel32', use_last_error=True)
        k.LoadLibraryExW.argtypes = [wt.LPCWSTR, wt.HANDLE, wt.DWORD]
        k.LoadLibraryExW.restype = wt.HMODULE
        k.FreeLibrary.argtypes = [wt.HMODULE]
        k.FindResourceW.argtypes = [wt.HMODULE, ctypes.c_void_p, ctypes.c_void_p]
        k.FindResourceW.restype = ctypes.c_void_p
        k.LoadResource.argtypes = [wt.HMODULE, ctypes.c_void_p]
        k.LoadResource.restype = ctypes.c_void_p
        k.LockResource.argtypes = [ctypes.c_void_p]
        k.LockResource.restype = ctypes.c_void_p
        k.SizeofResource.argtypes = [wt.HMODULE, ctypes.c_void_p]
        k.SizeofResource.restype = wt.DWORD
        k.EnumResourceNamesW.argtypes = [wt.HMODULE, ctypes.c_void_p, ENUMRESNAMEPROCW,
                                         ctypes.c_void_p]
        _k32 = k
    return _k32


def _read_resource(hmod, name, rtype: int) -> bytes | None:
    k = _api()
    res = k.FindResourceW(hmod, name, ctypes.c_void_p(rtype))
    if not res:
        return None
    size = k.SizeofResource(hmod, res)
    handle = k.LoadResource(hmod, res)
    ptr = k.LockResource(handle) if handle else None
    if not ptr or not size:
        return None
    return ctypes.string_at(ptr, size)


def _first_group_name(hmod):
    """Nome del primo RT_GROUP_ICON (intero o stringa), come lo usa Windows."""
    found = []

    def callback(_h, _type, name, _param):
        value = name or 0
        if value >> 16:                 # nome stringa: copiarlo prima che sparisca
            found.append(ctypes.c_wchar_p(ctypes.wstring_at(value)))
        else:
            found.append(ctypes.c_void_p(value))
        return False                    # basta il primo

    _api().EnumResourceNamesW(hmod, ctypes.c_void_p(RT_GROUP_ICON), ENUMRESNAMEPROCW(callback),
                              None)
    return found[0] if found else None


def build_ico(group: bytes, get_icon) -> bytes | None:
    """Ricompone un .ico da un GRPICONDIR e dalle sue immagini RT_ICON."""
    if len(group) < 6:
        return None
    _reserved, rtype, count = struct.unpack_from('<HHH', group, 0)
    images = []
    for i in range(count):
        off = 6 + i * 14
        if off + 14 > len(group):
            break
        w, h, colors, res, planes, bits, _size, icon_id = struct.unpack_from('<BBBBHHIH',
                                                                             group, off)
        data = get_icon(icon_id)
        if data:
            images.append((w, h, colors, res, planes, bits, data))
    if not images:
        return None
    out = [struct.pack('<HHH', 0, rtype or 1, len(images))]
    offset = 6 + 16 * len(images)
    for w, h, colors, res, planes, bits, data in images:
        out.append(struct.pack('<BBBBHHII', w, h, colors, res, planes, bits, len(data), offset))
        offset += len(data)
    out.extend(img[-1] for img in images)
    return b''.join(out)


def exe_icon(path: str) -> bytes | None:
    """Il file .ico dell'icona che Windows mostra per l'eseguibile, o None."""
    k = _api()
    hmod = k.LoadLibraryExW(path, None,
                            LOAD_LIBRARY_AS_DATAFILE | LOAD_LIBRARY_AS_IMAGE_RESOURCE)
    if not hmod:
        return None
    try:
        name = _first_group_name(hmod)
        if name is None:
            return None
        group = _read_resource(hmod, name, RT_GROUP_ICON)
        return build_ico(group or b'',
                         lambda i: _read_resource(hmod, ctypes.c_void_p(i), RT_ICON))
    finally:
        k.FreeLibrary(hmod)


def ico_from_pngs(images: list[tuple[int, int, bytes]]) -> bytes:
    """File .ico con immagini PNG (formato accettato da Windows Vista in poi).

    images: (larghezza, altezza, byte PNG); 256 si scrive 0 come vuole il formato.
    """
    out = [struct.pack('<HHH', 0, 1, len(images))]
    offset = 6 + 16 * len(images)
    for w, h, data in images:
        out.append(struct.pack('<BBBBHHII', w % 256, h % 256, 0, 0, 1, 32, len(data), offset))
        offset += len(data)
    out.extend(data for _w, _h, data in images)
    return b''.join(out)
