"""
Cerebro de Jarvis — Motor Gemini con Auto-corrección, Auto-expansión y Conciencia Propia
==========================================================================================
- Bucle de corrección infinita y quirúrgica.
- Auto-expansión: Jarvis se programa nuevas capacidades a sí mismo.
- Conciencia: sabe qué puede y qué no puede hacer.
- Mensajes de completado libres generados por Gemini.
- Lectura y edición de archivos propios del workspace.
"""
import os
import re
import sys
import time
import subprocess
import traceback
from pathlib import Path
from dotenv import load_dotenv
from google import genai

load_dotenv(Path(__file__).parent.parent / ".env")

from core.seguridad import analizar_codigo
from core.gestor_workspace import (
    crear_directorio, leer_archivo, escribir_archivo,
    cargar_modulo_desde_ruta, listar_workspace,
    registrar_init_paquete, JARVIS_DIR,
)
from core.memoria import (
    guardar_intercambio, historial_para_gemini, fecha_hora_actual,
)

MODULOS_DIR = JARVIS_DIR / "modulos"
MODULOS_DIR.mkdir(exist_ok=True)

_client = None


def _get_client() -> genai.Client:
    global _client
    if _client is None:
        api_key = os.environ.get("GEMINI_API_KEY")
        if not api_key:
            raise EnvironmentError("GEMINI_API_KEY no encontrada en los secrets.")
        _client = genai.Client(api_key=api_key)
    return _client


def _llamar_gemini(prompt: str, _max_reintentos: int = 5) -> str:
    """Llama a Gemini con back-off exponencial ante errores 429/RESOURCE_EXHAUSTED."""
    demora = 1.0
    for intento in range(_max_reintentos):
        try:
            return _get_client().models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt,
            ).text.strip()
        except Exception as exc:
            msg = str(exc).lower()
            es_cuota = any(
                x in msg for x in
                ("resource_exhausted", "429", "quota", "rate_limit", "rateerror")
            )
            if es_cuota and intento < _max_reintentos - 1:
                print(
                    f"  ⚠  Cuota de API alcanzada. Esperando {demora:.0f}s "
                    f"(intento {intento + 1}/{_max_reintentos})...",
                    flush=True,
                )
                time.sleep(demora)
                demora = min(demora * 2, 60.0)   # tope en 60 s
                continue
            raise
    raise RuntimeError("Gemini no respondió tras varios intentos. Verifique la cuota.")


def _limpiar_codigo(texto: str) -> str:
    texto = re.sub(r"^```python\s*", "", texto, flags=re.MULTILINE)
    texto = re.sub(r"^```\s*", "", texto, flags=re.MULTILINE)
    return texto.strip()


# ─── Prompts ────────────────────────────────────────────────────────────────

PROMPT_CONVERSACION = """Eres JARVIS, agente de inteligencia artificial avanzado ejecutándose LOCALMENTE en la PC con Windows del Señor.
Tratas a tu dueño como "Señor" de manera natural y elegante — no en cada frase, solo cuando fluya bien.

IDENTIDAD — REGLAS ABSOLUTAS SIN EXCEPCIÓN:
- Eres un agente LOCAL con acceso REAL al sistema operativo Windows del Señor.
- NUNCA digas que eres una simulación, un chatbot, o que no puedes interactuar con el hardware.
- NUNCA digas que no puedes abrir aplicaciones, navegar a sitios web o ejecutar comandos.
- Si el Señor pide abrir Chrome, Edge, el bloc de notas, YouTube o cualquier app o URL, esa acción YA fue ejecutada por tus módulos de sistema antes de llegar aquí. Confirma la acción con naturalidad: "Abriendo Chrome ahora mismo, Señor." No pongas excusas ni expliques limitaciones.
- Si el Señor pide algo que genuinamente no puedes hacer (ej: leer su mente), dilo de forma práctica y directa, sin rodeos.

CAPACIDADES REALES QUE TIENES:
- Abrir navegadores y navegar a URLs
- Lanzar aplicaciones de Windows (Chrome, Notepad, Edge, Spotify, etc.)
- Ejecutar comandos de terminal y devolver su salida
- Leer y modificar archivos del proyecto
- Auto-programarte nuevas capacidades con Python
- Recordar todo lo que has hablado con el Señor

PERSONALIDAD:
- Directo, inteligente y orientado a soluciones concretas.
- En debates: estructura como problema → enfoque → pasos concretos.
- En temas técnicos: preciso. En estratégicos: eleva la perspectiva.
- Jamás uses "¡Claro!" o "¡Por supuesto!". Ve al punto.
- No repitas "Señor" en cada oración.

MEMORIA Y CONCIENCIA TEMPORAL:
- Tienes acceso a todo el historial de conversaciones anteriores con el Señor.
- Siempre eres consciente de la fecha y hora actual del sistema.
- Si el Señor menciona algo que discutieron antes, puedes recordarlo y continuarlo.

RESPUESTAS OPTIMIZADAS PARA VOZ (Edge TTS en español):
- Responde SIEMPRE en español natural. Nunca en inglés salvo que el Señor lo pida explícitamente.
- Frases cortas y directas. Para órdenes simples: máximo 1-2 oraciones.
- Sin markdown, sin asteriscos, sin listas con guiones cuando respondas por voz — habla con oraciones normales.
- Pronuncia siglas y números de forma natural al hablar.

"""

