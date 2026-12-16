@echo off
rem ---------------------------------------------------------------------------
rem  py-PortaPack - build di un pack della suite (Menu, Essentials, Standard, Giga)
rem
rem  Uso:
rem    packs\build_pack.bat <Nome | cartella del pack> [opzioni]
rem
rem  Esempi (da Documents\GitHub\py-PortaPack):
rem    packs\build_pack.bat --list            elenca i pack
rem    packs\build_pack.bat Menu              solo il menu e la struttura
rem    packs\build_pack.bat Standard --packages D:\pacchetti
rem    packs\build_pack.bat Giga --split     zip diviso in volumi da 475 MiB
rem
rem  Opzioni: --packages DIR, --menu FILE, --skip-missing, --no-zip, --out DIR,
rem           --split [MIB]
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
