# -*- coding: utf-8 -*-
"""Test di py-PortaPack: python -m unittest (dalla cartella del progetto)."""

import atexit
import os
import shutil
import tempfile

# I test non devono toccare il Desktop e "Invia a" veri ne' andare in rete.
_SHORTCUTS_DIR = tempfile.mkdtemp(prefix='py-PortaPack-test-shortcuts_')
atexit.register(shutil.rmtree, _SHORTCUTS_DIR, True)


def _fake_special_folder(kind: str) -> str:
    path = os.path.join(_SHORTCUTS_DIR, kind)
    os.makedirs(path, exist_ok=True)
    return path


from py_portapack.shell import shortcuts as _shortcuts  # noqa: E402
_shortcuts.special_folder = _fake_special_folder
try:
    from py_portapack.ui import main_window as _main_window  # noqa: E402
    _main_window.AUTO_UPGRADE_CHECK = False
except ImportError:                     # pragma: no cover - senza PySide6
    pass
