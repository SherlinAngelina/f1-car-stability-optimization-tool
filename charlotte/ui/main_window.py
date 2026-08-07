"""
ui/main_window.py
-----------------
MainWindow — Single QMainWindow with QTabWidget navigation.

Tabs:
  0 — Race Control
  1 — Telemetry Center
  2 — CHARLOTTE Engineering
  3 — Comparative Analysis

Orchestrates:
  - AppStateManager (central state)
  - TelemetryAdapter (FastF1 loading)
  - AnalysisEngine (computation)
  - All tabs receive/emit via AppStateManager signals
"""

import os
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTabWidget, QLabel, QStatusBar, QFrame,
    QApplication,
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui  import QFont, QIcon, QPixmap

from ..core.app_state        import AppStateManager
from ..core.telemetry_adapter import TelemetryAdapter
from ..core.analysis_engine   import AnalysisEngine

from .tab_race_selection  import RaceSelectionTab
from .tab_driver_dashboard import DriverDashboardTab
from .tab_hologram         import HologramDiagnosticsTab
from .tab_recommendations  import RecommendationsTab
from .tab_charlotte        import CharlotteAITab
from .tab_telemetry_analysis import TelemetryAnalysisTab


class TopBar(QWidget):
    """Application header bar with CHARLOTTE branding."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(56)
        self.setStyleSheet("""
            QWidget {
                background-color: #0A0A0A;
                border-bottom: 1px solid #1A1A1A;
            }
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(24, 0, 24, 0)
        layout.setSpacing(16)

        # Logo / brand
        brand = QLabel("CHARLOTTE")
        brand.setStyleSheet(
            "font-size: 18px; font-weight: 700; color: #FFFFFF; "
            "letter-spacing: 2px; background: transparent; border: none;")
        layout.addWidget(brand)

        dot = QLabel("●")
        dot.setStyleSheet("font-size: 8px; color: #FF3B30; background: transparent; border: none;")
        layout.addWidget(dot)

        sub = QLabel("F1 Car Stability Optimization Tool Using Telemetry Data")
        sub.setStyleSheet(
            "font-size: 13px; color: #404040; background: transparent; border: none;")
        layout.addWidget(sub)

        tagline = QLabel("Transforming Raw Telemetry into Intelligent Engineering Decisions")
        tagline.setStyleSheet(
            "font-size: 11px; color: #303030; background: transparent; border: none;")
        layout.addWidget(tagline)

        layout.addStretch()

        # Status indicator
        self._status = QLabel("● OFFLINE")
        self._status.setStyleSheet(
            "font-size: 12px; color: #505050; background: transparent; border: none;")
        layout.addWidget(self._status)

        # Season badge
        season_frame = QFrame()
        season_frame.setStyleSheet("""
            QFrame {
                background: #141414;
                border: 1px solid #2A2A2A;
                border-radius: 3px;
            }
        """)
        season_layout = QHBoxLayout(season_frame)
        season_layout.setContentsMargins(10, 4, 10, 4)
        season_label = QLabel("2024 SEASON")
        season_label.setStyleSheet(
            "font-size: 12px; font-weight: 600; color: #808080; "
            "background: transparent; border: none; letter-spacing: 1px;")
        season_layout.addWidget(season_label)
        layout.addWidget(season_frame)

    def set_status(self, text: str, color: str = "#30D158"):
        self._status.setText(f"● {text}")
        self._status.setStyleSheet(
            f"font-size: 12px; color: {color}; background: transparent; border: none;")


