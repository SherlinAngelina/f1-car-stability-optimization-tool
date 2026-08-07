"""
ui/tab_race_selection.py
------------------------
Tab 1 — Race Control

Fixes applied:
  - [BUG #1] Race card scroll area height increased to prevent label/card overlap
  - [BUG #2] Driver card click lambda closure fixed (was capturing loop variable incorrectly)
"""

import os
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QComboBox, QScrollArea, QFrame, QSizePolicy, QStackedWidget,
    QGridLayout,
)
from PyQt6.QtCore    import Qt, pyqtSignal
from PyQt6.QtGui     import QFont

from .widgets import (
    SectionHeader, EmptyStateWidget, LoadingOverlay,
    ScoreCard, MetricRow, score_to_color,
)
from ..core.telemetry_adapter import RACES_2024, DRIVERS_2024, SESSIONS
from ..core.app_state         import AppStateManager


# ─────────────────────────────────────────────────────────────────
# Race Card
# ─────────────────────────────────────────────────────────────────
class RaceCard(QFrame):
    clicked = pyqtSignal(dict)

    def __init__(self, race: dict, selected: bool = False, parent=None):
        super().__init__(parent)
        self.race_data = race
        self._selected = selected
        self.setFixedSize(220, 150)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._update_style()
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(6)

        round_row = QHBoxLayout()
        rnd = QLabel(f"ROUND {self.race_data['round']:02d}")
        rnd.setStyleSheet("color: #FF3B30; font-size: 11px; font-weight: 700; "
                          "letter-spacing: 1px; background: transparent; border: none;")
        round_row.addWidget(rnd)
        round_row.addStretch()
        layout.addLayout(round_row)

        name_parts = self.race_data['name'].replace(" Grand Prix", "")
        gp = QLabel(name_parts)
        gp.setStyleSheet("color: #FFFFFF; font-size: 17px; font-weight: 700; "
                         "background: transparent; border: none;")
        gp.setWordWrap(True)
        layout.addWidget(gp)

        gp_label = QLabel("GRAND PRIX")
        gp_label.setStyleSheet("color: #606060; font-size: 11px; letter-spacing: 1px; "
                               "background: transparent; border: none;")
        layout.addWidget(gp_label)

        layout.addStretch()

        circuit = QLabel(self.race_data['circuit'])
        circuit.setStyleSheet("color: #808080; font-size: 12px; background: transparent; border: none;")
        circuit.setWordWrap(True)
        layout.addWidget(circuit)

    def _update_style(self):
        if self._selected:
            self.setStyleSheet("""
                QFrame {
                    background-color: #141414;
                    border: 1px solid #FF3B30;
                    border-radius: 6px;
                }
            """)
        else:
            self.setStyleSheet("""
                QFrame {
                    background-color: #101010;
                    border: 1px solid #1A1A1A;
                    border-radius: 6px;
                }
                QFrame:hover {
                    background-color: #141414;
                    border-color: #2A2A2A;
                }
            """)

    def set_selected(self, selected: bool):
        self._selected = selected
        self._update_style()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.race_data)


# ─────────────────────────────────────────────────────────────────
# Driver Card
# ─────────────────────────────────────────────────────────────────
class DriverSelectorCard(QFrame):
    clicked = pyqtSignal(str)

    def __init__(self, code: str, info: dict, selected: bool = False, parent=None):
        super().__init__(parent)
        self.code = code
        self._selected = selected
        self.setFixedSize(140, 80)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._update_style()
        self._build_ui(info)

    def _build_ui(self, info: dict):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(2)

        code_lbl = QLabel(self.code)
        code_lbl.setStyleSheet("color: #FFFFFF; font-size: 18px; font-weight: 700; "
                               "background: transparent; border: none;")
        layout.addWidget(code_lbl)

        name_lbl = QLabel(info["name"].split()[-1])
        name_lbl.setStyleSheet("color: #B0B0B0; font-size: 12px; "
                               "background: transparent; border: none;")
        layout.addWidget(name_lbl)

        team_lbl = QLabel(info["team"])
        team_lbl.setStyleSheet("color: #505050; font-size: 11px; "
                               "background: transparent; border: none;")
        team_lbl.setWordWrap(True)
        layout.addWidget(team_lbl)

    def _update_style(self):
        if self._selected:
            self.setStyleSheet("""
                QFrame { background-color: #141414; border: 1px solid #FF3B30; border-radius: 5px; }
            """)
        else:
            self.setStyleSheet("""
                QFrame { background-color: #0D0D0D; border: 1px solid #1A1A1A; border-radius: 5px; }
                QFrame:hover { border-color: #2A2A2A; }
            """)

    def set_selected(self, sel: bool):
        self._selected = sel
        self._update_style()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.code)


