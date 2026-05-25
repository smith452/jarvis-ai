"""
Registro de Capacidades de Jarvis
===================================
Permite que Jarvis conozca exactamente qué puede hacer,
qué módulos ha instalado, y responda con conciencia propia
sobre sus habilidades actuales.
"""
import ast
from pathlib import Path

JARVIS_DIR = Path(__file__).parent.parent

CAPACIDADES_NUCLEO: dict[str, str] = {
    "programar_modulos":
        "Generar, guardar e integrar módulos Python dinámicamente desde una descripción en lenguaje natural.",
    "auto_correccion_infinita":
        "Bucle de corrección quirúrgica sin límite: detecta errores en pruebas internas y los manda a Gemini para corrección precisa hasta que el código funcione.",
    "crear_carpetas":
        "Crear directorios y subdirectorios en el workspace de forma autónoma con pathlib.",
    "crear_proyectos_estructurados":
        "Diseñar y construir proyectos multi-archivo con estructura de carpetas completa.",
    "conversacion_fluida":
        "Conversar, debatir ideas y planificar proyectos con Gemini en lenguaje natural.",
    "instalar_dependencias":
        "Detectar e instalar dependencias Python externas automáticamente con pip.",
    "cargar_modulos_en_caliente":
        "Integrar módulos en tiempo real usando importlib sin reiniciar el sistema.",
    "candado_de_seguridad":
        "Filtrar y bloquear código malicioso o destructivo antes de guardarlo o ejecutarlo.",
    "auto_expansion":
        "Programarse nuevas capacidades a sí mismo cuando el usuario lo solicite, probar el código internamente y corregirlo hasta que funcione.",
    "leer_workspace":
        "Leer el contenido de cualquier archivo del workspace y listar carpetas completas.",
    "editar_archivos":
        "Editar archivos del workspace usando Gemini (excepto los archivos del núcleo protegidos).",
    "verificar_capacidades":
        "Conocer en tiempo real qué puede y qué no puede hacer, y construir lo que le falta.",
    "voz_continua":
        "Reconocimiento de voz continuo en español (Perú) con activación por palabra clave 'Jarvis' y escucha persistente. Disponible con --voz para uso local.",
    "function_calling":
        "Modo avanzado: Gemini usa herramientas nativas (leer_archivo, escribir_o_modificar_archivo) para analizar y editar archivos del proyecto de forma autónoma. Activar con 'analiza y modifica', 'parchea', 'revisa y mejora', etc.",
}


def leer_capacidades_modulos() -> dict[str, str]:
    modulos_dir = JARVIS_DIR / "modulos"
    caps: dict[str, str] = {}
    if not modulos_dir.exists():
        return caps
    for archivo in sorted(modulos_dir.rglob("*.py")):
        if archivo.name.startswith("_"):
            continue
        try:
            source = archivo.read_text(encoding="utf-8")
            tree = ast.parse(source)
            doc = ast.get_docstring(tree)
            descripcion = doc[:180] if doc else f"Módulo instalado: {archivo.relative_to(JARVIS_DIR)}"
            caps[archivo.stem] = descripcion
        except Exception:
            caps[archivo.stem] = f"Módulo en {archivo.relative_to(JARVIS_DIR)}"
    return caps


def todas_las_capacidades() -> dict[str, str]:
    caps = dict(CAPACIDADES_NUCLEO)
    caps.update(leer_capacidades_modulos())
    return caps


def resumen_para_gemini() -> str:
    lineas = ["=== CAPACIDADES ACTUALES DE JARVIS ===", "", "NÚCLEO:"]
    for k, v in CAPACIDADES_NUCLEO.items():
        lineas.append(f"  • {k}: {v}")
    modulos = leer_capacidades_modulos()
    if modulos:
        lineas.append("\nMÓDULOS INSTALADOS POR AUTO-PROGRAMACIÓN:")
        for k, v in modulos.items():
            lineas.append(f"  • {k}: {v}")
    else:
        lineas.append("\nMÓDULOS INSTALADOS: ninguno aún.")
    return "\n".join(lineas)
