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
| **Menu** | solo il menu e la struttura delle cartelle, senza programmi, come `wpp_menu_net_2.9.71.zip` (anche in versione `_onedir`) | pubblicato dalla 1.0a1 |
| **Essentials** | 7-Zip, FileZilla, Thunderbird, LibreOffice, VSCodium, SumatraPDF e Notepad++ (portatile nativo) | pronto in locale |
| **Standard** | i programmi di winPenPack 4.5.1 (stesso ordine e categorie), con KeePassXC al posto di KeePass-1, Notepad++ al posto di SciTE e in più VSCodium e SumatraPDF; Cafe e MagicMailMonitor restano solo come pacchetti | pronto in locale (pacchetti pubblicati tranne py-Gimp, che non funziona ancora) |
| **Giga** | in fase di studio: per ora uguale a Standard, elenco da definire | in fase di studio |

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
packs\build_pack.bat Menu
packs\build_pack.bat Menu --menu dist\onedir\py-PortaPack.exe
packs\build_pack.bat Standard --packages ..\py-Launch\dist\py-Software
```

| Opzione | Significato |
|---|---|
| `--packages DIR` | cartella con i pacchetti di `build_custom` di py-Launch (`py-<Nome>_<versione>_win64|win32_rev<N>[_launcher].zip`, anche nelle sottocartelle `py-<Nome>\`); predefinita `dist\py-Software` di `..\py-Launch` (o `..\py-Launcher`). Se ce n'è più d'uno si prende il più recente |
| `--menu FILE` | `py-PortaPack.exe` da mettere nel pack; predefinito `dist\onefile\py-PortaPack.exe` del repository (`build.bat`); con la build onedir si copia anche `py-PortaPack-runtime\`. Senza exe il pack esce senza menu, con un avviso |
| `--skip-missing` | salta i pacchetti che non trova invece di fermarsi |
| `--no-zip` | crea solo la cartella |
| `--out DIR` | cartella di uscita, predefinita `dist\packs` |

Risultato in `dist\packs\`: la cartella `py-PortaPack_<Nome>_<Version>_win64\`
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
`py-PortaPack\User\`. Senza programmi (Menu) il menu non c'è: lo crea
py-PortaPack al primo avvio, come l'originale.

Come in `wpp_menu_net_2.9.71.zip`, accanto all'exe c'è `ReadMe\` con le note
del pack in italiano e inglese (`py-PortaPack_menu_*`, `py-PortaPack_info_*`,
`authors_*`, `credits_*`, `license_*`, `py-PortaPack_home.html`), prese da
`packs\ReadMe\` (`%VERSION%` diventa la versione del pack). A differenza
dell'originale i file delle lingue e i modelli del menu non vengono copiati in
`User\py-portapack_launcher\`: sono dentro l'exe, e una copia vecchia
nasconderebbe i testi nuovi quando si aggiorna l'exe. Con la build onedir
(`--menu dist\onedir\py-PortaPack.exe`) il nome diventa
`py-PortaPack_<Nome>_<Version>_onedir_win64`.

---

## English

A pack is the ready-to-extract suite for a USB stick or a folder, like the
winPenPack packs: the `py-PortaPack.exe` menu, the suite folders and, if the
pack lists them, the programs taken from the
[py-Software](https://github.com/pyportapack/py-Software) packages.

| Pack | Contents | Status |
|---|---|---|
| **Menu** | the menu and the folder layout only, no programs, like `wpp_menu_net_2.9.71.zip` (also as `_onedir`) | published since 1.0a1 |
| **Essentials** | 7-Zip, FileZilla, Thunderbird, LibreOffice, VSCodium, SumatraPDF and Notepad++ (natively portable) | ready locally |
| **Standard** | the winPenPack 4.5.1 programs (same order and categories), with KeePassXC instead of KeePass-1, Notepad++ instead of SciTE, plus VSCodium and SumatraPDF; Cafe and MagicMailMonitor stay available as packages only | ready locally (packages published except py-Gimp, which does not work yet) |
| **Giga** | under study: the same as Standard for now, list to be decided | under study |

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
packs\build_pack.bat Menu
packs\build_pack.bat Menu --menu dist\onedir\py-PortaPack.exe
packs\build_pack.bat Standard --packages ..\py-Launch\dist\py-Software
```

Options: `--packages DIR` (the py-Launch `build_custom` zips; default
`dist\py-Software` of `..\py-Launch`, the newest zip wins), `--menu FILE`
(default `dist\onefile\py-PortaPack.exe` from `build.bat`; with the onedir
build `py-PortaPack-runtime\` is copied too; without it the pack has no menu,
with a warning; with the onedir build the name becomes
`py-PortaPack_<Name>_<Version>_onedir_win64`), `--skip-missing`, `--no-zip`,
`--out DIR` (default `dist\packs`). The result is the
`py-PortaPack_<Name>_<Version>_win64\` folder and zip, with the Italian and
English pack notes from `packs\ReadMe\` in `ReadMe\` next to the menu, as in
`wpp_menu_net_2.9.71.zip`: launchers go to `py-PortaPack\py-Drive\`, the `Bin`, `User` and
`Lib` folders of each package to `py-PortaPack\`, its notes to
`py-PortaPack\ReadMe\py-<Name>\`, and a menu listing the programs is written
to `py-PortaPack\User\py-portapack_launcher\py-portapack.xml`.
