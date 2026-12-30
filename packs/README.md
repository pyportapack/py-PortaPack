# Pack di py-PortaPack

[Italiano](#italiano) · [English](#english)

---

## Italiano

Un pack è la suite pronta da estrarre su una chiavetta o in una cartella, come
i pack di winPenPack: il menu `py-PortaPack.exe`, le cartelle della suite e,
se il pack li prevede, i programmi presi dai pacchetti di
[py-Software](https://github.com/pyportapack/py-Software).

| Pack | Contenuto | Stato |
|---|---|---|
| **Personal** | il menu e la struttura delle cartelle, senza programmi, come `wpp_menu_net_2.9.71.zip` (dalla 2.1 solo nella forma a file unico); fino alla 2.0b2 si chiamava Menu | con il menu 2.0 |
| **Essentials** | 7-Zip, Firefox, WinSCP, PuTTY, Thunderbird, LibreOffice, VSCodium, SumatraPDF (portatile nativo) e py-Notepad++ | dalla 1.0 |
| **Standard** | i programmi di winPenPack 4.5.1 (stesso ordine e categorie), con KeePassXC al posto di KeePass-1 e Notepad++ al posto di SciTE, con EjectUSB, Cafe e MagicMailMonitor | dalla 1.0 |
| **Giga** | Standard più SumatraPDF, VSCodium, OBS Studio, Kdenlive e Zen; dalla 2.0b1 anche Inkscape, dalla 2.1 HeidiSQL e WinHTTrack | dalla 1.0 |
| **Forge** | gli strumenti per creare i py-Software: py-Python (con PyInstaller), VSCodium, WinMerge, 7-Zip, WinSCP, PuTTY, Git e RegShot | con il menu 2.0 |
| **Web** | siti web in locale: py-LAMP (con Mailpit e Redis), Node.js, VSCodium, Notepad++, Git, HeidiSQL, WinMerge, Python, WinSCP, PuTTY, FileZilla, WinHTTrack, Firefox, Chromium, Gimp, Inkscape, JPEGView e 7-Zip | dal menu 2.1.1, con py-LAMP 1.0 |

In un pack vanno solo programmi completi: il pacchetto deve contenere il
programma in `Bin\` o scaricarlo al primo avvio (`Download=true` in `build.ini`).
I pacchetti solo launcher (py-Supremo, py-FreeFileSync, py-Greenshot...) restano
fuori.

Dalla 2.0b3 il pacchetto del menu (`--menu-package`,
`py-PortaPack_Menu_<versione>[_onedir]_win64.zip`) contiene solo il programma,
`py-PortaPack.exe` (con `py-PortaPack-runtime\` nella versione onedir) e
`ReadMe\`, senza la struttura delle cartelle: serve per aggiornare il menu di
una suite già esistente. Per una suite nuova senza programmi c'e' il pack
Personal.

Ogni pack ha una cartella con il suo `pack.ini` (impostazioni di build, non
distribuite), come i progetti di py-Software hanno `build.ini`:

```ini
[Pack]
Name=Standard
; vuota: la versione del menu
Version=
Description=struttura e una scelta di programmi liberi

[Software]
; py-<Nome>=Categoria del menu (vuota: voce in cima al menu)
py-VideoLAN=Multimedia
py-Firefox=Internet

[Portable]
; <Nome>=Categoria|exe: programmi gia' portatili, senza launcher
SumatraPDF=Ufficio|SumatraPDF*.exe
```

I programmi di `[Portable]` sono già portatili (per esempio SumatraPDF e
KeePassXC): niente launcher. Lo zip (o l'exe) ufficiale si mette in
`<packages>\portable\<Nome>\`; il build lo estrae in `Bin\<Nome>\` e la voce
del menu avvia direttamente l'exe.

Per un pack nuovo basta creare `packs\<Nome>\pack.ini`.

### Creare un pack

Da `Documents\GitHub\py-PortaPack` (Windows 10/11 a 64 bit, Python 3.14; serve
solo la libreria standard):

```bat
packs\build_pack.bat --list
packs\build_pack.bat Personal
packs\build_pack.bat --menu-package
packs\build_pack.bat --menu-package --menu "N:\py-PortaPack Project\py-PortaPack\build\onedir\py-PortaPack.exe"
packs\build_pack.bat Standard --packages D:\pacchetti
packs\build_pack.bat Giga
```

| Opzione | Significato |
|---|---|
| `--packages DIR` | cartella con i pacchetti di `build_custom` di py-Launch (`py-<Nome>_<versione>_win64|win32_rev<N>[_launcher].zip`, anche nelle sottocartelle `py-<Nome>\`); predefinita `py-Software\` del progetto (senza progetto `dist\py-Software` di `..\py-Launch` o `..\py-Launcher`). Se ce n'è più d'uno si prende il più recente |
| `--menu FILE` | `py-PortaPack.exe` da mettere nel pack; predefinito `py-PortaPack\build\onefile\py-PortaPack.exe` del progetto (`build.bat`; senza progetto `dist\onefile` del repository); con la build onedir si copia anche `py-PortaPack-runtime\`. Senza exe il pack esce senza menu, con un avviso |
| `--skip-missing` | salta i pacchetti che non trova invece di fermarsi |
| `--no-zip` | crea solo la cartella |
| `--menu-package` | invece di un pack, il pacchetto del solo menu: `py-PortaPack_Menu_<versione>[_onedir]_win64.zip` con l'exe di `--menu`, il runtime se onedir e `ReadMe\` |
| `--out DIR` | cartella di uscita, predefinita `py-PortaPack\` del progetto (senza progetto `dist\packs`) |
| `--split [MIB]` | facoltativo: zip diviso in volumi di al massimo `MIB` MiB (predefiniti 475, sotto il limite di 476,8 MiB del caricamento web di SourceForge) in `<out>\split\`: `<nome>.z01`, `.z02`, …, `<nome>.zip`. Se lo zip intero del pack c'è già in `<out>` lo verifica e, se è integro, lo divide senza ricostruire il pack; altrimenti costruisce il pack e lo comprime direttamente in volumi, senza lo zip intero. I volumi vengono riletti e controllati (CRC) alla fine |

Senza `--split` il pack è un unico zip, riletto e controllato alla fine; oltre
65.535 voci o 4 GiB è in formato zip64, che aprono anche Esplora file di
Windows, 7-Zip, WinRAR e WinZip. La 2.1 divideva da sola gli zip oltre 475 MiB.

I volumi di `--split` si aprono con 7-Zip, WinRAR o WinZip, tutti nella stessa cartella,
aprendo il `.zip`; Esplora file di Windows non apre gli zip divisi.

Il progetto è la cartella delle build fuori dal repository, `N:\py-PortaPack Project`
(o quella della variabile d'ambiente `PYPORTAPACK_PROJECT`), divisa come su
SourceForge; se non c'è valgono le `dist\` del repository e di py-Launch.

Risultato nella cartella di uscita: la cartella `py-PortaPack_<Nome>_<Version>_win64\`
e lo zip con lo stesso nome.

```
py-PortaPack.exe                         il menu
ReadMe\                                  note del pack in IT/EN (da packs\ReadMe\)
py-PortaPack\
    Backups\  Bin\  Cache\  Documents\  Downloads\  Lib\  User\
    py-Drive\py-Launch.cfg               come lo crea il menu
    py-Drive\py-<Nome>.exe, .ini         i launcher dei pacchetti
    Bin\<Nome>\  User\<Nome>\  Lib\<Nome>\   dai pacchetti
    ReadMe\py-<Nome>\                    le note di ogni pacchetto
    User\py-portapack_launcher\py-portapack.xml   menu con i programmi
```

Il cfg dei launcher (`Root=..`, `Bin=.\Bin`, `Home=.\$UserName$`) fa trovare ai
launcher in `py-Drive\` i programmi in `py-PortaPack\Bin\` e le impostazioni in
`py-PortaPack\User\`. Senza programmi (Personal) il menu non c'è: lo crea
py-PortaPack al primo avvio, come l'originale.

Come in `wpp_menu_net_2.9.71.zip`, accanto all'exe c'è `ReadMe\` con le note
del pack in italiano e inglese (`py-PortaPack_menu_*`, `py-PortaPack_info_*`,
`authors_*`, `credits_*`, `license_*`, `py-PortaPack_home.html`), prese da
`packs\ReadMe\` (`%VERSION%` diventa la versione del pack). A differenza
dell'originale i file delle lingue e i modelli del menu non vengono copiati in
`User\py-portapack_launcher\`: sono dentro l'exe, e una copia vecchia
nasconderebbe i testi nuovi quando si aggiorna l'exe. Con la build onedir
(`--menu` con `py-PortaPack\build\onedir\py-PortaPack.exe`) il nome diventa
`py-PortaPack_<Nome>_<Version>_onedir_win64`.

---

## English

A pack is the ready-to-extract suite for a USB stick or a folder, like the
winPenPack packs: the `py-PortaPack.exe` menu, the suite folders and, if the
pack lists them, the programs taken from the
[py-Software](https://github.com/pyportapack/py-Software) packages.

| Pack | Contents | Status |
|---|---|---|
| **Personal** | the menu and the folder layout, no programs, like `wpp_menu_net_2.9.71.zip` (since 2.1 only as a single file); called Menu up to 2.0b2 | with menu 2.0 |
| **Essentials** | 7-Zip, Firefox, WinSCP, PuTTY, Thunderbird, LibreOffice, VSCodium, SumatraPDF (natively portable) and py-Notepad++ | since 1.0 |
| **Standard** | the winPenPack 4.5.1 programs (same order and categories), with KeePassXC instead of KeePass-1 and Notepad++ instead of SciTE, with EjectUSB, Cafe and MagicMailMonitor | since 1.0 |
| **Giga** | Standard plus SumatraPDF, VSCodium, OBS Studio, Kdenlive and Zen; since 2.0b1 also Inkscape, since 2.1 HeidiSQL and WinHTTrack | since 1.0 |
| **Forge** | the tools to create py-Software packages: py-Python (with PyInstaller), VSCodium, WinMerge, 7-Zip, WinSCP, PuTTY, Git and RegShot | with menu 2.0 |
| **Web** | local web sites: py-LAMP (with Mailpit and Redis), Node.js, VSCodium, Notepad++, Git, HeidiSQL, WinMerge, Python, WinSCP, PuTTY, FileZilla, WinHTTrack, Firefox, Chromium, Gimp, Inkscape, JPEGView and 7-Zip | since menu 2.1.1, with py-LAMP 1.0 |

A pack only holds complete programs: the package must contain the program in
`Bin\` or download it on first start (`Download=true` in `build.ini`).
Launcher-only packages (py-Supremo, py-FreeFileSync, py-Greenshot...) stay out.

Since 2.0b3 the menu package (`--menu-package`,
`py-PortaPack_Menu_<version>[_onedir]_win64.zip`) holds only the program,
`py-PortaPack.exe` (with `py-PortaPack-runtime\` in the onedir build) and
`ReadMe\`, without the folder layout: it updates the menu of an existing
suite. For a new suite without programs there is the Personal pack.

Each pack has a folder with its `pack.ini` (build settings, not distributed),
like the py-Software projects have `build.ini`. `[Pack]` holds `Name`,
`Version` (empty: the menu version) and `Description`; `[Software]` lists
`py-<Name>=Menu category`; `[Portable]` lists `<Name>=Category|exe` for
programs that are already portable (for example SumatraPDF and KeePassXC): no
launcher, the official zip (or exe) in `<packages>\portable\<Name>\` goes into
`Bin\<Name>\` and the menu item starts the exe directly (`*` allowed when the
name holds the version). A new pack only needs `packs\<Name>\pack.ini`.

From `Documents\GitHub\py-PortaPack` (64-bit Windows 10/11, Python 3.14,
standard library only):

```bat
packs\build_pack.bat --list
packs\build_pack.bat Personal
packs\build_pack.bat --menu-package
packs\build_pack.bat --menu-package --menu "N:\py-PortaPack Project\py-PortaPack\build\onedir\py-PortaPack.exe"
packs\build_pack.bat Standard --packages D:\packages
packs\build_pack.bat Giga
```

Options: `--packages DIR` (the py-Launch `build_custom` zips; default
`py-Software\` of the project folder, `N:\py-PortaPack Project` or the
`PYPORTAPACK_PROJECT` environment variable, laid out like SourceForge; without
it `dist\py-Software` of `..\py-Launch`; the newest zip wins), `--menu FILE`
(default `py-PortaPack\build\onefile\py-PortaPack.exe` of the project, from
`build.bat`, without it the repository `dist\onefile`; with the onedir
build `py-PortaPack-runtime\` is copied too; without it the pack has no menu,
with a warning; with the onedir build the name becomes
`py-PortaPack_<Name>_<Version>_onedir_win64`), `--menu-package` (instead of a
pack, the menu-only package `py-PortaPack_Menu_<version>[_onedir]_win64.zip`
with the `--menu` exe, the runtime if onedir and `ReadMe\`), `--skip-missing`, `--no-zip`,
`--out DIR` (default `py-PortaPack\` of the project, without it `dist\packs`), `--split [MIB]` (optional: zip split into volumes
of at most `MIB` MiB, default 475, below SourceForge's 476.8 MiB web upload
limit, in `<out>\split\`: `<name>.z01`, `.z02`, …, `<name>.zip`; if the full
pack zip is already in `<out>` it is tested and, if sound, split without
rebuilding the pack, otherwise the pack is built and compressed straight into
volumes; open them with 7-Zip, WinRAR or WinZip, not with File Explorer).
Without `--split` the pack is a single zip, read back and checked at the end; over
65,535 entries or 4 GiB it uses zip64, which File Explorer, 7-Zip, WinRAR and
WinZip can open.
The result is the
`py-PortaPack_<Name>_<Version>_win64\` folder and zip, with the Italian and
English pack notes from `packs\ReadMe\` in `ReadMe\` next to the menu, as in
`wpp_menu_net_2.9.71.zip`: launchers go to `py-PortaPack\py-Drive\`, the `Bin`, `User` and
`Lib` folders of each package to `py-PortaPack\`, its notes to
`py-PortaPack\ReadMe\py-<Name>\`, and a menu listing the programs is written
to `py-PortaPack\User\py-portapack_launcher\py-portapack.xml`.
