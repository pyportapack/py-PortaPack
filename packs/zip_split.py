# -*- coding: utf-8 -*-
# Parte di py-PortaPack (GPL v3 o successiva): zip divisi in volumi.
"""Zip divisi in volumi (formato Info-ZIP / WinZip: nome.z01, nome.z02, ...,
nome.zip), per caricare i pack dove c'e' un limite alla dimensione dei file,
come il caricamento web di SourceForge (476,8 MiB).

Si aprono con 7-Zip, WinRAR o WinZip tenendo tutti i volumi nella stessa
cartella e aprendo il .zip; Esplora file di Windows non li apre.

Regole del formato (APPNOTE 8.5): il primo volume inizia con la firma
50 4B 07 08; intestazioni locali, voci della directory centrale e record
finale non vengono spezzati tra volumi (i dati compressi si'); nella
directory centrale ogni voce porta il numero del volume e lo scostamento,
relativo a quel volume, della propria intestazione locale; il record finale
sta tutto nell'ultimo volume. Oltre 65535 voci prima del record finale ci sono
quelli zip64 (4.3.14 e 4.3.15); i singoli file restano sotto i 4 GiB.
"""
from __future__ import annotations

import glob
import os
import struct
import tempfile
import zipfile
import zlib

# Limite del caricamento web di SourceForge: 476,8 MiB (500.000.000 byte).
DEFAULT_VOLUME_SIZE = 475 * 1024 * 1024
SPAN_SIG = b'PK\x07\x08'
LOCAL_SIG = b'PK\x03\x04'
CENTRAL_SIG = b'PK\x01\x02'
END_SIG = b'PK\x05\x06'
LOCAL_FMT = '<4s2B4HL2L2H'              # 30 byte
CENTRAL_FMT = '<4s4B4HL2L5H2L'          # 46 byte
END_FMT = '<4s4H2LH'                    # 22 byte
END64_SIG = b'PK\x06\x06'
LOC64_SIG = b'PK\x06\x07'
END64_FMT = '<4sQ2H2L4Q'                # 56 byte
LOC64_FMT = '<4sLQL'                    # 20 byte
CHUNK = 8 << 20


class SplitError(Exception):
    """Zip diviso non creabile o non valido."""


def volume_names(base: str, count: int) -> list[str]:
    """Nomi dei volumi di base (senza .zip): .z01 ... e per ultimo .zip."""
    return [f'{base}.z{i:02d}' for i in range(1, count)] + [base + '.zip']


def remove_volumes(base: str) -> None:
    """Toglie i volumi di una divisione precedente (base.z?? e base.zip)."""
    for path in glob.glob(glob.escape(base) + '.z[0-9][0-9]') + [base + '.zip']:
        if os.path.isfile(path):
            os.remove(path)


class _Volumes:
    """Scrive un flusso unico su volumi di al massimo `limit` byte."""

    def __init__(self, base: str, limit: int):
        if limit < 64 * 1024:
            raise SplitError(f'volume troppo piccolo: {limit} byte')
        self.base, self.limit = base, limit
        self.disk, self.pos, self.f = -1, 0, None
        self._next()
        self.write(SPAN_SIG)

    def _path(self, disk: int) -> str:
        return f'{self.base}.z{disk + 1:02d}'

    def _next(self) -> None:
        if self.f:
            self.f.close()
        self.disk += 1
        if self.disk >= 99:
            raise SplitError('piu\' di 99 volumi: aumenta la dimensione')
        self.f = open(self._path(self.disk), 'wb')
        self.pos = 0

    def keep_together(self, size: int) -> None:
        """Il prossimo blocco di `size` byte non va spezzato tra volumi."""
        if size > self.limit:
            raise SplitError(f'blocco di {size} byte piu\' grande del volume')
        if self.pos + size > self.limit:
            self._next()

    def write(self, data: bytes) -> None:
        view = memoryview(data)
        while view:
            room = self.limit - self.pos
            if not room:
                self._next()
                continue
            chunk = view[:room]
            self.f.write(chunk)
            self.pos += len(chunk)
            view = view[len(chunk):]

    def close(self) -> list[str]:
        """Chiude; l'ultimo volume prende il nome .zip."""
        self.f.close()
        os.replace(self._path(self.disk), self.base + '.zip')
        return volume_names(self.base, self.disk + 1)


def _encoded_name(zi: zipfile.ZipInfo) -> bytes:
    return zi.orig_filename.encode('utf-8' if zi.flag_bits & 0x800 else 'cp437')


def _strip_zip64(extra: bytes) -> bytes:
    out, i = b'', 0
    while i + 4 <= len(extra):
        hid, ln = struct.unpack('<HH', extra[i:i + 4])
        if hid != 0x0001:
            out += extra[i:i + 4 + ln]
        i += 4 + ln
    return out


def _dos_time(zi: zipfile.ZipInfo) -> tuple[int, int]:
    y, mo, d, h, mi, s = zi.date_time
    return h << 11 | mi << 5 | s // 2, (y - 1980) << 9 | mo << 5 | d


