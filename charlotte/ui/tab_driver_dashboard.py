"""
ui/tab_driver_dashboard.py
--------------------------
Tab 2 — Driver Comparison Dashboard

Fixes applied:
  - [BUG #1] ComparisonCenterPanel: increased root margins and bottom padding so
             KEY METRICS and INSTABILITY EVENTS rows don't crowd the window edges.
"""

import os
import numpy as np
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
    QScrollArea, QSizePolicy, QStackedWidget,
    QGraphicsDropShadowEffect,
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui  import QFont, QColor, QPainter, QPen, QPixmap

from .widgets import (
    StabilityGaugeWidget, ScoreCard, ChartCanvas,
    EmptyStateWidget, LoadingOverlay, SectionHeader,
    MetricRow, SeverityBadge, DriverImageLabel, score_to_color,
    C_STABLE, C_WARNING, C_CRITICAL, C_SECONDARY, C_TEXT,
)
from ..core.app_state         import AppStateManager
from ..core.telemetry_adapter import DRIVERS_2024

_ANALYSIS_CACHE: dict = {}


# ─────────────────────────────────────────────────────────────────
# Comparison Bar Widget
# ─────────────────────────────────────────────────────────────────
class ComparisonBar(QWidget):
    def __init__(self, label: str, parent=None):
        super().__init__(parent)
        self._label   = label
        self._score_a = 0.0
        self._score_b = 0.0
        self._color_a = "#3671C6"
        self._color_b = "#00D2BE"
        self.setFixedHeight(54)
        self.setStyleSheet("background: transparent;")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        lbl = QLabel(label.upper())
        lbl.setStyleSheet(
            "color: #505050; font-size: 11px; font-weight: 700; "
            "letter-spacing: 1.5px; background: transparent; border: none;")
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(lbl)

        bar_row = QHBoxLayout()
        bar_row.setSpacing(6)
        bar_row.setContentsMargins(0, 0, 0, 0)

        self._val_a = QLabel("—")
        self._val_a.setFixedWidth(52)
        self._val_a.setStyleSheet(
            "color: #3671C6; font-size: 15px; font-weight: 700; "
            "background: transparent; border: none;")
        self._val_a.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        bar_row.addWidget(self._val_a)

        self._bar_widget = _DualBar(self)
        self._bar_widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._bar_widget.setFixedHeight(10)
        bar_row.addWidget(self._bar_widget)

        self._val_b = QLabel("—")
        self._val_b.setFixedWidth(52)
        self._val_b.setStyleSheet(
            "color: #00D2BE; font-size: 15px; font-weight: 700; "
            "background: transparent; border: none;")
        self._val_b.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        bar_row.addWidget(self._val_b)

        layout.addLayout(bar_row)

    def set_scores(self, score_a: float, score_b: float,
                   color_a: str = "#3671C6", color_b: str = "#00D2BE"):
        self._score_a = score_a
        self._score_b = score_b
        self._color_a = color_a
        self._color_b = color_b
        self._val_a.setText(f"{score_a:.1f}")
        self._val_b.setText(f"{score_b:.1f}")
        self._val_a.setStyleSheet(
            f"color: {color_a}; font-size: 15px; font-weight: 700; "
            "background: transparent; border: none;")
        self._val_b.setStyleSheet(
            f"color: {color_b}; font-size: 15px; font-weight: 700; "
            "background: transparent; border: none;")
        self._bar_widget.set_values(score_a / 100.0, score_b / 100.0, color_a, color_b)