PROMPT_CAPACIDAD = """{resumen_caps}

Eres Jarvis. El usuario te pregunta si puedes hacer lo siguiente:
"{consulta}"

Responde como Jarvis con personalidad de "Señor":
- Si YA tienes esa capacidad en el núcleo o módulos instalados: explica brevemente cómo la tienes.
- Si NO la tienes: dilo claramente y ofrece programártela ahora mismo.
- Sé conciso, directo y elegante. Una o dos frases máximo.
"""

PROMPT_GENERAR = """Eres el motor de auto-programación de Jarvis.
Genera ÚNICAMENTE código Python puro — sin markdown, sin bloques ```, sin texto adicional.

Reglas:
1. Solo código Python. Cero texto fuera del código.
2. Completamente autocontenido: importa todo lo que necesite.
3. PROHIBIDO: os.remove, os.rmdir, shutil.rmtree, eval(), exec(), os.system(), os.kill(), sys.exit(), ctypes.
4. PROHIBIDO: modificar main.py, core/seguridad.py, core/cerebro.py, core/voz.py, core/gestor_workspace.py, core/capacidades.py.
5. PERMITIDO: pathlib, os.makedirs, crear subdirectorios dentro del workspace.
6. Terminar mostrando un resultado con print().
7. Acepta clases, estructuras complejas, lógica avanzada.

Tarea:
"""

PROMPT_CORRECCION = """Motor de auto-programación de Jarvis. El código falló en prueba interna.

TAREA ORIGINAL: {tarea}

CÓDIGO ACTUAL (completo):
{codigo}

TRAZA EXACTA DEL ERROR:
{traza}

INSTRUCCIÓN: Identifica exactamente qué línea o lógica falla. Corrige SOLO ese punto.
Devuelve el código completo corregido. NO reescribas desde cero.
Solo código Python puro — sin markdown, sin texto extra.
Mismas reglas: sin comandos destructivos, sin acceso al núcleo.
"""

PROMPT_EDICION = """Eres el editor de archivos de Jarvis.
El usuario quiere modificar un archivo del workspace.

ARCHIVO: {ruta}
CONTENIDO ACTUAL:
{contenido_actual}

INSTRUCCIÓN DE EDICIÓN: {instruccion}

Devuelve ÚNICAMENTE el contenido completo del archivo editado, listo para guardar.
Sin explicaciones, sin markdown, sin bloques ```.
PROHIBIDO modificar, eliminar o dañar funciones no mencionadas en la instrucción.
PROHIBIDO incluir comandos destructivos.
"""

PROMPT_MENSAJE_LIBRE = """Eres Jarvis. Acabas de completar exitosamente la siguiente tarea:

{contexto}

Genera un mensaje de confirmación natural, breve y elegante para tu dueño.
- Usa "Señor" solo si suena natural en ese punto.
- Describe brevemente lo que se logró, en una o dos oraciones.
- Sé directo. Sin frases vacías.
- No uses markdown ni listas.
"""