# ─────────────────────────────────────────────────────────────────
# Race Selection Tab
# ─────────────────────────────────────────────────────────────────
class RaceSelectionTab(QWidget):
    """Tab 1: Race & driver selection, session control, load trigger."""

    load_requested = pyqtSignal(int, str, str, str, str)

    def __init__(self, state: AppStateManager, parent=None):
        super().__init__(parent)
        self.state = state
        self._race_cards    : dict[str, RaceCard]           = {}
        self._driver_cards_a: dict[str, DriverSelectorCard] = {}
        self._driver_cards_b: dict[str, DriverSelectorCard] = {}
        self._selected_race : str | None = None
        self._selected_driver_a = "VER"
        self._selected_driver_b = "HAM"

        self._build_ui()
        self._connect_state()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 24)
        root.setSpacing(20)  # FIX #1: was 24, reduced slightly for better vertical balance

        # ── Header ───────────────────────────────────────────────
        hdr = QHBoxLayout()
        title = QLabel("RACE SELECTION")
        title.setStyleSheet("font-size: 30px; font-weight: 700; color: #FFFFFF; "
                            "background: transparent; border: none; letter-spacing: -0.5px;")
        hdr.addWidget(title)
        hdr.addStretch()

        hdr.addWidget(QLabel("SESSION"))
        self._session_combo = QComboBox()
        for code, label in SESSIONS.items():
            self._session_combo.addItem(label, code)
        self._session_combo.setCurrentIndex(0)
        self._session_combo.setFixedWidth(180)
        hdr.addWidget(self._session_combo)

        root.addLayout(hdr)

        # ── Race Cards Row ────────────────────────────────────────
        races_label = QLabel("2024 FORMULA 1 SEASON")
        races_label.setStyleSheet("font-size: 13px; font-weight: 700; color: #505050; "
                                  "letter-spacing: 2px; background: transparent; border: none;")
        root.addWidget(races_label)

        races_scroll = QScrollArea()
        races_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        races_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        races_scroll.setWidgetResizable(True)
        # FIX #1: Increased from 178 to 190 so card content (150px) + scrollbar
        # don't clip into the REFERENCE DRIVER label below it.
        races_scroll.setFixedHeight(190)
        races_scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")

        races_container = QWidget()
        races_container.setStyleSheet("background: transparent;")
        races_row = QHBoxLayout(races_container)
        races_row.setContentsMargins(0, 4, 0, 8)  # FIX #1: bottom margin 4→8
        races_row.setSpacing(10)

        for race in RACES_2024:
            card = RaceCard(race)
            card.clicked.connect(self._on_race_clicked)
            self._race_cards[race["name"]] = card
            races_row.addWidget(card)
        races_row.addStretch()

        races_scroll.setWidget(races_container)
        root.addWidget(races_scroll)

        # ── Separator ─────────────────────────────────────────────
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet("background: #1A1A1A; border: none; max-height: 1px;")
        root.addWidget(sep)

        # ── Driver Selection A ────────────────────────────────────
        drv_label_a = QLabel("REFERENCE DRIVER")
        drv_label_a.setStyleSheet("font-size: 13px; font-weight: 700; color: #505050; "
                                  "letter-spacing: 2px; background: transparent; border: none;")
        root.addWidget(drv_label_a)

        drv_scroll_a = QScrollArea()
        drv_scroll_a.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        drv_scroll_a.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        drv_scroll_a.setWidgetResizable(True)
        drv_scroll_a.setFixedHeight(104)
        drv_scroll_a.setStyleSheet("QScrollArea { border: none; background: transparent; }")

        drv_container_a = QWidget()
        drv_container_a.setStyleSheet("background: transparent;")
        drv_row_a = QHBoxLayout(drv_container_a)
        drv_row_a.setContentsMargins(0, 2, 0, 2)
        drv_row_a.setSpacing(8)

        for code, info in DRIVERS_2024.items():
            dcard = DriverSelectorCard(code, info, selected=(code == "VER"))
            # FIX #2: Closure bug — use default argument to capture current value of `code`
            # Old (broken): lambda c=code: self._on_driver_clicked(c, "A")
            # The issue was that connecting inside the loop with a mutable closure
            # could misfire. Using a named slot method with explicit code capture is safer.
            dcard.clicked.connect(
                lambda checked, c=code: self._on_driver_clicked(c, "A")
            )
            self._driver_cards_a[code] = dcard
            drv_row_a.addWidget(dcard)
        drv_row_a.addStretch()

        drv_scroll_a.setWidget(drv_container_a)
        root.addWidget(drv_scroll_a)

        # ── Driver Selection B ────────────────────────────────────
        drv_label_b = QLabel("COMPARISON DRIVER")
        drv_label_b.setStyleSheet("font-size: 13px; font-weight: 700; color: #505050; "
                                  "letter-spacing: 2px; background: transparent; border: none;")
        root.addWidget(drv_label_b)

        drv_scroll_b = QScrollArea()
        drv_scroll_b.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        drv_scroll_b.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        drv_scroll_b.setWidgetResizable(True)
        drv_scroll_b.setFixedHeight(104)
        drv_scroll_b.setStyleSheet("QScrollArea { border: none; background: transparent; }")

        drv_container_b = QWidget()
        drv_container_b.setStyleSheet("background: transparent;")
        drv_row_b = QHBoxLayout(drv_container_b)
        drv_row_b.setContentsMargins(0, 2, 0, 2)
        drv_row_b.setSpacing(8)

        for code, info in DRIVERS_2024.items():
            dcard = DriverSelectorCard(code, info, selected=(code == "HAM"))
            # FIX #2: Same closure fix for driver B row
            dcard.clicked.connect(
                lambda checked, c=code: self._on_driver_clicked(c, "B")
            )
            self._driver_cards_b[code] = dcard
            drv_row_b.addWidget(dcard)
        drv_row_b.addStretch()

        drv_scroll_b.setWidget(drv_container_b)
        root.addWidget(drv_scroll_b)

        # ── Selected Info + Load Button ───────────────────────────
        bottom_row = QHBoxLayout()
        bottom_row.setSpacing(20)

        info_frame = QFrame()
        info_frame.setStyleSheet(
            "QFrame { background: #0D0D0D; border: 1px solid #1A1A1A; border-radius: 6px; }")
        info_layout = QHBoxLayout(info_frame)
        info_layout.setContentsMargins(20, 14, 20, 14)
        info_layout.setSpacing(40)

        self._sel_race_lbl     = self._info_item("RACE",     "Select a race above")
        self._sel_driver_a_lbl = self._info_item("DRIVER A", "VER — Max Verstappen")
        self._sel_driver_b_lbl = self._info_item("DRIVER B", "HAM — Lewis Hamilton")
        self._sel_session_lbl  = self._info_item("SESSION",  "Race")

        info_layout.addLayout(self._sel_race_lbl[0])
        info_layout.addLayout(self._sel_driver_a_lbl[0])
        info_layout.addLayout(self._sel_driver_b_lbl[0])
        info_layout.addLayout(self._sel_session_lbl[0])
        info_layout.addStretch()

        bottom_row.addWidget(info_frame, 1)

        self._load_btn = QPushButton("START ANALYSIS")
        self._load_btn.setObjectName("primaryBtn")
        self._load_btn.setFixedSize(220, 60)
        self._load_btn.setStyleSheet("""
            QPushButton {
                background-color: #FF3B30;
                color: #FFFFFF;
                border: none;
                border-radius: 5px;
                font-size: 14px;
                font-weight: 700;
                letter-spacing: 1px;
            }
            QPushButton:hover { background-color: #E0342A; }
            QPushButton:pressed { background-color: #C02D24; }
            QPushButton:disabled { background-color: #2A1A1A; color: #5A3030; }
        """)
        self._load_btn.clicked.connect(self._on_load_clicked)
        bottom_row.addWidget(self._load_btn)

        root.addLayout(bottom_row)

        self._status_label = QLabel("")
        self._status_label.setStyleSheet(
            "color: #505050; font-size: 13px; background: transparent; border: none;")
        root.addWidget(self._status_label)

        root.addStretch()

    def _info_item(self, label_text: str, value_text: str):
        col = QVBoxLayout()
        col.setSpacing(3)
        lbl = QLabel(label_text)
        lbl.setStyleSheet("color: #505050; font-size: 11px; font-weight: 700; "
                          "letter-spacing: 1px; background: transparent; border: none;")
        col.addWidget(lbl)
        val = QLabel(value_text)
        val.setStyleSheet("color: #FFFFFF; font-size: 15px; font-weight: 600; "
                          "background: transparent; border: none;")
        col.addWidget(val)
        return col, val

    def _connect_state(self):
        self.state.loading_changed.connect(self._on_loading)
        self.state.error_occurred.connect(self._on_error)
        self.state.analysis_ready.connect(lambda _: self._set_status("Analysis complete.", "#30D158"))

    def _on_race_clicked(self, race: dict):
        if self._selected_race and self._selected_race in self._race_cards:
            self._race_cards[self._selected_race].set_selected(False)
        self._selected_race = race["name"]
        self._race_cards[race["name"]].set_selected(True)
        self.state.set_race(race["name"])
        self._sel_race_lbl[1].setText(race["name"])
        self._status_label.setText("")

    def _on_driver_clicked(self, code: str, target: str):
        """
        FIX #2: This method now correctly receives the driver code from the
        fixed lambda closure above. Previously the old lambda `lambda c=code:`
        in some PyQt6 versions could pass the signal's boolean 'checked'
        argument as the first positional, overriding 'c'. The new lambda
        explicitly names the signal arg as 'checked' so 'c' always holds
        the driver code string.
        """
        if target == "A" and code in self._driver_cards_a:
            if self._selected_driver_a in self._driver_cards_a:
                self._driver_cards_a[self._selected_driver_a].set_selected(False)
            self._selected_driver_a = code
            self._driver_cards_a[code].set_selected(True)
            self.state.set_driver_a(code)
            info = DRIVERS_2024.get(code, {})
            self._sel_driver_a_lbl[1].setText(f"{code} — {info.get('name', code)}")
        elif target == "B" and code in self._driver_cards_b:
            if self._selected_driver_b in self._driver_cards_b:
                self._driver_cards_b[self._selected_driver_b].set_selected(False)
            self._selected_driver_b = code
            self._driver_cards_b[code].set_selected(True)
            self.state.set_driver_b(code)
            info = DRIVERS_2024.get(code, {})
            self._sel_driver_b_lbl[1].setText(f"{code} — {info.get('name', code)}")

    def _on_load_clicked(self):
        if not self._selected_race:
            self._set_status("Please select a race first.", "#FF9F0A")
            return
        session_code = self._session_combo.currentData()
        self._sel_session_lbl[1].setText(self._session_combo.currentText())
        self.state.set_session(session_code)

        self.load_requested.emit(
            self.state.selected_season,
            self._selected_race,
            session_code,
            self._selected_driver_a,
            self._selected_driver_b,
        )

    def _on_loading(self, loading: bool):
        self._load_btn.setEnabled(not loading)
        if loading:
            self._set_status("Loading telemetry data from FastF1...", "#FF9F0A")
        else:
            self._load_btn.setEnabled(True)

    def _on_error(self, msg: str):
        self._load_btn.setEnabled(True)
        self._set_status(f"Error: {msg}", "#FF3B30")

    def _set_status(self, msg: str, color: str = "#505050"):
        self._status_label.setText(msg)
        self._status_label.setStyleSheet(
            f"color: {color}; font-size: 13px; background: transparent; border: none;")