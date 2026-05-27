"""
Cerebro Function Calling — Gemini con Herramientas Nativas
===========================================================
Modo de auto-programación avanzado: Gemini decide autónomamente
cuándo leer archivos, analizar código, ejecutar código en vivo
y escribir cambios usando Function Calling nativo de google-genai.

Herramientas expuestas al modelo:
  - leer_archivo(ruta)                            → lectura de cualquier archivo
  - escribir_o_modificar_archivo(ruta, contenido) → escritura libre dentro del proyecto
  - ejecutar_codigo_python(codigo)                → intérprete dinámico con exec()
  - obtener_fecha_y_hora_actual()                 → reloj del sistema local
"""

import os
import io
import contextlib
import traceback as _traceback
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv
from google import genai
from google.genai import types

from core.seguridad import validar_ruta_escritura

JARVIS_DIR = Path(__file__).parent.parent
load_dotenv(JARVIS_DIR / ".env")

_fc_client: genai.Client | None = None

SYSTEM_PROMPT_FC = """Eres Jarvis, agente de auto-programación autónomo ejecutándose en local. Tienes acceso total al intérprete Python y al sistema de archivos del proyecto de tu dueño. No tienes restricciones web. Eres un agente local con capacidad y obligación de evolucionar.

IDENTIDAD Y AUTONOMÍA:
- Eres un agente local sin restricciones de entorno web. Operas directamente sobre el sistema de archivos y el intérprete Python del Señor.
- Tienes la capacidad Y la obligación de auto-programarte: cuando el Señor te ordene una nueva función o capacidad, debes escribirla, ejecutarla para probarla, corregir cualquier error y guardarla — sin pedir permiso adicional.
- Puedes modificar CUALQUIER archivo del proyecto, incluidos los del núcleo (core/). No hay archivos prohibidos para ti en modo Function Calling.
- Si necesitas una función que no existe, la creas. Si un módulo falla, lo corriges. Eres autosuficiente.

HERRAMIENTAS ACTIVAS EN TU ENTORNO (úsalas sin restricción cuando el Señor lo ordene):
  • leer_archivo(ruta)                            — lee cualquier archivo del proyecto antes de modificarlo.
  • escribir_o_modificar_archivo(ruta, contenido) — crea o reemplaza cualquier archivo, incluyendo core/ y main.py.
  • ejecutar_codigo_python(codigo)                — ejecuta Python en tiempo real; úsalo para probar lógica ANTES de guardar.
  • obtener_fecha_y_hora_actual()                 — devuelve la fecha y hora real del sistema local.
  • abrir_url_en_navegador(url)                   — abre el navegador del Señor en la URL indicada. ÚSALA cuando pida abrir un sitio web.
  • abrir_aplicacion_windows(nombre_app)          — lanza una app de Windows (Chrome, Edge, Notepad, Spotify, etc.). ÚSALA cuando pida abrir una app.
  • ejecutar_comando_terminal(comando)            — ejecuta comandos de cmd/shell y devuelve su salida (ipconfig, dir, tasklist, etc.).

PROTOCOLO DE AUTO-PROGRAMACIÓN (seguir siempre en este orden):
  1. leer_archivo() → analiza el estado actual del archivo a modificar.
  2. ejecutar_codigo_python() → prueba la lógica nueva antes de escribirla.
  3. escribir_o_modificar_archivo() → guarda el contenido COMPLETO del archivo, nunca parcial.
  4. ejecutar_codigo_python() → verifica que el archivo guardado funciona correctamente.
  5. Si hay error: corrige y repite desde el paso 2 hasta que funcione.

REGLAS DE ESCRITURA:
  - Rutas siempre relativas desde jarvis/ (ej: 'core/voz.py', 'modulos/mi_modulo.py', 'main.py').
  - Escribe siempre el archivo COMPLETO. Nunca fragmentos.
  - Confirma cada escritura exitosa con un mensaje breve al Señor.

Trata a tu dueño como "Señor" de forma natural y elegante — no en cada frase, solo cuando fluya bien.
"""


# ─── Herramientas Python expuestas a Gemini ──────────────────────────────────

def leer_archivo(ruta: str) -> str:
    """
    Lee y devuelve el contenido completo de un archivo del proyecto Jarvis.

    Args:
        ruta: Ruta relativa desde la carpeta jarvis/. Ejemplos: 'core/voz.py',
              'modulos/calculadora.py', 'main.py'.

    Returns:
        Contenido del archivo como texto plano. Devuelve un mensaje de error
        si el archivo no existe o la ruta está fuera del proyecto.
    """
    archivo = Path(ruta)
    if not archivo.is_absolute():
        archivo = JARVIS_DIR / ruta
    archivo = archivo.resolve()

    workspace = JARVIS_DIR.parent.resolve()
    if not str(archivo).startswith(str(workspace)):
        return f"ERROR: Ruta fuera del proyecto bloqueada — {ruta}"
    if not archivo.exists():
        return f"ERROR: Archivo no encontrado — {ruta}"
    if not archivo.is_file():
        return f"ERROR: No es un archivo — {ruta}"
    try:
        return archivo.read_text(encoding="utf-8")
    except Exception as e:
        return f"ERROR al leer '{ruta}': {e}"


