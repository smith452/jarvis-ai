import threading
import queue
import re
import time

PALABRA_CLAVE = "jarvis"
COMANDO_PROGRAMAR = re.compile(r'(?:jarvis[,.]?\s+)?programa\s+(.+)', re.IGNORECASE)
TIEMPO_ESPERA_ACTIVO = 30

_cola_comandos: queue.Queue = queue.Queue()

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


class EscuchaVoz:
    def __init__(self, cola: queue.Queue):
        self.cola = cola
        self.activo = False
        self._ultimo_activacion = 0
        self._hilo = None

    def _escuchar(self, sr):
        reconocedor = sr.Recognizer()
        reconocedor.energy_threshold = 350          # subido desde 300
        reconocedor.dynamic_energy_threshold = False # apagado: umbral fijo
        reconocedor.pause_threshold = 0.8

        print("[Jarvis] Sistema de voz listo — esperando activación ('Jarvis')...", flush=True)

        with sr.Microphone() as fuente:
            reconocedor.adjust_for_ambient_noise(fuente, duration=1)
            while True:
                try:
                    audio = reconocedor.listen(fuente, timeout=4, phrase_time_limit=12)

                    # Debounce físico: pausa antes de enviar a la API
                    time.sleep(0.5)

                    texto = reconocedor.recognize_google(audio, language="es-PE").lower().strip()

                    # Filtro anti-ruido: descartar texto demasiado corto
                    if not texto or len(texto) < 3:
                        continue

                    ahora = time.time()

                    if PALABRA_CLAVE in texto:
                        self.activo = True
                        self._ultimo_activacion = ahora
                        texto_limpio = texto.replace(PALABRA_CLAVE, '').strip().lstrip(',. ')
                        if texto_limpio and len(texto_limpio) >= 3:
                            self.cola.put(texto_limpio)
                        else:
                            print("[Jarvis] Activo — escuchando...", flush=True)
                        continue

                    if self.activo:
                        if ahora - self._ultimo_activacion > TIEMPO_ESPERA_ACTIVO:
                            self.activo = False
                            print("[Jarvis] Modo espera — di 'Jarvis' para activar.", flush=True)
                        else:
                            self._ultimo_activacion = ahora
                            self.cola.put(texto)

                except sr.WaitTimeoutError:
                    if self.activo and time.time() - self._ultimo_activacion > TIEMPO_ESPERA_ACTIVO:
                        self.activo = False
                        print("[Jarvis] Modo espera.", flush=True)
                except sr.UnknownValueError:
                    pass
                except sr.RequestError as e:
                    print(f"[Jarvis] Error de reconocimiento de voz: {e}", flush=True)
                except Exception as e:
                    print(f"[Jarvis] Error en módulo de voz: {e}", flush=True)

    def iniciar(self, sr) -> bool:
        try:
            self._hilo = threading.Thread(
                target=self._escuchar,
                args=(sr,),
                daemon=True
            )
            self._hilo.start()
            return True
        except Exception as e:
            print(f"[Jarvis] No se pudo iniciar el micrófono: {e}", flush=True)
            return False


def iniciar_escucha_voz() -> queue.Queue | None:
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
    m = COMANDO_PROGRAMAR.search(texto)
    if m:
        return "programar", m.group(1).strip()
    return "conversar", texto.strip()
