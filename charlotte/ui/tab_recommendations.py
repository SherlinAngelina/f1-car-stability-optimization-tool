"""
ui/tab_recommendations.py
--------------------------
Tab 4 — Recommendations Engine

Engineering pit-wall report layout:
  - Severity-banded recommendation cards
  - Before/After stability simulation
  - Score breakdown comparison
  - Formatted for pit-wall decision making
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
    QScrollArea, QSizePolicy, QStackedWidget, QGridLayout,
    QPushButton, QSplitter,
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui  import QFont, QColor, QPainter

from .widgets import (
    EmptyStateWidget, SeverityBadge, ChartCanvas,
    ScoreCard, MetricRow, score_to_color,
    C_CRITICAL, C_WARNING, C_STABLE, C_TEXT, C_SECONDARY,
)
from ..core.app_state import AppStateManager


# ─────────────────────────────────────────────────────────────────
# Recommendation Card
# ─────────────────────────────────────────────────────────────────
class RecommendationCard(QFrame):
    """
    Pit-wall engineering report card.
    Left severity strip + structured content.
    """
    SEV_COLORS = {"HIGH": C_CRITICAL, "MEDIUM": C_WARNING, "LOW": C_STABLE}

    def __init__(self, rec: dict, parent=None):
        super().__init__(parent)
        priority = rec.get("priority", "LOW")
        color    = self.SEV_COLORS.get(priority, C_STABLE)

        self.setStyleSheet(f"""
            QFrame {{
                background-color: #0D0D0D;
                border: 1px solid #1A1A1A;
                border-left: 3px solid {color};
                border-radius: 4px;
            }}
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(20)

        # Left: category + rule
        left_col = QVBoxLayout()
        left_col.setSpacing(4)
        left_col.setAlignment(Qt.AlignmentFlag.AlignTop)

        cat = QLabel(rec.get("category", "—").upper())
        cat.setStyleSheet(
            "font-size: 11px; font-weight: 700; color: #505050; "
            "letter-spacing: 1.5px; background: transparent; border: none;")
        left_col.addWidget(cat)

        badge = SeverityBadge(priority)
        left_col.addWidget(badge)

        rule = QLabel(f"Rule {rec.get('rule', '—')}")
        rule.setStyleSheet(
            "font-size: 11px; color: #333333; background: transparent; border: none;")
        left_col.addWidget(rule)

        left_col.addStretch()

        # Wrapper with fixed width
        left_widget = QWidget()
        left_widget.setFixedWidth(130)
        left_widget.setStyleSheet("background: transparent;")
        left_widget.setLayout(left_col)
        layout.addWidget(left_widget)

        # Right: message + detail + expected
        right_col = QVBoxLayout()
        right_col.setSpacing(6)

        msg = QLabel(rec.get("message", ""))
        msg.setStyleSheet(
            "font-size: 16px; font-weight: 600; color: #FFFFFF; "
            "background: transparent; border: none;")
        msg.setWordWrap(True)
        right_col.addWidget(msg)

        detail = QLabel(rec.get("detail", "")[:220] +
                       ("..." if len(rec.get("detail", "")) > 220 else ""))
        detail.setStyleSheet(
            "font-size: 13px; color: #808080; background: transparent; border: none;")
        detail.setWordWrap(True)
        right_col.addWidget(detail)

        improve = QLabel("◆ Expected: Stability improvement +5–15 points following implementation.")
        improve.setStyleSheet(
            f"font-size: 12px; color: {C_STABLE}; background: transparent; border: none;")
        improve.setWordWrap(True)
        right_col.addWidget(improve)

        layout.addLayout(right_col, 1)