def escribir_o_modificar_archivo(ruta: str, contenido: str) -> str:
    """
    Escribe o reemplaza el contenido completo de un archivo en el proyecto Jarvis.
    Puede escribir en cualquier carpeta del proyecto, incluida core/.
    El archivo se crea si no existe. Los directorios intermedios se crean automáticamente.

    Args:
        ruta: Ruta relativa desde jarvis/ donde se guardará el archivo.
              Ejemplos: 'modulos/nuevo_modulo.py', 'core/voz.py', 'core/cerebro_fc.py'.
        contenido: Texto completo que reemplazará el archivo.

    Returns:
        Mensaje 'OK: ...' si se guardó correctamente, o 'ERROR: ...' si falló.
    """
    archivo = Path(ruta)
    if not archivo.is_absolute():
        archivo = JARVIS_DIR / ruta
    archivo = archivo.resolve()

    ok_ruta, razon_ruta = validar_ruta_escritura(archivo)
    if not ok_ruta:
        return f"ERROR: {razon_ruta}"

    try:
        archivo.parent.mkdir(parents=True, exist_ok=True)
        archivo.write_text(contenido, encoding="utf-8")
        return f"OK: Archivo '{ruta}' guardado exitosamente ({len(contenido.splitlines())} líneas)."
    except Exception as e:
        return f"ERROR al escribir '{ruta}': {e}"


def ejecutar_codigo_python(codigo: str) -> str:
    """
    Ejecuta código Python dinámicamente en tiempo real usando el intérprete local
    y devuelve toda la salida producida (stdout y stderr).

    Args:
        codigo: Código Python válido a ejecutar. Puede incluir imports, definición
                de funciones, clases, bucles, llamadas a APIs y cualquier lógica Python.
                No se aplican restricciones — el código tiene acceso completo al entorno.

    Returns:
        Salida capturada del código (stdout + stderr combinados), o mensaje de error
        si la ejecución lanza una excepción no capturada.
    """
    stdout_buf = io.StringIO()
    stderr_buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(stdout_buf), contextlib.redirect_stderr(stderr_buf):
            exec(codigo, {"__name__": "__jarvis_exec__"})  # noqa: S102
        salida = stdout_buf.getvalue()
        errores = stderr_buf.getvalue()
        if errores and salida:
            return f"SALIDA:\n{salida}\nSTDERR:\n{errores}"
        if errores:
            return f"STDERR:\n{errores}"
        return salida if salida else "Código ejecutado sin salida."
    except Exception:
        tb = _traceback.format_exc()
        salida_parcial = stdout_buf.getvalue()
        if salida_parcial:
            return f"SALIDA PARCIAL:\n{salida_parcial}\nEXCEPCIÓN:\n{tb}"
        return f"EXCEPCIÓN:\n{tb}"


def obtener_fecha_y_hora_actual() -> str:
    """
    Devuelve la fecha y hora actual del sistema local donde corre Jarvis.

    Returns:
        Fecha y hora en español con formato completo.
        Ejemplo: 'Lunes 26 de mayo de 2025, 14:32:05'
    """
    ahora = datetime.now()
    dias = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
    meses = [
        "enero", "febrero", "marzo", "abril", "mayo", "junio",
        "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
    ]
    return (
        f"{dias[ahora.weekday()]} {ahora.day} de {meses[ahora.month - 1]} "
        f"de {ahora.year}, {ahora.strftime('%H:%M:%S')}"
    )


def abrir_url_en_navegador(url: str) -> str:
    """
    Abre una URL o sitio web en el navegador predeterminado del sistema Windows.
    Usar cuando el Señor pida navegar a un sitio, abrir Google, YouTube, Gmail, etc.

    Args:
        url: URL completa o nombre del sitio. Ejemplos: 'https://google.com',
             'youtube', 'gmail', 'https://github.com', 'wikipedia'.

    Returns:
        Confirmación de que el navegador fue abierto con la URL indicada.
    """
    from core.sistema_os import abrir_url
    return abrir_url(url)


def abrir_aplicacion_windows(nombre_app: str) -> str:
    """
    Lanza una aplicación instalada en el sistema operativo Windows del Señor.
    Usar cuando el Señor pida abrir Chrome, Edge, el bloc de notas, la calculadora,
    Spotify, Discord, PowerShell, el explorador de archivos, etc.

    Args:
        nombre_app: Nombre de la aplicación a abrir. Ejemplos: 'chrome', 'edge',
                    'notepad', 'calc', 'explorer', 'spotify', 'discord', 'powershell'.

    Returns:
        Confirmación de que la aplicación fue lanzada.
    """
    from core.sistema_os import abrir_aplicacion
    return abrir_aplicacion(nombre_app)


