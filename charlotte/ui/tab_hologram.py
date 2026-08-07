"""
ui/tab_hologram.py
------------------
Tab 3 — AI Engineering Diagnosis  (CHARLOTTE v4)
 
- hologram_top.png (1744x901) loaded with Screen blend
- All overlay anchors pixel-measured from the actual image
- Car displayed large and centred, zooms into clicked part
- Jarvis-style word-by-word streaming in plain English
- Metric bar gauge per subsystem
"""
 
import os, math, random
 
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
    QGraphicsView, QGraphicsScene, QGraphicsItem,
    QGraphicsPixmapItem, QScrollArea, QSizePolicy,
    QPushButton, QButtonGroup,
)
from PyQt6.QtCore  import Qt, QRectF, QTimer, QPointF, pyqtSignal, QVariantAnimation, QEasingCurve
from PyQt6.QtGui   import (
    QPixmap, QColor, QPen, QBrush, QFont, QPainter,
    QWheelEvent, QRadialGradient, QPainterPath, QLinearGradient,
)
from ..core.telemetry_adapter import DRIVERS_2024
 
# ── colours ───────────────────────────────────────────────────────────────
C_CRIT   = "#FF3B30"
C_WARN   = "#FF9F0A"
C_NOM    = "#00C8E8"
C_OK     = "#30D158"
C_BG     = "#05080A"
C_SURF   = "#080C0F"
C_CARD   = "#0D1115"
C_BORD   = "#1A2028"
C_DIM    = "#4A5560"
C_TEXT   = "#A8B8C4"
C_WHITE  = "#E0EAF0"
 
# ── image / scene constants ────────────────────────────────────────────────
IMG_W        = 1744          # hologram_top.png width
IMG_H        = 901           # hologram_top.png height
SCENE_W      = 700           # wider scene so car has breathing room
SCENE_H      = 560           # landscape — car fits naturally
CAR_SCALE    = SCENE_W / IMG_W          # ≈ 0.4014
CAR_Y_OFFSET = 30            # small top padding in scene
BASE_ZOOM    = 1.0           # show full scene at 1:1
FOCUS_ZOOM   = 2.4           # zoom when a part is clicked
 
def img_to_scene(ix, iy):
    """Convert image-pixel coords to scene coords."""
    return round(ix * CAR_SCALE), round(iy * CAR_SCALE + CAR_Y_OFFSET)
 
# ── subsystem table ────────────────────────────────────────────────────────
# All anchor positions verified against debug_parts2.png
_RAW = {
    # key               img_x  img_y   rx   ry   node_sx  node_sy
    "front_wing":       ( 295,  750,    28,  14,   -45,     460),
    "front_suspension": ( 435,  590,    24,  14,   -45,     355),
    "brakes":           ( 400,  650,    20,  14,   -45,     398),
    "floor":            ( 780,  590,    55,  16,   530,     368),
    "diffuser":         (1370,  490,    26,  14,   530,     328),
    "rear_suspension":  (1270,  400,    22,  14,   530,     300),
    "rear_tyres":       (1460,  340,    30,  18,   530,     274),
    "rear_wing":        (1390,  185,    34,  12,   530,     220),
}
 
SUBSYSTEMS = {}
for key, (ix, iy, rx, ry, nx, ny) in _RAW.items():
    ax, ay = img_to_scene(ix, iy)
    SUBSYSTEMS[key] = {
        "anchor":  (ax, ay),
        "overlay": (ax, ay, rx, ry),
        "node":    (nx, ny),
        "zoom_to": (ax, ay),
    }
 
SUBSYSTEMS["front_wing"]["label"]       = "Front Wing"
SUBSYSTEMS["front_suspension"]["label"] = "Front Suspension"
SUBSYSTEMS["brakes"]["label"]           = "Brake System"
SUBSYSTEMS["floor"]["label"]            = "Floor / Ground Effect"
SUBSYSTEMS["diffuser"]["label"]         = "Diffuser"
SUBSYSTEMS["rear_suspension"]["label"]  = "Rear Suspension"
SUBSYSTEMS["rear_tyres"]["label"]       = "Rear Tyres"
SUBSYSTEMS["rear_wing"]["label"]        = "Rear Wing"
 
