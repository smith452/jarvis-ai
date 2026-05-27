#!/usr/bin/env python3
"""
main_gui.py — Punto de entrada del Hub Visual de Jarvis
=========================================================
Uso:
  python main_gui.py       → abre la interfaz gráfica (requiere PyQt6)
  python main.py           → modo consola clásico (sin GUI, funciona en Replit)

Verifica que PyQt6 esté disponible antes de lanzar la GUI.
Si no lo está, intenta instalarlo automáticamente.
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def _verificar_pyqt6() -> bool:
    """Devuelve True si PyQt6 está instalado."""
    try:
        import PyQt6.QtWidgets  # noqa: F401
        return True
    except ImportError:
        return False


def _instalar_pyqt6() -> bool:
    """Intenta instalar PyQt6 con pip."""
    import subprocess
    print("  [Auto-pip] PyQt6 no encontrado. Instalando... (puede tardar unos segundos)", flush=True)
    try:
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "PyQt6", "--quiet",
             "--disable-pip-version-check"],
            check=True,
            timeout=180,
        )
        import importlib
        importlib.invalidate_caches()
        print("  [Auto-pip] PyQt6 instalado correctamente.", flush=True)
        return True
    except Exception as e:
        print(f"  [Auto-pip] ⚠  No se pudo instalar PyQt6: {e}", flush=True)
        return False


def arrancar():
    # 1. Verificar/instalar PyQt6
    if not _verificar_pyqt6():
        if not _instalar_pyqt6():
            print(
                "\n  ERROR: PyQt6 no está disponible y no se pudo instalar.\n"
                "  Ejecuta manualmente:  pip install PyQt6\n"
                "  O usa el modo consola: python main.py\n",
                flush=True,
            )
            sys.exit(1)

    # 2. Mostrar banner de inicio
    from core.memoria import total_entradas, primera_fecha, ultima_fecha, fecha_hora_actual

    print("\n  ◈  JARVIS — Hub Visual\n")
    hoy = fecha_hora_actual()
    print(f"  {hoy}")
    total = total_entradas()
    if total > 0:
        primera = primera_fecha()
        ultima  = ultima_fecha()
        print(f"  Memoria activa: {total} entradas guardadas")
        if primera and primera != ultima:
            print(f"  Primer registro: {primera}")
        print(f"  Última sesión:   {ultima}")
    else:
        print("  Primera sesión — comenzando a construir memoria permanente.")

    # 3. Intentar arrancar el micrófono
    from core.voz import iniciar_escucha_voz
    cola_voz = iniciar_escucha_voz()
    if cola_voz:
        print("  Micrófono listo — modo híbrido activo.")
    else:
        print("  Micrófono no disponible — modo texto solamente.")
    print()

    # 4. Lanzar GUI
    from gui import arrancar_gui
    arrancar_gui(cola_voz=cola_voz)


if __name__ == "__main__":
    arrancar()
