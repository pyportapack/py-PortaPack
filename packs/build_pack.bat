@echo off
rem ---------------------------------------------------------------------------
rem  py-PortaPack - build di un pack della suite (Personal, Essentials, Standard,
rem  Giga, Forge) o del pacchetto del solo menu (--menu-package)
rem
rem  Uso:
rem    packs\build_pack.bat <Nome | cartella del pack> [opzioni]
rem
rem  Esempi (da Documents\GitHub\py-PortaPack):
rem    packs\build_pack.bat --list            elenca i pack
rem    packs\build_pack.bat Personal          il menu e la struttura
rem    packs\build_pack.bat --menu-package    solo il menu (py-PortaPack.exe e ReadMe)
rem    packs\build_pack.bat Standard --packages D:\pacchetti
rem    packs\build_pack.bat Giga              oltre 475 MiB anche in volumi (split\)
rem
rem  Opzioni: --menu-package, --packages DIR, --menu FILE, --skip-missing, --no-zip, --out DIR,
rem           --split [MIB], --no-split
rem           (dettagli: packs\README.md)
rem
rem  I percorsi relativi valgono rispetto alla cartella da cui si lancia il BAT.
rem ---------------------------------------------------------------------------
setlocal EnableExtensions
set "HERE=%~dp0"
set "PY=py -3.14"
rem PY_BUILD_PYTHON: interprete alternativo (es. "python" nella GitHub Action)
if defined PY_BUILD_PYTHON set "PY=%PY_BUILD_PYTHON%"
%PY% -c "import sys" >nul 2>&1 || (
    echo [ERRORE] Python 3.14 non trovato ^(serve il launcher "py" di python.org^).
    exit /b 1
)
%PY% "%HERE%build_pack.py" %*
exit /b %ERRORLEVEL%
