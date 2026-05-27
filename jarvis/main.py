#!/usr/bin/env python3
"""
Jarvis — Asistente Virtual Autónomo
=====================================
Uso:
  python main.py    → modo híbrido: texto + voz simultáneos en la misma ventana.
                      El hilo de voz arranca en segundo plano automáticamente.
                      Si no hay micrófono disponible, sigue funcionando solo por texto.

Comandos:
  "programa [desc]"                    → genera módulo Python
  "agregate [capacidad]"               → Jarvis se autoprograma
  "¿puedes [desc]?" / "puedes [desc]"  → verifica capacidad
  "crea el proyecto [desc]"            → proyecto multi-archivo
  "lee el archivo [ruta]"              → muestra contenido
  "edita el archivo [ruta]: [instr]"   → edita con Gemini
  "muestra el workspace"               → árbol de archivos
  "muestra las capacidades"            → todo lo que sabe hacer
  "salir"                              → termina
  cualquier otra cosa                  → conversación libre
"""

import sys
import os
import queue
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.cerebro import (
    programar, conversar, verificar_capacidad,
    auto_expandirse, leer_archivo_workspace,
    editar_archivo_workspace, crear_proyecto_estructurado,
    recordar_tema,
)
from core.cerebro_fc import ejecutar_con_herramientas
from core.gestor_workspace import listar_workspace
from core.capacidades import resumen_para_gemini
from core.voz import iniciar_escucha_voz, parsear_comando
from core.memoria import total_entradas, primera_fecha, ultima_fecha, fecha_hora_actual, guardar_intercambio
from core.sistema_os import detectar_y_ejecutar_os
from core.pip_auto import ejecutar_con_auto_pip
from core.voz_salida import hablar_async, silenciar, activar, esta_activa

BANNER = r"""
     _ ___  ____  _   _ ___ ____
    | |  _ \|  _ \| | | |_ _/ ___|
 _  | | |_) | |_) | | | || |\___ \
| |_| |  __/|  __/| |_| || | ___) |
 \___/|_|   |_|    \___/|___|____/

  Autónomo · Texto + Voz Simultáneos · Auto-expansión
"""
SEP = "─" * 54

_TRIGGERS_PROGRAMAR = (
    "programa ", "desarrolla ", "escribe un ", "escribe una ",
    "genera un ", "genera una ", "construye ", "implementa ",
    "haz un ", "haz una ", "crea un script", "crea una función",
    "crea un módulo", "crea una clase",
)
_TRIGGERS_AUTOEXPANSION = (
    "agregate ", "agrégrate ", "intégrate ", "integra en ti ",
    "agrega a ti ", "añádete ", "añade a ti mismo ",
    "créate la función", "créate la capacidad", "créate un ",
    "programate ", "prográmate ", "agrega la capacidad",
    "instálate ", "incorpórate ",
)
_TRIGGERS_PROYECTO = (
    "crea el proyecto", "crea un proyecto", "crea una estructura",
    "estructura el proyecto", "proyecto completo", "proyecto con carpetas",
    "genera el proyecto", "arma el proyecto", "múltiples archivos",
)
_TRIGGERS_CAPACIDAD = (
    "¿puedes ", "puedes ", "¿sabes ", "sabes ", "¿eres capaz",
    "eres capaz", "¿tienes la capacidad", "tienes la capacidad",
    "¿tienes ", "¿podrías ", "podrías ", "¿serías capaz",
)
_TRIGGERS_LEE = (
    "lee el archivo ", "muestra el archivo ", "abre el archivo ",
    "muéstrame el archivo ", "lee el código de ", "ver archivo ",
)
_TRIGGERS_FC = (
    "analiza y modifica ", "analiza y mejora ", "analiza y corrige ",
    "analiza y actualiza ", "parchea ", "parchear ",
    "revisa y modifica ", "revisa y mejora ", "revisa y corrige ",
    "con function calling ", "auto-programa ", "autoprograma ",
    "modifica con ia ", "usa las herramientas ",
)

