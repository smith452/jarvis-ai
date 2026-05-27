@echo off
chcp 65001 >nul
title Jarvis — Iniciando Hub Visual...

if not exist "jarvis\.env" (
    echo.
    echo  ERROR: No se encontró jarvis\.env con la API Key.
    echo  Ejecuta primero setup_windows.bat para configurar Jarvis.
    echo.
    pause
    exit /b 1
)

for /f "tokens=2 delims==" %%k in ('findstr /i "GEMINI_API_KEY" "jarvis\.env"') do set "CHECK_KEY=%%k"
if "%CHECK_KEY%"=="" (
    echo.
    echo  ERROR: GEMINI_API_KEY vacía en jarvis\.env
    echo  Ejecuta setup_windows.bat para configurarla.
    echo.
    pause
    exit /b 1
)

:: Lanzar el Hub Visual (GUI)
python jarvis\main_gui.py

:: Si PyQt6 falla, ofrecer modo consola como respaldo
if errorlevel 1 (
    echo.
    echo  ⚠  El Hub Visual no pudo iniciarse.
    echo  Iniciando modo consola clásico...
    echo.
    python jarvis\main.py
    pause
)
