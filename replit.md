# Jarvis — Asistente Inteligente Autónomo

Asistente virtual autónomo en Python que usa Google Gemini para conversar, auto-programarse nuevas capacidades, editar su propio código y gestionar un workspace de módulos.

## Run & Operate

- `python3 jarvis/main.py` — inicia Jarvis en modo texto (+ voz en PC local con micrófono)
- Workflow **Jarvis** en Replit — la consola interactiva principal

## Stack

- Python 3.12
- Google Gemini 2.5 Flash (via `google-genai`)
- `python-dotenv` para variables de entorno
- `SpeechRecognition` + `pyaudio` (para voz local, no disponible en Replit)
- pnpm workspaces, Node.js 24, TypeScript 5.9 (infraestructura base del repo)

## Donde viven las cosas

- `jarvis/main.py` — punto de entrada, bucle híbrido texto+voz, detección de intenciones
- `jarvis/core/cerebro.py` — motor Gemini: programar, conversar, auto-corrección, edición
- `jarvis/core/cerebro_fc.py` — modo Function Calling avanzado: lectura/escritura de archivos con herramientas nativas
- `jarvis/core/capacidades.py` — registro de capacidades del núcleo + módulos instalados
- `jarvis/core/seguridad.py` — candado de seguridad: bloquea código peligroso y archivos del núcleo
- `jarvis/core/gestor_workspace.py` — CRUD de archivos y directorios del workspace
- `jarvis/core/voz.py` — reconocimiento de voz continuo (español Perú), activación por "Jarvis"
- `jarvis/modulos/` — módulos generados dinámicamente por Jarvis

## Comandos disponibles en la consola

| Comando | Acción |
|---|---|
| `programa [descripción]` | Genera e integra un módulo Python |
| `agregate [capacidad]` | Jarvis se auto-programa una nueva capacidad |
| `¿puedes [desc]?` | Verifica si Jarvis tiene esa capacidad |
| `crea el proyecto [desc]` | Crea proyecto multi-archivo con estructura |
| `lee el archivo [ruta]` | Muestra contenido de un archivo |
| `edita el archivo [ruta]: [instrucción]` | Edita un archivo con Gemini |
| `analiza y modifica [instrucción]` | Modo Function Calling avanzado |
| `muestra el workspace` | Árbol de archivos del workspace |
| `muestra las capacidades` | Lista todo lo que sabe hacer |
| `salir` | Termina el programa |
| cualquier otra cosa | Conversación libre con Gemini |

## Arquitectura / Decisiones

- **Bucle de auto-corrección infinita**: cuando genera un módulo, lo prueba importándolo en memoria. Si falla, manda el error exacto a Gemini para corrección quirúrgica y repite hasta que funcione.
- **Doble motor**: `cerebro.py` para generación de código estándar; `cerebro_fc.py` para Function Calling nativo donde Gemini decide autónomamente qué archivos leer/escribir.
- **Candado de seguridad**: antes de guardar o ejecutar cualquier código, `seguridad.py` bloquea patrones destructivos (`os.remove`, `eval`, `exec`, etc.) y acceso a archivos del núcleo.
- **Modo voz**: diseñado para PC local con micrófono. En Replit funciona solo por texto; el hilo de voz falla silenciosamente y el sistema sigue operando.
- **Auto-expansión**: Jarvis puede generarse nuevas capacidades a sí mismo y cargarlas en caliente sin reiniciar.

## Secrets requeridos

- `GEMINI_API_KEY` — API Key de Google Gemini (https://aistudio.google.com/app/apikey)

## User preferences

- El asistente se dirige al usuario como "Señor" de forma natural y elegante.
- Modelo usado: `gemini-2.5-flash`

## Gotchas

- El archivo `jarvis/.env` existe para uso local en Windows. En Replit, la API key viene de los Secrets.
- `pyaudio` y reconocimiento de voz no funcionan en Replit (sin micrófono); el hilo de voz se desactiva automáticamente.
- No modificar los archivos del núcleo (`core/cerebro.py`, `core/seguridad.py`, etc.) directamente — usar el comando `edita el archivo` para que Jarvis lo haga con sus protecciones.

## Pointers

- Ver el skill `pnpm-workspace` para la estructura del monorepo base.