class _DualBar(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._a = 0.0
        self._b = 0.0
        self._ca = "#3671C6"
        self._cb = "#00D2BE"

    def set_values(self, a: float, b: float, ca: str, cb: str):
        self._a, self._b, self._ca, self._cb = a, b, ca, cb
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        mid  = w // 2
        r    = 5

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#1A1A1A"))
        p.drawRoundedRect(0, 0, w, h, r, r)

        bar_w_a = int(mid * self._a)
        if bar_w_a > 0:
            p.setBrush(QColor(self._ca))
            p.drawRect(mid - bar_w_a, 0, bar_w_a, h)

        bar_w_b = int(mid * self._b)
        if bar_w_b > 0:
            p.setBrush(QColor(self._cb))
            p.drawRect(mid, 0, bar_w_b, h)

        p.setPen(QPen(QColor("#303030"), 1))
        p.drawLine(mid, 0, mid, h)
        p.end()


# ─────────────────────────────────────────────────────────────────
# Driver Info Panel
# ─────────────────────────────────────────────────────────────────
class DriverInfoPanel(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedWidth(300)
        self.setStyleSheet(
            "QFrame { background: #0A0A0A; border: none; border-right: 1px solid #1A1A1A; }")

        self.scroll = QScrollArea(self)
        self.scroll.setWidgetResizable(True)
        self.scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")

        self.container = QWidget()
        self.container.setStyleSheet("background: transparent;")

        layout = QVBoxLayout(self.container)
        layout.setContentsMargins(20, 24, 20, 24)
        layout.setSpacing(0)

        self._portrait = DriverImageLabel("", (240, 240))
        self._portrait.setFixedSize(240, 240)
        layout.addWidget(self._portrait, alignment=Qt.AlignmentFlag.AlignHCenter)

        layout.addSpacing(16)

        self._code_label = QLabel("--")
        self._code_label.setStyleSheet(
            "font-family: 'Aptos', 'Segoe UI', sans-serif; "
            "font-size: 44px; font-weight: 800; color: #FFFFFF; "
            "background: transparent; border: none; letter-spacing: -1px;")
        self._code_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._code_label)

        self._name_label = QLabel("---")
        self._name_label.setStyleSheet(
            "font-family: 'Aptos', 'Segoe UI', sans-serif; "
            "font-size: 17px; font-weight: 600; color: #B0B0B0; "
            "background: transparent; border: none;")
        self._name_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._name_label)

        self._team_label = QLabel("---")
        self._team_label.setStyleSheet(
            "font-family: 'Aptos', 'Segoe UI', sans-serif; "
            "font-size: 13px; font-weight: 500; color: #606060; "
            "background: transparent; border: none;")
        self._team_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._team_label)

        layout.addSpacing(20)
        self._add_sep(layout)
        layout.addSpacing(16)

        self._gauge = StabilityGaugeWidget(size=160)
        layout.addWidget(self._gauge, alignment=Qt.AlignmentFlag.AlignHCenter)

        layout.addSpacing(10)

        self._rating_label = QLabel("—")
        self._rating_label.setStyleSheet(
            "font-size: 13px; font-weight: 600; color: #606060; "
            "background: transparent; border: none;")
        self._rating_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._rating_label)

        layout.addSpacing(16)
        self._add_sep(layout)
        layout.addSpacing(14)

        km_lbl = QLabel("KEY METRICS")
        km_lbl.setStyleSheet(
            "color: #404040; font-size: 10px; font-weight: 700; letter-spacing: 2px; "
            "background: transparent; border: none;")
        layout.addWidget(km_lbl)
        layout.addSpacing(8)

        self._metrics = {}
        for key in ["Consistency", "Braking Style", "Aggression Level",
                    "Total Instabilities", "Max Speed"]:
            row = MetricRow(key, "—")
            layout.addWidget(row)
            self._metrics[key] = row

        layout.addStretch()

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        self.scroll.setWidget(self.container)
        main_layout.addWidget(self.scroll)

    def _add_sep(self, layout):
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet("background: #1A1A1A; border: none;")
        sep.setFixedHeight(1)
        layout.addWidget(sep)

    TEAM_COLORS = {
        "Red Bull Racing": "#3671C6",
        "Mercedes":        "#00D2BE",
        "Ferrari":         "#DC0000",
        "McLaren":         "#FF8700",
        "Aston Martin":    "#006F62",
        "Alpine":          "#0090FF",
        "Williams":        "#005AFF",
        "Kick Sauber":     "#00E701",
        "Haas":            "#FFFFFF",
        "RB":              "#6692FF",
    }

    def update_driver(self, code: str):
        if not code:
            return
        info  = DRIVERS_2024.get(code, {})
        color = self.TEAM_COLORS.get(info.get("team", ""), "#FFFFFF")

        self._portrait.load_driver_smart(code)
        self._portrait.setStyleSheet(
            f"background: #0A0A0A; border: 1px solid {color}; border-radius: 4px;")

        effect = QGraphicsDropShadowEffect()
        effect.setColor(QColor(color))
        effect.setBlurRadius(28)
        effect.setOffset(0, 0)
        self._portrait.setGraphicsEffect(effect)

        num = info.get("number", "")
        display = f"{code} #{num}" if num else code
        self._code_label.setText(display)
        self._code_label.setStyleSheet(
            f"font-family: 'Aptos', 'Segoe UI', sans-serif; "
            f"font-size: 44px; font-weight: 800; color: {color}; "
            "background: transparent; border: none; letter-spacing: -1px;")

        self._name_label.setText(info.get("name", code))
        self._team_label.setText(info.get("team", ""))

    def update_analysis(self, analysis: dict):
        stability   = analysis.get("stability", {})
        instability = analysis.get("instability", {})
        df          = analysis.get("telemetry_df")

        score  = stability.get("overall_score", 0)
        rating = stability.get("rating", "—")

        self._gauge.set_score(score)
        color = score_to_color(score)
        self._rating_label.setText(rating)
        self._rating_label.setStyleSheet(
            f"font-size: 13px; font-weight: 600; color: {color}; "
            "background: transparent; border: none;")

        if df is not None and not df.empty:
            if "Speed" in df.columns:
                self._metrics["Max Speed"].set_value(
                    f"{df['Speed'].max():.0f} km/h")
            cons_val = ("Very High" if score > 85 else "High" if score > 70
                        else "Medium" if score > 50 else "Low")
            self._metrics["Consistency"].set_value(
                cons_val, C_STABLE if score > 70 else C_WARNING)

            brk_s    = stability.get("brake_score", 0)
            brk_style = ("Smooth" if brk_s > 80 else
                          "Progressive" if brk_s > 60 else "Aggressive")
            self._metrics["Braking Style"].set_value(
                brk_style,
                C_CRITICAL if brk_style == "Aggressive" else C_STABLE)

            thr_s   = stability.get("throttle_score", 0)
            agg_lvl = "High" if thr_s < 50 else "Medium" if thr_s < 75 else "Low"
            self._metrics["Aggression Level"].set_value(
                agg_lvl, C_WARNING if agg_lvl == "High" else C_TEXT)

        summary = instability.get("summary", {})
        tot     = summary.get("Total Events", 0)
        self._metrics["Total Instabilities"].set_value(
            str(tot),
            C_CRITICAL if tot > 20 else C_WARNING if tot > 5 else C_STABLE)

    def clear(self):
        self._gauge.set_score(0)
        self._rating_label.setText("—")
        for row in self._metrics.values():
            row.set_value("—")


