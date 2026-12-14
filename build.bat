@echo off
rem ---------------------------------------------------------------------------
rem  py-PortaPack - compilazione del menu py-PortaPack.exe (bytecode, PyInstaller)
rem
rem  Uso:
rem    build.bat            tutte e due le forme (da confrontare, PIANO 8.5)
rem    build.bat onefile    dist\onefile\py-PortaPack.exe (un solo file)
rem    build.bat onedir     dist\onedir\py-PortaPack.exe + py-PortaPack-runtime\
rem
rem  Requisiti: Windows 10 o 11 a 64 bit e Python 3.14 a 64 bit (launcher "py"
rem  di python.org).
rem ---------------------------------------------------------------------------
setlocal EnableExtensions
cd /d "%~dp0"

set "MODE=%~1"
if "%MODE%"=="" set "MODE=all"
if /i not "%MODE%"=="all" if /i not "%MODE%"=="onefile" if /i not "%MODE%"=="onedir" (
    echo [ERRORE] Forma sconosciuta: "%MODE%" ^(onefile, onedir o niente per tutte e due^).
    exit /b 1
)

set "PY=py -3.14"
rem PY_BUILD_PYTHON: interprete alternativo (es. "python" nella GitHub Action)
if defined PY_BUILD_PYTHON set "PY=%PY_BUILD_PYTHON%"
%PY% -c "import sys" >nul 2>&1 || (
    echo [ERRORE] Python 3.14 non trovato ^(serve il launcher "py" di python.org^).
    exit /b 1
)
for /f "delims=" %%A in ('%PY% -c "import struct;print(struct.calcsize('P')*8)"') do set "BITS=%%A"
if not "%BITS%"=="64" (
    echo [ERRORE] Serve Python 3.14 a 64 bit: py-PortaPack non supporta i 32 bit.
    exit /b 1
)

set "VENV=.venv-build"
if not exist "%VENV%\Scripts\python.exe" (
    %PY% -m venv "%VENV%" || exit /b 1
)
"%VENV%\Scripts\python.exe" -m pip install --quiet --upgrade pip
"%VENV%\Scripts\python.exe" -m pip install --quiet -r requirements-build.txt || exit /b 1

echo.
echo Test...
set "QT_QPA_PLATFORM=offscreen"
"%VENV%\Scripts\python.exe" -m unittest discover -s tests -t . -q || (
    echo [ERRORE] Test falliti: compilazione annullata.
    exit /b 1
)
set "QT_QPA_PLATFORM="

set COMMON=--noconfirm --clean --windowed --noupx --name py-PortaPack ^
 --icon "%CD%\icon\default.ico" --version-file "%CD%\version_info.txt" ^
 --add-data "%CD%\py_portapack\lang;py_portapack\lang" ^
 --add-data "%CD%\py_portapack\resources;py_portapack\resources" ^
 --add-data "%CD%\py_portapack\templates;py_portapack\templates" ^
 --add-data "%CD%\alternative-icons\*.ico;py_portapack\resources\FolderIcons" ^
 --exclude-module tkinter ^
 --workpath "%CD%\build" --specpath "%CD%\build"

if /i not "%MODE%"=="onedir" (
    echo.
    echo Compilazione onefile...
    "%VENV%\Scripts\python.exe" -m PyInstaller %COMMON% --onefile ^
        --distpath "%CD%\dist\onefile" pyportapack.py || exit /b 1
)
if /i not "%MODE%"=="onefile" (
    echo.
    echo Compilazione onedir...
    "%VENV%\Scripts\python.exe" -m PyInstaller %COMMON% --onedir ^
        --contents-directory "py-PortaPack-runtime" ^
        --distpath "%CD%\dist\onedir-build" pyportapack.py || exit /b 1
    rem PyInstaller crea dist\onedir-build\py-PortaPack\: l'exe va accanto a
    rem py-PortaPack\ (la cartella della suite), quindi si sposta tutto su.
    if exist "%CD%\dist\onedir" rmdir /s /q "%CD%\dist\onedir"
    move "%CD%\dist\onedir-build\py-PortaPack" "%CD%\dist\onedir" >nul || exit /b 1
    rmdir /s /q "%CD%\dist\onedir-build"
)

echo.
echo Fatto: dist\onefile e/o dist\onedir
endlocal
