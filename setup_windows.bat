@echo off
chcp 65001 >nul
title Jarvis — Instalación y Configuración

echo.
echo  ╔══════════════════════════════════════════════════╗
echo  ║         JARVIS — INSTALADOR PARA WINDOWS         ║
echo  ║      Asistente Inteligente Autónomo con Gemini   ║
echo  ╚══════════════════════════════════════════════════╝
echo.

:: ════════════════════════════════════════════════════════════
:: PASO 1 — Verificar Python
:: ════════════════════════════════════════════════════════════
echo  [1/5] Verificando Python en el PATH...
python --version >nul 2>&1
if errorlevel 1 (
    echo.
    echo  ╔══════════════════════════════════════════════════╗
    echo  ║  ERROR: Python no encontrado en el PATH.         ║
    echo  ║                                                  ║
    echo  ║  1. Descarga Python en: https://python.org       ║
    echo  ║  2. Durante la instalación, marca:               ║
    echo  ║     [x] Add Python to PATH                       ║
    echo  ║  3. Reinicia esta ventana y vuelve a ejecutar.   ║
    echo  ╚══════════════════════════════════════════════════╝
    echo.
    pause
    exit /b 1
)
for /f "tokens=*" %%v in ('python --version 2^>^&1') do echo  ✓ %%v detectado
echo.

:: ════════════════════════════════════════════════════════════
:: PASO 2 — Crear entorno virtual (si no existe)
:: ════════════════════════════════════════════════════════════
echo  [2/5] Preparando entorno virtual (venv)...
if not exist "venv\Scripts\activate.bat" (
    echo  Creando venv por primera vez...
    python -m venv venv
    if errorlevel 1 (
        echo.
        echo  ERROR: No se pudo crear el entorno virtual.
        echo  Comprueba que tienes permisos de escritura en esta carpeta.
        echo.
        pause
        exit /b 1
    )
    echo  ✓ Entorno virtual creado en .\venv\
) else (
    echo  ✓ Entorno virtual ya existe, reutilizando.
)
echo.

:: ════════════════════════════════════════════════════════════
:: PASO 3 — Activar el entorno virtual
:: ════════════════════════════════════════════════════════════
echo  [3/5] Activando entorno virtual...
call venv\Scripts\activate.bat
if errorlevel 1 (
    echo.
    echo  ERROR: No se pudo activar el entorno virtual.
    echo  Intenta eliminar la carpeta 'venv' y vuelve a ejecutar este .bat.
    echo.
    pause
    exit /b 1
)
echo  ✓ Entorno virtual activo.
echo.

:: ════════════════════════════════════════════════════════════
:: PASO 4 — Instalar dependencias dentro del venv
:: ════════════════════════════════════════════════════════════
echo  [4/5] Instalando dependencias (puede tardar 1-3 minutos)...
echo  (google-genai, edge-tts, pygame, PyQt6, SpeechRecognition, etc.)
echo.

python -m pip install --upgrade pip --quiet
if errorlevel 1 (
    echo  ⚠  No se pudo actualizar pip, continuando de todas formas...
)

pip install -r jarvis\requirements.txt
if errorlevel 1 (
    echo.
    echo  ╔══════════════════════════════════════════════════╗
    echo  ║  ERROR al instalar dependencias.                 ║
    echo  ║                                                  ║
    echo  ║  Posibles causas:                                ║
    echo  ║  · Sin conexión a internet                       ║
    echo  ║  · pip bloqueado por antivirus/firewall          ║
    echo  ║  · Carpeta protegida por permisos                ║
    echo  ║                                                  ║
    echo  ║  Lee el error arriba y corrige antes de seguir.  ║
    echo  ╚══════════════════════════════════════════════════╝
    echo.
    pause
    exit /b 1
)
echo.
echo  ✓ Todas las dependencias instaladas correctamente.
echo.

:: pyaudio puede fallar (requiere compilador C) — es opcional
pip install pyaudio --quiet 2>nul
if errorlevel 1 (
    echo  ⚠  pyaudio no se instaló (voz de entrada requiere compilador C).
    echo     Jarvis funcionará en modo texto. La voz de entrada quedará inactiva.
    echo.
)

:: ════════════════════════════════════════════════════════════
:: PASO 5 — Configurar API Key de Gemini
:: ════════════════════════════════════════════════════════════
echo  [5/5] Configurando API Key de Gemini...
echo.

set "ENV_FILE=jarvis\.env"
set "API_KEY_ACTUAL="

if exist "%ENV_FILE%" (
    for /f "tokens=2 delims==" %%k in ('findstr /i "GEMINI_API_KEY" "%ENV_FILE%" 2^>nul') do (
        set "API_KEY_ACTUAL=%%k"
    )
)

if not "%API_KEY_ACTUAL%"=="" (
    echo  ✓ API Key ya configurada en jarvis\.env — no se sobreescribe.
    echo.
    goto :LISTO
)

echo  Necesitas una API Key gratuita de Google Gemini.
echo  Obtén la tuya en: https://aistudio.google.com/app/apikey
echo.
echo  ┌─────────────────────────────────────────────────────┐
set /p "NUEVA_KEY=  │  Pega tu GEMINI_API_KEY y presiona Enter: "
echo  └─────────────────────────────────────────────────────┘
echo.

if "%NUEVA_KEY%"=="" (
    echo  ⚠  No ingresaste ninguna clave.
    echo  Puedes agregarla después editando jarvis\.env manualmente:
    echo      GEMINI_API_KEY=tu_clave_aqui
    echo.
    goto :LISTO
)

(
    echo # Jarvis — Configuración local generada por setup_windows.bat
    echo GEMINI_API_KEY=%NUEVA_KEY%
) > "%ENV_FILE%"
echo  ✓ API Key guardada en jarvis\.env
echo.

:LISTO
:: ════════════════════════════════════════════════════════════
:: RESUMEN FINAL
:: ════════════════════════════════════════════════════════════
echo  ╔══════════════════════════════════════════════════╗
echo  ║          INSTALACIÓN COMPLETADA ✓                ║
echo  ╚══════════════════════════════════════════════════╝
echo.
echo  Para iniciar Jarvis la próxima vez:
echo    • Doble clic en:  iniciar_jarvis.bat
echo.
echo  Modos disponibles:
echo    Hub Visual (GUI):   python jarvis\main_gui.py
echo    Consola clásica:    python jarvis\main.py
echo.

set /p "INICIAR=  ¿Iniciar el Hub Visual de Jarvis ahora? (s/n): "
if /i "%INICIAR%"=="s" (
    echo.
    python jarvis\main_gui.py
    if errorlevel 1 (
        echo.
        echo  ⚠  El Hub Visual falló. Iniciando modo consola...
        python jarvis\main.py
    )
) else (
    echo.
    echo  Listo. Ejecuta iniciar_jarvis.bat cuando quieras comenzar.
)

echo.
pause