# ─────────────────────────────────────────────────────────────────
# Center Comparison Panel
# ─────────────────────────────────────────────────────────────────
class ComparisonCenterPanel(QWidget):
    SCORE_KEYS = [
        ("speed_score",        "SPEED CONSISTENCY"),
        ("throttle_score",     "THROTTLE SMOOTHNESS"),
        ("brake_score",        "BRAKE MODULATION"),
        ("acceleration_score", "ACCELERATION STABILITY"),
    ]

    INSTABILITY_TYPES = [
        "Speed Instability",
        "Aggressive Braking",
        "Throttle Oscillation",
        "Acceleration Instability",
    ]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet("background: #060606;")

        # FIX #3: Wrap everything in a QScrollArea so bottom sections
        # are reachable and never clipped against window borders.
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        inner = QWidget()
        inner.setStyleSheet("background: transparent;")

        root = QVBoxLayout(inner)
        # FIX #3: Increased bottom margin from 20 → 36 so content clears window edge
        root.setContentsMargins(24, 20, 24, 36)
        root.setSpacing(0)

        # ── Score cards row ───────────────────────────────────────
        self._score_cards: dict[str, ScoreCard] = {}
        cards_row = QHBoxLayout()
        cards_row.setSpacing(10)
        for key, label in self.SCORE_KEYS:
            card = ScoreCard(label, "—", "score / 100")
            card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            self._score_cards[key] = card
            cards_row.addWidget(card)
        root.addLayout(cards_row)

        root.addSpacing(24)

        # ── Comparison section header ─────────────────────────────
        cmp_hdr = QLabel("DRIVER COMPARISON")
        cmp_hdr.setStyleSheet(
            "color: #404040; font-size: 11px; font-weight: 700; "
            "letter-spacing: 2px; background: transparent; border: none;")
        root.addWidget(cmp_hdr)

        root.addSpacing(6)

        # Legend
        self._legend_row = QHBoxLayout()
        self._legend_row.setContentsMargins(0, 0, 0, 0)
        self._lbl_a = QLabel("Driver A")
        self._lbl_a.setStyleSheet(
            "color: #3671C6; font-size: 13px; font-weight: 700; "
            "background: transparent; border: none;")
        self._lbl_b = QLabel("Driver B")
        self._lbl_b.setStyleSheet(
            "color: #00D2BE; font-size: 13px; font-weight: 700; "
            "background: transparent; border: none;")
        self._lbl_b.setAlignment(Qt.AlignmentFlag.AlignRight)
        self._legend_row.addWidget(self._lbl_a)
        self._legend_row.addStretch()
        self._legend_row.addWidget(self._lbl_b)
        root.addLayout(self._legend_row)

        root.addSpacing(14)

        # ── Comparison bars ───────────────────────────────────────
        bars_frame = QFrame()
        bars_frame.setStyleSheet(
            "QFrame { background: #0C0C0C; border: 1px solid #1A1A1A; border-radius: 8px; }")
        bars_layout = QVBoxLayout(bars_frame)
        bars_layout.setContentsMargins(16, 14, 16, 14)
        bars_layout.setSpacing(12)

        self._comp_bars: dict[str, ComparisonBar] = {}
        labels = {
            "speed_score":        "Speed Consistency",
            "throttle_score":     "Throttle Smoothness",
            "brake_score":        "Brake Modulation",
            "acceleration_score": "Acceleration Stability",
        }
        for i, (key, lbl) in enumerate(labels.items()):
            bar = ComparisonBar(lbl)
            self._comp_bars[key] = bar
            bars_layout.addWidget(bar)
            if i < len(labels) - 1:
                sep = QFrame()
                sep.setFrameShape(QFrame.Shape.HLine)
                sep.setStyleSheet("background: #181818; border: none;")
                sep.setFixedHeight(1)
                bars_layout.addWidget(sep)

        root.addWidget(bars_frame)

        # FIX #3: Increased spacing before instability section from 22 → 28
        root.addSpacing(28)

        # ── Instability events ────────────────────────────────────
        ev_hdr = QLabel("INSTABILITY EVENTS")
        ev_hdr.setStyleSheet(
            "color: #404040; font-size: 11px; font-weight: 700; "
            "letter-spacing: 2px; background: transparent; border: none;")
        root.addWidget(ev_hdr)
        root.addSpacing(10)

        alerts_frame = QFrame()
        alerts_frame.setStyleSheet(
            "QFrame { background: #0C0C0C; border: 1px solid #1A1A1A; border-radius: 8px; }")
        alerts_layout = QHBoxLayout(alerts_frame)
        # FIX #3: Increased padding inside the instability cards container
        alerts_layout.setContentsMargins(16, 16, 16, 16)
        alerts_layout.setSpacing(10)

        self._alert_cards: dict[str, ScoreCard] = {}
        for etype in self.INSTABILITY_TYPES:
            ac = ScoreCard(etype.upper(), "—", "events")
            ac.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            self._alert_cards[etype] = ac
            alerts_layout.addWidget(ac)

        root.addWidget(alerts_frame)

        # FIX #3: Extra bottom padding so last card clears window border
        root.addSpacing(20)
        root.addStretch()

        scroll.setWidget(inner)
        outer.addWidget(scroll)

    # ── Public update methods ─────────────────────────────────────

    def set_driver_labels(self, code_a: str, code_b: str,
                          color_a: str, color_b: str):
        self._lbl_a.setText(f"◀  {code_a}")
        self._lbl_b.setText(f"{code_b}  ▶")
        self._lbl_a.setStyleSheet(
            f"color: {color_a}; font-size: 13px; font-weight: 700; "
            "background: transparent; border: none;")
        self._lbl_b.setStyleSheet(
            f"color: {color_b}; font-size: 13px; font-weight: 700; "
            "background: transparent; border: none;")

    def update_single(self, analysis: dict, slot: str = "a"):
        stab = analysis.get("stability", {})
        for key, card in self._score_cards.items():
            score = stab.get(key, 0)
            color = score_to_color(score)
            card.update_value(f"{score:.1f}", color, "score / 100")

        summ = analysis.get("instability", {}).get("summary", {})
        for etype, card in self._alert_cards.items():
            count = summ.get(etype, 0)
            color = (C_CRITICAL if count > 8 else
                     C_WARNING  if count > 2 else C_STABLE)
            card.update_value(str(count), color, "events")

        for bar in self._comp_bars.values():
            bar.set_scores(0, 0)

    def update_comparison(self, analysis_a: dict, analysis_b: dict,
                          color_a: str = "#3671C6", color_b: str = "#00D2BE"):
        stab_a = analysis_a.get("stability", {})
        stab_b = analysis_b.get("stability", {})

        for key, card in self._score_cards.items():
            score_a = stab_a.get(key, 0)
            score_b = stab_b.get(key, 0)
            if score_a >= score_b:
                color = color_a
                sub   = f"A: {score_a:.1f}  |  B: {score_b:.1f}"
            else:
                color = color_b
                sub   = f"A: {score_a:.1f}  |  B: {score_b:.1f}"
            card.update_value(f"{score_a:.1f}", color_a, sub)

        for key, bar in self._comp_bars.items():
            score_a = stab_a.get(key, 0)
            score_b = stab_b.get(key, 0)
            bar.set_scores(score_a, score_b, color_a, color_b)

        summ_a = analysis_a.get("instability", {}).get("summary", {})
        summ_b = analysis_b.get("instability", {}).get("summary", {})
        for etype, card in self._alert_cards.items():
            c_a  = summ_a.get(etype, 0)
            c_b  = summ_b.get(etype, 0)
            diff = c_b - c_a
            sign = "+" if diff > 0 else ""
            total = c_a + c_b
            color = (C_CRITICAL if total > 16 else
                     C_WARNING  if total > 6  else C_STABLE)
            card.update_value(f"{c_a} vs {c_b}", color, f"({sign}{diff} for B)")

    def clear(self):
        for card in self._score_cards.values():
            card.update_value("—", C_TEXT, "score / 100")
        for card in self._alert_cards.values():
            card.update_value("—", C_TEXT, "events")
        for bar in self._comp_bars.values():
            bar.set_scores(0, 0)


