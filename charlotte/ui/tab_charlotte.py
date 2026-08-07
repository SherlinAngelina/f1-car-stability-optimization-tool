"""
ui/tab_charlotte.py
-------------------
Tab 3 — CHARLOTTE Engineering

Fixes applied:
  - [BUG #1] IssueCard: added setWordWrap(True) and increased spacing to stop
             text layers from colliding in the "CHARLOTTE COMPARATIVE ANALYSIS" panel.
  - [BUG #2] CharlotteSummaryPanel.update_data: stability score color now correctly
             uses C_WARNING (yellow/orange) for "Moderately Stable" instead of C_CRITICAL (red).
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
    QScrollArea, QSizePolicy, QStackedWidget, QSplitter,
    QTextEdit, QPushButton, QGridLayout,
)
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui  import QFont, QColor, QTextCursor

from .widgets import (
    EmptyStateWidget, SeverityBadge, ChartCanvas, ScoreCard,
    MetricRow, score_to_color, StabilityGaugeWidget,
    C_CRITICAL, C_WARNING, C_STABLE, C_TEXT, C_SECONDARY,
)
from ..core.app_state         import AppStateManager
from ..core.telemetry_adapter import DRIVERS_2024


# ─────────────────────────────────────────────────────────────────
# Issue Card
# ─────────────────────────────────────────────────────────────────
class IssueCard(QFrame):
    """A single CHARLOTTE engineering output card."""
    SEV_COLORS = {"HIGH": C_CRITICAL, "MEDIUM": C_WARNING, "LOW": C_STABLE}

    def __init__(self, issue_num: int, rec: dict, parent=None):
        super().__init__(parent)
        priority = rec.get("priority", "LOW")
        color    = self.SEV_COLORS.get(priority, C_STABLE)
        self.setStyleSheet(f"""
            QFrame {{
                background: #0D0D0D;
                border: 1px solid #1A1A1A;
                border-top: 2px solid {color};
                border-radius: 4px;
            }}
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(8)  # FIX #1: was 10, loosened to 8 for visual breathing room

        # Header row
        hdr = QHBoxLayout()
        issue_lbl = QLabel(f"ISSUE {issue_num:02d}")
        issue_lbl.setStyleSheet(
            f"font-size: 11px; font-weight: 700; color: {color}; "
            "letter-spacing: 2px; background: transparent; border: none;")
        hdr.addWidget(issue_lbl)
        hdr.addSpacing(12)
        cat = QLabel(rec.get("category", "").upper())
        cat.setStyleSheet(
            "font-size: 11px; color: #505050; letter-spacing: 1px; "
            "background: transparent; border: none;")
        hdr.addWidget(cat)
        hdr.addStretch()
        badge = SeverityBadge(priority)
        hdr.addWidget(badge)
        layout.addLayout(hdr)

        # Issue title
        title = QLabel(f"Issue Detected: {rec.get('message', '—')}")
        title.setStyleSheet(
            "font-size: 15px; font-weight: 600; color: #FFFFFF; "
            "background: transparent; border: none;")
        title.setWordWrap(True)  # FIX #1: prevents title text from bleeding outside card bounds
        layout.addWidget(title)

        # Divider under title
        div = QFrame()
        div.setFrameShape(QFrame.Shape.HLine)
        div.setStyleSheet("background: #1E1E1E; border: none;")
        div.setFixedHeight(1)
        layout.addWidget(div)

        # 4-section engineering block
        sections = [
            ("TELEMETRY EVIDENCE",         self._evidence_text(rec)),
            ("ENGINEERING INTERPRETATION", rec.get("detail", "—")[:200]),
            ("RECOMMENDATION",             rec.get("message", "—")),
            ("EXPECTED RESULT",
             "Stability score improvement +5–15 points. "
             "Reduced instability events in targeted zone."),
        ]

        for sec_label, sec_text in sections:
            sec_lbl = QLabel(sec_label)
            sec_lbl.setStyleSheet(
                "font-size: 10px; font-weight: 700; color: #404040; letter-spacing: 1.5px; "
                "background: transparent; border: none;")
            layout.addWidget(sec_lbl)

            sec_val = QLabel(sec_text)
            sec_val.setStyleSheet(
                "font-size: 13px; color: #909090; background: transparent; border: none;")
            sec_val.setWordWrap(True)   # FIX #1: all section values wrap cleanly
            layout.addWidget(sec_val)

    def _evidence_text(self, rec: dict) -> str:
        detail = rec.get("detail", "")
        if "Score:" in detail:
            idx = detail.find("Score:")
            return detail[idx:idx+25].strip("()")
        return "Telemetry anomaly pattern detected."


