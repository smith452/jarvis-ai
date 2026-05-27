"""
gui.py — Hub Visual de Jarvis
==============================
Interfaz gráfica PyQt6 con estética Cyberpunk premium:
  · Átomo central animado (partículas en esfera 3D)
  · Consola de logs en tiempo real
  · Editor de código con resaltado de sintaxis
  · Bloqueo de input mientras Jarvis procesa
  · Toggle de micrófono

Estados del átomo:
  IDLE        → partículas orbitan lento, cian tenue
  ESCUCHANDO  → partículas congeladas, blanco
  PROCESANDO  → partículas giran rápido, azul neón + "Pensando..."
"""

from __future__ import annotations

import sys
import io
import os
import math
import time
import threading
import queue
from enum import Enum, auto

# PyQt6
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QHBoxLayout, QVBoxLayout,
    QSplitter, QTextEdit, QPlainTextEdit, QLineEdit, QPushButton,
    QLabel, QSizePolicy, QFrame,
)
from PyQt6.QtCore import (
    Qt, QTimer, QThread, pyqtSignal, QPointF, QRectF,
)
from PyQt6.QtGui import (
    QPainter, QColor, QPen, QBrush, QFont, QFontDatabase,
    QSyntaxHighlighter, QTextCharFormat, QTextDocument,
    QLinearGradient, QPalette, QKeyEvent,
)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# ── Paleta de colores ────────────────────────────────────────────────────────
BG_DEEP     = QColor("#080810")
BG_SURFACE  = QColor("#0d0d1a")
BG_PANEL    = QColor("#0a0a16")
BORDER      = QColor("#1a1a2e")
CYAN_DIM    = QColor("#00aacc")
CYAN_BRIGHT = QColor("#00d4ff")
BLUE_NEON   = QColor("#0055ff")
BLUE_BRIGHT = QColor("#3388ff")
WHITE_DIM   = QColor("#c0c0e0")
TEXT_PRI    = QColor("#e0e0f0")
TEXT_DIM    = QColor("#505070")
GREEN_OK    = QColor("#00ff88")
ORANGE_WARN = QColor("#ff8800")
RED_ERR     = QColor("#ff4455")


# ── Estado del sistema ───────────────────────────────────────────────────────
class Estado(Enum):
    IDLE       = auto()
    ESCUCHANDO = auto()
    PROCESANDO = auto()


