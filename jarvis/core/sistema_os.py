"""
core/sistema_os.py — Control del Sistema Operativo local
=========================================================
Permite a Jarvis abrir URLs, aplicaciones y ejecutar comandos
del sistema operativo directamente desde lenguaje natural.
"""

import subprocess
import webbrowser
import sys

# ── Mapeo de nombres naturales → ejecutables Windows ────────────────────────
_APPS_WINDOWS: dict[str, str] = {
    "bloc de notas": "notepad",
    "notepad":       "notepad",
    "calculadora":   "calc",
    "explorador":    "explorer",
    "explorer":      "explorer",
    "paint":         "mspaint",
    "word":          "winword",
    "excel":         "excel",
    "powerpoint":    "powerpnt",
    "cmd":           "cmd",
    "terminal":      "cmd",
    "powershell":    "powershell",
    "chrome":        "chrome",
    "firefox":       "firefox",
    "edge":          "msedge",
    "spotify":       "spotify",
    "discord":       "discord",
    "steam":         "steam",
    "taskmgr":       "taskmgr",
    "administrador de tareas": "taskmgr",
}

# ── URLs directas por nombre ─────────────────────────────────────────────────
_URLS_DIRECTAS: dict[str, str] = {
    "google":    "https://www.google.com",
    "youtube":   "https://www.youtube.com",
    "wikipedia": "https://www.wikipedia.org",
    "gmail":     "https://mail.google.com",
    "github":    "https://www.github.com",
    "twitter":   "https://www.twitter.com",
    "x":         "https://www.x.com",
    "reddit":    "https://www.reddit.com",
    "linkedin":  "https://www.linkedin.com",
    "netflix":   "https://www.netflix.com",
    "chatgpt":   "https://chat.openai.com",
}


def abrir_url(destino: str) -> str:
    """Abre una URL en el navegador predeterminado."""
    destino = destino.strip()

    # Verificar si es un nombre directo registrado
    clave = destino.lower().rstrip(".")
    if clave in _URLS_DIRECTAS:
        url = _URLS_DIRECTAS[clave]
    elif destino.startswith(("http://", "https://", "www.")):
        url = destino if destino.startswith("http") else "https://" + destino
    else:
        # Asumir búsqueda en Google
        url = f"https://www.google.com/search?q={destino.replace(' ', '+')}"

    webbrowser.open(url)
    return f"Abriendo '{url}' en el navegador."


def abrir_aplicacion(nombre: str) -> str:
    """Abre una aplicación por nombre en Windows/Linux/macOS."""
    nombre = nombre.strip()
    clave = nombre.lower()
    ejecutable = _APPS_WINDOWS.get(clave, nombre)

    try:
        if sys.platform == "win32":
            subprocess.Popen(ejecutable, shell=True,
                             creationflags=subprocess.CREATE_NO_WINDOW)
        else:
            subprocess.Popen(ejecutable, shell=True)
        return f"Abriendo '{nombre}'."
    except Exception as e:
        return f"No pude abrir '{nombre}': {e}"


def ejecutar_comando_shell(comando: str) -> str:
    """Ejecuta un comando de shell y devuelve su salida."""
    try:
        resultado = subprocess.run(
            comando,
            shell=True,
            capture_output=True,
            text=True,
            timeout=15,
        )
        salida = (resultado.stdout or resultado.stderr or "").strip()
        return salida or "(comando ejecutado sin salida visible)"
    except subprocess.TimeoutExpired:
        return "El comando tardó más de 15 s y fue cancelado."
    except Exception as e:
        return f"Error al ejecutar comando: {e}"


def _limpiar_prefijo(texto: str) -> str:
    """
    Elimina prefijos conversacionales comunes antes de analizar el comando.
    Ej: "Jarvis, abre Chrome" → "abre Chrome"
        "oye Jarvis abre el bloc" → "abre el bloc"
    """
    import re
    # Quitar "jarvis[,.]?" al inicio con posible espacio
    limpio = re.sub(r'^(jarvis[,.\s]*)+', '', texto.strip(), flags=re.IGNORECASE).strip()
    # Quitar vocativos comunes al inicio
    for vocativo in ("oye ", "por favor ", "necesito que ", "quiero que ", "puedes ", "¿puedes "):
        if limpio.lower().startswith(vocativo):
            limpio = limpio[len(vocativo):].strip()
    return limpio


def detectar_y_ejecutar_os(texto: str) -> str | None:
    """
    Analiza el texto y, si detecta un comando de OS, lo ejecuta y retorna
    la respuesta. Retorna None si no es un comando de OS.
    Maneja prefijos como "Jarvis, abre..." o "oye Jarvis abre...".
    """
    # Probar con el texto original y también con prefijos limpiados
    for candidato in (texto, _limpiar_prefijo(texto)):
        resultado = _evaluar_os(candidato)
        if resultado:
            return resultado
    return None


def _evaluar_os(texto: str) -> str | None:
    """Núcleo de detección — recibe texto ya limpio de prefijos."""
    t = texto.lower().strip()
    if not t:
        return None

    # ── Navegador por nombre directo (con `in` para mayor flexibilidad) ─────
    for nombre_sitio, url in _URLS_DIRECTAS.items():
        if f"entra a {nombre_sitio}" in t or f"abre {nombre_sitio}" in t:
            return abrir_url(url)

    # ── Triggers de URL/navegador ────────────────────────────────────────────
    _prefijos_url = (
        "entra a ", "navega a ", "ve a la página ", "abre la página ",
        "busca en google ", "busca ", "abre el sitio ",
    )
    for pfx in _prefijos_url:
        if t.startswith(pfx):
            return abrir_url(texto[len(pfx):].strip())

    # ── Triggers de aplicación ────────────────────────────────────────────────
    _prefijos_app = (
        "abre el ", "abre la ", "abre ",
        "ejecuta el programa ", "lanza el ", "lanza ",
        "inicia el ", "inicia ",
    )
    for pfx in _prefijos_app:
        if t.startswith(pfx):
            app = texto[len(pfx):].strip()
            # Evitar confundir "abre el archivo X.py" con abrir aplicación
            if any(x in app.lower() for x in (".py", ".txt", ".csv", "archivo")):
                return None
            return abrir_aplicacion(app)

    # ── Triggers de comando shell ────────────────────────────────────────────
    _prefijos_cmd = (
        "ejecuta el comando ", "corre el comando ",
        "ejecuta en terminal ", "comando: ",
    )
    for pfx in _prefijos_cmd:
        if t.startswith(pfx):
            cmd = texto[len(pfx):].strip()
            return ejecutar_comando_shell(cmd)

    return None
