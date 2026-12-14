# -*- coding: utf-8 -*-
# ------------------------------------------------------------------------------
#
#                    py-PortaPack - backup del menu all'avvio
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
#  Deriva da App/Controller/DataProviderOldXML.vb: MakeBackUp, MakeDailyBackup,
#  ClearBackUp. L'originale chiama MakeBackUp a ogni avvio, subito dopo aver
#  caricato il menu (frmMain_Load):
#   1. per ogni giorno passato che ha backup "<prefisso>aaaa-MM-gg-hh-mm-ss.bck"
#      copia il primo in "Daily_aaaa-MM-gg.bck", se non c'e' gia';
#      dei Daily_*.bck tiene solo gli ultimi 10;
#   2. se il backup e' attivo (ActiveBackup) copia il menu in un nuovo file con
#      data e ora e tiene solo gli ultimi BackupNumber.
#  Il prefisso e' "winPenPackLauncher_" nella cartella winPenPack\ e
#  "py-PortaPackLauncher_" nella cartella py-PortaPack\ (paths.Names).
#
#  FEDELTA': l'ora del nome e' nel formato a 12 ore ("hh"), quindi due backup
#  dello stesso giorno, uno del mattino e uno del pomeriggio, si ordinano male;
#  si tiene cosi' per restare compatibili con le cartelle di backup esistenti.
#
# ------------------------------------------------------------------------------
"""Backup giornalieri e con data e ora del file del menu."""

from __future__ import annotations

import datetime
import fnmatch
import ntpath
import os
import shutil

DAILY_PREFIX = 'Daily_'
BACKUP_EXT = '.bck'
DAILY_BACKUPS = 10          # "dei file giornalieri mantengo solo gli ultimi 10"

# Date.MaxValue: il "tappo" aggiunto all'elenco per chiudere l'ultimo giorno.
DATE_MAX = datetime.datetime(9999, 12, 31, 23, 59, 59)


def format_timestamp(when: datetime.datetime) -> str:
    """Format(data, "yyyy-MM-dd-hh-mm-ss"): ore da 01 a 12, senza AM/PM."""
    hour12 = when.hour % 12 or 12
    return (f'{when.year:04d}-{when.month:02d}-{when.day:02d}-'
            f'{hour12:02d}-{when.minute:02d}-{when.second:02d}')


def backup_file_name(backup_dir: str, prefix: str, when: datetime.datetime) -> str:
    return ntpath.join(backup_dir, f'{prefix}{format_timestamp(when)}{BACKUP_EXT}')


def _list(backup_dir: str, pattern: str) -> list[str]:
    """Directory.GetFiles(dir, pattern) ordinata come ArrayList.Sort.

    FEDELTA': come in Windows, un'estensione di 3 caratteri nel modello
    ("*.bck") trova anche le estensioni piu' lunghe che iniziano cosi' (".bck1").
    Solleva OSError se la cartella non esiste, come GetFiles.
    """
    pattern = pattern.lower()
    names = []
    for name in os.listdir(backup_dir):
        low = name.lower()
        if not os.path.isfile(ntpath.join(backup_dir, name)):
            continue
        if fnmatch.fnmatchcase(low, pattern) or fnmatch.fnmatchcase(low, pattern + '?*'):
            names.append(name)
    names.sort(key=str.casefold)
    return [ntpath.join(backup_dir, n) for n in names]


def _day_key(path: str, prefix: str) -> str:
    """sFileName.Remove(0, nLen - 1).Remove(10): "aaaa-MM-gg" dopo il prefisso."""
    rest = ntpath.basename(path)[len(prefix):]
    if len(rest) <= 10:
        raise ValueError(f'nome di backup non valido: {path}')  # ArgumentOutOfRange
    return rest[:10]


def make_daily_backup(backup_dir: str, prefix: str,
                      now: datetime.datetime | None = None) -> list[str]:
    """MakeDailyBackup. Restituisce gli errori di copia (MSG_BACKUP_ERROR)."""
    now = now or datetime.datetime.now()
    errors: list[str] = []
    files = _list(backup_dir, prefix + '*' + BACKUP_EXT)
    files.append(backup_file_name(backup_dir, prefix, DATE_MAX))
    files.sort(key=lambda p: ntpath.basename(p).casefold())
    today = now.strftime('%Y-%m-%d')
    file1 = files[0]
    key1 = _day_key(file1, prefix)
    for file2 in files[1:]:
        key2 = _day_key(file2, prefix)
        if key1 != key2:
            if key1 != today:           # i file di oggi non si toccano
                daily = ntpath.join(backup_dir, f'{DAILY_PREFIX}{key1}{BACKUP_EXT}')
                if not os.path.exists(daily):
                    try:
                        shutil.copyfile(file1, daily)
                    except OSError as exc:
                        errors.append(str(exc))
            key1, file1 = key2, file2
    dailies = _list(backup_dir, DAILY_PREFIX + '*' + BACKUP_EXT)
    for path in dailies[:max(0, len(dailies) - DAILY_BACKUPS)]:
        try:
            os.remove(path)
        except OSError:
            pass
    return errors


def make_backup(menu_file: str, backup_dir: str, prefix: str, active_backup: bool,
                backup_number: int, now: datetime.datetime | None = None) -> list[str]:
    """MakeBackUp: backup giornaliero e, se attivo, backup con data e ora.

    Restituisce i messaggi d'errore che l'originale mostrerebbe
    (MSG_BACKUP_ERROR, MSG_UNABLE_DELETE_BACKUP_FILE). Gli altri errori (per
    esempio cartella dei backup mancante) interrompono tutto in silenzio,
    come il Try/Catch vuoto dell'originale.
    """
    now = now or datetime.datetime.now()
    errors: list[str] = []
    try:
        errors += make_daily_backup(backup_dir, prefix, now)
        if active_backup:
            target = backup_file_name(backup_dir, prefix, now)
            try:
                shutil.copyfile(menu_file, target)
            except OSError as exc:
                errors.append(str(exc))
            files = _list(backup_dir, prefix + '*' + BACKUP_EXT)
            while len(files) > backup_number:
                try:
                    os.remove(files[0])
                except OSError as exc:
                    errors.append(f'{files[0]}: {exc}')
                files.pop(0)
    except (OSError, ValueError):
        pass
    return errors


def clear_backup(backup_dir: str, prefix: str) -> None:
    """ClearBackUp: cancella i backup con data e ora (non i Daily_*)."""
    for path in _list(backup_dir, prefix + '*' + BACKUP_EXT):
        try:
            os.remove(path)
        except OSError:
            pass