class _Writer:
    """Archivio diviso: voci aggiunte una alla volta, poi close()."""

    def __init__(self, base: str, limit: int):
        self.vol = _Volumes(base, limit)
        self.central: list[bytes] = []

    def add(self, zi: zipfile.ZipInfo, local_header: bytes, data_chunks) -> None:
        if zi.compress_size > 0xFFFFFFFF or zi.file_size > 0xFFFFFFFF:
            raise SplitError(f'{zi.filename}: file troppo grande (servirebbe zip64)')
        self.vol.keep_together(len(local_header))
        disk, offset = self.vol.disk, self.vol.pos
        self.vol.write(local_header)
        written = 0
        for chunk in data_chunks:
            self.vol.write(chunk)
            written += len(chunk)
        if written != zi.compress_size:
            raise SplitError(f'{zi.filename}: dati troncati')
        name, extra = _encoded_name(zi), _strip_zip64(zi.extra)
        dostime, dosdate = _dos_time(zi)
        self.central.append(struct.pack(
            CENTRAL_FMT, CENTRAL_SIG, zi.create_version, zi.create_system,
            zi.extract_version, zi.reserved, zi.flag_bits, zi.compress_type,
            dostime, dosdate, zi.CRC, zi.compress_size, zi.file_size,
            len(name), len(extra), len(zi.comment), disk, zi.internal_attr,
            zi.external_attr, offset) + name + extra + zi.comment)

    def close(self) -> list[str]:
        vol = self.vol
        if self.central:
            vol.keep_together(len(self.central[0]))
        cd_disk, cd_offset, cd_size, on_disk = vol.disk, vol.pos, 0, 0
        for rec in self.central:
            vol.keep_together(len(rec))
            if vol.pos == 0:
                on_disk = 0
            vol.write(rec)
            cd_size += len(rec)
            on_disk += 1
        total = len(self.central)
        zip64 = total >= 0xFFFF
        size64 = struct.calcsize(END64_FMT)
        vol.keep_together(struct.calcsize(END_FMT)
                          + (size64 + struct.calcsize(LOC64_FMT) if zip64 else 0))
        if vol.pos == 0:
            on_disk = 0
        if zip64:
            offset64 = vol.pos
            vol.write(struct.pack(END64_FMT, END64_SIG, size64 - 12, 45, 45, vol.disk, cd_disk,
                                  on_disk, total, cd_size, cd_offset))
            vol.write(struct.pack(LOC64_FMT, LOC64_SIG, vol.disk, offset64, vol.disk + 1))
        vol.write(struct.pack(END_FMT, END_SIG, vol.disk, cd_disk, min(on_disk, 0xFFFF),
                              min(total, 0xFFFF), cd_size, cd_offset, 0))
        return vol.close()


def split_zip(src: str, base: str, limit: int = DEFAULT_VOLUME_SIZE) -> list[str]:
    """Divide uno zip esistente in volumi copiando i dati compressi come sono
    (niente ricompressione). base: percorso dei volumi senza .zip."""
    remove_volumes(base)
    writer = _Writer(base, limit)
    with zipfile.ZipFile(src) as zf, open(src, 'rb') as raw:
        for zi in zf.infolist():
            if zi.flag_bits & 0x08:
                raise SplitError(f'{zi.filename}: data descriptor non gestito')
            raw.seek(zi.header_offset)
            head = raw.read(30)
            if head[:4] != LOCAL_SIG:
                raise SplitError(f'{zi.filename}: intestazione locale non valida')
            n, m = struct.unpack('<HH', head[26:30])
            head += raw.read(n + m)

            def chunks(left=zi.compress_size):
                while left:
                    buf = raw.read(min(left, CHUNK))
                    if not buf:
                        raise SplitError(f'{zi.filename}: dati troncati')
                    left -= len(buf)
                    yield buf
            writer.add(zi, head, chunks())
    return writer.close()


def write_split_zip(folder: str, root: str, base: str,
                    limit: int = DEFAULT_VOLUME_SIZE) -> list[str]:
    """Comprime `folder` direttamente in volumi, come ZipFile(ZIP_DEFLATED):
    nomi relativi a `root`, cartelle vuote come voci 'cartella/'. Ogni file
    passa da un file temporaneo per conoscere CRC e dimensione compressa
    prima di scrivere l'intestazione locale."""
    remove_volumes(base)
    writer = _Writer(base, limit)
    for current, dirs, files in os.walk(folder):
        dirs.sort()
        rel = os.path.relpath(current, root)
        if not dirs and not files:
            zi = zipfile.ZipInfo.from_file(current, rel + '/')
            zi.compress_type = zipfile.ZIP_STORED
            _add_data(writer, zi, None)
        for f in sorted(files):
            path = os.path.join(current, f)
            zi = zipfile.ZipInfo.from_file(path, os.path.join(rel, f))
            zi.compress_type = zipfile.ZIP_DEFLATED
            _add_data(writer, zi, path)
    return writer.close()