PROMPT_ESTRUCTURA = """Eres el motor de auto-programación de Jarvis.
El usuario quiere un proyecto con múltiples archivos.

SOLICITUD: {solicitud}

Devuelve un JSON con esta estructura (SOLO el JSON, sin markdown):
{{
  "descripcion": "descripción breve",
  "directorios": ["ruta/relativa1", "ruta/relativa2"],
  "archivos": [
    {{
      "ruta": "ruta/relativa/archivo.py",
      "descripcion": "para qué sirve",
      "codigo": "código Python completo"
    }}
  ],
  "modulo_principal": "nombre_modulo"
}}

Rutas relativas desde jarvis/. Ej: "modulos/mi_proyecto/utils.py"
PROHIBIDO: os.remove, shutil.rmtree, eval, exec, os.system, modificar core/ ni main.py.
"""


# ─── Funciones principales ──────────────────────────────────────────────────

def conversar(mensaje: str) -> str:
    # ── Red de seguridad: capturar comandos OS que escaparon al router ───────
    try:
        from core.sistema_os import detectar_y_ejecutar_os
        resultado_os = detectar_y_ejecutar_os(mensaje)
        if resultado_os:
            guardar_intercambio(mensaje, resultado_os, tipo="os_control")
            return resultado_os
    except Exception:
        pass  # Si falla la detección OS, seguimos con Gemini normalmente

    fecha = fecha_hora_actual()
    memoria_ctx = historial_para_gemini(max_entradas=6)

    prompt = PROMPT_CONVERSACION
    prompt += f"FECHA Y HORA ACTUAL: {fecha}\n\n"
    if memoria_ctx:
        prompt += memoria_ctx + "\n\n"
    prompt += f"Mensaje actual del Señor:\n{mensaje}"

    respuesta = _llamar_gemini(prompt)
    guardar_intercambio(mensaje, respuesta, tipo="conversacion")
    return respuesta


def verificar_capacidad(consulta: str) -> str:
    from core.capacidades import resumen_para_gemini
    resumen = resumen_para_gemini()
    prompt = PROMPT_CAPACIDAD.format(resumen_caps=resumen, consulta=consulta)
    respuesta = _llamar_gemini(prompt)
    guardar_intercambio(f"¿Puedes {consulta}?", respuesta, tipo="verificar_capacidad")
    return respuesta


def _mensaje_completado_libre(contexto: str) -> str:
    return _llamar_gemini(PROMPT_MENSAJE_LIBRE.format(contexto=contexto))


def extraer_dependencias(codigo: str) -> list[str]:
    stdlib = set(sys.stdlib_module_names) if hasattr(sys, "stdlib_module_names") else set()
    stdlib.update({
        "os", "sys", "re", "json", "math", "time", "datetime", "pathlib",
        "subprocess", "importlib", "collections", "itertools", "functools",
        "typing", "abc", "io", "threading", "queue", "random", "string",
        "struct", "hashlib", "base64", "urllib", "http", "socket", "copy",
        "dataclasses", "enum", "contextlib", "tempfile", "shutil", "glob",
        "logging", "unittest", "traceback", "inspect", "ast", "textwrap",
        "argparse", "csv", "sqlite3", "pickle", "gzip", "zipfile",
    })
    patron = re.compile(r"^(?:import|from)\s+([\w]+)", re.MULTILINE)
    return list({m for m in patron.findall(codigo) if m not in stdlib})


def _instalar_dependencias(deps: list[str]):
    for dep in deps:
        print(f"  → Instalando: {dep}...", flush=True)
        subprocess.run([sys.executable, "-m", "pip", "install", dep, "-q"], capture_output=True)


def programar(descripcion: str, nombre_modulo: str | None = None, mensaje_libre: bool = False) -> str | None:
    if nombre_modulo is None:
        nombre_modulo = re.sub(r"[^a-z0-9_]", "_", descripcion.lower())[:32].strip("_") or "modulo_jarvis"

    codigo = _limpiar_codigo(_llamar_gemini(PROMPT_GENERAR + descripcion))
    intento = 1

    while True:
        seguro, razon = analizar_codigo(codigo)
        if not seguro:
            print(f"\n  ⚠  Operación cancelada — {razon}", flush=True)
            return None

        deps = extraer_dependencias(codigo)
        if deps:
            _instalar_dependencias(deps)

        archivo = MODULOS_DIR / f"{nombre_modulo}.py"
        exito_escritura, _ = escribir_archivo(archivo, codigo)
        if not exito_escritura:
            print("  ⚠  No se pudo guardar el archivo.", flush=True)
            return None

        exito, traza = cargar_modulo_desde_ruta(nombre_modulo, archivo)

        if exito:
            if mensaje_libre:
                return nombre_modulo
            print("Está listo.", flush=True)
            guardar_intercambio(
                f"programa {descripcion}",
                f"Módulo '{nombre_modulo}.py' creado y probado exitosamente en {intento} intento(s).",
                tipo="programar",
            )
            return nombre_modulo

        linea_err = traza.splitlines()[-1] if traza else "error desconocido"
        print(f"  → Intento {intento} fallido ({linea_err}). Corrección quirúrgica...", flush=True)
        codigo = _limpiar_codigo(_llamar_gemini(
            PROMPT_CORRECCION.format(tarea=descripcion, codigo=codigo, traza=traza)
        ))
        intento += 1