# ─────────────────────────────────────────────────────────────────
# Before / After Simulation Panel
# ─────────────────────────────────────────────────────────────────
class BeforeAfterPanel(QFrame):
    """Shows before (current) vs after (projected) stability scores."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet(
            "QFrame { background: #0A0A0A; border: 1px solid #1A1A1A; border-radius: 4px; }")
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(14)

        title = QLabel("BEFORE / AFTER SIMULATION")
        title.setStyleSheet(
            "font-size: 13px; font-weight: 700; color: #505050; letter-spacing: 2px; "
            "background: transparent; border: none;")
        layout.addWidget(title)

        comparison = QHBoxLayout()
        comparison.setSpacing(40)

        # Before
        before_col = QVBoxLayout()
        before_col.setAlignment(Qt.AlignmentFlag.AlignTop)
        before_lbl = QLabel("BEFORE")
        before_lbl.setStyleSheet(
            "font-size: 11px; font-weight: 700; color: #FF3B30; letter-spacing: 2px; "
            "background: transparent; border: none;")
        before_col.addWidget(before_lbl)

        self._before_score = QLabel("—")
        self._before_score.setStyleSheet(
            "font-size: 48px; font-weight: 700; color: #FF3B30; "
            "background: transparent; border: none;")
        before_col.addWidget(self._before_score)

        self._before_rating = QLabel("—")
        self._before_rating.setStyleSheet(
            "font-size: 14px; color: #606060; background: transparent; border: none;")
        before_col.addWidget(self._before_rating)

        self._before_events = QLabel("Events: —")
        self._before_events.setStyleSheet(
            "font-size: 13px; color: #404040; background: transparent; border: none;")
        before_col.addWidget(self._before_events)

        comparison.addLayout(before_col)

        # Arrow
        arrow = QLabel("→")
        arrow.setStyleSheet(
            "font-size: 36px; color: #2A2A2A; background: transparent; border: none;")
        arrow.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        comparison.addWidget(arrow)

        # After
        after_col = QVBoxLayout()
        after_col.setAlignment(Qt.AlignmentFlag.AlignTop)
        after_lbl = QLabel("AFTER")
        after_lbl.setStyleSheet(
            "font-size: 11px; font-weight: 700; color: #30D158; letter-spacing: 2px; "
            "background: transparent; border: none;")
        after_col.addWidget(after_lbl)

        self._after_score = QLabel("—")
        self._after_score.setStyleSheet(
            "font-size: 48px; font-weight: 700; color: #30D158; "
            "background: transparent; border: none;")
        after_col.addWidget(self._after_score)

        self._after_rating = QLabel("—")
        self._after_rating.setStyleSheet(
            "font-size: 14px; color: #606060; background: transparent; border: none;")
        after_col.addWidget(self._after_rating)

        self._after_events = QLabel("Events: —")
        self._after_events.setStyleSheet(
            "font-size: 13px; color: #404040; background: transparent; border: none;")
        after_col.addWidget(self._after_events)

        comparison.addLayout(after_col)
        comparison.addStretch()

        layout.addLayout(comparison)

        # Delta
        self._delta_label = QLabel("")
        self._delta_label.setStyleSheet(
            "font-size: 14px; color: #30D158; background: transparent; border: none;")
        layout.addWidget(self._delta_label)

    def update_simulation(self, stability: dict, recommendations: list):
        """Compute projected 'after' score based on recommendations."""
        current = stability.get("overall_score", 0)
        high_recs = [r for r in recommendations if r.get("priority") == "HIGH"]

        # Project improvement: each HIGH rec improves score by 4–8 points
        improvement = min(len(high_recs) * 6, 25)
        projected   = min(current + improvement, 98)

        def _rating(s):
            if s >= 90: return "Highly Stable"
            if s >= 70: return "Stable"
            if s >= 50: return "Moderately Stable"
            return "Unstable"

        self._before_score.setText(f"{current:.1f}")
        self._before_rating.setText(_rating(current))
        events_before = len(high_recs)
        self._before_events.setText(f"High-priority issues: {events_before}")

        self._after_score.setText(f"{projected:.1f}")
        self._after_rating.setText(_rating(projected))
        self._after_events.setText(f"High-priority issues: 0")

        delta = projected - current
        self._delta_label.setText(
            f"▲ Projected improvement: +{delta:.1f} points "
            f"({len(high_recs)} engineering actions implemented)")


# ─────────────────────────────────────────────────────────────────
# Score Breakdown Chart
# ─────────────────────────────────────────────────────────────────
class ScoreBreakdownChart(QFrame):
    """Horizontal bar chart of 4 stability components."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet(
            "QFrame { background: #0A0A0A; border: 1px solid #1A1A1A; border-radius: 4px; }")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(8)

        lbl = QLabel("COMPONENT SCORE BREAKDOWN")
        lbl.setStyleSheet(
            "font-size: 13px; font-weight: 700; color: #505050; letter-spacing: 2px; "
            "background: transparent; border: none;")
        layout.addWidget(lbl)

        self._chart = ChartCanvas(figsize=(8, 2.8))
        layout.addWidget(self._chart)

    def update_chart(self, stability: dict):
        ax = self._chart.get_axes()
        labels = ["Speed\nConsistency", "Throttle\nSmoothness",
                  "Brake\nModulation", "Acceleration\nStability"]
        values = [
            stability.get("speed_score", 0),
            stability.get("throttle_score", 0),
            stability.get("brake_score", 0),
            stability.get("acceleration_score", 0),
        ]
        colors = [score_to_color(v) for v in values]

        bars = ax.barh(labels, values, color=colors, height=0.5, edgecolor="none")
        ax.set_xlim(0, 100)
        ax.axvline(x=70, color="#2A2A2A", linewidth=1.2, linestyle="--")
        ax.axvline(x=50, color="#2A2A2A", linewidth=0.8, linestyle=":")
        for bar, val in zip(bars, values):
            ax.text(bar.get_width() + 1.5, bar.get_y() + bar.get_height() / 2,
                    f"{val:.1f}", va="center", ha="left",
                    color=C_SECONDARY, fontsize=10)
        ax.set_xlabel("Score / 100", color=C_SECONDARY, fontsize=10)
        self._chart.refresh()