# ── Widget del Átomo Central ─────────────────────────────────────────────────
class AtomWidget(QWidget):
    """Esfera de partículas 3D proyectada con QPainter."""

    N_PARTICULAS = 90
    RADIO        = 110          # px en el sistema de coordenadas del widget

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(280, 280)
        self._estado  = Estado.IDLE
        self._rot_y   = 0.0     # ángulo de rotación acumulado
        self._rot_x   = 0.12    # inclinación fija para ver el polo

        # Generar posiciones iniciales con distribución Fibonacci uniforme
        self._particulas = self._fibonacci_sphere(self.N_PARTICULAS)

        # Timer de animación ~30 fps
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(33)

    # ── API pública ──────────────────────────────────────────────────────────

    def set_estado(self, estado: Estado) -> None:
        self._estado = estado

    # ── Generación de partículas ─────────────────────────────────────────────

    @staticmethod
    def _fibonacci_sphere(n: int) -> list[tuple[float, float, float]]:
        pts = []
        golden = (1 + math.sqrt(5)) / 2
        for i in range(n):
            theta = math.acos(1 - 2 * (i + 0.5) / n)
            phi   = 2 * math.pi * i / golden
            x = math.sin(theta) * math.cos(phi)
            y = math.cos(theta)
            z = math.sin(theta) * math.sin(phi)
            pts.append((x, y, z))
        return pts

    # ── Animación ────────────────────────────────────────────────────────────

    def _tick(self) -> None:
        if self._estado == Estado.IDLE:
            self._rot_y += 0.004          # rotación lenta
        elif self._estado == Estado.PROCESANDO:
            self._rot_y += 0.045          # rotación rápida
        # ESCUCHANDO: rot_y no cambia (congelado)
        self.update()

    # ── Proyección 3D → 2D ───────────────────────────────────────────────────

    def _proyectar(self, x: float, y: float, z: float) -> tuple[float, float, float]:
        """Rota el punto alrededor de Y, luego alrededor de X, y proyecta ortogonalmente.
        Retorna (px, py, profundidad 0..1)."""
        # Rotación Y
        cos_y, sin_y = math.cos(self._rot_y), math.sin(self._rot_y)
        x2 =  x * cos_y + z * sin_y
        z2 = -x * sin_y + z * cos_y
        y2 = y

        # Leve inclinación X para ver los polos
        cos_x, sin_x = math.cos(self._rot_x), math.sin(self._rot_x)
        y3 = y2 * cos_x - z2 * sin_x
        z3 = y2 * sin_x + z2 * cos_x

        # Profundidad: 0=fondo, 1=frente
        depth = (z3 + 1) / 2

        return x2 * self.RADIO, y3 * self.RADIO, depth

    # ── Dibujo ────────────────────────────────────────────────────────────────

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        w, h = self.width(), self.height()
        cx, cy = w / 2, h / 2

        # Fondo
        p.fillRect(0, 0, w, h, BG_DEEP)

        # Color base según estado
        if self._estado == Estado.IDLE:
            color_base = CYAN_DIM
        elif self._estado == Estado.ESCUCHANDO:
            color_base = WHITE_DIM
        else:
            color_base = BLUE_NEON

        # Anillo exterior decorativo
        anillo_color = QColor(color_base)
        anillo_color.setAlpha(30)
        pen = QPen(anillo_color, 1)
        p.setPen(pen)
        r = self.RADIO + 18
        p.drawEllipse(QRectF(cx - r, cy - r, r * 2, r * 2))

        # Ordenar partículas por profundidad para pintar de atrás a adelante
        proyectadas = []
        for (ox, oy, oz) in self._particulas:
            px, py, depth = self._proyectar(ox, oy, oz)
            proyectadas.append((depth, cx + px, cy + py))
        proyectadas.sort(key=lambda t: t[0])

        # Dibujar partículas
        p.setPen(Qt.PenStyle.NoPen)
        for depth, sx, sy in proyectadas:
            alpha = int(60 + depth * 195)     # 60..255
            size  = 0.8 + depth * 3.2         # 0.8..4.0 px

            c = QColor(color_base)
            c.setAlpha(alpha)
            p.setBrush(QBrush(c))
            p.drawEllipse(QPointF(sx, sy), size / 2, size / 2)

        # Punto central (núcleo)
        nucleo = QColor(color_base)
        nucleo.setAlpha(180)
        p.setBrush(QBrush(nucleo))
        p.drawEllipse(QPointF(cx, cy), 3, 3)

        # Etiqueta de estado
        if self._estado == Estado.PROCESANDO:
            p.setPen(QPen(BLUE_BRIGHT))
            font = QFont("Consolas", 10)
            p.setFont(font)
            p.drawText(QRectF(0, h - 30, w, 24),
                       Qt.AlignmentFlag.AlignCenter, "⟳  Pensando...")
        elif self._estado == Estado.ESCUCHANDO:
            p.setPen(QPen(WHITE_DIM))
            font = QFont("Consolas", 10)
            p.setFont(font)
            p.drawText(QRectF(0, h - 30, w, 24),
                       Qt.AlignmentFlag.AlignCenter, "●  Escuchando...")

        p.end()


