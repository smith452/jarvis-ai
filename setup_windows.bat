@echo off
chcp 65001 >nul
title Jarvis — Instalación y Configuración

echo.
echo  ╔══════════════════════════════════════════════════╗
echo  ║         JARVIS — INSTALADOR PARA WINDOWS         ║
echo  ║      Asistente Inteligente Autónomo con Gemini   ║
echo  ╚══════════════════════════════════════════════════╝
echo.

:: ── 1. Verificar Python ─────────────────────────────────────────────────────
echo  [1/4] Verificando Python...
python --version >nul 2>&1
if errorlevel 1 (
    echo.
    echo  ERROR: Python no está instalado o no está en el PATH.
    echo  Descárgalo gratis en: https://www.python.org/downloads/
    echo  Asegúrate de marcar "Add Python to PATH" durante la instalación.
    echo.
    pause
    exit /b 1
)
for /f "tokens=*" %%v in ('python --version') do echo  ✓ %%v detectado
echo.

:: ── 2. Actualizar pip ───────────────────────────────────────────────────────
echo  [2/4] Actualizando pip...
python -m pip install --upgrade pip --quiet
echo  ✓ pip actualizado
echo.

:: ── 3. Instalar dependencias ────────────────────────────────────────────────
echo  [3/4] Instalando dependencias de Jarvis...
echo  (google-genai, python-dotenv, SpeechRecognition, pyaudio)
echo.
python -m pip install google-genai python-dotenv SpeechRecognition --quiet
if errorlevel 1 (
    echo.
    echo  ERROR al instalar dependencias principales. Revisa tu conexión.
    pause
    exit /b 1
)
echo  ✓ Dependencias principales instaladas

:: pyaudio puede fallar si no hay compilador C — es opcional (solo para voz)
echo  Instalando soporte de voz (pyaudio)...
python -m pip install pyaudio --quiet 2>nul
if errorlevel 1 (
    echo  ⚠  pyaudio no se pudo instalar (requiere compilador C).
    echo     Jarvis funcionará perfecto en modo texto. La voz estará disponible
    echo     si instalas pyaudio manualmente luego.
) else (
    echo  ✓ Soporte de voz instalado (pyaudio)
)
echo.

:: ── 4. Configurar API Key ───────────────────────────────────────────────────
echo  [4/4] Configurando API Key de Gemini...
echo.

:: Verificar si ya tiene API key configurada
set "ENV_FILE=jarvis\.env"
set "API_KEY_ACTUAL="

if exist "%ENV_FILE%" (
    for /f "tokens=2 delims==" %%k in ('findstr /i "GEMINI_API_KEY" "%ENV_FILE%"') do (
        set "API_KEY_ACTUAL=%%k"
    )
)

if not "%API_KEY_ACTUAL%"=="" (
    echo  ✓ API Key ya configurada en jarvis\.env
    echo.
    goto :LISTO
)

echo  Necesitas una API Key gratuita de Google Gemini.
echo  Obtén la tuya en: https://aistudio.google.com/app/apikey
echo.
echo  ┌─────────────────────────────────────────────────────┐
set /p "NUEVA_KEY=  │  Pega tu GEMINI_API_KEY aquí y presiona Enter: "
echo  └─────────────────────────────────────────────────────┘
echo.

if "%NUEVA_KEY%"=="" (
    echo  ERROR: No ingresaste ninguna API Key.
    echo  Puedes agregarla manualmente editando el archivo jarvis\.env
    echo  y escribiendo: GEMINI_API_KEY=tu_clave_aqui
    echo.
    pause
    exit /b 1
)

:: Escribir la API key en el archivo .env
(
    echo # Jarvis — Configuración de entorno local
    echo # Generado automáticamente por setup_windows.bat
    echo.
    echo GEMINI_API_KEY=%NUEVA_KEY%
) > "%ENV_FILE%"

echo  ✓ API Key guardada en jarvis\.env
echo.

:LISTO
:: ── Resumen final ───────────────────────────────────────────────────────────
echo  ╔══════════════════════════════════════════════════╗
echo  ║             INSTALACIÓN COMPLETADA               ║
echo  ╚══════════════════════════════════════════════════╝
echo.
echo  Para iniciar Jarvis:
echo    • GUI  (recomendado): doble clic en  iniciar_jarvis.bat
echo                          o ejecuta:     python jarvis\main_gui.py
echo    • Consola clásica:    python jarvis\main.py
echo.
echo  Comandos de ejemplo en la consola de Jarvis:
echo    programa una calculadora con historial
echo    analiza y modifica core/voz.py: [instruccion]
echo    recuerda lo que hablamos sobre Python
echo    ¿puedes hacer reconocimiento facial?
echo    cualquier cosa → conversación libre
echo.

set /p "INICIAR=  ¿Iniciar Jarvis ahora? (s/n): "
if /i "%INICIAR%"=="s" (
    echo.
    python jarvis\main.py
) else (
    echo.
    echo  Listo. Ejecuta iniciar_jarvis.bat cuando quieras comenzar.
    echo.
    pause
)