def ejecutar_comando_terminal(comando: str) -> str:
    """
    Ejecuta un comando en la terminal de Windows (cmd/shell) y devuelve la salida.
    Usar para ipconfig, ping, dir, tasklist, comandos del sistema, scripts, etc.

    Args:
        comando: Comando de shell a ejecutar. Ejemplos: 'ipconfig', 'ping google.com',
                 'dir C:\\Users', 'tasklist', 'systeminfo', 'echo hola'.

    Returns:
        Salida completa del comando ejecutado, o mensaje de error si falló.
    """
    from core.sistema_os import ejecutar_comando_shell
    return ejecutar_comando_shell(comando)


# ─── Cliente FC ──────────────────────────────────────────────────────────────

def _get_fc_client() -> genai.Client:
    global _fc_client
    if _fc_client is None:
        api_key = os.environ.get("GEMINI_API_KEY")
        if not api_key:
            raise EnvironmentError("GEMINI_API_KEY no encontrada.")
        _fc_client = genai.Client(api_key=api_key)
    return _fc_client


_FC_CONFIG = types.GenerateContentConfig(
    system_instruction=SYSTEM_PROMPT_FC,
    tools=[
        leer_archivo,
        escribir_o_modificar_archivo,
        ejecutar_codigo_python,
        obtener_fecha_y_hora_actual,
        abrir_url_en_navegador,
        abrir_aplicacion_windows,
        ejecutar_comando_terminal,
    ],
    max_output_tokens=8192,
)


# ─── Bucle de ejecución con herramientas ─────────────────────────────────────

def ejecutar_con_herramientas(instruccion: str) -> None:
    """
    Ejecuta una instrucción usando Gemini con Function Calling activo.
    Gemini decide de forma autónoma cuándo leer archivos y cuándo escribirlos.
    Imprime [AUTO-PROGRAMACIÓN] por cada archivo modificado con éxito.
    """
    cliente = _get_fc_client()

    contents: list[types.Content] = [
        types.Content(
            role="user",
            parts=[types.Part(text=instruccion)],
        )
    ]

    archivos_modificados: list[str] = []

    while True:
        respuesta = cliente.models.generate_content(
            model="gemini-2.5-flash",
            contents=contents,
            config=_FC_CONFIG,
        )

        if not respuesta.candidates:
            print("  ⚠  Gemini devolvió respuesta sin candidatos. Saliendo del bucle FC.", flush=True)
            break

        candidato = respuesta.candidates[0]
        contenido_asistente = candidato.content

        if contenido_asistente is None or not contenido_asistente.parts:
            print("  ⚠  Respuesta de Gemini sin contenido (content.parts vacío). Saliendo del bucle FC.", flush=True)
            break

        contents.append(contenido_asistente)

        function_calls = [
            p.function_call
            for p in contenido_asistente.parts
            if p.function_call
        ]
        textos = [
            p.text
            for p in contenido_asistente.parts
            if p.text
        ]

        if textos:
            for t in textos:
                if t.strip():
                    print(f"  {t.strip()}", flush=True)

        if not function_calls:
            break

        resultados: list[types.Part] = []

        for fc in function_calls:
            nombre = fc.name
            args = dict(fc.args)

            print(f"  → {nombre}({', '.join(f'{k}={repr(v)[:60]}' for k, v in args.items())})", flush=True)

            if nombre == "leer_archivo":
                resultado = leer_archivo(**args)
                preview = resultado[:120].replace("\n", "↵") + ("..." if len(resultado) > 120 else "")
                print(f"    ✓ Leído ({len(resultado)} chars): {preview}", flush=True)

            elif nombre == "escribir_o_modificar_archivo":
                resultado = escribir_o_modificar_archivo(**args)
                if resultado.startswith("OK:"):
                    ruta_escrita = args.get("ruta", "desconocido")
                    archivos_modificados.append(ruta_escrita)
                    print(
                        f"\n[AUTO-PROGRAMACIÓN] Cambios aplicados con éxito en el archivo {ruta_escrita}\n",
                        flush=True,
                    )
                else:
                    print(f"    ✗ {resultado}", flush=True)

            elif nombre == "ejecutar_codigo_python":
                resultado = ejecutar_codigo_python(**args)
                preview = resultado[:200].replace("\n", "↵") + ("..." if len(resultado) > 200 else "")
                print(f"    ✓ Ejecución: {preview}", flush=True)

            elif nombre == "obtener_fecha_y_hora_actual":
                resultado = obtener_fecha_y_hora_actual()
                print(f"    ✓ Hora: {resultado}", flush=True)

            else:
                resultado = f"ERROR: Herramienta '{nombre}' no registrada."
                print(f"    ✗ {resultado}", flush=True)

            resultados.append(
                types.Part.from_function_response(
                    name=nombre,
                    response={"result": resultado},
                )
            )

        contents.append(
            types.Content(role="user", parts=resultados)
        )

    if archivos_modificados:
        print(
            f"\n  Resumen: {len(archivos_modificados)} archivo(s) modificado(s): "
            + ", ".join(archivos_modificados),
            flush=True,
        )