# ── Resaltado de sintaxis Python ─────────────────────────────────────────────
class PythonHighlighter(QSyntaxHighlighter):

    def __init__(self, doc: QTextDocument):
        super().__init__(doc)
        import re as _re
        self._re = _re
        self._reglas: list[tuple] = []

        kw_fmt = QTextCharFormat()
        kw_fmt.setForeground(QColor("#569cd6"))
        keywords = [
            "False", "None", "True", "and", "as", "assert", "async",
            "await", "break", "class", "continue", "def", "del", "elif",
            "else", "except", "finally", "for", "from", "global", "if",
            "import", "in", "is", "lambda", "nonlocal", "not", "or",
            "pass", "raise", "return", "try", "while", "with", "yield",
        ]
        for kw in keywords:
            self._reglas.append((self._re.compile(rf"\b{kw}\b"), kw_fmt))

        str_fmt = QTextCharFormat()
        str_fmt.setForeground(QColor("#ce9178"))
        self._reglas.append((self._re.compile(r'\".*?\"|\'.*?\''), str_fmt))

        cmt_fmt = QTextCharFormat()
        cmt_fmt.setForeground(QColor("#6a9955"))
        self._reglas.append((self._re.compile(r'#[^\n]*'), cmt_fmt))

        num_fmt = QTextCharFormat()
        num_fmt.setForeground(QColor("#b5cea8"))
        self._reglas.append((self._re.compile(r'\b\d+\.?\d*\b'), num_fmt))

        fn_fmt = QTextCharFormat()
        fn_fmt.setForeground(QColor("#dcdcaa"))
        self._reglas.append((self._re.compile(r'\b\w+(?=\()'), fn_fmt))

        deco_fmt = QTextCharFormat()
        deco_fmt.setForeground(QColor("#c586c0"))
        self._reglas.append((self._re.compile(r'@\w+'), deco_fmt))

    def highlightBlock(self, text: str):
        for pattern, fmt in self._reglas:
            for m in pattern.finditer(text):
                self.setFormat(m.start(), m.end() - m.start(), fmt)