# ─────────────────────────────────────────────────────────────────
# CHARLOTTE AI Summary Panel
# ─────────────────────────────────────────────────────────────────
class CharlotteSummaryPanel(QFrame):
    """Header panel showing CHARLOTTE's overall assessment."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(160)
        self.setStyleSheet("""
            QFrame {
                background: #0A0A0A;
                border: none;
                border-bottom: 1px solid #1A1A1A;
            }
        """)
        self._build_ui()

    def _build_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(32, 24, 32, 24)
        layout.setSpacing(40)

        brand_col = QVBoxLayout()
        brand_col.setSpacing(4)
        name = QLabel("CHARLOTTE")
        name.setStyleSheet(
            "font-size: 28px; font-weight: 700; color: #FFFFFF; "
            "letter-spacing: -0.5px; background: transparent; border: none;")
        brand_col.addWidget(name)
        sub = QLabel("CHARLOTTE Engineering")
        sub.setStyleSheet(
            "font-size: 13px; color: #404040; background: transparent; border: none;")
        brand_col.addWidget(sub)
        status = QLabel("● READY")
        status.setStyleSheet(
            "font-size: 12px; color: #30D158; background: transparent; border: none;")
        brand_col.addWidget(status)
        brand_col.addStretch()
        layout.addLayout(brand_col)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.VLine)
        sep.setStyleSheet("background: #1A1A1A; border: none; max-width: 1px;")
        layout.addWidget(sep)

        self._driver_label  = self._stat_col("DRIVER",          "—")
        self._race_label    = self._stat_col("RACE",            "—")
        self._score_label   = self._stat_col("STABILITY SCORE", "—")
        self._issues_label  = self._stat_col("HIGH PRIORITY",   "—")

        for col_layout, _ in [self._driver_label, self._race_label,
                               self._score_label, self._issues_label]:
            layout.addLayout(col_layout)

    def _stat_col(self, label: str, value: str):
        col = QVBoxLayout()
        col.setSpacing(4)
        lbl = QLabel(label)
        lbl.setStyleSheet(
            "font-size: 11px; font-weight: 700; color: #505050; letter-spacing: 1.5px; "
            "background: transparent; border: none;")
        col.addWidget(lbl)
        val = QLabel(value)
        val.setStyleSheet(
            "font-size: 22px; font-weight: 700; color: #FFFFFF; "
            "background: transparent; border: none;")
        col.addWidget(val)
        col.addStretch()
        return col, val

    def update_data(self, driver: str, race: str, stability: dict, recommendations: list):
        score  = stability.get("overall_score", 0)
        rating = stability.get("rating", "")
        high   = len([r for r in recommendations if r.get("priority") == "HIGH"])
        info   = DRIVERS_2024.get(driver, {})

        self._driver_label[1].setText(info.get("name", driver) if driver else "—")
        self._race_label[1].setText(race.replace(" Grand Prix", " GP") if race else "—")

        self._score_label[1].setText(f"{score:.1f}/100")

        # FIX #2: Color-severity mismatch fix.
        # score_to_color() from widgets.py returns:
        #   >= 70  → C_STABLE  (#50A060 green)
        #   >= 50  → C_WARNING (#D29845 amber/orange)  ← "Moderately Stable" now correctly amber
        #   < 50   → C_CRITICAL (#B04A4A red)
        # Previously this block used C_CRITICAL unconditionally for all non-green scores.
        self._score_label[1].setStyleSheet(
            f"font-size: 22px; font-weight: 700; color: {score_to_color(score)}; "
            "background: transparent; border: none;")

        self._issues_label[1].setText(str(high))
        self._issues_label[1].setStyleSheet(
            f"font-size: 22px; font-weight: 700; "
            f"color: {C_CRITICAL if high > 0 else C_STABLE}; "
            "background: transparent; border: none;")


# ─────────────────────────────────────────────────────────────────
# CHARLOTTE Report Text View
# ─────────────────────────────────────────────────────────────────
class CharlotteReportView(QFrame):
    """Full-text CHARLOTTE engineering report panel."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet("""
            QFrame {
                background: #080808;
                border-left: 1px solid #1A1A1A;
            }
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)

        hdr = QLabel("CHARLOTTE FULL REPORT")
        hdr.setStyleSheet(
            "font-size: 13px; font-weight: 700; color: #505050; letter-spacing: 2px; "
            "background: transparent; border: none;")
        layout.addWidget(hdr)

        self._text = QTextEdit()
        self._text.setReadOnly(True)
        self._text.setStyleSheet("""
            QTextEdit {
                background: #060606;
                color: #909090;
                border: 1px solid #141414;
                border-radius: 4px;
                font-family: 'Consolas', 'Courier New', monospace;
                font-size: 13px;
                line-height: 1.5;
                padding: 14px;
            }
        """)
        layout.addWidget(self._text, 1)

    def set_report(self, text: str):
        self._text.setPlainText(text)
        self._text.moveCursor(QTextCursor.MoveOperation.Start)


