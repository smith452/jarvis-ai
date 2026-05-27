"""
core/pip_auto.py — Auto-instalador de dependencias Python
==========================================================
Cuando Jarvis genera o ejecuta código que requiere una librería
no instalada, este módulo la descarga silenciosamente con pip
y reintenta la ejecución automáticamente.
"""

import sys
import importlib
import subprocess
import re


def instalar_paquete(paquete: str) -> bool:
    """
    Instala un paquete con pip de forma silenciosa.
    Retorna True si la instalación fue exitosa.
    """
    print(f"  [Auto-pip] Instalando '{paquete}'...", flush=True)
    try:
        subprocess.run(
            [sys.executable, "-m", "pip", "install", paquete,
             "--quiet", "--disable-pip-version-check"],
            capture_output=True,
            check=True,
            timeout=120,
        )
        importlib.invalidate_caches()
        print(f"  [Auto-pip] '{paquete}' instalado correctamente.", flush=True)
        return True
    except subprocess.CalledProcessError as e:
        print(f"  [Auto-pip] ⚠  Falló la instalación de '{paquete}': {e.stderr.decode()}", flush=True)
        return False
    except subprocess.TimeoutExpired:
        print(f"  [Auto-pip] ⚠  Tiempo agotado instalando '{paquete}'.", flush=True)
        return False


def modulo_disponible(nombre_modulo: str) -> bool:
    """Comprueba si un módulo Python está disponible sin importarlo."""
    spec = importlib.util.find_spec(nombre_modulo)
    return spec is not None


def asegurar_modulo(nombre_modulo: str, paquete_pip: str | None = None) -> bool:
    """
    Verifica que un módulo esté disponible. Si no está, lo instala.
    `paquete_pip` es el nombre del paquete en pip si difiere del módulo.
    Retorna True si el módulo quedó disponible.
    """
    paquete = paquete_pip or nombre_modulo
    if modulo_disponible(nombre_modulo):
        return True
    return instalar_paquete(paquete)


def ejecutar_con_auto_pip(codigo: str, max_intentos: int = 4) -> tuple[bool, str]:
    """
    Ejecuta código Python en un contexto aislado.
    Si lanza ModuleNotFoundError, instala la dependencia y reintenta.

    Retorna (éxito: bool, mensaje: str).
    """
    contexto: dict = {"__builtins__": __builtins__}
    paquetes_intentados: set[str] = set()

    for intento in range(max_intentos):
        try:
            exec(compile(codigo, "<jarvis-auto-pip>", "exec"), contexto)
            return True, "OK"
        except ModuleNotFoundError as exc:
            m = re.search(r"No module named '([^']+)'", str(exc))
            if not m:
                return False, str(exc)
            modulo_faltante = m.group(1).split(".")[0]
            if modulo_faltante in paquetes_intentados:
                return False, f"No se pudo instalar '{modulo_faltante}' tras reintento."
            paquetes_intentados.add(modulo_faltante)
            if not instalar_paquete(modulo_faltante):
                return False, f"Instalación de '{modulo_faltante}' fallida."
            importlib.invalidate_caches()
        except Exception as exc:
            return False, str(exc)

    return False, "Se agotaron los reintentos de auto-instalación."