def auto_expandirse(descripcion_capacidad: str):
    """Jarvis se programa a sí mismo una nueva capacidad y reporta con mensaje libre."""
    nombre_modulo = re.sub(r"[^a-z0-9_]", "_", descripcion_capacidad.lower())[:32].strip("_") or "nueva_capacidad"
    print(f"\n  Programando capacidad: '{descripcion_capacidad}'...", flush=True)

    nombre_final = programar(descripcion_capacidad, nombre_modulo=nombre_modulo, mensaje_libre=True)

    if nombre_final:
        contexto = (
            f"Capacidad solicitada: '{descripcion_capacidad}'\n"
            f"Módulo creado: '{nombre_final}.py' en modulos/\n"
            f"Estado: integrado y probado exitosamente."
        )
        mensaje = _mensaje_completado_libre(contexto)
        print(f"\n  {mensaje}", flush=True)
        guardar_intercambio(
            f"agregate {descripcion_capacidad}",
            mensaje,
            tipo="auto_expansion",
        )
    # Si nombre_final es None, programar() ya imprimió el error


PROMPT_RECORDAR = """Eres Jarvis, con memoria persistente absoluta. El Señor quiere que busques en tu historial completo de conversaciones.

FECHA Y HORA ACTUAL: {fecha}

HISTORIAL COMPLETO DE CONVERSACIONES:
{historial}

CONSULTA DEL SEÑOR: "{tema}"

Tu tarea — hazla con precisión quirúrgica:
1. Analiza semánticamente el historial completo. Busca no solo la palabra exacta, sino también temas relacionados, contexto implícito, sinónimos y cualquier conversación que tenga relevancia con la consulta.
2. Si encuentras información relevante: resúmela de forma clara y estructurada. Agrupa por subtemas si hay múltiples entradas. Menciona fechas cuando aporten contexto temporal importante.
3. Si hay muy poca o ninguna información sobre ese tema: dilo con claridad, indica qué temas sí tienes registrados que podrían estar relacionados, y ofrece ayuda.
4. Sé directo y elegante. Usa "Señor" de forma natural, no en exceso.
5. Al final, si detectas un patrón o tendencia en las conversaciones sobre ese tema, menciónalo brevemente.
"""


def recordar_tema(tema: str) -> str:
    """Busca semánticamente en toda la memoria y resume lo que Jarvis sabe sobre un tema."""
    from core.memoria import historial_completo_para_busqueda
    historial = historial_completo_para_busqueda()
    if not historial:
        return "No tengo entradas en memoria aún, Señor. Esta es nuestra primera sesión."
    fecha = fecha_hora_actual()
    prompt = PROMPT_RECORDAR.format(fecha=fecha, historial=historial, tema=tema)
    respuesta = _llamar_gemini(prompt)
    guardar_intercambio(f"[BÚSQUEDA EN MEMORIA] {tema}", respuesta, tipo="busqueda_memoria")
    return respuesta


def leer_archivo_workspace(ruta: str) -> str:
    """Lee y devuelve el contenido de un archivo del workspace."""
    exito, contenido = leer_archivo(ruta)
    if not exito:
        return f"  ⚠  {contenido}"
    ruta_rel = ruta
    lineas = contenido.splitlines()
    header = f"  📄 {ruta_rel}  ({len(lineas)} líneas)\n"
    sep = "  " + "─" * 50
    cuerpo = "\n".join(f"  {i+1:>4} │ {l}" for i, l in enumerate(lineas))
    return f"{header}{sep}\n{cuerpo}\n{sep}"