_TRIGGERS_EDITA = (
    "edita el archivo ", "modifica el archivo ", "cambia el archivo ",
    "actualiza el archivo ", "editar el archivo ",
)
_TRIGGERS_WORKSPACE = (
    "muestra el workspace", "lista el workspace", "muestra la estructura",
    "qué tienes", "qué has creado", "lista los módulos",
    "muestra los archivos", "estructura actual", "árbol de archivos",
)
_TRIGGERS_CAPACIDADES = (
    "muestra las capacidades", "lista las capacidades", "qué puedes hacer",
    "cuáles son tus capacidades", "qué sabes hacer", "tus habilidades",
    "qué tienes instalado",
)
_TRIGGERS_OS = (
    "abre ", "entra a ", "navega a ", "ve a la página ",
    "abre la página ", "busca en google ", "ejecuta el comando ",
    "corre el comando ", "lanza ", "inicia ",
)
_TRIGGERS_SILENCIAR = (
    "silencia tu voz", "silencia la voz", "cállate", "modo silencio",
    "apaga tu voz", "apaga la voz", "sin voz", "no hables",
)
_TRIGGERS_ACTIVAR_VOZ = (
    "activa tu voz", "activa la voz", "habla de nuevo", "vuelve a hablar",
    "enciende tu voz", "enciende la voz", "modo voz",
)
_TRIGGERS_RECORDAR = (
    "recuerda ", "recuérdame ", "recuérdame sobre ",
    "¿recuerdas ", "recuerdas ", "¿te acuerdas ", "te acuerdas ",
    "¿qué sabes sobre ", "qué sabes sobre ",
    "¿qué hemos hablado ", "qué hemos hablado ",
    "busca en tu memoria ", "busca en memoria ",
    "¿hablamos de ", "hablamos de ", "¿hablamos sobre ", "hablamos sobre ",
    "¿alguna vez hablamos ", "alguna vez hablamos ",
    "¿te mencioné ", "te mencioné ", "¿te dije algo sobre ", "te dije algo sobre ",
    "¿tengo algo guardado ", "tienes algo sobre ", "¿tienes algo sobre ",
    "resume lo que sabes sobre ", "resume lo que recuerdas ",
    "¿qué recuerdas de ", "qué recuerdas de ", "¿qué recuerdas sobre ", "qué recuerdas sobre ",
    "dime lo que sabes sobre ", "cuéntame lo que recuerdas de ",
    "busca en el historial ", "revisa tu memoria ",
    "¿en algún momento ", "en algún momento hablamos ",
    "¿tenemos conversaciones sobre ", "¿hay algo en tu memoria sobre ",
)

_lock_print = threading.Lock()


def _print(*args, reprompt: bool = True, **kwargs):
    """Print thread-safe con re-impresión del prompt."""
    with _lock_print:
        sys.stdout.write("\r" + " " * 4 + "\r")  # limpia línea del prompt
        print(*args, **kwargs)
        if reprompt:
            sys.stdout.write("► ")
            sys.stdout.flush()


