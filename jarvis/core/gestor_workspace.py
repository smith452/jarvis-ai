"""
Gestor de Workspace — Auto-evolución de Jarvis
================================================
Permite a Jarvis crear, leer, editar y listar carpetas y archivos
en el workspace de forma autónoma, respetando el candado de seguridad.
"""
import os
import sys
import importlib
import importlib.util
import traceback
from pathlib import Path

from core.seguridad import validar_ruta_escritura

JARVIS_DIR = Path(__file__).parent.parent
WORKSPACE_DIR = JARVIS_DIR.parent


def crear_directorio(ruta: str | Path) -> tuple[bool, str]:
    ruta = Path(ruta)
    if not ruta.is_absolute():
        ruta = JARVIS_DIR / ruta
    ok, razon = validar_ruta_escritura(ruta)
    if not ok:
        return False, razon
    ruta.mkdir(parents=True, exist_ok=True)
    gitkeep = ruta / ".gitkeep"
    if not any(ruta.iterdir()):
        gitkeep.touch()
    return True, str(ruta)


def leer_archivo(ruta: str | Path) -> tuple[bool, str]:
    """Lee el contenido de cualquier archivo del workspace (sin restricciones de lectura)."""
    ruta = Path(ruta)
    if not ruta.is_absolute():
        ruta = JARVIS_DIR / ruta
    ruta = ruta.resolve()
    workspace = WORKSPACE_DIR.resolve()
    if not str(ruta).startswith(str(workspace)):
        return False, f"Ruta fuera del workspace bloqueada: {ruta}"
    if not ruta.exists():
        return False, f"Archivo no encontrado: {ruta}"
    if not ruta.is_file():
        return False, f"No es un archivo: {ruta}"
    try:
        contenido = ruta.read_text(encoding="utf-8")
        return True, contenido
    except Exception as e:
        return False, f"Error al leer: {e}"


def escribir_archivo(ruta: str | Path, contenido: str) -> tuple[bool, str]:
    ruta = Path(ruta)
    if not ruta.is_absolute():
        ruta = JARVIS_DIR / ruta
    ok, razon = validar_ruta_escritura(ruta)
    if not ok:
        return False, razon
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(contenido, encoding="utf-8")
    return True, str(ruta)


def cargar_modulo_desde_ruta(nombre: str, ruta: str | Path) -> tuple[bool, str]:
    ruta = Path(ruta)
    if not ruta.exists():
        return False, f"Archivo no encontrado: {ruta}"
    try:
        if nombre in sys.modules:
            del sys.modules[nombre]
        spec = importlib.util.spec_from_file_location(nombre, str(ruta))
        modulo = importlib.util.module_from_spec(spec)
        sys.modules[nombre] = modulo
        spec.loader.exec_module(modulo)
        return True, ""
    except Exception:
        error = traceback.format_exc()
        if nombre in sys.modules:
            del sys.modules[nombre]
        return False, error


def listar_workspace(desde: str | Path | None = None) -> str:
    raiz = Path(desde).resolve() if desde else JARVIS_DIR
    lineas = [f"📁 {raiz.name}/"]

    def _recorrer(carpeta: Path, prefijo: str = "  "):
        try:
            entradas = sorted(carpeta.iterdir(), key=lambda e: (e.is_file(), e.name))
        except PermissionError:
            return
        for entrada in entradas:
            if entrada.name.startswith(".") or entrada.name == "__pycache__":
                continue
            if entrada.is_dir():
                lineas.append(f"{prefijo}📁 {entrada.name}/")
                _recorrer(entrada, prefijo + "  ")
            else:
                lineas.append(f"{prefijo}📄 {entrada.name}")

    _recorrer(raiz)
    return "\n".join(lineas)


def registrar_init_paquete(directorio: str | Path):
    directorio = Path(directorio)
    init = directorio / "__init__.py"
    if not init.exists():
        init.write_text("", encoding="utf-8")
