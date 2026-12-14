# -*- coding: utf-8 -*-
# ------------------------------------------------------------------------------
#
#                 py-PortaPack - avvio dei programmi e MRU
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
#  Solo libreria standard (ctypes per le API di Windows), nessuna interfaccia:
#    winapi    ShellExecuteExW, elenco dei processi        (Utility/Shell.vb)
#    launch    avvio di voci e gruppi, autorun             (ItemShell.vb, ProcessStarter.vb)
#    mru       elenco dei programmi usati di recente       (NotifyIconController.MRUQueue)
#
# ------------------------------------------------------------------------------
"""Avvio dei programmi del menu e programmi recenti."""