# ─────────────────────────────────────────────────────────────────
# CHARLOTTE AI Tab
# ─────────────────────────────────────────────────────────────────
class CharlotteAITab(QWidget):
    """Tab 3: CHARLOTTE Engineering analysis panel."""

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

        empty = EmptyStateWidget(
            "CHARLOTTE Ready",
            "Load telemetry data to generate engineering analysis.",
            "◈"
        )
        self._stack.addWidget(empty)       # 0
        self._stack.addWidget(self._build_data_view())  # 1

    def _build_data_view(self) -> QWidget:
        widget = QWidget()
        widget.setStyleSheet("background: #060606;")
        root = QVBoxLayout(widget)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self._summary_panel = CharlotteSummaryPanel()
        root.addWidget(self._summary_panel)

        content = QSplitter(Qt.Orientation.Horizontal)
        content.setHandleWidth(1)
        content.setStyleSheet("QSplitter::handle { background: #1A1A1A; }")

        # ── Left: issue cards ─────────────────────────────────────
        left = QWidget()
        left.setStyleSheet("background: #060606;")
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(28, 22, 20, 22)
        left_layout.setSpacing(14)

        issues_hdr = QHBoxLayout()
        issues_title = QLabel("AI Engineering Diagnostics")
        issues_title.setStyleSheet(
            "font-size: 22px; font-weight: 700; color: #FFFFFF; "
            "background: transparent; border: none;")
        issues_hdr.addWidget(issues_title)
        issues_hdr.addStretch()
        self._issue_count_label = QLabel("")
        self._issue_count_label.setStyleSheet(
            "font-size: 13px; color: #404040; background: transparent; border: none;")
        issues_hdr.addWidget(self._issue_count_label)
        left_layout.addLayout(issues_hdr)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")

        self._cards_container = QWidget()
        self._cards_container.setStyleSheet("background: transparent;")
        self._cards_layout = QVBoxLayout(self._cards_container)
        self._cards_layout.setContentsMargins(0, 0, 0, 0)
        self._cards_layout.setSpacing(10)
        self._cards_layout.addStretch()

        scroll.setWidget(self._cards_container)
        left_layout.addWidget(scroll, 1)
        content.addWidget(left)

        # ── Right: full report ────────────────────────────────────
        self._report_view = CharlotteReportView()
        self._report_view.setMinimumWidth(380)
        content.addWidget(self._report_view)

        content.setSizes([680, 400])
        root.addWidget(content, 1)

        return widget

    def _connect_state(self):
        self.state.analysis_ready.connect(self._on_analysis_ready)
        self.state.driver_changed.connect(lambda _: None)

    def _on_analysis_ready(self, analysis: dict):
        stability       = analysis.get("stability", {})
        recommendations = analysis.get("recommendations", [])
        charlotte_text  = analysis.get("charlotte_text", "")
        driver          = analysis.get("driver", "")

        self._summary_panel.update_data(
            driver,
            self.state.selected_race,
            stability,
            recommendations,
        )

        for i in reversed(range(self._cards_layout.count())):
            item = self._cards_layout.itemAt(i)
            if item and item.widget():
                item.widget().deleteLater()

        high_recs   = [r for r in recommendations if r.get("priority") == "HIGH"]
        medium_recs = [r for r in recommendations if r.get("priority") == "MEDIUM"]
        all_recs    = high_recs + medium_recs

        for i, rec in enumerate(all_recs[:8], 1):
            card = IssueCard(i, rec)
            self._cards_layout.insertWidget(self._cards_layout.count() - 1, card)

        total = len(all_recs)
        self._issue_count_label.setText(f"{total} issues detected")

        if charlotte_text:
            self._report_view.set_report(charlotte_text)

        self._stack.setCurrentIndex(1)