class MainWindow(QMainWindow):
    """
    Single-window PyQt6 application.
    QTabWidget is the ONLY navigation method.
    """

    def __init__(self):
        super().__init__()
        self.setWindowTitle("CHARLOTTE F1 Car Stability Optimization Tool Using Telemetry Data")
        self.setMinimumSize(1400, 840)
        self.resize(1600, 960)

        # ── State manager (global) ────────────────────────────────
        self.state = AppStateManager(self)

        # ── Backend services ──────────────────────────────────────
        self.telemetry_adapter = TelemetryAdapter(self.state, self)
        self.analysis_engine   = AnalysisEngine(self)

        # ── Build UI ──────────────────────────────────────────────
        self._build_ui()
        self._connect_signals()

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)

        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Top bar
        self._top_bar = TopBar()
        root.addWidget(self._top_bar)

        # Tab widget
        self._tabs = QTabWidget()
        self._tabs.setObjectName("mainTabs")
        self._tabs.setTabPosition(QTabWidget.TabPosition.North)
        self._tabs.setDocumentMode(True)
        root.addWidget(self._tabs, 1)

        # ── Instantiate tabs ──────────────────────────────────────
        self._tab_race      = RaceSelectionTab(self.state)
        self._tab_telemetry = TelemetryAnalysisTab(self.state)
        self._tab_hologram  = HologramDiagnosticsTab(self.state)
        self._tab_dashboard = DriverDashboardTab(self.state)
        self._tab_recs      = RecommendationsTab(self.state)
        self._tab_charlotte = CharlotteAITab(self.state)

        self._tabs.addTab(self._tab_race,      "  Race Control  ")
        self._tabs.addTab(self._tab_telemetry, "  Telemetry Center  ")
        self._tabs.addTab(self._tab_hologram,  "  CHARLOTTE Engineering  ")
        self._tabs.addTab(self._tab_dashboard, "  Comparative Analysis  ")

        # Status bar
        self._status_bar = QStatusBar()
        self._status_bar.setStyleSheet("""
            QStatusBar {
                background: #090909;
                color: #404040;
                border-top: 1px solid #141414;
                font-size: 12px;
                padding: 0 16px;
            }
        """)
        self.setStatusBar(self._status_bar)
        self._status_bar.showMessage("CHARLOTTE ready — select a race and click START ANALYSIS")

    def _connect_signals(self):
        # Tab 1 → load request → adapter
        self._tab_race.load_requested.connect(self._on_load_requested)

        # Adapter → analysis engine
        self.telemetry_adapter.loading_done.connect(self._on_telemetry_loaded)
        self.telemetry_adapter.loading_error.connect(self._on_load_error)
        self.telemetry_adapter.loading_started.connect(
            lambda: self.state.set_loading(True))

        # Analysis done → state
        self.analysis_engine.analysis_ready.connect(self._on_analysis_ready)
        self.analysis_engine.analysis_error.connect(self._on_analysis_error)

        # State signals → top bar
        self.state.loading_changed.connect(self._on_loading_changed)
        self.state.error_occurred.connect(self._on_state_error)
        self.state.analysis_ready.connect(self._on_state_analysis_ready)

        # Tab switch on successful load
        self.state.analysis_ready.connect(lambda _: self._tabs.setCurrentIndex(1))

    def _on_load_requested(self, year: int, race: str, session: str, driver_a: str, driver_b: str):
        self.state.set_loading(True)
        self._top_bar.set_status("Loading...", "#FF9F0A")
        self._status_bar.showMessage(
            f"Loading {race} — {session} — {driver_a} vs {driver_b} from FastF1...")
        self.telemetry_adapter.load(year, race, session, driver_a, driver_b)

    def _on_telemetry_loaded(self, dfs: dict, session):
        self._status_bar.showMessage("Telemetry loaded — running analysis...")
        self.state.set_loading(False)
        self.analysis_engine.run(dfs)

    def _on_load_error(self, msg: str):
        self.state.set_loading(False)
        self.state.set_error(f"FastF1 error: {msg}")
        self._top_bar.set_status("Session Unavailable", "#FF3B30")
        self._status_bar.showMessage(f"Error: {msg}")

    def _on_analysis_ready(self, results: dict):
        # Store in state and emit the full result dict once
        for drv, res in results.items():
            self.state.set_analysis(drv, res)
        # Emit a final signal indicating all is done
        self.state.analysis_ready.emit(results)

    def _on_analysis_error(self, msg: str):
        self.state.set_error(f"Analysis error: {msg}")

    def _on_loading_changed(self, loading: bool):
        if loading:
            self._top_bar.set_status("Loading...", "#FF9F0A")
        else:
            self._top_bar.set_status("Ready", "#30D158")

    def _on_state_error(self, msg: str):
        self._top_bar.set_status("Error", "#FF3B30")
        self._status_bar.showMessage(f"Error: {msg}")

    def _on_state_analysis_ready(self, results: dict):
        # Just use Driver A's score for the status bar
        driver_a = self.state.selected_driver_a
        score  = results.get(driver_a, {}).get("stability", {}).get("overall_score", 0)
        race   = self.state.selected_race.replace(" Grand Prix", " GP")
        self._status_bar.showMessage(
            f"Analysis complete — {driver_a} @ {race} — "
            f"Stability Score: {score:.1f}/100")
        self._top_bar.set_status("Engineering Report Ready", "#30D158")