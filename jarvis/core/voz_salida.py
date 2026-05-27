"""
core/voz_salida.py — Motor de voz de salida de Jarvis
======================================================
Usa Microsoft Edge TTS (edge-tts) con la voz neural británica
en-GB-RyanNeural: tono masculino, neutro, calmado y preciso —
el perfil más cercano a la voz de JARVIS de Tony Stark.

Sin API key. Sin costo. Requiere conexión a internet la primera vez.

Instalación automática:
    pip install edge-tts pygame
"""

from __future__ import annotations

import asyncio
import os
import sys
import time
import threading
import tempfile

# ── Configuración de voz ─────────────────────────────────────────────────────
# es-MX-JorgeNeural  → voz masculina mexicana, natural y clara (principal)
# es-ES-AlvaroNeural → voz masculina española como respaldo
VOZ_PRINCIPAL  = "es-MX-JorgeNeural"
VOZ_RESPALDO   = "es-ES-AlvaroNeural"
VELOCIDAD      = "-8%"       # ligeramente más lento, más peso y autoridad
VOLUMEN        = "+0%"

_voz_activa: bool = True     # puede apagarse con silenciar()/activar()
_lock_audio  = threading.Lock()


# ── Auto-instalación de dependencias ─────────────────────────────────────────

def _asegurar_dependencias() -> bool:
    """Instala edge-tts y pygame si no están disponibles. Retorna True si OK."""
    paquetes_faltantes = []
    try:
        import edge_tts  # noqa: F401
    except ImportError:
        paquetes_faltantes.append("edge-tts")
    try:
        import pygame  # noqa: F401
    except ImportError:
        paquetes_faltantes.append("pygame")

    if not paquetes_faltantes:
        return True

    import subprocess
    print(f"  [Voz] Instalando: {', '.join(paquetes_faltantes)}...", flush=True)
    try:
        subprocess.run(
            [sys.executable, "-m", "pip", "install"] + paquetes_faltantes +
            ["--quiet", "--disable-pip-version-check"],
            check=True,
            capture_output=True,
            timeout=120,
        )
        import importlib
        importlib.invalidate_caches()
        print("  [Voz] Dependencias de voz instaladas.", flush=True)
        return True
    except Exception as e:
        print(f"  [Voz] ⚠  No se pudieron instalar dependencias de voz: {e}", flush=True)
        return False


# ── Generación de audio con edge-tts ─────────────────────────────────────────

async def _sintetizar(texto: str, archivo: str, voz: str) -> None:
    import edge_tts
    communicate = edge_tts.Communicate(
        texto,
        voz,
        rate=VELOCIDAD,
        volume=VOLUMEN,
    )
    await communicate.save(archivo)


def _generar_mp3(texto: str, archivo: str) -> bool:
    """Genera el archivo MP3. Retorna True si tuvo éxito."""
    for voz in (VOZ_PRINCIPAL, VOZ_RESPALDO):
        try:
            asyncio.run(_sintetizar(texto, archivo, voz))
            return True
        except Exception as e:
            print(f"  [Voz] ⚠  Voz {voz} falló: {e}", flush=True)
    return False


# ── Reproducción de audio ─────────────────────────────────────────────────────

def _reproducir_mp3(archivo: str) -> None:
    """Reproduce el MP3. Intenta pygame primero, luego alternativas."""
    # Opción 1: pygame (recomendado, multiplataforma)
    try:
        import pygame
        with _lock_audio:
            pygame.mixer.init(frequency=22050)
            pygame.mixer.music.load(archivo)
            pygame.mixer.music.play()
            while pygame.mixer.music.get_busy():
                time.sleep(0.05)
            pygame.mixer.music.stop()
            pygame.mixer.quit()
        return
    except Exception:
        pass

    # Opción 2: playsound
    try:
        from playsound import playsound
        playsound(archivo, block=True)
        return
    except Exception:
        pass

    # Opción 3: Windows nativo
    if sys.platform == "win32":
        try:
            import winsound
            # winsound no soporta mp3 directamente — convertir a wav primero
            pass
        except Exception:
            pass
        # Fallback: abrir con el player predeterminado de Windows
        import subprocess
        subprocess.run(["start", "/wait", "", archivo], shell=True)


# ── API pública ───────────────────────────────────────────────────────────────

def silenciar() -> None:
    """Apaga la voz de Jarvis."""
    global _voz_activa
    _voz_activa = False


def activar() -> None:
    """Enciende la voz de Jarvis."""
    global _voz_activa
    _voz_activa = True


def esta_activa() -> bool:
    return _voz_activa


def hablar(texto: str) -> None:
    """
    Convierte texto a voz y lo reproduce de forma BLOQUEANTE.
    Ideal para llamadas desde un hilo worker.
    """
    if not _voz_activa or not texto.strip():
        return

    if not _asegurar_dependencias():
        return

    # Limpiar el texto: quitar marcadores internos de Jarvis
    import re
    texto_limpio = re.sub(r'\[AUTO-PROGRAMACIÓN\].*', '', texto)
    texto_limpio = re.sub(r'\[.*?\]', '', texto_limpio)
    texto_limpio = texto_limpio.strip()

    if not texto_limpio:
        return

    # Truncar si es demasiado largo (más de 600 chars → leer un resumen)
    if len(texto_limpio) > 600:
        texto_limpio = texto_limpio[:580] + "... and so on, Sir."

    tmp = tempfile.NamedTemporaryFile(
        suffix=".mp3", delete=False,
        dir=tempfile.gettempdir(),
        prefix="jarvis_",
    )
    archivo_mp3 = tmp.name
    tmp.close()

    try:
        if _generar_mp3(texto_limpio, archivo_mp3):
            _reproducir_mp3(archivo_mp3)
    finally:
        try:
            os.unlink(archivo_mp3)
        except OSError:
            pass


def hablar_async(texto: str) -> None:
    """
    Convierte texto a voz en un hilo daemon — NO bloquea el flujo principal.
    Usar cuando se quiere que Jarvis hable sin pausar la consola.
    """
    if not _voz_activa or not texto.strip():
        return
    hilo = threading.Thread(
        target=hablar,
        args=(texto,),
        daemon=True,
        name="jarvis-voz-salida",
    )
    hilo.start()
