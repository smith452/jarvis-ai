"""
Memoria Persistente de Jarvis
===============================
Guarda absolutamente todo: conversaciones, comandos, respuestas, fechas.
La memoria NUNCA se borra. Puede contener años de historial.
Cada entrada incluye timestamp ISO completo para conciencia temporal perfecta.
"""
import json
from datetime import datetime
from pathlib import Path

JARVIS_DIR = Path(__file__).parent.parent
MEMORIA_DIR = JARVIS_DIR / "memoria"
HISTORIAL_FILE = MEMORIA_DIR / "historial.jsonl"

DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
MESES = [
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
]


def fecha_hora_actual() -> str:
    """Fecha y hora completa en español para uso en prompts."""
    ahora = datetime.now()
    return (
        f"{DIAS[ahora.weekday()]} {ahora.day} de {MESES[ahora.month - 1]} "
        f"de {ahora.year}, {ahora.strftime('%H:%M:%S')}"
    )


def guardar_intercambio(usuario: str, jarvis: str, tipo: str = "conversacion"):
    """
    Guarda un intercambio completo en el historial permanente.
    El archivo nunca se trunca — solo se añade al final.
    """
    MEMORIA_DIR.mkdir(parents=True, exist_ok=True)
    ahora = datetime.now()
    entrada = {
        "ts": ahora.isoformat(),
        "fecha_legible": fecha_hora_actual(),
        "tipo": tipo,
        "usuario": usuario,
        "jarvis": jarvis,
    }
    with HISTORIAL_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entrada, ensure_ascii=False) + "\n")


def cargar_historial_completo() -> list[dict]:
    """Carga todo el historial desde el principio de los tiempos."""
    if not HISTORIAL_FILE.exists():
        return []
    entradas = []
    with HISTORIAL_FILE.open("r", encoding="utf-8") as f:
        for linea in f:
            linea = linea.strip()
            if linea:
                try:
                    entradas.append(json.loads(linea))
                except Exception:
                    pass
    return entradas


def cargar_historial_reciente(max_entradas: int = 60) -> list[dict]:
    """Carga las últimas N entradas para el contexto inmediato."""
    return cargar_historial_completo()[-max_entradas:]


def historial_para_gemini(max_entradas: int = 60) -> str:
    """
    Formatea el historial reciente para incluirlo en el contexto de Gemini.
    Incluye fechas exactas para que Jarvis tenga conciencia temporal total.
    """
    entradas = cargar_historial_reciente(max_entradas)
    if not entradas:
        return ""

    lineas = [
        "╔══════════════════════════════════════════════════╗",
        "║           MEMORIA PERSISTENTE DE JARVIS          ║",
        "╚══════════════════════════════════════════════════╝",
        f"Total de entradas en memoria: {total_entradas()}",
        "",
    ]

    primera = entradas[0]
    ultima = entradas[-1]
    if primera["ts"] != ultima["ts"]:
        lineas.append(f"Registro desde: {primera['fecha_legible']}")
        lineas.append(f"Última entrada: {ultima['fecha_legible']}")
        lineas.append("")

    lineas.append("--- Conversaciones recientes ---")
    lineas.append("")

    for e in entradas:
        lineas.append(f"[{e['fecha_legible']}]")
        if e.get("tipo") and e["tipo"] != "conversacion":
            lineas.append(f"(Tipo: {e['tipo']})")
        lineas.append(f"Señor: {e['usuario']}")
        lineas.append(f"Jarvis: {e['jarvis']}")
        lineas.append("")

    lineas.append("--- FIN DE MEMORIA ---")
    return "\n".join(lineas)


def total_entradas() -> int:
    """Cuenta el total de entradas en el historial."""
    if not HISTORIAL_FILE.exists():
        return 0
    count = 0
    with HISTORIAL_FILE.open("r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                count += 1
    return count


def primera_fecha() -> str | None:
    """Devuelve la fecha del primer registro, o None si no hay historial."""
    if not HISTORIAL_FILE.exists():
        return None
    with HISTORIAL_FILE.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    return json.loads(line).get("fecha_legible")
                except Exception:
                    pass
    return None


def ultima_fecha() -> str | None:
    """Devuelve la fecha del último registro."""
    entradas = cargar_historial_reciente(1)
    if entradas:
        return entradas[-1].get("fecha_legible")
    return None


def historial_completo_para_busqueda() -> str:
    """
    Devuelve todo el historial formateado para que Gemini lo analice semánticamente.
    Se usa exclusivamente para búsquedas y resúmenes por tema.
    """
    entradas = cargar_historial_completo()
    if not entradas:
        return ""

    lineas = [f"TOTAL DE ENTRADAS EN MEMORIA: {len(entradas)}", ""]
    for e in entradas:
        lineas.append(f"[{e.get('fecha_legible', '?')}] ({e.get('tipo', 'conversacion')})")
        lineas.append(f"Señor: {e.get('usuario', '')}")
        lineas.append(f"Jarvis: {e.get('jarvis', '')}")
        lineas.append("")
    return "\n".join(lineas)