def _detectar(texto: str) -> tuple[str, str | None, str | None]:
    t = texto.lower().strip()

    if t in ("salir", "exit", "quit", "apagar", "cerrar"):
        return "salir", None, None

    for tr in _TRIGGERS_SILENCIAR:
        if tr in t:
            return "silenciar_voz", None, None

    for tr in _TRIGGERS_ACTIVAR_VOZ:
        if tr in t:
            return "activar_voz", None, None

    for tr in _TRIGGERS_WORKSPACE:
        if tr in t:
            return "workspace", None, None

    for tr in _TRIGGERS_CAPACIDADES:
        if tr in t:
            return "capacidades", None, None

    for tr in _TRIGGERS_CAPACIDAD:
        if t.startswith(tr):
            return "verificar", texto[len(tr):].rstrip("?").strip(), None

    for tr in _TRIGGERS_AUTOEXPANSION:
        if t.startswith(tr):
            return "autoexpandir", texto[len(tr):].strip(), None

    for tr in _TRIGGERS_PROYECTO:
        if tr in t:
            return "proyecto", texto.strip(), None

    for tr in _TRIGGERS_FC:
        if t.startswith(tr):
            return "fc", texto[len(tr):].strip(), None

    for tr in _TRIGGERS_EDITA:
        if t.startswith(tr):
            resto = texto[len(tr):].strip()
            if ":" in resto:
                ruta, instruccion = resto.split(":", 1)
                return "editar", ruta.strip(), instruccion.strip()
            return "editar", resto, None

    for tr in _TRIGGERS_LEE:
        if t.startswith(tr):
            return "leer", texto[len(tr):].strip(), None

    for tr in _TRIGGERS_RECORDAR:
        if t.startswith(tr) or tr in t:
            # Extraer el tema: todo lo que viene después del trigger
            if t.startswith(tr):
                tema = texto[len(tr):].rstrip("?").strip()
            else:
                idx = t.index(tr)
                tema = texto[idx + len(tr):].rstrip("?").strip()
            # Si no queda tema, usar el texto completo como consulta libre
            return "recordar", tema or texto, None

    for tr in _TRIGGERS_PROGRAMAR:
        if t.startswith(tr):
            return "programar", texto[len(tr):].strip(), None

    if t.startswith("crea ") and not any(tr in t for tr in ("crea el proyecto", "crea un proyecto")):
        return "programar", texto[5:].strip(), None

    # Control del sistema operativo (URLs, apps, comandos shell)
    resultado_os = detectar_y_ejecutar_os(texto)
    if resultado_os:
        return "os_control", resultado_os, None

    return "conversar", texto.strip(), None


def _manejar(texto: str, fuente: str = "texto") -> bool:
    tipo, arg1, arg2 = _detectar(texto)

    if tipo == "salir":
        hablar_async("Hasta luego, Señor.")
        _print("\n  Hasta luego, Señor.", reprompt=False)
        return False

    elif tipo == "silenciar_voz":
        silenciar()
        _print(f"\n{SEP}\n  Modo silencio activado, Señor.\n{SEP}")
        return True

    elif tipo == "activar_voz":
        activar()
        msg = "Voz activada. De nuevo a su servicio, Señor."
        _print(f"\n{SEP}\n  {msg}\n{SEP}")
        hablar_async(msg)
        return True

    elif tipo == "workspace":
        _print(f"\n{SEP}\n{listar_workspace()}\n{SEP}")

    elif tipo == "capacidades":
        _print(f"\n{SEP}\n{resumen_para_gemini()}\n{SEP}")

    elif tipo == "verificar":
        resp = verificar_capacidad(arg1 or texto)
        _print(f"\n{SEP}\n  {resp}\n{SEP}")
        hablar_async(resp)

    elif tipo == "fc":
        instruccion = arg1 or texto
        _print(f"\n  Modo Function Calling activo, Señor. Analizando...\n{SEP}", reprompt=False)
        try:
            ejecutar_con_herramientas(instruccion)
        except Exception as e:
            print(f"  ⚠  Error en Function Calling: {e}", flush=True)
        _print(SEP)

    elif tipo == "autoexpandir":
        if not arg1:
            _print("  ¿Qué capacidad desea que me integre, Señor?")
        else:
            _print(f"\n{SEP}", reprompt=False)
            auto_expandirse(arg1)
            _print(SEP)

    elif tipo == "proyecto":
        _print(f"\n  Entendido, Señor. Diseñando proyecto...\n{SEP}", reprompt=False)
        crear_proyecto_estructurado(arg1 or texto)
        _print(SEP)

    elif tipo == "recordar":
        tema = arg1 or texto
        _print(f"\n  Buscando en memoria: '{tema}'...\n{SEP}", reprompt=False)
        try:
            resp = recordar_tema(tema)
            _print(f"\n{SEP}\n  {resp}\n{SEP}")
            hablar_async(resp)
        except Exception as e:
            _print(f"  ⚠  Error al buscar en memoria: {e}")

    elif tipo == "programar":
        if not arg1:
            _print("  ¿Qué desea que programe, Señor?")
        else:
            _print(f"\n  Entendido, Señor. Trabajando en: '{arg1}'\n{SEP}", reprompt=False)
            programar(arg1)
            _print(SEP)

    elif tipo == "leer":
        _print(f"\n{SEP}\n{leer_archivo_workspace(arg1 or texto)}\n{SEP}")

    elif tipo == "editar":
        ruta = arg1 or ""
        instruccion = arg2
        if not ruta:
            _print("  Indique la ruta del archivo, Señor.")
        elif not instruccion:
            _print("  Formato: 'edita el archivo ruta: instrucción'")
        else:
            _print(f"\n  Editando '{ruta}'...\n{SEP}", reprompt=False)
            editar_archivo_workspace(ruta, instruccion)
            _print(SEP)

    elif tipo == "os_control":
        _print(f"\n{SEP}\n  {arg1}\n{SEP}")
        hablar_async(arg1)

    elif tipo == "conversar":
        try:
            respuesta = conversar(arg1 or texto)
            _print(f"\n{SEP}\n  {respuesta}\n{SEP}")
            hablar_async(respuesta)
        except Exception as e:
            _print(f"  Error al contactar Gemini: {e}")

    return True


