@echo off
setlocal enabledelayedexpansion

echo ========================================================
echo   PDFZERO - Compilacion de ejecutable unico para Windows
echo ========================================================
echo.

where python >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python 3.12 no esta instalado o no se encuentra en PATH.
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo [1/6] Creando entorno virtual .venv...
    python -m venv .venv
    if errorlevel 1 exit /b 1
) else (
    echo [1/6] Usando entorno virtual existente .venv...
)

set "PY=.venv\Scripts\python.exe"

echo [2/6] Instalando dependencias desde requirements.txt...
"%PY%" -m pip install --upgrade pip
if errorlevel 1 exit /b 1
"%PY%" -m pip install -r requirements.txt
if errorlevel 1 exit /b 1

if not exist "assets\icons\pdfzero.ico" (
    echo [3/6] Generando iconos de la aplicacion...
    "%PY%" scripts\generate_app_icon.py
    if errorlevel 1 exit /b 1
) else (
    echo [3/6] Iconos verificados en assets\icons\pdfzero.ico.
)

echo [4/6] Ejecutando suite completa de pruebas (pytest)...
set "QT_QPA_PLATFORM=offscreen"
"%PY%" -m pytest -v
if errorlevel 1 (
    echo [ERROR] Las pruebas automatizadas fallaron. Compilacion cancelada.
    exit /b 1
)

echo [5/6] Compilando dist\PDFZERO.exe con PyInstaller...
"%PY%" -m PyInstaller --clean --noconfirm PDFZERO.spec
if errorlevel 1 (
    echo [ERROR] Fallo la compilacion con PyInstaller.
    exit /b 1
)

if not exist "dist\PDFZERO.exe" (
    echo [ERROR] No se encontro dist\PDFZERO.exe tras la compilacion.
    exit /b 1
)

echo [6/6] Verificando arranque y funciones reales de dist\PDFZERO.exe...
"dist\PDFZERO.exe" --smoke-test --smoke-report "build\smoke_report.json"
if errorlevel 1 (
    echo [ERROR] El smoke test de PDFZERO.exe fallo.
    exit /b 1
)

if not defined CI (
    if exist "%USERPROFILE%\Downloads" (
        copy /Y "dist\PDFZERO.exe" "%USERPROFILE%\Downloads\PDFZERO.exe" >nul
        echo      Copia lista: %USERPROFILE%\Downloads\PDFZERO.exe
    )
)

for %%I in ("dist\PDFZERO.exe") do set "EXE_SIZE=%%~zI"
echo.
echo [OK] Compilacion y verificacion completadas con exito.
echo      Ejecutable: dist\PDFZERO.exe (!EXE_SIZE! bytes)
echo      Informe:    build\smoke_report.json
echo.
exit /b 0
