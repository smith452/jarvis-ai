@echo off
chcp 65001 >nul
title Jarvis — Hub Visual

echo.
echo  ◈  JARVIS — Iniciando Hub Visual...
echo.

:: ════════════════════════════════════════════════════════════
:: PASO 1 — Verificar que el setup ya fue ejecutado
:: ════════════════════════════════════════════════════════════
if not exist "venv\Scripts\activate.bat" (
    echo  ╔══════════════════════════════════════════════════╗
    echo  ║  ERROR: Entorno virtual no encontrado.           ║
    echo  ║  Ejecuta primero: setup_windows.bat              ║
    echo  ╚══════════════════════════════════════════════════╝
    echo.
    pause
    exit /b 1
)

if not exist "jarvis\.env" (
    echo  ╔══════════════════════════════════════════════════╗
    echo  ║  ERROR: jarvis\.env no encontrado.               ║
    echo  ║  Ejecuta primero: setup_windows.bat              ║
    echo  ╚══════════════════════════════════════════════════╝
    echo.
    pause
    exit /b 1
)

for /f "tokens=2 delims==" %%k in ('findstr /i "GEMINI_API_KEY" "jarvis\.env" 2^>nul') do set "CHECK_KEY=%%k"
if "%CHECK_KEY%"=="" (
    echo  ╔══════════════════════════════════════════════════╗
    echo  ║  ERROR: GEMINI_API_KEY vacía en jarvis\.env      ║
    echo  ║  Ejecuta setup_windows.bat para configurarla.    ║
    echo  ╚══════════════════════════════════════════════════╝
    echo.
    pause
    exit /b 1
)

:: ════════════════════════════════════════════════════════════
:: PASO 2 — Activar entorno virtual
:: ════════════════════════════════════════════════════════════
call venv\Scripts\activate.bat
if errorlevel 1 (
    echo  ╔══════════════════════════════════════════════════╗
    echo  ║  ERROR: No se pudo activar el entorno virtual.   ║
    echo  ║  Intenta eliminar la carpeta venv y vuelve a     ║
    echo  ║  ejecutar setup_windows.bat.                     ║
    echo  ╚══════════════════════════════════════════════════╝
    echo.
    pause
    exit /b 1
)

:: ════════════════════════════════════════════════════════════
:: PASO 3 — Lanzar Hub Visual
:: ════════════════════════════════════════════════════════════
echo  ✓ Entorno listo. Abriendo Hub Visual...
echo.
python jarvis\main_gui.py

:: Si el Hub Visual falla, ofrecer modo consola como respaldo
if errorlevel 1 (
    echo.
    echo  ╔══════════════════════════════════════════════════╗
    echo  ║  El Hub Visual (PyQt6) no pudo iniciarse.        ║
    echo  ║  Iniciando modo consola clásico como respaldo... ║
    echo  ╚══════════════════════════════════════════════════╝
    echo.
    python jarvis\main.py
    if errorlevel 1 (
        echo.
        echo  ERROR CRÍTICO: Jarvis no pudo iniciarse en ningún modo.
        echo  Revisa los mensajes de error arriba.
    )
)

echo.
pause
