"""
ui/widgets.py
-------------
Shared custom widgets for CHARLOTTE.

Includes:
  - StabilityGaugeWidget   (QPainter arc gauge)
  - ScoreCard              (metric display card)
  - SeverityBadge          (HIGH/MEDIUM/LOW badge)
  - LoadingOverlay         (loading state panel)
  - EmptyStateWidget       (empty/error state)
  - SectionHeader          (section title bar)
  - MetricRow              (key-value metric row)
  - ChartCanvas            (matplotlib QtAgg canvas)
  - DriverImageLabel       (driver portrait with smart photo lookup)
"""

import math
import os
import numpy as np
from typing import Optional

from PyQt6.QtWidgets import (
    QWidget, QLabel, QVBoxLayout, QHBoxLayout, QFrame,
    QSizePolicy, QProgressBar,
)
from PyQt6.QtCore    import Qt, QRect, QRectF, QTimer, pyqtProperty
from PyQt6.QtGui     import (
    QPainter, QPen, QColor, QFont, QFontMetrics,
    QBrush, QPainterPath, QLinearGradient,
)

# ── Matplotlib integration ────────────────────────────────────────
import matplotlib
matplotlib.use("QtAgg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure

# ── Color constants matching theme.qss ───────────────────────────
C_CRITICAL = "#B04A4A"
C_WARNING  = "#D29845"
C_STABLE   = "#50A060"
C_BG       = "#060606"
C_PANEL    = "#101010"
C_BORDER   = "#222222"
C_TEXT     = "#FFFFFF"
C_SECONDARY= "#B0B0B0"


# ─────────────────────────────────────────────────────────────────
# Stability Gauge (QPainter arc)
# ─────────────────────────────────────────────────────────────────
class StabilityGaugeWidget(QWidget):
    """
    Cockpit-style arc gauge for displaying a 0–100 stability score.
    Thin arc, no glow, matte style.
    """
    def __init__(self, parent=None, size: int = 200):
        super().__init__(parent)
        self._score = 0.0
        self._size  = size
        self.setFixedSize(size, size)
        self.setStyleSheet("background: transparent;")

    def set_score(self, value: float):
        self._score = max(0.0, min(100.0, value))
        self.update()

    def _score_color(self) -> QColor:
        if self._score >= 70:
            return QColor(C_STABLE)
        elif self._score >= 50:
            return QColor(C_WARNING)
        return QColor(C_CRITICAL)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w, h   = self.width(), self.height()
        margin = 22
        rect   = QRectF(margin, margin, w - 2 * margin, h - 2 * margin)

        arc_start = 225   # degrees (bottom-left)
        arc_span  = 270   # degrees total sweep

        # Background arc track
        pen = QPen(QColor("#1A1A1A"), 12)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.drawArc(rect, arc_start * 16, -arc_span * 16)

        # Value arc
        if self._score > 0:
            filled = int(arc_span * (self._score / 100.0))
            pen2   = QPen(self._score_color(), 12)
            pen2.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(pen2)
            painter.drawArc(rect, arc_start * 16, -filled * 16)

        # Score text (center)
        painter.setPen(QPen(QColor(C_TEXT)))
        font_score = QFont("Segoe UI", int(self._size * 0.20), QFont.Weight.Bold)
        painter.setFont(font_score)
        painter.drawText(
            QRectF(0, h * 0.30, w, h * 0.35),
            Qt.AlignmentFlag.AlignCenter,
            f"{self._score:.1f}"
        )

        # Label
        painter.setPen(QPen(QColor(C_SECONDARY)))
        font_label = QFont("Segoe UI", int(self._size * 0.07))
        painter.setFont(font_label)
        painter.drawText(
            QRectF(0, h * 0.54, w, h * 0.18),
            Qt.AlignmentFlag.AlignCenter,
            "STABILITY"
        )

        painter.end()


# ─────────────────────────────────────────────────────────────────
# Score Card
# ─────────────────────────────────────────────────────────────────
class ScoreCard(QFrame):
    """A compact metric card showing label + value + optional sub-text."""
    def __init__(self, label: str, value: str = "—",
                 sub: str = "", color: str = C_TEXT, parent=None):
        super().__init__(parent)
        self.setObjectName("scoreCard")
        self.setStyleSheet(f"""
            QFrame#scoreCard {{
                background-color: #111111;
                border: 1px solid #1E1E1E;
                border-radius: 6px;
                padding: 0px;
            }}
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(4)

        lbl = QLabel(label)
        lbl.setStyleSheet("color: #B0B0B0; font-size: 12px; font-weight: 600; "
                          "letter-spacing: 1px; background: transparent; border: none;")
        layout.addWidget(lbl)

        self._val_label = QLabel(value)
        self._val_label.setStyleSheet(
            f"color: {color}; font-size: 26px; font-weight: 700; "
            "background: transparent; border: none;")
        layout.addWidget(self._val_label)

        if sub:
            self._sub_label = QLabel(sub)
            self._sub_label.setStyleSheet(
                "color: #808080; font-size: 12px; background: transparent; border: none;")
            layout.addWidget(self._sub_label)
        else:
            self._sub_label = None

    def update_value(self, value: str, color: str = C_TEXT, sub: str = ""):
        self._val_label.setText(value)
        self._val_label.setStyleSheet(
            f"color: {color}; font-size: 26px; font-weight: 700; "
            "background: transparent; border: none;")
        if self._sub_label is None and sub:
            from PyQt6.QtWidgets import QVBoxLayout
            self._sub_label = QLabel(sub)
            self._sub_label.setStyleSheet(
                "color: #808080; font-size: 12px; background: transparent; border: none;")
            self.layout().addWidget(self._sub_label)
        elif self._sub_label and sub:
            self._sub_label.setText(sub)


# ─────────────────────────────────────────────────────────────────
# Severity Badge
# ─────────────────────────────────────────────────────────────────
class SeverityBadge(QLabel):
    """Compact colored badge for HIGH / MEDIUM / LOW severity."""
    COLORS = {
        "HIGH":   (C_CRITICAL,  "#1A0000"),
        "MEDIUM": (C_WARNING,   "#1A0D00"),
        "LOW":    (C_STABLE,    "#001A06"),
    }

    def __init__(self, severity: str = "LOW", parent=None):
        super().__init__(parent)
        self.set_severity(severity)
        self.setFixedHeight(22)

    def set_severity(self, severity: str):
        fg, bg = self.COLORS.get(severity.upper(), (C_SECONDARY, "#111111"))
        self.setText(severity.upper())
        self.setStyleSheet(f"""
            QLabel {{
                color: {fg};
                background-color: {bg};
                border: 1px solid {fg};
                border-radius: 3px;
                padding: 2px 8px;
                font-size: 11px;
                font-weight: 700;
                letter-spacing: 1px;
            }}
        """)
        self.adjustSize()


# ─────────────────────────────────────────────────────────────────
# Loading Overlay
# ─────────────────────────────────────────────────────────────────
class LoadingOverlay(QWidget):
    """Full-panel loading state widget."""
    def __init__(self, message: str = "Loading telemetry data...", parent=None):
        super().__init__(parent)
        self.setStyleSheet("background-color: #080808; border: none;")

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(20)

        icon = QLabel("◉")
        icon.setStyleSheet("font-size: 40px; color: #FF3B30; background: transparent; border: none;")
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(icon)

        msg = QLabel(message)
        msg.setStyleSheet("font-size: 16px; color: #B0B0B0; background: transparent; border: none;")
        msg.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(msg)

        self._bar = QProgressBar()
        self._bar.setRange(0, 0)  # indeterminate
        self._bar.setFixedWidth(280)
        self._bar.setFixedHeight(3)
        self._bar.setStyleSheet("""
            QProgressBar { background: #1A1A1A; border: none; border-radius: 2px; }
            QProgressBar::chunk { background: #FF3B30; border-radius: 2px; }
        """)
        layout.addWidget(self._bar, alignment=Qt.AlignmentFlag.AlignCenter)

        self._sub = QLabel("This may take a moment on first load")
        self._sub.setStyleSheet("font-size: 13px; color: #404040; background: transparent; border: none;")
        self._sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._sub)

    def set_message(self, msg: str):
        self.findChild(QLabel).setText(msg)


# ─────────────────────────────────────────────────────────────────
# Empty State
# ─────────────────────────────────────────────────────────────────
class EmptyStateWidget(QWidget):
    """Shown when data is unavailable or session failed."""
    def __init__(self, title: str = "No Data",
                 message: str = "Select a race and load telemetry.",
                 icon: str = "○", parent=None):
        super().__init__(parent)
        self.setStyleSheet("background: transparent;")

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(14)

        ico = QLabel(icon)
        ico.setStyleSheet("font-size: 48px; color: #2A2A2A; background: transparent; border: none;")
        ico.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(ico)

        ttl = QLabel(title)
        ttl.setStyleSheet("font-size: 18px; font-weight: 600; color: #444444; "
                          "background: transparent; border: none;")
        ttl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(ttl)

        msg = QLabel(message)
        msg.setStyleSheet("font-size: 14px; color: #333333; background: transparent; border: none;")
        msg.setAlignment(Qt.AlignmentFlag.AlignCenter)
        msg.setWordWrap(True)
        layout.addWidget(msg)


# ─────────────────────────────────────────────────────────────────
# Section Header
# ─────────────────────────────────────────────────────────────────
class SectionHeader(QWidget):
    """Top section header bar with title and optional subtitle."""
    def __init__(self, title: str, subtitle: str = "", parent=None):
        super().__init__(parent)
        self.setFixedHeight(56 if subtitle else 44)
        self.setStyleSheet("background: transparent;")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)

        t = QLabel(title)
        t.setStyleSheet("font-size: 22px; font-weight: 700; color: #FFFFFF; "
                        "background: transparent; border: none;")
        layout.addWidget(t)

        if subtitle:
            s = QLabel(subtitle)
            s.setStyleSheet("font-size: 13px; color: #606060; "
                            "background: transparent; border: none;")
            layout.addWidget(s)


# ─────────────────────────────────────────────────────────────────
# Metric Row
# ─────────────────────────────────────────────────────────────────
class MetricRow(QWidget):
    """Single label : value row for telemetry data display."""
    def __init__(self, label: str, value: str = "—",
                 value_color: str = C_TEXT, parent=None):
        super().__init__(parent)
        self.setStyleSheet("background: transparent;")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 2, 0, 2)

        lbl = QLabel(label)
        lbl.setStyleSheet(f"color: {C_SECONDARY}; font-size: 13px; "
                          "background: transparent; border: none;")
        layout.addWidget(lbl)
        layout.addStretch()

        self._val = QLabel(value)
        self._val.setStyleSheet(
            f"color: {value_color}; font-size: 14px; font-weight: 600; "
            "background: transparent; border: none;")
        layout.addWidget(self._val)

    def set_value(self, value: str, color: str = C_TEXT):
        self._val.setText(value)
        self._val.setStyleSheet(
            f"color: {color}; font-size: 14px; font-weight: 600; "
            "background: transparent; border: none;")


# ─────────────────────────────────────────────────────────────────
# Matplotlib Chart Canvas
# ─────────────────────────────────────────────────────────────────
class ChartCanvas(FigureCanvas):
    """
    Embedded matplotlib chart — QtAgg backend.
    Dark matte style, thin grid, large labels.
    NO external windows.
    """
    def __init__(self, figsize=(8, 3.5), parent=None):
        self.fig = Figure(figsize=figsize, facecolor=C_PANEL, tight_layout=True)
        super().__init__(self.fig)
        self.setParent(parent)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setStyleSheet("background-color: #101010; border: none;")

    def get_axes(self, nrows=1, ncols=1, **kwargs):
        """Clear and return fresh axes. Always returns a flat list."""
        import numpy as np
        self.fig.clear()
        axes = self.fig.subplots(nrows, ncols, **kwargs)

        # Normalise to a flat list regardless of shape
        if isinstance(axes, np.ndarray):
            style_axes = list(axes.flatten())
        elif hasattr(axes, '__iter__'):
            style_axes = list(axes)
        else:
            style_axes = [axes]

        for ax in style_axes:
            ax.set_facecolor("#0A0A0A")
            ax.tick_params(colors=C_SECONDARY, labelsize=11)
            ax.spines["bottom"].set_color("#2A2A2A")
            ax.spines["left"].set_color("#2A2A2A")
            ax.spines["top"].set_visible(False)
            ax.spines["right"].set_visible(False)
            ax.grid(True, color="#1A1A1A", linewidth=0.6, linestyle="-")

        # Return the flat list if multiple, single item if just one
        if len(style_axes) == 1:
            return style_axes[0]
        return style_axes

    def refresh(self):
        self.fig.tight_layout(pad=1.5)
        self.draw()


class DriverImageLabel(QLabel):
    """
    Driver portrait widget.
    Explicit mapping system to load driver images (.jpg, .jpeg, .png).
    """
    
    DRIVER_MAP = {
        "VER": "verstappen", "PER": "perez", "HAM": "hamilton", "RUS": "russell",
        "LEC": "leclerc", "SAI": "sainz", "NOR": "norris", "PIA": "piastri",
        "ALO": "alonso", "STR": "stroll", "GAS": "gasly", "OCO": "ocon",
        "ALB": "albon", "SAR": "sargeant", "BOT": "bottas", "ZHO": "zhou",
        "MAG": "magnussen", "HUL": "hulkenberg", "TSU": "tsunoda", "RIC": "ricciardo",
        "LAW": "lawson", "COL": "colapinto",
    }
    
    _validated = False

    def __init__(self, driver_code: str = "", size: tuple = (140, 140), parent=None):
        super().__init__(parent)
        w, h = size
        self.setFixedSize(w, h)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setStyleSheet(
            "background: #0A0A0A; border: 1px solid #1A1A1A; border-radius: 4px;")
        if driver_code:
            self.load_driver_smart(driver_code)
        else:
            self._load_placeholder()

    def _assets_dir(self) -> str:
        return os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "assets", "drivers")

    def _validate_assets(self):
        assets = self._assets_dir()
        if not os.path.exists(assets):
            print("WARNING: assets/drivers directory not found!")
            return
            
        files = [f.lower() for f in os.listdir(assets)]
        missing = []
        for code, mapped in self.DRIVER_MAP.items():
            found = False
            for f in files:
                if code.lower() in f or mapped.lower() in f:
                    found = True
                    break
                if code == "NOR" and "lando" in f:
                    found = True
                    break
                if code == "LAW" and ("liam" in f or "lawson" in f):
                    found = True
                    break
            if not found:
                missing.append(code)
                
        if missing:
            print(f"WARNING: Missing driver portraits for: {', '.join(missing)}")

    def load_driver(self, code: str):
        self.load_driver_smart(code)
        
    def _load_placeholder(self):
        from PyQt6.QtGui import QPixmap
        assets = self._assets_dir()
        ph_path = os.path.join(assets, "placeholder.png")
        pix = QPixmap(ph_path) if os.path.exists(ph_path) else self._make_silhouette("?")
        self._apply_pixmap(pix)

    def load_driver_smart(self, code: str):
        if not DriverImageLabel._validated:
            self._validate_assets()
            DriverImageLabel._validated = True

        if not code:
            self._load_placeholder()
            return
            
        from PyQt6.QtGui import QPixmap
        assets = self._assets_dir()
        
        code_upper = code.upper()
        code_lower = code.lower()
        mapped_name = self.DRIVER_MAP.get(code_upper, code_lower)
        
        # 1. Exact code & case-insensitive candidates
        candidates = [
            f"{code_upper}.png",
            f"{code_upper}.jpg",
            f"{code_lower}.png",
            f"{code_lower}.jpg",
            f"{mapped_name}.jpg",
            f"{mapped_name}.jpeg",
            f"{mapped_name}.png",
            f"driver_{code_lower}.jpg",
            f"driver_{code_lower}.png",
            f"driver_{code_lower}.png.jpg",
            f"driver_{mapped_name}.jpg",
            f"driver_{mapped_name}.png",
            f"driver_{mapped_name}.png.jpg",
        ]
        
        # Special case mappings requested for NOR and LAW
        if code_upper == "NOR":
            candidates.extend(["driver_lando.png.jpg", "lando.png", "lando.jpg"])
        if code_upper == "LAW":
            candidates.extend(["driver_liam.png.jpg", "liam.png", "liam.jpg", "driver_lawson.png.jpg"])
        
        pix = None
        resolved_path = None
        
        # Check standard candidates first
        for filename in candidates:
            path = os.path.join(assets, filename)
            if os.path.exists(path):
                p = QPixmap(path)
                if not p.isNull():
                    pix = p
                    resolved_path = path
                    break
        
        # 3. Any matching file beginning with the driver code
        if pix is None and os.path.exists(assets):
            files = os.listdir(assets)
            for f in files:
                fl = f.lower()
                if fl.startswith(code_lower) or fl.startswith(mapped_name) or fl.startswith(f"driver_{code_lower}"):
                    path = os.path.join(assets, f)
                    p = QPixmap(path)
                    if not p.isNull():
                        pix = p
                        resolved_path = path
                        break
                if code_upper == "NOR" and "lando" in fl:
                    path = os.path.join(assets, f)
                    p = QPixmap(path)
                    if not p.isNull():
                        pix = p
                        resolved_path = path
                        break
                if code_upper == "LAW" and ("liam" in fl or "lawson" in fl):
                    path = os.path.join(assets, f)
                    p = QPixmap(path)
                    if not p.isNull():
                        pix = p
                        resolved_path = path
                        break
        
        # Debugging Output
        print(f"\nDriver: {code_upper}")
        print(f"Expected Image:\nassets/drivers/{code_upper}.png")
        if resolved_path:
            print("FOUND")
            print(f"Resolved Path: {resolved_path}")
        else:
            print("NOT FOUND")
        
        if pix is None:
            ph_path = os.path.join(assets, "placeholder.png")
            if os.path.exists(ph_path):
                pix = QPixmap(ph_path)
            else:
                pix = self._make_silhouette(code)
                
        self._apply_pixmap(pix)
        
    def _apply_pixmap(self, pix):
        """Applies the pixmap while preserving aspect ratio and cropping gracefully."""
        # Scale keeping aspect ratio by expanding
        scaled = pix.scaled(
            self.width(), self.height(),
            Qt.AspectRatioMode.KeepAspectRatioByExpanding,
            Qt.TransformationMode.SmoothTransformation,
        )
        # Crop to widget size
        crop_x = (scaled.width() - self.width()) // 2
        crop_y = (scaled.height() - self.height()) // 2
        cropped = scaled.copy(crop_x, crop_y, self.width(), self.height())
        
        self.setPixmap(cropped)

    def _make_silhouette(self, code: str):
        from PyQt6.QtGui import QPixmap, QPainter, QColor, QPen, QFont
        pix = QPixmap(self.width(), self.height())
        pix.fill(QColor("#111111"))
        p = QPainter(pix)
        p.setPen(QPen(QColor("#2A2A2A")))
        font = QFont("Segoe UI", 28, QFont.Weight.Bold)
        p.setFont(font)
        p.drawText(pix.rect(), Qt.AlignmentFlag.AlignCenter, code.upper())
        p.end()
        return pix


def score_to_color(score: float) -> str:
    """Return hex color for stability score."""
    if score >= 70:
        return C_STABLE
    elif score >= 50:
        return C_WARNING
    return C_CRITICAL