# ── CHARLOTTE speech (plain English) ──────────────────────────────────────
SPEECH = {
    "front_wing": {
        "status": "CRITICAL — Front Wing",
        "lines": [
            "The front wing is not generating enough downforce.",
            "In fast corners the front end slides wide — the car understeers.",
            "The wing angle is too flat so the nose lifts under load.",
            "Increase the front wing angle by half a degree to fix this.",
        ],
        "metric_label": "Downforce loss",
        "metric_val": 12.4, "metric_max": 20.0, "metric_unit": "%",
    },
    "front_suspension": {
        "status": "CRITICAL — Front Suspension",
        "lines": [
            "The front suspension is bottoming out under hard braking.",
            "You feel a nervous shake when you brake into slow corners.",
            "The dampers are too soft and cannot stop the nose from diving.",
            "Stiffen the front bump dampers by two clicks to fix this.",
        ],
        "metric_label": "Damper overload",
        "metric_val": 120, "metric_max": 150, "metric_unit": "mm/s",
    },
    "brakes": {
        "status": "WARNING — Brake System",
        "lines": [
            "The front brakes are locking up slightly under heavy stops.",
            "This pulls the car sideways when you brake deep into corners.",
            "The brake balance is too far forward.",
            "Move the brake bias 1.5 percent towards the rear to fix it.",
        ],
        "metric_label": "Bias imbalance",
        "metric_val": 1.5, "metric_max": 5.0, "metric_unit": "%",
    },
    "floor": {
        "status": "CRITICAL — Floor",
        "lines": [
            "The car floor is losing its suction grip over fast bumps.",
            "This causes the car to bounce unpredictably at high speed — called porpoising.",
            "The floor stalls momentarily and the car drops all its downforce.",
            "Raise the rear ride height by one millimetre to stop the stalling.",
        ],
        "metric_label": "Porpoising index",
        "metric_val": 4.2, "metric_max": 6.0, "metric_unit": "",
    },
    "diffuser": {
        "status": "WARNING — Diffuser",
        "lines": [
            "The diffuser airflow is breaking away at corner exit.",
            "When you get back on the throttle, the rear steps out more than it should.",
            "The air under the car is losing its seal and separating.",
            "Stiffen the rear third damper to keep the car pitch stable.",
        ],
        "metric_label": "Exit velocity loss",
        "metric_val": 8.0, "metric_max": 15.0, "metric_unit": "%",
    },
    "rear_suspension": {
        "status": "NOMINAL — Rear Suspension",
        "lines": [
            "Rear suspension is within normal operating limits.",
            "There is a small stiffness increase over kerbs but nothing serious.",
            "Keep monitoring vertical load spikes in the high speed section.",
            "No changes needed at this point.",
        ],
        "metric_label": "Vertical G peak",
        "metric_val": 2.1, "metric_max": 4.0, "metric_unit": "G",
    },
    "rear_tyres": {
        "status": "WARNING — Rear Tyres",
        "lines": [
            "The rear tyres are running too hot and wearing faster than the fronts.",
            "They are losing grip at corner exit and could go off before the end of the stint.",
            "The rear is being overworked on every lap.",
            "Soften the rear suspension slightly and drop tyre pressure by half a bar.",
        ],
        "metric_label": "Tyre temperature",
        "metric_val": 115, "metric_max": 130, "metric_unit": "°C",
    },
    "rear_wing": {
        "status": "NOMINAL — Rear Wing",
        "lines": [
            "Rear wing is performing within expected parameters.",
            "Drag and downforce balance is consistent through all sectors.",
            "No anomalies detected in the aero data.",
            "No changes required.",
        ],
        "metric_label": "Drag coefficient",
        "metric_val": 0.8, "metric_max": 1.2, "metric_unit": "",
    },
}
 
OVERVIEW_LINES = [
    "Running full vehicle diagnostic scan.",
    "I found issues with the floor, the front suspension, and the front wing.",
    "The most urgent problem is the floor losing ground suction at high speed.",
    "Click on any glowing part on the car for a full breakdown.",
]
 
 
# =============================================================================
# EmissivePixmapItem
# =============================================================================
class EmissivePixmapItem(QGraphicsPixmapItem):
    def __init__(self, pixmap):
        super().__init__(pixmap)
        self.setTransformationMode(Qt.TransformationMode.SmoothTransformation)
 
    def paint(self, painter, option, widget=None):
        painter.save()
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Screen)
        super().paint(painter, option, widget)
        painter.restore()
 
 
