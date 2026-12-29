# -*- coding: utf-8 -*-
# Parte di py-PortaPack (GPL v3 o successiva), dalla 2.1.
"""Domande e messaggi su 7-Zip, comuni a esportazione e installazione."""

from __future__ import annotations

from PySide6.QtWidgets import QMessageBox

from ..shell import sevenzip


def ask_download(parent, lang, title: str) -> bool:
    """Prima di scaricare 7zr.exe in Lib\\7zip."""
    return QMessageBox.question(
        parent, title,
        lang.message('MSG_DOWNLOAD_7ZIP',
                     '.7z packages need 7-Zip, which is not in the suite.\n'
                     'Download {0} from {1} into {2}?',
                     sevenzip.LIB_EXE, 'github.com/ip7z/7zip', 'Lib\\' + sevenzip.LIB_SUBFOLDER),
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        QMessageBox.StandardButton.Yes) == QMessageBox.StandardButton.Yes


def no_seven_zip_text(lang, exc: Exception) -> str:
    return lang.message('MSG_NO_7ZIP',
                        '7-Zip not found: install py-7Zip in the suite, or use a .zip package.'
                        ) + f'\n\n{exc}'
