"""
core/voz.py — Motor de reconocimiento de voz de Jarvis
=======================================================
Diseñado para ejecutarse en PC local con micrófono (Windows/Linux/macOS).
En Replit (sin micrófono) falla silenciosamente y el sistema sigue en modo texto.

ARQUITECTURA ANTI-429 Y ANTI-CORTE:
  1. energy_threshold FIJO en 400  → puerta de energía estricta, rechaza ruido ambiente
  2. dynamic_energy_threshold=False → el umbral nunca baja solo adaptándose al ruido
  3. pause_threshold=1.8 s         → el micrófono espera 1.8 s de silencio antes de cerrar
                                     (soluciona el corte prematuro de voz)
  4. Cooldown de API (1.5 s mín.)  → aunque el bucle capture audio rápido, la llamada
                                     a recognize_google no puede dispararse más de una
                                     vez cada 1.5 segundos (debounce real)
  5. Filtro local < 3 chars        → texto demasiado corto se descarta SIN consumir cuota
"""

import threading
import queue
import re
import time

PALABRA_CLAVE = "jarvis"
COMANDO_PROGRAMAR = re.compile(r'(?:jarvis[,.]?\s+)?programa\s+(.+)', re.IGNORECASE)
TIEMPO_ESPERA_ACTIVO = 30  # segundos sin hablar antes de volver a modo espera

# Intervalo mínimo entre llamadas consecutivas a la API de Google Speech
_COOLDOWN_API_SEG = 1.5

_cola_comandos: queue.Queue = queue.Queue()


# ── Helpers de detección de entorno ─────────────────────────────────────────

def _intentar_importar_sr():
    try:
        import speech_recognition as sr
        return sr
    except ImportError:
        return None


def _pyaudio_disponible(sr) -> bool:
    try:
        import pyaudio as _pa
        p = _pa.PyAudio()
        p.terminate()
        return True
    except Exception:
        return False


# ── Motor principal de escucha ───────────────────────────────────────────────

