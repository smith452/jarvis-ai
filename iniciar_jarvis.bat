@echo off
chcp 65001 >nul
title Jarvis — Asistente Inteligente Autónomo

:: Verificar que existe la API key antes de arrancar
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

python jarvis\main.py
pause
