# py-PortaPack

<p align="center"><b>Programmi portatili per Windows 10/11 a 64 bit</b><br>
<i>Portable programs for 64-bit Windows 10/11</i></p>

<p align="center"><a href="https://pyportapack.github.io/"><img src="https://raw.githubusercontent.com/pyportapack/py-PortaPack/main/alternative-icons/viola_pack.svg" width="96" alt="Sito di py-PortaPack"><br><b>pyportapack.github.io</b></a><br>il sito: i pack, i programmi e i download<br><i>the website: packs, programs and downloads</i></p>

<table align="center">
  <tr>
    <td align="center" valign="top" width="20%"><a href="https://github.com/pyportapack/py-PortaPack"><img src="https://raw.githubusercontent.com/pyportapack/py-PortaPack/main/alternative-icons/azzurro_py-PortaPack.svg" width="80" alt="py-PortaPack"><br><b>py-PortaPack</b></a><br>la suite portabile e il suo menu, nato come clone Python del menu di winPenPack<br><i>the portable suite and its menu, which started as a Python clone of the winPenPack menu</i></td>
    <td align="center" valign="top" width="20%"><a href="https://github.com/pyportapack/py-Launch"><img src="https://raw.githubusercontent.com/pyportapack/py-PortaPack/main/alternative-icons/verde_O.svg" width="80" alt="py-Launch"><br><b>py-Launch</b></a><br>il launcher che rende portatile un programma<br><i>the launcher that makes a program portable</i></td>
    <td align="center" valign="top" width="20%"><a href="https://github.com/pyportapack/py-Software"><img src="https://raw.githubusercontent.com/pyportapack/py-PortaPack/main/alternative-icons/arancio_B.svg" width="80" alt="py-Software"><br><b>py-Software</b></a><br>i progetti dei launcher, uno per programma<br><i>launcher projects, one per program</i></td>
    <td align="center" valign="top" width="20%"><a href="https://github.com/pyportapack/py-MultiPack"><img src="https://raw.githubusercontent.com/pyportapack/py-PortaPack/main/alternative-icons/rosso_D.svg" width="80" alt="py-MultiPack"><br><b>py-MultiPack</b></a><br>avvia insieme più suite, con o senza unità virtuali<br><i>starts several suites together, with or without virtual drives</i></td>
    <td align="center" valign="top" width="20%"><a href="https://sourceforge.net/projects/py-portapack/files/"><img src="https://raw.githubusercontent.com/pyportapack/py-PortaPack/main/alternative-icons/blu_S.svg" width="80" alt="Download"><br><b>Download</b></a><br>i pacchetti pronti su SourceForge<br><i>ready-made packages on SourceForge</i></td>
  </tr>
</table>

Ogni programma si avvia da una sua cartella, anche su una chiavetta USB, e tiene
lì impostazioni, profilo e dati, senza installazione. I launcher `py-<Nome>.exe`
sono compilati con py-Launch, nato come clone Python di X-Launcher 1.5.4;
py-PortaPack Menu, nato come clone Python del menu di winPenPack, li raccoglie e
li avvia;
py-MultiPack avvia insieme più suite tenute una accanto all'altra.

*Each program starts from its own folder, even on a USB stick, and keeps its
settings, profile and data there, without installation. The `py-<Name>.exe`
launchers are built with py-Launch, which started as a Python clone of X-Launcher
1.5.4; py-PortaPack Menu, which started as a Python clone of the winPenPack
menu, gathers and starts them; py-MultiPack starts several side-by-side suites together.*

> py-Launch e py-PortaPack nascono come cloni Python indipendenti di X-Launcher e
> del menu di winPenPack (winPenPack Net Menu), basati sul lavoro del progetto
> [winPenPack](http://www.winpenpack.com/) (Danilo Leggieri, Gabriele
> Tittonel, Roberto Bragaglia e winPenPack Development Team). Non sono prodotti
> ufficiali di winPenPack. Di Daniele Lolli (UncleDan) feat. Claude Code,
> verificato con test automatici.
>
> *py-Launch and py-PortaPack started as independent Python clones of X-Launcher
> and of the winPenPack menu (winPenPack Net Menu), based on the work of the
> winPenPack project. They are not official winPenPack products. By Daniele
> Lolli (UncleDan) feat. Claude Code, checked with automated tests.*

---

**py-PortaPack** — *Your portable software suite, powered by Python.*
La suite portabile: struttura delle cartelle, pacchetti e py-PortaPack Menu,
nato come clone Python del menu di winPenPack (winPenPack Net Menu).
*The portable suite: folder layout, packages and py-PortaPack Menu,
which started as a Python clone of the winPenPack menu (winPenPack Net Menu).*