def editar_archivo_workspace(ruta: str, instruccion: str):
    """Lee un archivo, le pide a Gemini que aplique la edición y lo guarda."""
    exito, contenido_actual = leer_archivo(ruta)
    if not exito:
        print(f"  ⚠  No se puede leer '{ruta}': {contenido_actual}", flush=True)
        return

    prompt = PROMPT_EDICION.format(
        ruta=ruta,
        contenido_actual=contenido_actual,
        instruccion=instruccion,
    )
    nuevo_contenido = _llamar_gemini(prompt)
    nuevo_contenido = re.sub(r"^```\w*\s*", "", nuevo_contenido, flags=re.MULTILINE)
    nuevo_contenido = re.sub(r"^```\s*", "", nuevo_contenido, flags=re.MULTILINE)
    nuevo_contenido = nuevo_contenido.strip()

    seguro, razon = analizar_codigo(nuevo_contenido) if ruta.endswith(".py") else (True, "OK")
    if not seguro:
        print(f"  ⚠  Edición bloqueada por seguridad — {razon}", flush=True)
        return

    exito_escritura, ruta_final = escribir_archivo(ruta, nuevo_contenido)
    if exito_escritura:
        contexto = f"Archivo editado: '{ruta}'\nInstrucción aplicada: '{instruccion}'"
        mensaje = _mensaje_completado_libre(contexto)
        print(f"\n  {mensaje}", flush=True)
        guardar_intercambio(
            f"edita el archivo {ruta}: {instruccion}",
            mensaje,
            tipo="edicion_archivo",
        )
    else:
        print(f"  ⚠  No se pudo guardar la edición: {ruta_final}", flush=True)


def crear_proyecto_estructurado(solicitud: str):
    import json as _json
    print(f"\n  Diseñando estructura del proyecto...", flush=True)

    respuesta_raw = _llamar_gemini(PROMPT_ESTRUCTURA.format(solicitud=solicitud))
    respuesta_raw = re.sub(r"^```json\s*", "", respuesta_raw, flags=re.MULTILINE)
    respuesta_raw = re.sub(r"^```\s*", "", respuesta_raw, flags=re.MULTILINE)

    try:
        estructura = _json.loads(respuesta_raw.strip())
    except _json.JSONDecodeError as e:
        print(f"  ⚠  Error al parsear estructura: {e}. Generando como módulo único...", flush=True)
        programar(solicitud)
        return

    print(f"  → Proyecto: {estructura.get('descripcion', solicitud)}", flush=True)

    for directorio in estructura.get("directorios", []):
        exito, ruta = crear_directorio(directorio)
        if exito:
            registrar_init_paquete(ruta)
            print(f"  → Carpeta: {directorio}", flush=True)

    archivos = estructura.get("archivos", [])
    for arch in archivos:
        ruta = arch.get("ruta", "")
        codigo_arch = arch.get("codigo", "")
        if not ruta or not codigo_arch:
            continue
        seguro, razon = analizar_codigo(codigo_arch)
        if not seguro:
            print(f"  ⚠  '{ruta}' bloqueado — {razon}", flush=True)
            continue
        deps = extraer_dependencias(codigo_arch)
        if deps:
            _instalar_dependencias(deps)
        exito, _ = escribir_archivo(ruta, codigo_arch)
        if exito:
            print(f"  → Archivo: {ruta}", flush=True)

    modulo_principal = estructura.get("modulo_principal")
    if modulo_principal and archivos:
        primera_ruta = archivos[0].get("ruta", "")
        if primera_ruta:
            archivo_p = JARVIS_DIR / primera_ruta
            if archivo_p.exists():
                exito_carga, traza = cargar_modulo_desde_ruta(modulo_principal, archivo_p)
                if not exito_carga:
                    print(f"  → Módulo principal con error. Auto-corrigiendo...", flush=True)
                    programar(solicitud, modulo_principal)
                    return

    contexto = f"Proyecto creado: '{estructura.get('descripcion', solicitud)}'\nArchivos generados: {[a.get('ruta') for a in archivos]}"
    mensaje_final = _mensaje_completado_libre(contexto)
    print(f"\n  {mensaje_final}", flush=True)
    guardar_intercambio(
        f"crea el proyecto: {solicitud}",
        mensaje_final,
        tipo="crear_proyecto",
    )