# ─── Hilo de lectura de teclado ─────────────────────────────────────────────

def _hilo_stdin(cola: queue.Queue):
    """Lee stdin de forma no bloqueante en un hilo daemon."""
    while True:
        try:
            linea = sys.stdin.readline()
            if not linea:
                cola.put(("__eof__", None))
                break
            texto = linea.strip()
            if texto:
                cola.put(("texto", texto))
        except Exception:
            cola.put(("__eof__", None))
            break


# ─── Bucle híbrido principal ─────────────────────────────────────────────────

def arrancar():
    print(BANNER)

    # ── Estado de memoria ──────────────────────────────────────
    hoy = fecha_hora_actual()
    print(f"  {hoy}")
    total = total_entradas()
    if total > 0:
        primera = primera_fecha()
        ultima  = ultima_fecha()
        print(f"  Memoria activa: {total} entradas guardadas")
        if primera and primera != ultima:
            print(f"  Primer registro: {primera}")
        print(f"  Última sesión:  {ultima}")
    else:
        print("  Primera sesión — comenzando a construir memoria permanente.")
    print()

    cola_central: queue.Queue = queue.Queue()

    # 1. Hilo de teclado
    threading.Thread(
        target=_hilo_stdin,
        args=(cola_central,),
        daemon=True,
        name="stdin-reader",
    ).start()

    # 2. Hilo de voz (arranque en segundo plano, falla silenciosamente si no hay mic)
    voz_cola = iniciar_escucha_voz()
    voz_disponible = voz_cola is not None

    if voz_disponible:
        def _puente_voz():
            while True:
                try:
                    texto_voz = voz_cola.get(timeout=1)
                    if texto_voz:
                        cola_central.put(("voz", texto_voz))
                except queue.Empty:
                    pass
        threading.Thread(
            target=_puente_voz,
            daemon=True,
            name="voz-bridge",
        ).start()
        print("Modo híbrido activo — texto y voz escuchando simultáneamente.")
        print('Di "Jarvis" para activar la voz. Escribe libremente en cualquier momento.')
    else:
        print("Modo texto activo (micrófono no disponible en este entorno).")
        print("En tu PC local con micrófono, ambos modos arrancan automáticamente.")

    print(f"\n{SEP}\n")
    sys.stdout.write("► ")
    sys.stdout.flush()

    # 3. Bucle central: consume tanto texto como voz de la misma cola
    try:
        while True:
            try:
                fuente, texto = cola_central.get(timeout=0.15)

                if fuente == "__eof__":
                    print("\n\n  Hasta luego, Señor.")
                    break

                if fuente == "voz":
                    with _lock_print:
                        sys.stdout.write(f"\r[VOZ] {texto}\n")
                        sys.stdout.flush()
                    tipo_voz, arg_voz = parsear_comando(texto)
                    entrada = arg_voz if arg_voz else texto
                    if not _manejar(entrada, fuente="voz"):
                        break

                elif fuente == "texto":
                    if not _manejar(texto, fuente="texto"):
                        break

            except queue.Empty:
                pass

    except KeyboardInterrupt:
        print("\n\n  Sistema detenido. Hasta luego, Señor.")


if __name__ == "__main__":
    arrancar()
