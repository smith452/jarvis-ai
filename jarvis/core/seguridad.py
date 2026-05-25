import re
import ast
import os
from pathlib import Path

WORKSPACE_DIR = Path(__file__).parent.parent.parent

COMANDOS_PELIGROSOS = [
    r'\bos\.remove\b',
    r'\bos\.rmdir\b',
    r'\bshutil\.rmtree\b',
    r'\bos\.unlink\b',
    r'\bsubprocess\b.*?\brm\b',
    r'\bformat\b.*?\bdisk\b',
    r'\bos\.system\b',
    r'\bos\.kill\b',
    r'\bos\.execv\b',
    r'\beval\s*\(',
    r'\bexec\s*\(',
    r'__import__\s*\(\s*[\'"]os[\'"]',
    r'__builtins__',
    r'\bimportlib\.reload\s*\(.*main',
    r'\bsys\.exit\b',
    r'\bctypes\b',
    r'\bdrop\s+table\b',
]

ARCHIVOS_NUCLEO_PROTEGIDOS = [
    'main.py',
    'core/seguridad.py',
    'core/cerebro.py',
    'core/voz.py',
    'core/gestor_workspace.py',
    'core/__init__.py',
]

def _ruta_es_protegida(ruta_str: str) -> bool:
    try:
        ruta = Path(ruta_str).resolve()
        for nucleo in ARCHIVOS_NUCLEO_PROTEGIDOS:
            if str(ruta).endswith(nucleo.replace('/', os.sep)):
                return True
        return False
    except Exception:
        return False

def analizar_codigo(codigo: str) -> tuple[bool, str]:
    for patron in COMANDOS_PELIGROSOS:
        if re.search(patron, codigo, re.IGNORECASE):
            return False, f"Comando peligroso bloqueado — patrón: '{patron}'"

    for archivo in ARCHIVOS_NUCLEO_PROTEGIDOS:
        patron_archivo = re.escape(archivo)
        if re.search(patron_archivo, codigo, re.IGNORECASE):
            return False, f"Acceso bloqueado a archivo protegido del núcleo: '{archivo}'"

    try:
        ast.parse(codigo)
    except SyntaxError as e:
        return False, f"Error de sintaxis en el código generado — {e}"

    return True, "OK"

def validar_ruta_escritura(ruta: Path | str) -> tuple[bool, str]:
    ruta = Path(ruta).resolve()
    workspace = WORKSPACE_DIR.resolve()

    if not str(ruta).startswith(str(workspace)):
        return False, f"Ruta fuera del workspace bloqueada: {ruta}"

    return True, "OK"