# =============================================================================
# DamageOverlayItem  — pulsing glow ellipse + leader line + label box
# =============================================================================
class DamageOverlayItem(QGraphicsItem):
 
    @property
    def subsystem_key(self): return self._key
 
    def __init__(self, key, cx, cy, rx, ry, severity="stable"):
        super().__init__()
        self._key      = key
        self._rx       = rx
        self._ry       = ry
        self._sev      = severity
        self._selected = False
        self._faded    = False
        self._hovered  = False
        self._anim     = random.random()
 
        self.setPos(cx, cy)
        self.setAcceptHoverEvents(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
 
        self._timer = QTimer()
        self._timer.timeout.connect(self._tick)
        self._timer.start(35)
 
    def _tick(self):
        self._anim = (self._anim + 0.025) % 1.0
        self.update()
 
    def set_selected(self, v): self._selected = v; self.update()
    def set_faded(self, v):    self._faded    = v; self.update()
 
    def hoverEnterEvent(self, e): self._hovered = True;  self.update()
    def hoverLeaveEvent(self, e): self._hovered = False; self.update()
 
    def boundingRect(self):
        data  = SUBSYSTEMS[self._key]
        nx, ny = data["node"]
        ax, ay = data["anchor"]
        lx = nx - ax - 180   # label can extend left
        rx = nx - ax + 180
        ty = ny - ay - 40
        by = ny - ay + 40
        pad = 60
        return QRectF(min(lx, -self._rx - pad), min(ty, -self._ry - pad),
                      max(rx, self._rx + pad) - min(lx, -self._rx - pad),
                      max(by, self._ry + pad) - min(ty, -self._ry - pad))

    def shape(self):
        path = QPainterPath()
        path.addEllipse(QPointF(0, 0), self._rx + 35, self._ry + 35)

        data = SUBSYSTEMS[self._key]
        ax, ay = data["anchor"]
        nx, ny = data["node"]
        lx = nx - ax
        ly = ny - ay
        is_right = lx > 0
        
        bw, bh = 172, 42
        bx = lx + (8 if is_right else -bw - 8)
        by = ly - bh / 2
        
        path.addRect(QRectF(bx, by, bw, bh))
        return path
 
    # ── colour helper ──────────────────────────────────────────────────────
    def _color(self):
        if self._sev == "critical": return QColor(C_CRIT)
        if self._sev == "warning":  return QColor(C_WARN)
        return QColor(C_NOM)
 
    def paint(self, painter, option, widget=None):
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
 
        base   = self._color()
        active = self._selected or self._hovered
        alpha  = 0.18 if (self._faded and not self._selected) else 1.0
        pulse  = 0.5 + 0.5 * math.sin(self._anim * math.pi * 2)
 
        # ── outer glow ────────────────────────────────────────────────
        if self._sev in ("critical", "warning") or active:
            gr = (self._rx + 28) + pulse * 10
            grad = QRadialGradient(QPointF(0, 0), gr)
            gc = QColor(base); gc.setAlpha(int(160 * (0.9 if active else 0.4) * alpha * pulse))
            grad.setColorAt(0.0, gc)
            grad.setColorAt(0.55, QColor(base.red(), base.green(), base.blue(), int(50 * alpha * pulse)))
            grad.setColorAt(1.0, QColor(0,0,0,0))
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Screen)
            painter.setBrush(grad); painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(QPointF(0,0), gr, gr * (self._ry / self._rx))
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
 
        # ── core ellipse ──────────────────────────────────────────────
        fill = QColor(base); fill.setAlpha(int((80 if active else 35) * alpha * (0.7 + 0.3*pulse)))
        bord = QColor(base); bord.setAlpha(int((230 if active else 120) * alpha))
        painter.setBrush(QBrush(fill))
        painter.setPen(QPen(bord, 1.6 if active else 0.9))
        painter.drawEllipse(QPointF(0,0), self._rx, self._ry)
 
        # ── expanding pulse wave ──────────────────────────────────────
        if self._sev in ("critical","warning"):
            wr = self._rx + self._anim * 26
            wry = self._ry + self._anim * 16
            wc = QColor(base); wc.setAlpha(int(210 * (1 - self._anim) * alpha))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(wc, 1.2))
            painter.drawEllipse(QPointF(0,0), wr, wry)
 
        # ── leader line + label ───────────────────────────────────────
        self._draw_callout(painter, base, alpha, active)
 
    def _draw_callout(self, painter, base, alpha, active):
        data = SUBSYSTEMS[self._key]
        ax, ay = data["anchor"]
        nx, ny = data["node"]
        # local coords: anchor is (0,0), node is relative
        lx = nx - ax
        ly = ny - ay
        is_right = lx > 0
 
        # leader line
        lc = QColor(base); lc.setAlpha(int((200 if active else 70) * alpha))
        pen = QPen(lc, 1.3 if active else 0.7)
        if self._selected:
            pen.setDashPattern([5,4])
            pen.setDashOffset(self._anim * -16)
        mid_x = lx / 2
        path = QPainterPath()
        path.moveTo(0, 0)
        path.lineTo(mid_x, 0)
        path.lineTo(mid_x, ly)
        path.lineTo(lx, ly)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(pen)
        painter.drawPath(path)
 
        # label box
        bw, bh = 172, 42
        bx = lx + (8 if is_right else -bw - 8)
        by = ly - bh / 2
        box = QRectF(bx, by, bw, bh)
 
        bg = QColor(6, 9, 13, int(250 * alpha))
        bc = QColor(base); bc.setAlpha(int((230 if active else 75) * alpha))
        painter.setBrush(QBrush(bg))
        painter.setPen(QPen(bc, 1.5 if active else 0.8))
        painter.drawRect(box)
 
        # name
        tc = QColor(C_WHITE if active else C_TEXT); tc.setAlpha(int(255 * alpha))
        painter.setPen(QPen(tc))
        painter.setFont(QFont("Monospace", 9, QFont.Weight.Bold))
        painter.drawText(QRectF(bx+8, by+4, bw-16, 18),
                         Qt.AlignmentFlag.AlignLeft, data["label"].upper())
 
        # severity
        if self._sev == "critical":   sc, st = QColor(C_CRIT), "● CRITICAL"
        elif self._sev == "warning":  sc, st = QColor(C_WARN), "● WARNING"
        else:                          sc, st = QColor(C_NOM),  "● NOMINAL"
        sc.setAlpha(int(255 * alpha))
        painter.setPen(QPen(sc))
        painter.setFont(QFont("Monospace", 8))
        painter.drawText(QRectF(bx+8, by+24, bw-16, 14),
                         Qt.AlignmentFlag.AlignLeft, st)
 
 