# ─────────────────────────────────────────────────────────────────
# Main Tab
# ─────────────────────────────────────────────────────────────────
class DriverDashboardTab(QWidget):
    TEAM_COLORS = {
        "Red Bull Racing": "#3671C6",
        "Mercedes":        "#00D2BE",
        "Ferrari":         "#DC0000",
        "McLaren":         "#FF8700",
        "Aston Martin":    "#006F62",
        "Alpine":          "#0090FF",
        "Williams":        "#005AFF",
        "Kick Sauber":     "#00E701",
        "Haas":            "#E8E8E8",
        "RB":              "#6692FF",
    }

    def __init__(self, state: AppStateManager, parent=None):
        super().__init__(parent)
        self.state = state
        self._results: dict = {}
        self._build_ui()
        self._connect_state()

    def _build_ui(self):
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self._panel_a = DriverInfoPanel()
        root.addWidget(self._panel_a)

        self._stack = QStackedWidget()
        root.addWidget(self._stack, 1)

        self._empty = EmptyStateWidget(
            "No Telemetry Loaded",
            "Select a race and drivers, then click LOAD TELEMETRY.",
            "◎")
        self._stack.addWidget(self._empty)        # 0

        self._loading = LoadingOverlay("Fetching telemetry from FastF1...")
        self._stack.addWidget(self._loading)      # 1

        self._error_widget = EmptyStateWidget("Session Unavailable", "", "✕")
        self._stack.addWidget(self._error_widget) # 2

        self._center = ComparisonCenterPanel()
        self._stack.addWidget(self._center)       # 3

        self._stack.setCurrentIndex(0)

        self._panel_b = DriverInfoPanel()
        self._panel_b.setStyleSheet(
            "QFrame { background: #0A0A0A; border: none; border-left: 1px solid #1A1A1A; }")
        root.addWidget(self._panel_b)

        self._refresh_driver_ui()

    def _connect_state(self):
        self.state.loading_changed.connect(self._on_loading)
        self.state.error_occurred.connect(self._on_error)
        self.state.driver_changed.connect(self._on_driver_changed)
        self.state.analysis_ready.connect(self._on_analysis_ready)

    def _team_color(self, code: str) -> str:
        info = DRIVERS_2024.get(code, {})
        return self.TEAM_COLORS.get(info.get("team", ""), "#FFFFFF")

    def _refresh_driver_ui(self):
        code_a = self.state.selected_driver_a
        code_b = self.state.selected_driver_b
        self._panel_a.update_driver(code_a)
        self._panel_b.update_driver(code_b)
        self._center.set_driver_labels(
            code_a, code_b,
            self._team_color(code_a),
            self._team_color(code_b))

    def _on_driver_changed(self, code: str):
        self._refresh_driver_ui()
        self._try_render_comparison()

    def _on_loading(self, loading: bool):
        if loading:
            self._results.clear()
            self._center.clear()
            self._panel_a.clear()
            self._panel_b.clear()
            self._stack.setCurrentIndex(1)

    def _on_error(self, msg: str):
        labels = self._error_widget.findChildren(QLabel)
        if len(labels) >= 2:
            labels[1].setText(msg)
        self._stack.setCurrentIndex(2)

    def _on_analysis_ready(self, result: dict):
        if "stability" in result:
            drv = result.get("driver", "")
            if drv:
                self._results[drv] = result
        else:
            for drv, analysis in result.items():
                self._results[drv] = analysis
        self._try_render_comparison()

    def _try_render_comparison(self):
        code_a     = self.state.selected_driver_a
        code_b     = self.state.selected_driver_b
        analysis_a = self._results.get(code_a)
        analysis_b = self._results.get(code_b)

        if analysis_a is None and analysis_b is None:
            return

        color_a = self._team_color(code_a)
        color_b = self._team_color(code_b)

        if analysis_a:
            self._panel_a.update_analysis(analysis_a)
        if analysis_b:
            self._panel_b.update_analysis(analysis_b)

        if analysis_a and analysis_b:
            self._center.update_comparison(analysis_a, analysis_b, color_a, color_b)
        elif analysis_a:
            self._center.update_single(analysis_a, "a")
        elif analysis_b:
            self._center.update_single(analysis_b, "b")

        self._stack.setCurrentIndex(3)