# ── Consola de Logs ──────────────────────────────────────────────────────────
class ConsolaLogs(QTextEdit):

    COLORES = {
        "⚠": ORANGE_WARN,
        "ERROR": RED_ERR,
        "[AUTO-PROGRAMACIÓN]": GREEN_OK,
        "[Auto-pip]": CYAN_DIM,
        "✓": GREEN_OK,
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setReadOnly(True)
        self.setFont(QFont("Consolas", 8))
        self.setMinimumHeight(120)
        self.setMaximumHeight(220)
        self._aplicar_estilo()

    def _aplicar_estilo(self):
        self.setStyleSheet(f"""
            QTextEdit {{
                background-color: #06060e;
                color: #44bb66;
                border: 1px solid #1a2a1a;
                border-radius: 4px;
                padding: 4px;
                selection-background-color: #1a3a1a;
            }}
        """)

    def agregar(self, texto: str):
        """Agrega una línea al log con color apropiado."""
        color = TEXT_DIM
        for marca, c in self.COLORES.items():
            if marca in texto:
                color = c
                break

        cursor = self.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        fmt = cursor.charFormat()
        fmt.setForeground(color)
        cursor.setCharFormat(fmt)
        cursor.insertText(texto + "\n")
        self.setTextCursor(cursor)
        self.ensureCursorVisible()


# ── Editor de Código ──────────────────────────────────────────────────────────
class EditorCodigo(QPlainTextEdit):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setReadOnly(True)
        self.setFont(QFont("Consolas", 9))
        self.setMinimumHeight(180)
        self.setStyleSheet(f"""
            QPlainTextEdit {{
                background-color: #0b0b18;
                color: #d4d4d4;
                border: 1px solid #1e1e3a;
                border-radius: 4px;
                padding: 6px;
                selection-background-color: #264f78;
            }}
        """)
        self._hl = PythonHighlighter(self.document())

    def mostrar_codigo(self, ruta: str, codigo: str):
        """Muestra el código de un archivo en el editor."""
        self.setPlainText(codigo)
        # Scroll al inicio
        cursor = self.textCursor()
        cursor.movePosition(cursor.MoveOperation.Start)
        self.setTextCursor(cursor)


# ── Captura de stdout en tiempo real ─────────────────────────────────────────
class QtLogStream(io.TextIOBase):
    """Redirige stdout al slot de log del GUI."""

    def __init__(self, signal):
        super().__init__()
        self._signal = signal
        self._buffer = ""

    def write(self, texto: str) -> int:
        self._buffer += texto
        while "\n" in self._buffer:
            linea, self._buffer = self._buffer.split("\n", 1)
            if linea.strip():
                self._signal.emit(linea)
        return len(texto)

    def flush(self):
        if self._buffer.strip():
            self._signal.emit(self._buffer)
            self._buffer = ""


# ── Worker de Jarvis (hilo de backend) ───────────────────────────────────────
class TrabajoJarvis(QThread):
    respuesta_lista  = pyqtSignal(str)          # respuesta final de texto
    log_emitido      = pyqtSignal(str)          # línea de log en vivo
    codigo_editado   = pyqtSignal(str, str)     # (ruta, codigo) cuando se escribe archivo
    terminado        = pyqtSignal()

    def __init__(self, fn, *args):
        super().__init__()
        self.fn   = fn
        self.args = args

    def run(self):
        stream     = QtLogStream(self.log_emitido)
        old_stdout = sys.stdout
        sys.stdout = stream
        try:
            resultado = self.fn(*self.args)
            if resultado and isinstance(resultado, str):
                self.respuesta_lista.emit(resultado)
        except Exception as exc:
            self.log_emitido.emit(f"⚠ Error: {exc}")
        finally:
            sys.stdout = old_stdout
            stream.flush()
            self.terminado.emit()


# ── Ventana Principal ─────────────────────────────────────────────────────────
class VentanaPrincipal(QMainWindow):

    # Señales internas
    _log_signal   = pyqtSignal(str)
    _estado_signal = pyqtSignal(Estado)

    def __init__(self, cola_voz: queue.Queue | None = None):
        super().__init__()
        self._cola_voz    = cola_voz
        self._mic_activo  = cola_voz is not None
        self._worker: TrabajoJarvis | None = None

        # Importar backend
        from core.cerebro import conversar, programar, verificar_capacidad
        from core.cerebro import auto_expandirse, leer_archivo_workspace
        from core.cerebro import editar_archivo_workspace, recordar_tema
        from core.cerebro import crear_proyecto_estructurado
        from core.cerebro_fc import ejecutar_con_herramientas
        from core.gestor_workspace import listar_workspace
        from core.capacidades import resumen_para_gemini
        from core.voz import parsear_comando
        from core.sistema_os import detectar_y_ejecutar_os

        # Guardar referencias locales
        from core.voz_salida import hablar_async, silenciar, activar, esta_activa

        self._conversar         = conversar
        self._programar         = programar
        self._verificar         = verificar_capacidad
        self._autoexpandir      = auto_expandirse
        self._leer_archivo      = leer_archivo_workspace
        self._editar_archivo    = editar_archivo_workspace
        self._recordar          = recordar_tema
        self._crear_proyecto    = crear_proyecto_estructurado
        self._fc                = ejecutar_con_herramientas
        self._listar_workspace  = listar_workspace
        self._caps              = resumen_para_gemini
        self._parsear_voz       = parsear_comando
        self._os_control        = detectar_y_ejecutar_os
        self._hablar            = hablar_async
        self._silenciar_voz     = silenciar
        self._activar_voz       = activar
        self._voz_salida_activa = esta_activa

        self._construir_ui()
        self._aplicar_tema()
        self._log_signal.connect(self._consola.agregar)
        self._estado_signal.connect(self._atomo.set_estado)

        # Hilo que puente la cola de voz a la GUI
        if self._cola_voz:
            self._arrancar_puente_voz()

        self.setWindowTitle("JARVIS — Hub Visual")
        self.resize(1280, 820)

    # ── Construcción de la UI ────────────────────────────────────────────────

    def _construir_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ── Barra de título personalizada ────────────────────────────────────
        titulo_bar = QWidget()
        titulo_bar.setFixedHeight(48)
        titulo_bar.setObjectName("tituloBarra")
        tb_layout = QHBoxLayout(titulo_bar)
        tb_layout.setContentsMargins(16, 0, 16, 0)

        lbl_titulo = QLabel("◈  JARVIS")
        lbl_titulo.setObjectName("lblTitulo")
        lbl_titulo.setFont(QFont("Consolas", 14, QFont.Weight.Bold))

        self._lbl_estado = QLabel("IDLE")
        self._lbl_estado.setObjectName("lblEstadoBar")
        self._lbl_estado.setFont(QFont("Consolas", 9))

        tb_layout.addWidget(lbl_titulo)
        tb_layout.addStretch()
        tb_layout.addWidget(self._lbl_estado)
        root.addWidget(titulo_bar)

        # ── Separador ────────────────────────────────────────────────────────
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setObjectName("sepPrincipal")
        sep.setFixedHeight(1)
        root.addWidget(sep)

        # ── Zona central (átomo izq | chat+editor der) ────────────────────────
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(1)
        splitter.setObjectName("splitterPrincipal")

        # Panel izquierdo: átomo + consola logs
        izq = QWidget()
        izq.setObjectName("panelIzq")
        izq.setMinimumWidth(320)
        izq.setMaximumWidth(400)
        izq_layout = QVBoxLayout(izq)
        izq_layout.setContentsMargins(12, 12, 12, 8)
        izq_layout.setSpacing(8)

        self._atomo = AtomWidget()
        izq_layout.addWidget(self._atomo, stretch=1)

        lbl_logs = QLabel("▸ ACTIVIDAD INTERNA")
        lbl_logs.setObjectName("lblSeccion")
        lbl_logs.setFont(QFont("Consolas", 8))
        izq_layout.addWidget(lbl_logs)

        self._consola = ConsolaLogs()
        izq_layout.addWidget(self._consola)

        # Panel derecho: chat + editor
        der = QWidget()
        der_layout = QVBoxLayout(der)
        der_layout.setContentsMargins(8, 12, 12, 8)
        der_layout.setSpacing(8)

        # Splitter vertical: chat arriba, editor abajo
        splitter_der = QSplitter(Qt.Orientation.Vertical)
        splitter_der.setHandleWidth(1)

        # Chat
        chat_container = QWidget()
        chat_lyt = QVBoxLayout(chat_container)
        chat_lyt.setContentsMargins(0, 0, 0, 0)
        chat_lyt.setSpacing(4)
        lbl_chat = QLabel("▸ CONVERSACIÓN")
        lbl_chat.setObjectName("lblSeccion")
        lbl_chat.setFont(QFont("Consolas", 8))
        self._chat = QTextEdit()
        self._chat.setReadOnly(True)
        self._chat.setObjectName("chatDisplay")
        self._chat.setFont(QFont("Segoe UI", 10))
        chat_lyt.addWidget(lbl_chat)
        chat_lyt.addWidget(self._chat)
        splitter_der.addWidget(chat_container)

        # Editor de código
        editor_container = QWidget()
        editor_lyt = QVBoxLayout(editor_container)
        editor_lyt.setContentsMargins(0, 0, 0, 0)
        editor_lyt.setSpacing(4)
        lbl_editor = QLabel("▸ EDITOR DE CÓDIGO  (auto-programación en vivo)")
        lbl_editor.setObjectName("lblSeccion")
        lbl_editor.setFont(QFont("Consolas", 8))
        self._editor = EditorCodigo()
        editor_lyt.addWidget(lbl_editor)
        editor_lyt.addWidget(self._editor)
        splitter_der.addWidget(editor_container)

        splitter_der.setSizes([480, 220])
        der_layout.addWidget(splitter_der)

        splitter.addWidget(izq)
        splitter.addWidget(der)
        splitter.setSizes([360, 920])

        root.addWidget(splitter, stretch=1)

        # ── Barra de input ────────────────────────────────────────────────────
        input_bar = QWidget()
        input_bar.setFixedHeight(58)
        input_bar.setObjectName("inputBar")
        ib_layout = QHBoxLayout(input_bar)
        ib_layout.setContentsMargins(12, 8, 12, 8)
        ib_layout.setSpacing(8)

        self._btn_mic = QPushButton("🎙  MIC ON" if self._mic_activo else "🎙  MIC OFF")
        self._btn_mic.setObjectName("btnMic")
        self._btn_mic.setCheckable(True)
        self._btn_mic.setChecked(self._mic_activo)
        self._btn_mic.setFixedWidth(110)
        self._btn_mic.clicked.connect(self._toggle_mic)

        self._btn_voz_salida = QPushButton("🔊  VOZ ON")
        self._btn_voz_salida.setObjectName("btnVozSalida")
        self._btn_voz_salida.setCheckable(True)
        self._btn_voz_salida.setChecked(True)
        self._btn_voz_salida.setFixedWidth(110)
        self._btn_voz_salida.clicked.connect(self._toggle_voz_salida)

        self._input = QLineEdit()
        self._input.setObjectName("inputField")
        self._input.setPlaceholderText("Escriba su orden al Señor Jarvis...")
        self._input.setFont(QFont("Segoe UI", 11))
        self._input.returnPressed.connect(self._enviar)

        self._btn_send = QPushButton("▶")
        self._btn_send.setObjectName("btnSend")
        self._btn_send.setFixedWidth(44)
        self._btn_send.clicked.connect(self._enviar)

        ib_layout.addWidget(self._btn_mic)
        ib_layout.addWidget(self._btn_voz_salida)
        ib_layout.addWidget(self._input)
        ib_layout.addWidget(self._btn_send)
        root.addWidget(input_bar)

    # ── Tema visual ───────────────────────────────────────────────────────────

    def _aplicar_tema(self):
        self.setStyleSheet(f"""
            QMainWindow, QWidget {{
                background-color: #080810;
                color: #e0e0f0;
            }}
            #tituloBarra {{
                background-color: #0a0a18;
                border-bottom: 1px solid #1a1a2e;
            }}
            #lblTitulo {{
                color: #00d4ff;
                letter-spacing: 2px;
            }}
            #lblEstadoBar {{
                color: #505070;
            }}
            #sepPrincipal {{
                background-color: #1a1a2e;
                border: none;
            }}
            #panelIzq {{
                background-color: #0a0a16;
                border-right: 1px solid #1a1a2e;
            }}
            #lblSeccion {{
                color: #303055;
                letter-spacing: 1px;
            }}
            #chatDisplay {{
                background-color: #0b0b18;
                color: #d0d0e8;
                border: 1px solid #1a1a2e;
                border-radius: 4px;
                padding: 10px;
                line-height: 1.5;
                selection-background-color: #1a1a3a;
            }}
            #inputBar {{
                background-color: #0a0a18;
                border-top: 1px solid #1a1a2e;
            }}
            #inputField {{
                background-color: #0d0d20;
                color: #e0e0f0;
                border: 1px solid #2a2a4a;
                border-radius: 6px;
                padding: 8px 12px;
                font-size: 11pt;
                selection-background-color: #2a2a6a;
            }}
            #inputField:focus {{
                border: 1px solid #0055ff;
            }}
            #inputField:disabled {{
                background-color: #0a0a16;
                color: #303050;
                border-color: #1a1a2e;
            }}
            #btnSend {{
                background-color: #0055ff;
                color: white;
                border: none;
                border-radius: 6px;
                font-size: 13pt;
                font-weight: bold;
            }}
            #btnSend:hover  {{ background-color: #3377ff; }}
            #btnSend:pressed {{ background-color: #0033cc; }}
            #btnSend:disabled {{ background-color: #1a1a2e; color: #303050; }}
            #btnMic {{
                background-color: #0d1a0d;
                color: #00cc66;
                border: 1px solid #0d3a1a;
                border-radius: 6px;
                font-size: 9pt;
            }}
            #btnMic:checked {{
                background-color: #1a0d0d;
                color: #ff4455;
                border-color: #3a0d0d;
            }}
            #btnVozSalida {{
                background-color: #0d1220;
                color: #3388ff;
                border: 1px solid #0d2040;
                border-radius: 6px;
                font-size: 9pt;
            }}
            #btnVozSalida:checked {{
                background-color: #0d1220;
                color: #3388ff;
                border-color: #1a3060;
            }}
            QSplitter::handle {{
                background-color: #1a1a2e;
            }}
        """)

    # ── Lógica de envío y backend ────────────────────────────────────────────

    def _enviar(self):
        texto = self._input.text().strip()
        if not texto or self._worker is not None:
            return
        self._input.clear()
        self._procesar_entrada(texto, fuente="texto")

    def _procesar_entrada(self, texto: str, fuente: str = "texto"):
        """Detecta la intención y lanza el worker correspondiente."""
        # Mostrar entrada del usuario en el chat
        self._chat_agregar("usuario", texto)
        self._bloquear_input(True)
        self._cambiar_estado(Estado.PROCESANDO)

        t = texto.lower().strip()
        fn, args = self._resolver_fn(t, texto)
        self._lanzar_worker(fn, *args)

    def _resolver_fn(self, t: str, texto: str):
        """Mapea el texto al par (función, argumentos) del backend."""
        from main import (
            _TRIGGERS_PROGRAMAR, _TRIGGERS_AUTOEXPANSION, _TRIGGERS_PROYECTO,
            _TRIGGERS_CAPACIDAD, _TRIGGERS_LEE, _TRIGGERS_FC, _TRIGGERS_EDITA,
            _TRIGGERS_WORKSPACE, _TRIGGERS_CAPACIDADES, _TRIGGERS_RECORDAR,
        )

        if t in ("salir", "exit", "quit", "apagar", "cerrar"):
            return self.close, ()

        for tr in _TRIGGERS_WORKSPACE:
            if tr in t:
                return self._listar_workspace, ()

        for tr in _TRIGGERS_CAPACIDADES:
            if tr in t:
                return self._caps, ()

        for tr in _TRIGGERS_CAPACIDAD:
            if t.startswith(tr):
                return self._verificar, (texto[len(tr):].rstrip("?").strip(),)

        for tr in _TRIGGERS_AUTOEXPANSION:
            if t.startswith(tr):
                return self._autoexpandir, (texto[len(tr):].strip(),)

        for tr in _TRIGGERS_PROYECTO:
            if tr in t:
                return self._crear_proyecto, (texto.strip(),)

        for tr in _TRIGGERS_FC:
            if t.startswith(tr):
                return self._fc, (texto[len(tr):].strip(),)

        for tr in _TRIGGERS_EDITA:
            if t.startswith(tr):
                resto = texto[len(tr):].strip()
                if ":" in resto:
                    ruta, instr = resto.split(":", 1)
                    return self._editar_archivo, (ruta.strip(), instr.strip())
                return self._editar_archivo, (resto, "")

        for tr in _TRIGGERS_LEE:
            if t.startswith(tr):
                return self._leer_archivo, (texto[len(tr):].strip(),)

        for tr in _TRIGGERS_RECORDAR:
            if t.startswith(tr) or tr in t:
                tema = texto[len(tr):].rstrip("?").strip() if t.startswith(tr) else texto
                return self._recordar, (tema or texto,)

        for tr in _TRIGGERS_PROGRAMAR:
            if t.startswith(tr):
                return self._programar, (texto[len(tr):].strip(),)

        # OS control antes de caer en conversar
        resultado_os = self._os_control(texto)
        if resultado_os:
            return lambda: resultado_os, ()

        return self._conversar, (texto,)

    def _lanzar_worker(self, fn, *args):
        self._worker = TrabajoJarvis(fn, *args)
        self._worker.respuesta_lista.connect(self._on_respuesta)
        self._worker.log_emitido.connect(self._on_log)
        self._worker.terminado.connect(self._on_terminado)
        self._worker.start()

    # ── Slots del worker ──────────────────────────────────────────────────────

    def _on_respuesta(self, texto: str):
        self._chat_agregar("jarvis", texto)
        # Hablar la respuesta si la voz de salida está activa
        if self._voz_salida_activa():
            self._hablar(texto)
        # Si la respuesta contiene código, mostrarlo en el editor
        if "```" in texto or "def " in texto or "class " in texto:
            self._editor.mostrar_codigo("<respuesta>", texto)

    def _on_log(self, linea: str):
        self._consola.agregar(linea)
        # Detectar escritura de archivo para mostrar en editor
        if "[AUTO-PROGRAMACIÓN]" in linea or "escribiendo" in linea.lower():
            pass  # El código llega a través de on_respuesta

    def _on_terminado(self):
        self._worker = None
        self._bloquear_input(False)
        self._cambiar_estado(Estado.IDLE)

    # ── Voz ───────────────────────────────────────────────────────────────────

    def _arrancar_puente_voz(self):
        """Lee la cola de voz en un hilo daemon y lo envía a procesar."""
        def _puente():
            while True:
                try:
                    texto = self._cola_voz.get(timeout=1)
                    if texto and self._mic_activo and self._worker is None:
                        self._cambiar_estado(Estado.ESCUCHANDO)
                        # Breve delay para mostrar el estado visual
                        time.sleep(0.3)
                        # Invocar en hilo principal
                        from PyQt6.QtCore import QMetaObject, Q_ARG
                        QMetaObject.invokeMethod(
                            self, "_procesar_voz_slot",
                            Qt.ConnectionType.QueuedConnection,
                            Q_ARG(str, texto),
                        )
                except queue.Empty:
                    pass
        threading.Thread(target=_puente, daemon=True, name="gui-voz-bridge").start()

    def _procesar_voz_slot(self, texto: str):
        from core.voz import parsear_comando
        _, arg = parsear_comando(texto)
        self._procesar_entrada(arg or texto, fuente="voz")

    def _toggle_mic(self, checked: bool):
        self._mic_activo = checked
        self._btn_mic.setText("🎙  MIC ON" if checked else "🎙  MIC OFF")

    def _toggle_voz_salida(self, checked: bool):
        if checked:
            self._activar_voz()
            self._btn_voz_salida.setText("🔊  VOZ ON")
        else:
            self._silenciar_voz()
            self._btn_voz_salida.setText("🔇  VOZ OFF")

    # ── Helpers de UI ─────────────────────────────────────────────────────────

    def _cambiar_estado(self, estado: Estado):
        self._atomo.set_estado(estado)
        labels = {
            Estado.IDLE:        ("IDLE",        "#505070"),
            Estado.ESCUCHANDO:  ("ESCUCHANDO",  "#c0c0e0"),
            Estado.PROCESANDO:  ("PROCESANDO",  "#3388ff"),
        }
        texto, color = labels[estado]
        self._lbl_estado.setText(texto)
        self._lbl_estado.setStyleSheet(f"color: {color};")

    def _bloquear_input(self, bloqueado: bool):
        self._input.setEnabled(not bloqueado)
        self._btn_send.setEnabled(not bloqueado)

    def _chat_agregar(self, rol: str, texto: str):
        cursor = self._chat.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)

        if rol == "usuario":
            encabezado_color = "#505070"
            texto_color      = "#a0a0c0"
            prefijo          = "▶  Señor"
        else:
            encabezado_color = "#00aacc"
            texto_color      = "#e0e0f0"
            prefijo          = "◈  Jarvis"

        fmt_enc = cursor.charFormat()
        fmt_enc.setForeground(QColor(encabezado_color))
        fmt_enc.setFontWeight(QFont.Weight.Bold)
        fmt_enc.setFontPointSize(9)
        cursor.setCharFormat(fmt_enc)
        cursor.insertText(f"\n{prefijo}\n")

        fmt_txt = cursor.charFormat()
        fmt_txt.setForeground(QColor(texto_color))
        fmt_txt.setFontWeight(QFont.Weight.Normal)
        fmt_txt.setFontPointSize(10)
        cursor.setCharFormat(fmt_txt)
        cursor.insertText(texto + "\n")

        self._chat.setTextCursor(cursor)
        self._chat.ensureCursorVisible()


# ── Entry point ───────────────────────────────────────────────────────────────

def arrancar_gui(cola_voz: queue.Queue | None = None):
    """Inicia la aplicación Qt. Llamar desde main_gui.py."""
    app = QApplication.instance() or QApplication(sys.argv)
    ventana = VentanaPrincipal(cola_voz=cola_voz)
    ventana.show()
    sys.exit(app.exec())