def _add_data(writer: _Writer, zi: zipfile.ZipInfo, path: str | None) -> None:
    zi.orig_filename = zi.filename          # con '/' come separatore
    try:
        zi.filename.encode('ascii')
    except UnicodeEncodeError:
        zi.flag_bits |= 0x800
    zi.create_version = zi.extract_version = zipfile.DEFAULT_VERSION
    with tempfile.TemporaryFile() as tmp:
        crc = size = 0
        if path is not None:
            comp = zlib.compressobj(zlib.Z_DEFAULT_COMPRESSION, zlib.DEFLATED, -15)
            with open(path, 'rb') as src:
                while buf := src.read(CHUNK):
                    crc = zlib.crc32(buf, crc)
                    size += len(buf)
                    tmp.write(comp.compress(buf))
            tmp.write(comp.flush())
        zi.CRC, zi.file_size, zi.compress_size = crc, size, tmp.tell()
        tmp.seek(0)
        name = _encoded_name(zi)
        dostime, dosdate = _dos_time(zi)
        header = struct.pack(LOCAL_FMT, LOCAL_SIG, zi.extract_version, zi.reserved,
                             zi.flag_bits, zi.compress_type, dostime, dosdate,
                             zi.CRC, zi.compress_size, zi.file_size, len(name), 0) + name
        writer.add(zi, header, iter(lambda: tmp.read(CHUNK), b''))


def verify_split(zip_path: str) -> int:
    """Legge tutti i volumi e controlla ogni voce (intestazioni e CRC).
    Restituisce il numero di voci; SplitError se qualcosa non torna."""
    base = zip_path[:-4]
    with open(zip_path, 'rb') as f:
        f.seek(0, os.SEEK_END)
        size = f.tell()
        f.seek(max(0, size - 22 - 0xFFFF))
        tail = f.read()
    pos = tail.rfind(END_SIG)
    if pos < 0:
        raise SplitError(f'{zip_path}: record finale non trovato')
    (_, last, cd_disk, _, total, cd_size, cd_offset, _) = struct.unpack(
        END_FMT, tail[pos:pos + 22])
    if total == 0xFFFF:
        loc = tail[pos - 20:pos] if pos >= 20 else b''
        if loc[:4] != LOC64_SIG:
            raise SplitError(f'{zip_path}: record zip64 non trovato')
        with open(zip_path, 'rb') as f:
            f.seek(struct.unpack(LOC64_FMT, loc)[2])
            rec = f.read(struct.calcsize(END64_FMT))
        if rec[:4] != END64_SIG:
            raise SplitError(f'{zip_path}: record zip64 non valido')
        total = struct.unpack(END64_FMT, rec)[7]
    names = volume_names(base, last + 1)
    missing = [n for n in names if not os.path.isfile(n)]
    if missing:
        raise SplitError('volumi mancanti: ' + ', '.join(os.path.basename(m) for m in missing))
    files = [open(n, 'rb') for n in names]
    try:
        if files[0].read(4) != SPAN_SIG:
            raise SplitError(f'{names[0]}: firma del primo volume mancante')

        def read(disk, offset, n):
            out = b''
            while len(out) < n:
                if disk > last:
                    raise SplitError('dati oltre l\'ultimo volume')
                files[disk].seek(offset)
                out += files[disk].read(n - len(out))
                if len(out) < n:
                    disk, offset = disk + 1, 0
                else:
                    offset += n
            return out, disk, files[disk].tell()

        cd, _, _ = read(cd_disk, cd_offset, cd_size)
        i = count = 0
        while i < len(cd):
            fields = struct.unpack(CENTRAL_FMT, cd[i:i + 46])
            if fields[0] != CENTRAL_SIG:
                raise SplitError('directory centrale non valida')
            (crc, csize, usize, n, m, k, disk, _, _, offset) = fields[9:19]
            method = fields[6]
            name = cd[i + 46:i + 46 + n]
            i += 46 + n + m + k
            head, d, o = read(disk, offset, 30)
            if head[:4] != LOCAL_SIG:
                raise SplitError(f'{name!r}: intestazione locale non valida')
            ln, lm = struct.unpack('<HH', head[26:30])
            _, d, o = read(d, o, ln + lm) if ln + lm else (b'', d, o)
            dec = zlib.decompressobj(-15) if method == zipfile.ZIP_DEFLATED else None
            got, check, left = 0, 0, csize
            while left:
                chunk, d, o = read(d, o, min(left, CHUNK))
                left -= len(chunk)
                data = dec.decompress(chunk) if dec else chunk
                check = zlib.crc32(data, check)
                got += len(data)
            if dec:
                data = dec.flush()
                check = zlib.crc32(data, check)
                got += len(data)
            if check != crc or got != usize:
                raise SplitError(f'{name!r}: CRC o dimensione errati')
            count += 1
        if count != total:
            raise SplitError(f'voci: {count} invece di {total}')
        return count
    finally:
        for f in files:
            f.close()