# =============================================================================
# MetricBar
# =============================================================================
class MetricBar(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._v = 0.0; self._m = 1.0; self._sev = "nominal"
        self.setFixedHeight(8)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
 
    def set_value(self, v, m, sev):
        self._v = v; self._m = m; self._sev = sev; self.update()
 
    def paintEvent(self, e):
        p = QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        p.setBrush(QColor(C_BORD)); p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(0, 0, w, h, 3, 3)
        fw = int(w * min(self._v / self._m, 1.0)) if self._m else 0
        col = QColor(C_CRIT if self._sev=="critical" else C_WARN if self._sev=="warning" else C_NOM)
        p.setBrush(QBrush(col))
        p.drawRoundedRect(0, 0, fw, h, 3, 3)
        p.end()
 
 
# =============================================================================
# HologramView
# =============================================================================
class HologramView(QGraphicsView):
    part_clicked = pyqtSignal(str)
 
    def __init__(self, scene, parent=None):
        super().__init__(scene, parent)
        self.setRenderHints(
            QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        self.setDragMode(QGraphicsView.DragMode.NoDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setStyleSheet(f"QGraphicsView {{ background: {C_BG}; border: none; }}")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
 
        self._zoom     = BASE_ZOOM
        self.car_item  = None
        self._cam_anim = None
 
        # bg animation state
        self._scan_y  = 0.0
        self._sweep_x = 0.0
        self._particles = [(random.uniform(20,680), random.uniform(0,560),
                            random.uniform(0.4,1.3)) for _ in range(22)]
 
        self.scale(BASE_ZOOM, BASE_ZOOM)
 
        self._bg_timer = QTimer()
        self._bg_timer.timeout.connect(self._tick_bg)
        self._bg_timer.start(50)
 
    def _tick_bg(self):
        self._scan_y  = (self._scan_y + 1.6) % 52
        self._sweep_x = (self._sweep_x + 5) % 900
        for i,(px,py,s) in enumerate(self._particles):
            py -= s * 1.1
            if py < 0: py = 560
            self._particles[i] = (px, py, s)
        self.scene().update()
 
    # ── camera ──────────────────────────────────────────────────────────
    def _animate_camera(self, target_pt, target_zoom, ms=780):
        if self._cam_anim and self._cam_anim.state() == QVariantAnimation.State.Running:
            self._cam_anim.stop()
        start_pt   = self.mapToScene(self.viewport().rect()).boundingRect().center()
        start_zoom = self._zoom
        a = QVariantAnimation(); a.setDuration(ms)
        a.setStartValue(0.0); a.setEndValue(1.0)
        a.setEasingCurve(QEasingCurve.Type.InOutCubic)
        def _step(t):
            z  = start_zoom + (target_zoom - start_zoom) * t
            cx = start_pt.x() + (target_pt.x() - start_pt.x()) * t
            cy = start_pt.y() + (target_pt.y() - start_pt.y()) * t
            self.resetTransform(); self.scale(z, z); self._zoom = z
            self.centerOn(QPointF(cx, cy))
            if self.car_item:
                op = 0.95 - 0.38 * min((z-BASE_ZOOM)/(FOCUS_ZOOM-BASE_ZOOM),1.0)
                self.car_item.setOpacity(max(0.45, op))
        a.valueChanged.connect(_step); a.start(); self._cam_anim = a
 
    def zoom_to(self, pt): self._animate_camera(pt, FOCUS_ZOOM)
    def zoom_out(self):
        self._animate_camera(QPointF(SCENE_W/2, SCENE_H/2), BASE_ZOOM, ms=620)
 
    # ── interaction ─────────────────────────────────────────────────────
    def wheelEvent(self, e):
        f = 1.11 if e.angleDelta().y() > 0 else 0.90
        nz = self._zoom * f
        if 0.4 <= nz <= 7.0:
            self._zoom = nz; self.scale(f, f)
 
    def mousePressEvent(self, e):
        item = self.itemAt(e.position().toPoint())
        if isinstance(item, DamageOverlayItem):
            self.part_clicked.emit(item.subsystem_key)
        elif item is None or isinstance(item, EmissivePixmapItem):
            self.zoom_out(); self.part_clicked.emit("")
        super().mousePressEvent(e)
 
    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self.zoom_out(); self.part_clicked.emit("")
        super().keyPressEvent(e)
 
    # ── background ──────────────────────────────────────────────────────
    def drawBackground(self, painter, rect):
        painter.fillRect(rect, QColor(C_BG))
        fog = QRadialGradient(SCENE_W/2, SCENE_H/2, 340)
        fog.setColorAt(0, QColor(0,150,200,9)); fog.setColorAt(1, QColor(0,0,0,0))
        painter.fillRect(rect, fog)
        painter.setPen(QPen(QColor(0,160,200,9), 0.5))
        g = 26
        for x in range(int(rect.left())-(int(rect.left())%g), int(rect.right()), g):
            painter.drawLine(x, int(rect.top()), x, int(rect.bottom()))
        for y in range(int(rect.top())-(int(rect.top())%g), int(rect.bottom()), g):
            painter.drawLine(int(rect.left()), y, int(rect.right()), y)
        painter.setPen(QPen(QColor(0,180,220,6), 1.5))
        for y in range(int(rect.top())+int(self._scan_y), int(rect.bottom()), 52):
            painter.drawLine(int(rect.left()), y, int(rect.right()), y)
        sg = QLinearGradient(self._sweep_x-90,0, self._sweep_x+90,0)
        sg.setColorAt(0.0, QColor(0,168,220,0)); sg.setColorAt(0.5, QColor(0,168,220,9))
        sg.setColorAt(1.0, QColor(0,168,220,0)); painter.fillRect(rect, sg)
        painter.setPen(Qt.PenStyle.NoPen)
        for px,py,s in self._particles:
            painter.setBrush(QColor(0,168,220,int(45*s)))
            painter.drawEllipse(QPointF(px,py), s, s)
 
 
# =============================================================================
# CharlottePanel
# =============================================================================
class CharlottePanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedWidth(360)
        self.setStyleSheet(f"QWidget {{ background:{C_SURF}; border-left:1px solid {C_BORD}; }}")
        self._words=[]; self._idx=0; self._buf=""
        self._timer = QTimer(self); self._timer.timeout.connect(self._stream_tick)
        self._build()
 
    def _build(self):
        root = QVBoxLayout(self); root.setContentsMargins(0,0,0,0); root.setSpacing(0)
 
        # header
        hdr = QFrame()
        hdr.setStyleSheet(f"background:#080C10; border-bottom:1px solid {C_BORD};")
        hdr.setFixedHeight(50)
        hl = QHBoxLayout(hdr); hl.setContentsMargins(16,0,16,0); hl.setSpacing(8)
        dot = QLabel("◆"); dot.setStyleSheet(f"color:{C_NOM}; font-size:12px;")
        hl.addWidget(dot)
        self._lbl_hdr = QLabel("CHARLOTTE")
        self._lbl_hdr.setStyleSheet(
            f"color:{C_WHITE}; font-size:13px; font-weight:900; letter-spacing:2px; font-family:monospace;")
        hl.addWidget(self._lbl_hdr); hl.addStretch()
        self._lbl_spk = QLabel("")
        self._lbl_spk.setStyleSheet(f"color:{C_NOM}; font-size:9px; font-family:monospace; letter-spacing:1px;")
        hl.addWidget(self._lbl_spk)
        root.addWidget(hdr)
 
        scroll = QScrollArea(); scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea{border:none;background:transparent;}")
        body = QWidget()
        self._bl = QVBoxLayout(body); self._bl.setContentsMargins(16,16,16,16); self._bl.setSpacing(12)
 
        # badge row
        br = QHBoxLayout()
        self._badge = QLabel("VEHICLE OVERVIEW")
        self._badge.setStyleSheet(
            f"color:{C_NOM}; font-size:11px; font-weight:900; border:1px solid {C_NOM}; "
            f"border-radius:2px; padding:4px 10px; background:rgba(0,200,232,0.06); letter-spacing:1px;")
        br.addWidget(self._badge); br.addStretch()
        self._sev = QLabel("SCANNING")
        self._sev.setStyleSheet(f"color:{C_NOM}; font-size:10px; font-weight:bold; padding:4px 8px;")
        br.addWidget(self._sev)
        self._bl.addLayout(br)
 
        # stream card
        sc = QFrame(); sc.setStyleSheet(
            f"QFrame{{background:{C_CARD}; border:1px solid {C_BORD}; border-radius:3px;}}")
        scl = QVBoxLayout(sc); scl.setContentsMargins(14,12,14,12)
        self._stream = QLabel("")
        self._stream.setStyleSheet(
            f"color:{C_WHITE}; font-size:12px; line-height:1.65; font-family:monospace; "
            "border:none; background:transparent;")
        self._stream.setWordWrap(True)
        self._stream.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self._stream.setMinimumHeight(130)
        scl.addWidget(self._stream)
        self._bl.addWidget(sc)
 
        # metric card
        self._met_card = QFrame(); self._met_card.setStyleSheet(
            f"QFrame{{background:{C_CARD}; border:1px solid {C_BORD}; border-radius:3px;}}")
        self._met_card.setVisible(False)
        ml = QVBoxLayout(self._met_card); ml.setContentsMargins(14,10,14,10); ml.setSpacing(6)
        self._met_name = QLabel("")
        self._met_name.setStyleSheet(f"color:{C_DIM}; font-size:10px; font-family:monospace; border:none;")
        ml.addWidget(self._met_name)
        self._met_bar = MetricBar(); ml.addWidget(self._met_bar)
        self._met_val = QLabel("")
        self._met_val.setStyleSheet(
            f"color:{C_WHITE}; font-size:11px; font-family:monospace; font-weight:bold; border:none;")
        ml.addWidget(self._met_val)
        self._bl.addWidget(self._met_card)
 
        # hint
        self._hint = QLabel("↑  Click any glowing part on the hologram")
        self._hint.setStyleSheet(f"color:{C_DIM}; font-size:10px; font-family:monospace;")
        self._hint.setWordWrap(True)
        self._bl.addWidget(self._hint)
        self._bl.addStretch()
 
        scroll.setWidget(body); root.addWidget(scroll)
 
    # ── streaming ─────────────────────────────────────────────────────
    def _stream_tick(self):
        if self._idx < len(self._words):
            self._buf += self._words[self._idx] + " "; self._idx += 1
            self._stream.setText(self._buf + "▌")
        else:
            self._timer.stop()
            self._stream.setText(self._buf.strip())
            self._lbl_spk.setText("")
 
    def _start_stream(self, lines):
        self._timer.stop()
        self._words = "  ".join(lines).split()
        self._idx = 0; self._buf = ""
        self._stream.setText("▌"); self._lbl_spk.setText("● SPEAKING")
        self._timer.start(52)
 
    def _set_badge(self, text, color, sev_text):
        self._badge.setText(text)
        self._badge.setStyleSheet(
            f"color:{color}; font-size:11px; font-weight:900; border:1px solid {color}; "
            f"border-radius:2px; padding:4px 10px; background:transparent; letter-spacing:1px;")
        self._sev.setText(sev_text)
        self._sev.setStyleSheet(f"color:{color}; font-size:10px; font-weight:bold; padding:4px 8px;")
 
    # ── public ────────────────────────────────────────────────────────
    def show_overview(self, has_critical):
        self._met_card.setVisible(False); self._hint.setVisible(True)
        c = C_CRIT if has_critical else C_NOM
        self._set_badge("VEHICLE OVERVIEW", c, "CRITICAL" if has_critical else "STABLE")
        self._start_stream(OVERVIEW_LINES)

    def show_report(self, title, severity, lines, hint=""):
        self._timer.stop()
        sev = severity.lower()
        c = C_CRIT if sev == "critical" else C_WARN if sev in ("warning", "moderate") else C_NOM
        sev_text = "CRITICAL" if sev == "critical" else "MODERATE" if sev in ("warning", "moderate") else "STABLE"
        self._met_card.setVisible(False)
        self._hint.setVisible(bool(hint))
        self._hint.setText(hint)
        self._set_badge(title.upper(), c, sev_text)
        self._stream.setText("\n\n".join(lines))
        self._lbl_spk.setText("")
 
    def show_part(self, key, sev):
        if key not in SPEECH: return
        d = SPEECH[key]
        self._met_card.setVisible(True); self._hint.setVisible(False)
        c = C_CRIT if sev=="critical" else C_WARN if sev=="warning" else C_NOM
        sl = "CRITICAL" if sev=="critical" else "WARNING" if sev=="warning" else "NOMINAL"
        self._set_badge(d["status"], c, sl)
        self._start_stream(d["lines"])
        self._met_name.setText(d["metric_label"].upper())
        self._met_bar.set_value(d["metric_val"], d["metric_max"], sev)
        self._met_val.setText(f"{d['metric_val']}{d['metric_unit']}  /  {d['metric_max']}{d['metric_unit']}")
 
 
# =============================================================================
# HologramDiagnosticsTab
# =============================================================================
class HologramDiagnosticsTab(QWidget):
 
    def __init__(self, state, parent=None):
        super().__init__(parent)
        self.state    = state
        self._overlays: dict[str, DamageOverlayItem] = {}
        self._analysis = None
        self._sev_map: dict[str, str] = {}
        self._pulse_on = True
        self._mode = "driver_a"
 
        pt = QTimer(self); pt.timeout.connect(self._pulse_dot); pt.start(500)
        self._build()
        self.state.analysis_ready.connect(self._on_analysis)
        self.state.driver_changed.connect(lambda _: self._on_driver_selection_changed())
 
    def _pulse_dot(self):
        self._pulse_on = not self._pulse_on
        if hasattr(self,"_dot"):
            c = C_CRIT if (self._lbl_sev.text()=="CRITICAL" and self._pulse_on) else "transparent"
            self._dot.setStyleSheet(f"color:{c}; font-size:14px;")
 
    def _build(self):
        root = QVBoxLayout(self); root.setContentsMargins(0,0,0,0); root.setSpacing(0)
 
        # status bar
        sb = QFrame()
        sb.setStyleSheet("background:#07090D; border-bottom:1px solid #151C24;")
        sbl = QHBoxLayout(sb); sbl.setContentsMargins(24,10,24,10); sbl.setSpacing(40)
 
        def _block(title, w):
            col=QVBoxLayout(); col.setSpacing(2)
            t=QLabel(title); t.setStyleSheet("color:#3A4450; font-size:9px; font-weight:800; letter-spacing:2px;")
            col.addWidget(t); col.addWidget(w); return col
 
        self._lbl_stat = QLabel("AWAITING SCAN")
        self._lbl_stat.setStyleSheet(f"color:{C_WHITE}; font-size:13px; font-family:monospace; font-weight:bold;")
 
        sh = QHBoxLayout(); sh.setContentsMargins(0,0,0,0); sh.setSpacing(5)
        self._dot = QLabel("●"); self._dot.setStyleSheet("color:transparent; font-size:14px;")
        self._lbl_sev = QLabel("—")
        self._lbl_sev.setStyleSheet(f"color:{C_WHITE}; font-size:13px; font-family:monospace; font-weight:bold;")
        sh.addWidget(self._dot); sh.addWidget(self._lbl_sev)
        sw = QWidget(); sw.setLayout(sh)
 
        self._lbl_conf = QLabel("—")
        self._lbl_conf.setStyleSheet(f"color:{C_WHITE}; font-size:13px; font-family:monospace; font-weight:bold;")
 
        sbl.addLayout(_block("ANALYSIS STATUS", self._lbl_stat))
        sbl.addLayout(_block("SEVERITY",        sw))
        sbl.addLayout(_block("AI CONFIDENCE",   self._lbl_conf))

        mode_box = QWidget()
        mode_l = QHBoxLayout(mode_box)
        mode_l.setContentsMargins(0,0,0,0)
        mode_l.setSpacing(6)
        self._mode_group = QButtonGroup(self)
        self._mode_group.setExclusive(True)
        self._mode_buttons = {}
        for mode, label in (("driver_a", "Driver A"), ("driver_b", "Driver B"), ("compare", "Compare")):
            btn = QPushButton(label)
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setStyleSheet(
                "QPushButton { color:#A8B8C4; background:#0D1115; border:1px solid #1A2028; "
                "padding:6px 12px; font-size:11px; font-weight:800; letter-spacing:1px; }"
                "QPushButton:checked { color:#FFFFFF; background:#12202A; border:1px solid #00C8E8; }"
            )
            if mode == self._mode:
                btn.setChecked(True)
            self._mode_group.addButton(btn)
            self._mode_buttons[mode] = btn
            mode_l.addWidget(btn)
            btn.clicked.connect(lambda checked, m=mode: self._set_mode(m))
        self._update_mode_button_labels()
        sbl.addLayout(_block("DIAGNOSTIC MODE", mode_box))

        sbl.addStretch(); root.addWidget(sb)
 
        # body
        body = QHBoxLayout(); body.setContentsMargins(0,0,0,0); body.setSpacing(0)
 
        centre = QWidget(); centre.setStyleSheet(f"background:{C_BG};")
        cl = QVBoxLayout(centre); cl.setContentsMargins(0,0,0,0)
 
        self._scene = QGraphicsScene()
        self._scene.setSceneRect(0, 0, SCENE_W, SCENE_H)
        self._scene.setBackgroundBrush(QBrush(QColor(C_BG)))
 
        self._view = HologramView(self._scene)
        self._view.part_clicked.connect(self._on_click)
        cl.addWidget(self._view, 1)
        body.addWidget(centre, stretch=1)
 
        self._panel = CharlottePanel()
        body.addWidget(self._panel)
        root.addLayout(body, stretch=1)
 
        self._load_car()
        self._place_overlays({})
 
    def showEvent(self, e):
        super().showEvent(e)
        if hasattr(self,"_view"): self._view.zoom_out()
 
    def _load_car(self):
        assets = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "assets","cars")
        pix = QPixmap()
        for name in ("hologram_top.png","f1_hologram_iso.png"):
            p = QPixmap(os.path.join(assets, name))
            if not p.isNull(): pix = p; break
        if pix.isNull(): return
 
        car = EmissivePixmapItem(pix)
        car.setScale(CAR_SCALE)
        car.setPos(0, CAR_Y_OFFSET)
        car.setOpacity(0.95)
        self._scene.addItem(car)
        self._view.car_item = car
        self._view.centerOn(SCENE_W/2, SCENE_H/2)
 
    def _place_overlays(self, sev_map):
        for it in self._overlays.values(): self._scene.removeItem(it)
        self._overlays.clear()
        for key, data in SUBSYSTEMS.items():
            cx,cy,rx,ry = data["overlay"]
            it = DamageOverlayItem(key, cx, cy, rx, ry, sev_map.get(key,"stable"))
            self._scene.addItem(it)
            self._overlays[key] = it
 
    def _on_analysis(self, results):
        self._refresh_mode()

    def _set_mode(self, mode):
        self._mode = mode
        self._refresh_mode()

    def _on_driver_selection_changed(self):
        self._update_mode_button_labels()
        self._refresh_mode()

    def _mode_driver(self, mode):
        if mode == "driver_b":
            return self.state.selected_driver_b
        return self.state.selected_driver_a

    def _short_driver_label(self, code):
        info = DRIVERS_2024.get(code, {})
        name = info.get("name", code)
        return name.split()[-1] if name else code

    def _update_mode_button_labels(self):
        if not hasattr(self, "_mode_buttons"):
            return
        driver_a = self.state.selected_driver_a
        driver_b = self.state.selected_driver_b
        self._mode_buttons["driver_a"].setText(self._short_driver_label(driver_a))
        self._mode_buttons["driver_b"].setText(self._short_driver_label(driver_b))
        self._mode_buttons["compare"].setText("Compare")

    def _analysis_for_code(self, code):
        analysis = self.state.get_analysis_for(code)
        if analysis:
            return analysis
        if code in (self.state.selected_driver_a, self.state.selected_driver_b):
            return self.state.get_analysis_for(code)
        return None

    def _driver_name(self, code):
        return DRIVERS_2024.get(code, {}).get("name", code)

    def _team_name(self, code):
        return DRIVERS_2024.get(code, {}).get("team", "F1")

    def _refresh_mode(self):
        if self._mode == "compare":
            self._show_compare_mode()
            return

        driver = self._mode_driver(self._mode)
        analysis = self._analysis_for_code(driver)
        if not analysis:
            self._show_missing(driver)
            return
        self._show_driver_mode(driver, analysis)

    def _show_missing(self, driver):
        self._analysis = None
        self._sev_map = {}
        self._place_overlays(self._sev_map)
        self._lbl_stat.setText(f"{driver} TELEMETRY NOT LOADED")
        self._lbl_stat.setStyleSheet(f"color:{C_WARN}; font-size:13px; font-family:monospace; font-weight:bold;")
        self._lbl_sev.setText("WAITING")
        self._lbl_sev.setStyleSheet(f"color:{C_WARN}; font-size:13px; font-family:monospace; font-weight:bold;")
        self._lbl_conf.setText("--")
        self._panel.show_report(
            f"{self._driver_name(driver)} Mode",
            "warning",
            [
                f"{self._driver_name(driver)} telemetry analysis is not available in the current session.",
                "Load telemetry for the selected Driver A and Driver B to populate both diagnostics modes and Compare.",
            ],
        )

    def _show_driver_mode(self, driver, analysis):
        self._analysis = analysis
        self._sev_map = {}
        for rec in self._analysis.get("recommendations",[]):
            sub = rec.get("subsystem","")
            if sub not in SUBSYSTEMS: continue
            p = rec.get("priority","")
            if p=="HIGH": self._sev_map[sub]="critical"
            elif p=="MEDIUM" and self._sev_map.get(sub)!="critical": self._sev_map[sub]="warning"
        self._place_overlays(self._sev_map)
        self._update_bar(self._analysis, driver)
        self._panel.show_report(
            f"{self._driver_name(driver)} Diagnosis",
            self._overall_severity(analysis),
            self._driver_report_lines(driver, analysis),
            "Click a glowing subsystem for the detailed hologram diagnosis.",
        )

    def _overall_severity(self, analysis):
        recs = analysis.get("recommendations", [])
        if any(r.get("priority") == "HIGH" for r in recs):
            return "critical"
        if any(r.get("priority") == "MEDIUM" for r in recs):
            return "warning"
        return "stable"

    def _rating(self, score):
        if score >= 90: return "Highly Stable"
        if score >= 70: return "Stable"
        if score >= 50: return "Moderately Stable"
        return "Unstable"

    def _driver_report_lines(self, driver, analysis):
        stability = analysis.get("stability", {})
        instab = analysis.get("instability", {})
        summary = instab.get("summary", {})
        recs = analysis.get("recommendations", [])
        score = stability.get("overall_score", 0)
        high = [r for r in recs if r.get("priority") == "HIGH"]
        projected = min(score + min(len(high) * 6, 25), 98)
        top_events = [
            f"{k}: {v}" for k, v in summary.items()
            if k != "Total Events" and isinstance(v, (int, float)) and v
        ][:4]
        top_recs = [f"{r.get('priority', 'LOW')} - {r.get('message', '')}" for r in recs[:4]]
        charlotte = analysis.get("charlotte_text", "").strip()
        if charlotte:
            charlotte = charlotte[:520] + ("..." if len(charlotte) > 520 else "")
        else:
            charlotte = "Charlotte diagnosis is available after telemetry analysis completes."

        return [
            (
                f"{self._driver_name(driver)} {self._team_name(driver)} hologram active.\n"
                f"Overall stability: {score:.1f}/100 ({self._rating(score)}).\n"
                f"Speed: {stability.get('speed_score', 0):.1f} | "
                f"Throttle: {stability.get('throttle_score', 0):.1f} | "
                f"Brake: {stability.get('brake_score', 0):.1f} | "
                f"Ride: {stability.get('acceleration_score', 0):.1f}"
            ),
            "Instability highlights:\n" + ("\n".join(top_events) if top_events else "No major instability events detected."),
            "Recommendations:\n" + ("\n".join(top_recs) if top_recs else "No setup corrections required."),
            f"Before/after simulation:\nBefore: {score:.1f}/100. After: {projected:.1f}/100. Projected gain: +{projected - score:.1f} points.",
            "Charlotte AI diagnosis:\n" + charlotte,
        ]

    def _show_compare_mode(self):
        driver_a = self.state.selected_driver_a
        driver_b = self.state.selected_driver_b
        analysis_a = self._analysis_for_code(driver_a)
        analysis_b = self._analysis_for_code(driver_b)
        if not analysis_a or not analysis_b:
            missing = []
            if not analysis_a: missing.append(driver_a)
            if not analysis_b: missing.append(driver_b)
            self._show_missing(" / ".join(missing))
            return

        self._analysis = analysis_a
        self._sev_map = {}
        for analysis in (analysis_a, analysis_b):
            for rec in analysis.get("recommendations", []):
                sub = rec.get("subsystem", "")
                if sub not in SUBSYSTEMS:
                    continue
                p = rec.get("priority", "")
                if p == "HIGH":
                    self._sev_map[sub] = "critical"
                elif p == "MEDIUM" and self._sev_map.get(sub) != "critical":
                    self._sev_map[sub] = "warning"
        self._place_overlays(self._sev_map)
        self._update_compare_bar(analysis_a, analysis_b, driver_a, driver_b)
        self._panel.show_report(
            "Charlotte Comparative Analysis",
            self._compare_severity(analysis_a, analysis_b),
            self._compare_report_lines(analysis_a, analysis_b, driver_a, driver_b),
            "Compare mode uses one shared hologram area for combined subsystem risk.",
        )

    def _compare_severity(self, a, b):
        return "critical" if self._overall_severity(a) == "critical" or self._overall_severity(b) == "critical" else "warning"

    def _score(self, analysis, key):
        return analysis.get("stability", {}).get(key, 0)

    def _compare_report_lines(self, analysis_a, analysis_b, driver_a, driver_b):
        ns = analysis_a.get("stability", {})
        ls = analysis_b.get("stability", {})
        ni = analysis_a.get("instability", {}).get("summary", {})
        li = analysis_b.get("instability", {}).get("summary", {})
        nr = analysis_a.get("recommendations", [])
        lr = analysis_b.get("recommendations", [])
        n_score = ns.get("overall_score", 0)
        l_score = ls.get("overall_score", 0)
        label_a = self._short_driver_label(driver_a)
        label_b = self._short_driver_label(driver_b)
        verdict_driver = label_a if n_score >= l_score else label_b

        subsystem = (
            f"Speed consistency: {label_a} {ns.get('speed_score', 0):.1f} vs {label_b} {ls.get('speed_score', 0):.1f}\n"
            f"Throttle smoothness: {label_a} {ns.get('throttle_score', 0):.1f} vs {label_b} {ls.get('throttle_score', 0):.1f}\n"
            f"Brake modulation: {label_a} {ns.get('brake_score', 0):.1f} vs {label_b} {ls.get('brake_score', 0):.1f}\n"
            f"Ride stability: {label_a} {ns.get('acceleration_score', 0):.1f} vs {label_b} {ls.get('acceleration_score', 0):.1f}"
        )
        telemetry = (
            f"{label_a} instability events: {ni.get('Total Events', 0)}. "
            f"{label_b} instability events: {li.get('Total Events', 0)}. "
            f"{label_a} high-priority actions: {len([r for r in nr if r.get('priority') == 'HIGH'])}. "
            f"{label_b} high-priority actions: {len([r for r in lr if r.get('priority') == 'HIGH'])}."
        )
        observation = (
            "Charlotte observes the stronger platform as the car with fewer high-priority setup actions "
            "and the higher ride-stability score through the lap."
        )
        return [
            f"Overall Stability:\n{label_a} {n_score:.1f}/100 ({self._rating(n_score)}) vs {label_b} {l_score:.1f}/100 ({self._rating(l_score)}).",
            "Subsystem Comparison:\n" + subsystem,
            "Telemetry Interpretation:\n" + telemetry,
            "Charlotte Observation:\n" + observation,
            f"Final AI Verdict:\n{verdict_driver} currently shows the more stable telemetry profile for this session.",
        ]
 
    def _update_bar(self, analysis, driver=""):
        recs = analysis.get("recommendations",[])
        prefix = self._driver_name(driver).upper() if driver else "VEHICLE"
        if not recs:
            self._lbl_stat.setText(f"{prefix} SYSTEMS OPTIMAL")
            self._lbl_stat.setStyleSheet(f"color:{C_NOM}; font-size:13px; font-family:monospace; font-weight:bold;")
            self._lbl_sev.setText("STABLE")
            self._lbl_sev.setStyleSheet(f"color:{C_NOM}; font-size:13px; font-family:monospace; font-weight:bold;")
            self._lbl_conf.setText("98%"); return
        w = recs[0]
        lbl = SUBSYSTEMS.get(w.get("subsystem",""),{}).get("label","Vehicle")
        self._lbl_stat.setText(f"{prefix}: {lbl.upper()} ANOMALY")
        self._lbl_stat.setStyleSheet(f"color:{C_WARN}; font-size:13px; font-family:monospace; font-weight:bold;")
        if w.get("priority")=="HIGH":
            self._lbl_sev.setText("CRITICAL")
            self._lbl_sev.setStyleSheet(f"color:{C_CRIT}; font-size:13px; font-family:monospace; font-weight:bold;")
            self._lbl_conf.setText("92%")
        else:
            self._lbl_sev.setText("MODERATE")
            self._lbl_sev.setStyleSheet(f"color:{C_WARN}; font-size:13px; font-family:monospace; font-weight:bold;")
            self._lbl_conf.setText("87%")

    def _update_compare_bar(self, analysis_a, analysis_b, driver_a, driver_b):
        ns = analysis_a.get("stability", {}).get("overall_score", 0)
        ls = analysis_b.get("stability", {}).get("overall_score", 0)
        leader = self._short_driver_label(driver_a if ns >= ls else driver_b).upper()
        self._lbl_stat.setText(f"COMPARATIVE SCAN: {leader} ADVANTAGE")
        self._lbl_stat.setStyleSheet(f"color:{C_NOM}; font-size:13px; font-family:monospace; font-weight:bold;")
        if any(v == "critical" for v in self._sev_map.values()):
            self._lbl_sev.setText("CRITICAL")
            self._lbl_sev.setStyleSheet(f"color:{C_CRIT}; font-size:13px; font-family:monospace; font-weight:bold;")
            self._lbl_conf.setText("91%")
        else:
            self._lbl_sev.setText("MODERATE")
            self._lbl_sev.setStyleSheet(f"color:{C_WARN}; font-size:13px; font-family:monospace; font-weight:bold;")
            self._lbl_conf.setText("88%")
 
    def _on_click(self, key):
        for k,ov in self._overlays.items():
            ov.set_selected(k==key); ov.set_faded(bool(key) and k!=key)
        if key:
            sev = self._sev_map.get(key,"nominal")
            self._panel.show_part(key, sev)
            pt = SUBSYSTEMS[key]["zoom_to"]
            self._view.zoom_to(QPointF(pt[0], pt[1]))
        else:
            self._refresh_mode()
 