# ─────────────────────────────────────────────────────────────────
# Recommendations Tab
# ─────────────────────────────────────────────────────────────────
class RecommendationsTab(QWidget):
    """Tab 4: Pit-wall engineering recommendation report."""

    def __init__(self, state: AppStateManager, parent=None):
        super().__init__(parent)
        self.state = state
        self._build_ui()
        self._connect_state()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self._stack = QStackedWidget()
        root.addWidget(self._stack)

        # Empty state
        empty = EmptyStateWidget("No Recommendations",
                                 "Load telemetry data to generate engineering recommendations.",
                                 "⊙")
        self._stack.addWidget(empty)   # 0

        # Data view
        self._stack.addWidget(self._build_data_view())  # 1

    def _build_data_view(self) -> QWidget:
        widget = QWidget()
        widget.setStyleSheet("background: #060606;")

        root = QVBoxLayout(widget)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(1)
        splitter.setStyleSheet("QSplitter::handle { background: #1A1A1A; }")

        # ── Left: recommendation cards ────────────────────────────
        left_widget = QWidget()
        left_widget.setStyleSheet("background: #060606;")
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(28, 22, 20, 22)
        left_layout.setSpacing(16)

        title = QLabel("ENGINEERING RECOMMENDATIONS")
        title.setStyleSheet(
            "font-size: 22px; font-weight: 700; color: #FFFFFF; "
            "background: transparent; border: none;")
        left_layout.addWidget(title)

        subtitle = QLabel("Sorted by priority — implement HIGH priority items first")
        subtitle.setStyleSheet(
            "font-size: 13px; color: #404040; background: transparent; border: none;")
        left_layout.addWidget(subtitle)

        # Cards scroll
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")

        self._cards_container = QWidget()
        self._cards_container.setStyleSheet("background: transparent;")
        self._cards_layout = QVBoxLayout(self._cards_container)
        self._cards_layout.setContentsMargins(0, 0, 0, 0)
        self._cards_layout.setSpacing(8)
        self._cards_layout.addStretch()

        scroll.setWidget(self._cards_container)
        left_layout.addWidget(scroll, 1)

        splitter.addWidget(left_widget)

        # ── Right: charts and simulation ─────────────────────────
        right_widget = QWidget()
        right_widget.setStyleSheet("background: #080808;")
        right_widget.setMinimumWidth(440)
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(20, 22, 28, 22)
        right_layout.setSpacing(16)

        self._before_after = BeforeAfterPanel()
        right_layout.addWidget(self._before_after)

        self._score_chart = ScoreBreakdownChart()
        right_layout.addWidget(self._score_chart)

        right_layout.addStretch()
        splitter.addWidget(right_widget)
        splitter.setSizes([660, 460])

        root.addWidget(splitter)
        return widget

    def _connect_state(self):
        self.state.analysis_ready.connect(self._on_analysis_ready)

    def _on_analysis_ready(self, analysis: dict):
        recs       = analysis.get("recommendations", [])
        stability  = analysis.get("stability", {})

        # Clear existing cards
        for i in reversed(range(self._cards_layout.count())):
            item = self._cards_layout.itemAt(i)
            if item and item.widget():
                item.widget().deleteLater()

        # Add cards
        for rec in recs:
            card = RecommendationCard(rec)
            self._cards_layout.insertWidget(self._cards_layout.count() - 1, card)

        # Update charts
        self._before_after.update_simulation(stability, recs)
        self._score_chart.update_chart(stability)

        self._stack.setCurrentIndex(1)