class EscuchaVoz:
    def __init__(self, cola: queue.Queue):
        self.cola = cola
        self.activo = False
        self._ultimo_activacion: float = 0.0
        self._ultima_llamada_api: float = 0.0   # cooldown entre peticiones
        self._hilo: threading.Thread | None = None

    # ── Núcleo del hilo de escucha ───────────────────────────────────────────

    def _escuchar(self, sr) -> None:
        reconocedor = sr.Recognizer()

        # ── PILAR 1 y 2: umbral fijo y alto ─────────────────────────────────
        reconocedor.energy_threshold = 400       # rechaza ruido de fondo y soplos
        reconocedor.dynamic_energy_threshold = False  # el umbral NO baja solo

        # ── PILAR 3: anti-corte prematuro ────────────────────────────────────
        # pause_threshold: segundos de silencio que el mic tolera DENTRO de una
        # frase antes de darla por terminada. 0.8 s (original) cortaba al usuario.
        # 1.8 s da margen para hablar pausado o hacer una pausa entre ideas.
        reconocedor.pause_threshold = 1.8

        # non_speaking_duration: silencio mínimo al inicio/fin del audio grabado.
        # Reducirlo a 0.3 s evita que el reconocedor incluya silencios largos
        # al principio del clip que confunden a la API.
        reconocedor.non_speaking_duration = 0.3

        print("[Jarvis] Sistema de voz listo — di 'Jarvis' para activar.", flush=True)

        with sr.Microphone() as fuente:
            # Calibración inicial: mide el ruido ambiente durante 1.5 s
            # Solo sirve como punto de partida; con dynamic=False no se recalibra.
            reconocedor.adjust_for_ambient_noise(fuente, duration=1.5)

            while True:
                try:
                    # timeout=5: espera hasta 5 s a que empiece el habla
                    # phrase_time_limit=15: máximo 15 s por frase (comandos largos)
                    audio = reconocedor.listen(
                        fuente,
                        timeout=5,
                        phrase_time_limit=15,
                    )

                    # ── PILAR 4: cooldown de API (debounce real) ─────────────
                    # Si la última llamada a la API fue hace menos de 1.5 s,
                    # descartamos este audio SIN llamar a recognize_google.
                    # Esto es el freno que faltaba: no importa cuánto ruido
                    # capture el mic, la API no recibe más de ~40 req/min.
                    ahora = time.time()
                    if ahora - self._ultima_llamada_api < _COOLDOWN_API_SEG:
                        continue

                    # Marca el instante justo antes de llamar a la API
                    self._ultima_llamada_api = time.time()

                    texto = reconocedor.recognize_google(
                        audio,
                        language="es-PE",
                    ).lower().strip()

                    # ── PILAR 5: filtro local post-reconocimiento ─────────────
                    # Textos de 1-2 caracteres son falsos positivos del codec
                    # (clics, umms, pops). Se descartan localmente, cuota ya gastada
                    # en esta iteración pero la siguiente está protegida por cooldown.
                    if not texto or len(texto) < 3:
                        continue

                    self._despachar(texto, time.time())

                except sr.WaitTimeoutError:
                    # Silencio total durante 'timeout' segundos → chequear modo activo
                    if self.activo and time.time() - self._ultimo_activacion > TIEMPO_ESPERA_ACTIVO:
                        self.activo = False
                        print("[Jarvis] Modo espera — di 'Jarvis' para activar.", flush=True)

                except sr.UnknownValueError:
                    # Audio capturado pero no reconocible → ignorar silenciosamente
                    pass

                except sr.RequestError as e:
                    print(f"[Jarvis] ⚠  Error de API de voz: {e}", flush=True)
                    # Back-off extra: si la API falla, esperar 3 s antes de reintentar
                    time.sleep(3.0)

                except Exception as e:
                    print(f"[Jarvis] ⚠  Error inesperado en módulo de voz: {e}", flush=True)

    # ── Lógica de activación y despacho ─────────────────────────────────────

    def _despachar(self, texto: str, ahora: float) -> None:
        """Decide si el texto reconocido activa Jarvis o se envía a la cola."""

        if PALABRA_CLAVE in texto:
            self.activo = True
            self._ultimo_activacion = ahora

            # Extraer el comando que vino junto a "Jarvis ..."
            texto_limpio = texto.replace(PALABRA_CLAVE, "").strip().lstrip(",. ")

            if texto_limpio and len(texto_limpio) >= 3:
                self.cola.put(texto_limpio)
            else:
                print("[Jarvis] Activado — escuchando su orden, Señor...", flush=True)
            return

        if self.activo:
            if ahora - self._ultimo_activacion > TIEMPO_ESPERA_ACTIVO:
                self.activo = False
                print("[Jarvis] Modo espera — di 'Jarvis' para activar.", flush=True)
            else:
                self._ultimo_activacion = ahora
                self.cola.put(texto)

    # ── Arranque del hilo ────────────────────────────────────────────────────

    def iniciar(self, sr) -> bool:
        try:
            self._hilo = threading.Thread(
                target=self._escuchar,
                args=(sr,),
                daemon=True,
            )
            self._hilo.start()
            return True
        except Exception as e:
            print(f"[Jarvis] No se pudo iniciar el micrófono: {e}", flush=True)
            return False


# ── API pública ──────────────────────────────────────────────────────────────

def iniciar_escucha_voz() -> queue.Queue | None:
    """
    Intenta arrancar el hilo de voz. Devuelve la cola de comandos si tiene éxito,
    None si pyaudio/SpeechRecognition no están disponibles (p.ej. en Replit).
    """
    sr = _intentar_importar_sr()
    if sr is None:
        return None

    if not _pyaudio_disponible(sr):
        return None

    escucha = EscuchaVoz(_cola_comandos)
    if escucha.iniciar(sr):
        return _cola_comandos
    return None


def parsear_comando(texto: str) -> tuple[str, str | None]:
    """Clasifica el texto en 'programar' (con descripción) o 'conversar'."""
    m = COMANDO_PROGRAMAR.search(texto)
    if m:
        return "programar", m.group(1).strip()
    return "conversar", texto.strip()
