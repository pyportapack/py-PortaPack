# -*- coding: utf-8 -*-
# Parte di py-PortaPack (GPL v3 o successiva): punto di ingresso per PyInstaller.
"""py-PortaPack.exe: avvia il menu (come python -m py_portapack)."""
import sys

from py_portapack.app import main

if __name__ == '__main__':
    sys.exit(main())
