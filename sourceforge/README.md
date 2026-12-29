# py-PortaPack

**Your portable software suite, powered by Python.**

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

[Italiano](#italiano) · [English](#english)

---

## Italiano

Sito: https://pyportapack.github.io/ · Codice: https://github.com/pyportapack

### Cartelle

| Cartella | Contenuto |
|---|---|
| `py-PortaPack/` | il menu e la suite: `py-PortaPack_Menu_<versione>_win64.zip` e i sorgenti `py-PortaPack_<versione>.source.zip` (fino alla 1.0 direttamente qui). Dalla 2.0 una cartella per pacchetto e versione: per esempio `Menu/2.1.1/` (solo il menu; `_onedir_` se l'avvio dalla chiavetta è lento) e i pack `Personal/2.1.1/`, `Essentials/2.1.1/`, `Standard/2.1.1/`, `Giga/2.1.1/`, `Forge/2.1.1/`, ognuno in un unico zip. Il pack Web è in arrivo |
| `py-Software/` | una cartella per programma (per esempio `py-VideoLAN/`), con i pacchetti dei launcher; `update.xml.zip` è l'elenco letto dal controllo aggiornamenti del menu |
| `py-Launch/` | il launcher `py-Launch_<versione>.zip` e i suoi sorgenti |
| `py-MultiPack/` | `py-MultiPack_<versione>.zip`, per avviare insieme più suite, e i sorgenti |

### Per iniziare

1. Scarica `py-PortaPack_Menu_<versione>_win64.zip` da `py-PortaPack/Menu/<versione>/` ed estrailo
   su una chiavetta o in una cartella.
2. Avvia `py-PortaPack.exe`: al primo avvio sceglie la lingua e crea il menu.
3. Aggiungi i programmi con "Installa Software..." usando i pacchetti di
   `py-Software/` (vanno bene anche gli X-Software di winPenPack).

### Pacchetti dei programmi

In `py-Software/` ci sono due zip per revisione:

| File | Contenuto |
|---|---|
| `py-<Nome>_<versione>_win64_rev<N>.zip` | launcher **con** il programma: estrai e avvia `py-<Nome>.exe` |
| `py-<Nome>_<versione>_win64_rev<N>_launcher.zip` | **solo** il launcher: il programma non è ridistribuibile, scaricalo dal produttore e copialo in `Bin\<Nome>\` (istruzioni in `ReadMe\release.txt`). Alcuni programmi (per esempio Firefox, Thunderbird e Lazarus) vengono invece scaricati dal sito ufficiale al primo avvio: basta estrarre e avviare `py-<Nome>.exe` |
| `py-<Nome>_launcher_<versione py-Launch>_rev<N>.source.zip` | sorgenti del launcher, per ricompilarlo con Python |

Quando il programma ha bisogno di un file di traduzione separato, il pacchetto
include l'italiano: per esempio `py-WinSCP` contiene
`Bin\WinSCP\Translations\WinSCP.it`.

### Licenze

- py-PortaPack Menu e py-MultiPack: GNU GPL v3 o successiva.
- py-Launch: GNU GPL v2.
- Ogni programma incluso mantiene la propria licenza, indicata in
  `ReadMe\release.txt`.

---

## English

Site: https://pyportapack.github.io/ · Code: https://github.com/pyportapack

### Folders

| Folder | Contents |
|---|---|
| `py-PortaPack/` | the menu and the suite: `py-PortaPack_Menu_<version>_win64.zip` and the source `py-PortaPack_<version>.source.zip` (up to 1.0 directly here). Since 2.0 one folder per package and version: for example `Menu/2.1.1/` (the menu only; `_onedir_` if starting from the USB stick is slow) and the packs `Personal/2.1.1/`, `Essentials/2.1.1/`, `Standard/2.1.1/`, `Giga/2.1.1/`, `Forge/2.1.1/`, each as a single zip. The Web pack is coming soon |
| `py-Software/` | one folder per program (for example `py-VideoLAN/`) with the launcher packages; `update.xml.zip` is the list read by the menu's update check |
| `py-Launch/` | the launcher `py-Launch_<version>.zip` and its source |
| `py-MultiPack/` | `py-MultiPack_<version>.zip`, to start several suites together, and its source |

### Getting started

1. Download `py-PortaPack_Menu_<version>_win64.zip` from `py-PortaPack/Menu/<version>/` and
   extract it to a USB stick or a folder.
2. Run `py-PortaPack.exe`: on first start it asks for the language and creates
   the menu.
3. Add programs with "Install Software..." using the `py-Software/` packages
   (winPenPack X-Software work too).

### Program packages

`py-Software/` holds two zips per revision:

| File | Content |
|---|---|
| `py-<Name>_<version>_win64_rev<N>.zip` | launcher **with** the program: extract and run `py-<Name>.exe` |
| `py-<Name>_<version>_win64_rev<N>_launcher.zip` | launcher **only**: the program cannot be redistributed, download it from the vendor and copy it into `Bin\<Name>\` (instructions in `ReadMe\release.txt`). Some programs (for example Firefox, Thunderbird and Lazarus) are instead downloaded from the official site on first start: just extract and run `py-<Name>.exe` |
| `py-<Name>_launcher_<py-Launch version>_rev<N>.source.zip` | launcher source, to rebuild it with Python |

When the program needs a separate translation file, the package includes
Italian: for example `py-WinSCP` ships `Bin\WinSCP\Translations\WinSCP.it`.

### Licences

- py-PortaPack Menu and py-MultiPack: GNU GPL v3 or later.
- py-Launch: GNU GPL v2.
- Each included program keeps its own licence, stated in `ReadMe\release.txt`.