[Italiano](#italiano) · [English](#english)

---

## Italiano

### Stato

py-PortaPack Menu nasce come clone Python del menu di winPenPack: lo stesso menu ad
albero, con icona nella tray, per cercare e avviare i programmi portatili. La
**2.1.1** è la versione stabile attuale, con i pack Personal, Essentials, Standard, Giga e Forge (Web è in arrivo): si scarica da
[SourceForge](https://sourceforge.net/projects/py-portapack/files/py-PortaPack/)
o dalle [release di GitHub](https://github.com/pyportapack/py-PortaPack/releases)
(`py-PortaPack_Menu_2.1.1_win64.zip`, oppure `_onedir_` se l'avvio dalla
chiavetta è lento); i pack sono in `py-PortaPack/<Pack>/<versione>/`, ognuno in un unico zip.

| Fase | Contenuto | Stato |
|---|---|---|
| M1 | Modello dati: menu XML, opzioni INI, percorsi, backup | fatta |
| M2 | Finestra principale (PySide6) | 1.0a1: albero, avvio, tray, recenti, ricerca, modifica, Proprietà, icone, Opzioni |
| M3–M4 | Opzioni e integrazione con Windows | 2.0b2: anche modalità esperto (X Expert, X Credits), collegamenti su Desktop e "Invia a", elevazione globale, autorun.inf; associazioni e protocolli sospesi |
| M5–M6 | Installazione software, release | 2.0b2: procedura guidata dei portatili, esporta e rimuovi software, controllo aggiornamenti; 2.1: pacchetti `.7z`, "Rimuovi questo software" nel menu contestuale, avviso delle nuove versioni del menu |

Nel frattempo ogni programma si usa da solo: scarica il pacchetto da
[SourceForge](https://sourceforge.net/projects/py-portapack/files/), estrailo e
avvia `py-<Nome>.exe`.

### Contenuto del repository

| Cartella | Cosa contiene |
|---|---|
| `py_portapack/` | il menu: `model/` (menu XML, opzioni INI, percorsi, backup, ricerca; solo libreria standard), `shell/` (avvio dei programmi, recenti), `ui/` (finestra e tray, PySide6), `i18n.py` e `lang/` (le 4 lingue originali) |
| `packs/` | i pack della suite: [`build_pack.bat`](packs/README.md), una cartella con `pack.ini` per ogni pack (Personal, Essentials, Standard, Giga, Forge) e `ReadMe/`, le note messe accanto al menu |
| `sourceforge/` | `README.md` della cartella principale dei file su SourceForge e `description.md`, i testi da incollare nella descrizione del progetto |
| `tests/` | test automatici (`python -m unittest`) |
| `icon/`, `alternative-icons/` | icona del progetto (azzurro_py-PortaPack) e icone alternative; `viola_pack` è l'icona generale dei pack e ogni pack ha la sua, con la lettera e un colore ispirato al nome (`rosa_pack_Personal`, `menta_pack_Essentials`, `kraft_pack_Standard`, `lime_pack_Giga`, `antracite_pack_Forge`; `petrolio_pack_Web` per il pack Web in preparazione), per sito, documentazione, `autorun.inf` e la voce delle informazioni del pack nel menu |

Compatibilità con winPenPack: stessi formati di file dell'originale (il menu
XML viene riscritto identico byte per byte); accanto all'exe si usa
`py-PortaPack\` se esiste, altrimenti `winPenPack\`; i launcher possono stare
in `py-Drive\` o in `XDrive\` e chiamarsi `py-*` o `X-*`.

### Sviluppo

Windows 10/11 a 64 bit, Python 3.14. Dalla cartella del repository:

```bat
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m py_portapack --root C:\percorso\della\suite
.venv\Scripts\python -m unittest
```

Senza `--root` la suite è la cartella del repository (dove si crea
`py-PortaPack\`, esclusa da git). Senza PySide6 i test dell'interfaccia vengono
saltati.

Altri comandi. Le build stanno fuori dal repository, nella cartella del
progetto `N:\py-PortaPack Project` (o in quella della variabile d'ambiente
`PYPORTAPACK_PROJECT`), divisa come su SourceForge (`py-Launch\`,
`py-MultiPack\`, `py-PortaPack\`, `py-Software\py-<Nome>\`); se la cartella non
c'è si usa `dist\` del repository.

| Comando | Risultato |
|---|---|
| `build.bat [onefile\|onedir]` | `py-PortaPack\build\onefile\py-PortaPack.exe` e/o `py-PortaPack\build\onedir\` del progetto (exe + `py-PortaPack-runtime\`; senza progetto `dist\onefile`, `dist\onedir`): senza argomento tutte e due, da confrontare |
| `packs\build_pack.bat <Pack>` | il pack in `py-PortaPack\` del progetto (senza progetto `dist\packs\`; vedi [packs/README.md](packs/README.md)) |
| `python tools\make_update.py` | `py-PortaPack\update\update.xml.zip` del progetto (senza progetto `dist\update\`), la lista degli aggiornamenti con l'ultima revisione di ogni pacchetto di py-Software su SourceForge, da caricare in `py-Software/` |

### Dove si trova cosa

- **py-Launch**: il launcher, gli strumenti di build e la documentazione
  per creare un nuovo launcher.
- **py-Software**: un progetto per ogni programma (INI del launcher,
  impostazioni di build, icona).
- **SourceForge**: i pacchetti pronti, nella cartella `py-Software/`; i pack
  della suite andranno in `py-PortaPack/`.

### Licenza

py-PortaPack Menu è distribuito con la GNU General Public License v3 o
successiva, come i sorgenti del menu originale: vedi [LICENSE](LICENSE).
winPenPack Net Menu: Roberto Bragaglia (lordjim60), © 2005-2018 Danilo Leggieri
e winPenPack Development Team; py-PortaPack © 2026 Daniele Lolli (UncleDan)
feat. Claude Code.

---

## English

### Status

py-PortaPack Menu started as a Python clone of the winPenPack menu: the same tree
menu, with a tray icon, to search and start the portable programs.
**2.1.1** is the current stable release, with the Personal, Essentials, Standard, Giga and Forge packs (Web is coming soon): the data
model (M1) is done, the main window (M2) has the tree, launching, tray, recent
items, search, editing, properties, icons and the Options window, and global
HotKeys, virtual drives (subst) and automatic runs now work. Download it from
[SourceForge](https://sourceforge.net/projects/py-portapack/files/py-PortaPack/)
or the [GitHub releases](https://github.com/pyportapack/py-PortaPack/releases)
(`py-PortaPack_Menu_2.1.1_win64.zip`, or `_onedir_` if starting from the USB
stick is slow); the packs are in `py-PortaPack/<Pack>/<version>/`, each as a single zip.

In the meantime each program can be used on its own: download the package
from [SourceForge](https://sourceforge.net/projects/py-portapack/files/),
extract it and run `py-<Name>.exe`.

### Repository contents

| Folder | Contents |
|---|---|
| `py_portapack/` | the menu: `model/` (menu XML, INI options, paths, backups, search; standard library only), `shell/` (launching, recent items), `ui/` (window and tray, PySide6), `i18n.py` and `lang/` (the 4 original languages) |
| `packs/` | the suite packs: [`build_pack.bat`](packs/README.md), one folder with a `pack.ini` per pack (Personal, Essentials, Standard, Giga, Forge) and `ReadMe/`, the notes placed next to the menu |
| `sourceforge/` | the `README.md` of the SourceForge files root and `description.md`, the texts to paste into the project description |
| `tests/` | automated tests (`python -m unittest`) |
| `icon/`, `alternative-icons/` | project icon (azzurro_py-PortaPack) and alternative icons; `viola_pack` is the general pack icon and each pack has its own, with its letter and a colour inspired by its name (`rosa_pack_Personal`, `menta_pack_Essentials`, `kraft_pack_Standard`, `lime_pack_Giga`, `antracite_pack_Forge`; `petrolio_pack_Web` for the Web pack in preparation), for the site, the documentation, `autorun.inf` and the pack info entry of the menu |

winPenPack compatibility: same file formats as the original (the menu XML is
written back byte for byte); next to the executable `py-PortaPack\` is used if
it exists, otherwise `winPenPack\`; launchers may live in `py-Drive\` or
`XDrive\` and be named `py-*` or `X-*`.

### Development

64-bit Windows 10/11, Python 3.14. From the repository folder:

```bat
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m py_portapack --root C:\path\to\the\suite
.venv\Scripts\python -m unittest
```

Without `--root` the suite is the repository folder (where `py-PortaPack\` is
created, ignored by git). Without PySide6 the user interface tests are skipped.

Other commands. Builds live outside the repository, in the project folder
`N:\py-PortaPack Project` (or the one in the `PYPORTAPACK_PROJECT` environment
variable), laid out like SourceForge (`py-Launch\`, `py-MultiPack\`,
`py-PortaPack\`, `py-Software\py-<Name>\`); without it the repository `dist\`
is used. `build.bat [onefile|onedir]` builds
`py-PortaPack\build\onefile\py-PortaPack.exe` and/or `py-PortaPack\build\onedir\`
(both by default, to compare); `packs\build_pack.bat <Pack>` builds a pack in
`py-PortaPack\`; `python tools\make_update.py` writes
`py-PortaPack\update\update.xml.zip`, the update list with the latest revision of each
py-Software package on SourceForge, to upload to `py-Software/`.

### Where to find what

- **py-Launch**: the launcher, the build tools and the documentation to
  create a new launcher.
- **py-Software**: one project per program (launcher INI, build settings,
  icon).
- **SourceForge**: the ready-made packages, in the `py-Software/` folder.; the suite packs
  will go in `py-PortaPack/`.

### License

py-PortaPack Menu is released under the GNU General Public License v3 or
later, like the source code of the original menu: see [LICENSE](LICENSE).
winPenPack Net Menu by Roberto Bragaglia (lordjim60), © 2005-2018 Danilo
Leggieri and winPenPack Development Team; py-PortaPack © 2026 Daniele Lolli
(UncleDan) feat. Claude Code.
