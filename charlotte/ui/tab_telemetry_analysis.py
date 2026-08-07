"""
ui/tab_telemetry_analysis.py
----------------------------
Tab 2 — Telemetry Analysis (Primary Engineering View)

Fixes applied:
  - [BUG #3] Y-axis ticks now explicitly set on Ride Stability Oscillation
             and Stability Score Timeline graphs.
  - [BUG #4] AI string typos fixed:
             "on open." → "on open corners."
             "exhibit a additional" → "exhibits an additional"
  - Logic labels added to ExplanationCard (previous change retained).
"""

import numpy as np
import pandas as pd
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
    QScrollArea, QSizePolicy
)
from PyQt6.QtCore import Qt

from .widgets import ChartCanvas
from ..core.app_state import AppStateManager
from ..core.telemetry_adapter import DRIVERS_2024


class MetricCard(QFrame):
    def __init__(self, title: str, parent=None):
        super().__init__(parent)
        self.setStyleSheet("""
            QFrame {
                background-color: #0A0A0A;
                border: 1px solid #1A1A1A;
                border-radius: 6px;
                padding: 10px;
            }
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)

        self.title_lbl = QLabel(title)
        self.title_lbl.setStyleSheet("color: #606060; font-size: 11px; font-weight: 700; letter-spacing: 1px; background: transparent; border: none;")
        layout.addWidget(self.title_lbl)

        self.val_lbl = QLabel("—")
        self.val_lbl.setStyleSheet("color: #FFFFFF; font-size: 18px; font-weight: 600; font-family: monospace; background: transparent; border: none;")
        layout.addWidget(self.val_lbl)
        layout.addStretch()

    def set_value(self, val: str):
        self.val_lbl.setText(val)


class ExplanationCard(QFrame):
    def __init__(self, title: str, subtitle: str, desc: str, logic: str = "", parent=None):
        super().__init__(parent)
        self.setStyleSheet("""
            QFrame {
                background-color: #111111;
                border: 1px solid #1E1E1E;
                border-radius: 6px;
                padding: 12px;
            }
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(6)

        t_lbl = QLabel(title)
        t_lbl.setStyleSheet("color: #FFFFFF; font-size: 14px; font-weight: 700; background: transparent; border: none;")
        layout.addWidget(t_lbl)

        s_lbl = QLabel(subtitle)
        s_lbl.setStyleSheet("color: #FF3B30; font-size: 11px; font-weight: 600; background: transparent; border: none; letter-spacing: 1px;")
        layout.addWidget(s_lbl)

        d_lbl = QLabel(desc)
        d_lbl.setStyleSheet("color: #A0A0A0; font-size: 12px; background: transparent; border: none;")
        d_lbl.setWordWrap(True)
        layout.addWidget(d_lbl)

        if logic:
            logic_lbl = QLabel(f"Logic: {logic}")
            logic_lbl.setStyleSheet(
                "color: #505050; font-size: 10px; font-style: italic; "
                "background: transparent; border: none; font-family: monospace;"
            )
            logic_lbl.setWordWrap(True)
            layout.addWidget(logic_lbl)

        self.result_lbl = QLabel("Result: Awaiting telemetry")
        self.result_lbl.setStyleSheet(
            "color: #FFFFFF; font-size: 13px; font-weight: 600; "
            "background: transparent; border: none; font-family: monospace;"
        )
        self.result_lbl.setWordWrap(True)
        layout.addWidget(self.result_lbl)
        layout.addStretch()

    def set_result(self, text: str, color: str = "#FFFFFF"):
        self.result_lbl.setText(text)
        self.result_lbl.setStyleSheet(
            f"color: {color}; font-size: 13px; font-weight: 600; "
            "background: transparent; border: none; font-family: monospace;"
        )


class TelemetryAnalysisTab(QWidget):
    def __init__(self, state: AppStateManager, parent=None):
        super().__init__(parent)
        self.state = state
        self._build_ui()
        self._connect_state()

    def _build_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setStyleSheet("QScrollArea { border: none; background: #060606; }")

        self.container = QWidget()
        self.container.setStyleSheet("background: #060606;")
        self.container.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        layout = QVBoxLayout(self.container)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(24)

        # ── 1. HEADER ────────────────────────────────────────────────────
        top_row = QHBoxLayout()
        self._lbl_session = QLabel("Session: —")
        self._lbl_session.setStyleSheet("color: #FFFFFF; font-size: 24px; font-weight: 800; background: transparent; border: none;")

        self._lbl_driver_vs = QLabel("Driver A vs Driver B")
        self._lbl_driver_vs.setStyleSheet("color: #B0B0B0; font-size: 18px; font-weight: 600; background: transparent; border: none;")

        top_row.addWidget(self._lbl_session)
        top_row.addSpacing(20)
        top_row.addWidget(self._lbl_driver_vs)
        top_row.addStretch()
        layout.addLayout(top_row)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet("background: #1A1A1A; border: none; max-height: 1px;")
        layout.addWidget(sep)

        # ── 2. TELEMETRY SUMMARY CARDS ───────────────────────────────────
        metrics_row = QHBoxLayout()
        metrics_row.setSpacing(16)

        self._card_speed = MetricCard("MAX SPEED (Δ)")
        self._card_stab  = MetricCard("AVG STABILITY SCORE")
        self._card_brake = MetricCard("BRAKE AGGRESSION")
        self._card_osc   = MetricCard("OSCILLATION INDEX")

        metrics_row.addWidget(self._card_speed)
        metrics_row.addWidget(self._card_stab)
        metrics_row.addWidget(self._card_brake)
        metrics_row.addWidget(self._card_osc)
        layout.addLayout(metrics_row)

        # ── 3. CORE GRAPHS ───────────────────────────────────────────────
        self._canvas = ChartCanvas(figsize=(14, 8))
        self._canvas.setMinimumHeight(760)
        self._canvas.setMaximumHeight(760)
        self._canvas.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._canvas.wheelEvent = self._scroll_from_wheel
        layout.addWidget(self._canvas)

        # ── 4. ENGINEERING SUMMARY & INTERPRETATION ──────────────────────
        summary_split = QHBoxLayout()
        summary_split.setSpacing(20)

        summary_panel = QFrame()
        summary_panel.setMinimumHeight(190)
        summary_panel.setStyleSheet("background-color: #0A0A0A; border: 1px solid #1A1A1A; border-radius: 6px;")
        summary_layout = QVBoxLayout(summary_panel)
        summary_layout.setContentsMargins(20, 20, 20, 20)

        summary_title = QLabel("ENGINEERING COMPARISON SUMMARY")
        summary_title.setStyleSheet("color: #505050; font-size: 13px; font-weight: 700; letter-spacing: 2px; background: transparent; border: none;")
        summary_layout.addWidget(summary_title)

        self._lbl_summary_text = QLabel("Awaiting data...")
        self._lbl_summary_text.setStyleSheet("color: #D0D0D0; font-size: 14px; line-height: 1.6; background: transparent; border: none; font-family: monospace;")
        self._lbl_summary_text.setWordWrap(True)
        summary_layout.addWidget(self._lbl_summary_text)
        summary_layout.addStretch()
        summary_split.addWidget(summary_panel, stretch=1)

        interp_panel = QFrame()
        interp_panel.setMinimumHeight(190)
        interp_panel.setStyleSheet("background-color: #0A0A0A; border: 1px solid #1A1A1A; border-radius: 6px;")
        interp_layout = QVBoxLayout(interp_panel)
        interp_layout.setContentsMargins(20, 20, 20, 20)

        interp_title = QLabel("TELEMETRY INTERPRETATION")
        interp_title.setStyleSheet("color: #505050; font-size: 13px; font-weight: 700; letter-spacing: 2px; background: transparent; border: none;")
        interp_layout.addWidget(interp_title)

        self._lbl_interp_text = QLabel("—")
        self._lbl_interp_text.setStyleSheet("color: #D0D0D0; font-size: 13px; line-height: 1.8; background: transparent; border: none; font-family: monospace;")
        self._lbl_interp_text.setWordWrap(True)
        interp_layout.addWidget(self._lbl_interp_text)
        interp_layout.addStretch()
        summary_split.addWidget(interp_panel, stretch=1)

        layout.addLayout(summary_split)

        # ── 5. TECHNICAL EXPLANATION CARDS ───────────────────────────────
        cards_row = QHBoxLayout()
        cards_row.setSpacing(16)

        self._card_accel_variance = ExplanationCard(
            "Acceleration Variance", "RIDE STABILITY",
            "High variance indicates suspension struggling to absorb track irregularities.",
            logic="Variance(Longitudinal Acceleration)",
        )
        self._card_instability_thresholds = ExplanationCard(
            "AI Trigger Threshold", "AI BACKEND",
            "Events triggered when acceleration spikes exceed calculated 35 m/s² limits.",
            logic="Count(Acceleration > 35 m/s²)",
        )
        self._card_rolling_score = ExplanationCard(
            "Stability Index (0–100)", "METRIC LOGIC",
            "Dynamic 0-100 score computed via rolling standard deviation of longitudinal Gs.",
            logic="Rolling Std Dev → Stability Index",
        )
        self._card_suspension_oscillation = ExplanationCard(
            "Suspension Oscillation", "MECHANICAL",
            "High frequency acceleration spikes indicate bottoming out or setup imbalance.",
            logic="Peak Detection(Acceleration Spikes)",
        )

        cards_row.addWidget(self._card_accel_variance)
        cards_row.addWidget(self._card_instability_thresholds)
        cards_row.addWidget(self._card_rolling_score)
        cards_row.addWidget(self._card_suspension_oscillation)
        layout.addLayout(cards_row)

        self.scroll.setWidget(self.container)
        main_layout.addWidget(self.scroll)

    def _connect_state(self):
        self.state.analysis_ready.connect(self._on_analysis_ready)
        self.state.driver_changed.connect(self._on_driver_changed)

    def _scroll_from_wheel(self, event):
        bar = self.scroll.verticalScrollBar()
        bar.setValue(bar.value() - event.angleDelta().y())
        event.accept()

    def _on_driver_changed(self, code: str):
        self._draw_from_state()

    def _on_analysis_ready(self, results: dict):
        self._draw_from_state()

    def _draw_from_state(self):
        drv_a = self.state.selected_driver_a
        drv_b = self.state.selected_driver_b

        analysis_a = self.state.get_analysis_for(drv_a)
        analysis_b = self.state.get_analysis_for(drv_b)

        if not analysis_a or not analysis_b:
            return

        df_a = analysis_a.get("telemetry_df")
        df_b = analysis_b.get("telemetry_df")

        if df_a is None or df_a.empty or df_b is None or df_b.empty:
            return

        instab_a = analysis_a.get("instability", {})
        instab_b = analysis_b.get("instability", {})
        stab_a   = analysis_a.get("stability", {})
        stab_b   = analysis_b.get("stability", {})

        info_a = DRIVERS_2024.get(drv_a, {})
        info_b = DRIVERS_2024.get(drv_b, {})
        team_a = info_a.get("team", "")
        team_b = info_b.get("team", "")

        race = self.state.selected_race.replace(" Grand Prix", " GP")
        self._lbl_session.setText(f"{self.state.selected_season} {race}")
        self._lbl_driver_vs.setText(
            f"<span style='color:#00A8CC;'>{drv_a} ({team_a})</span> vs "
            f"<span style='color:#D29845;'>{drv_b} ({team_b})</span>")

        if "Speed" in df_a.columns and "Speed" in df_b.columns:
            max_spd_a = df_a["Speed"].max()
            max_spd_b = df_b["Speed"].max()
            diff = max_spd_a - max_spd_b
            sign = "+" if diff > 0 else ""
            self._card_speed.set_value(f"{drv_a}: {max_spd_a:.0f} km/h\n({sign}{diff:.0f} km/h vs {drv_b})")

        o_stab_a = stab_a.get("overall_score", 0)
        o_stab_b = stab_b.get("overall_score", 0)
        self._card_stab.set_value(f"{drv_a}: {o_stab_a:.1f}/100\n{drv_b}: {o_stab_b:.1f}/100")

        b_score_a = stab_a.get("brake_score", 0)
        b_score_b = stab_b.get("brake_score", 0)
        self._card_brake.set_value(f"{drv_a}: {b_score_a:.1f}\n{drv_b}: {b_score_b:.1f}")

        osc_a = instab_a.get("summary", {}).get("Acceleration Instability", 0)
        osc_b = instab_b.get("summary", {}).get("Acceleration Instability", 0)
        self._card_osc.set_value(f"{drv_a}: {osc_a} Events\n{drv_b}: {osc_b} Events")

        def cmp_str(metric_key, greater_is_better=True):
            v_a = stab_a.get(metric_key, 0)
            v_b = stab_b.get(metric_key, 0)
            return drv_a if (v_a >= v_b if greater_is_better else v_a <= v_b) else drv_b

        summary_text = (
            f"Braking Stability        → {cmp_str('brake_score')}\n"
            f"Throttle Smoothness      → {cmp_str('throttle_score')}\n"
            f"Ride Stability           → {cmp_str('acceleration_score')}\n"
            f"Corner Exit Stability    → {cmp_str('speed_score')}\n"
            f"Overall Stability Score  → {cmp_str('overall_score')}"
        )
        self._lbl_summary_text.setText(summary_text)
        self._update_explanation_results(df_a, df_b, instab_a, instab_b, drv_a, drv_b, stab_a, stab_b)
        self._draw_graphs(df_a, df_b, instab_a, instab_b, drv_a, drv_b, stab_a, stab_b)

    def _result_color(self, score: float) -> str:
        if score >= 70:
            return "#50A060"
        if score >= 50:
            return "#D29845"
        return "#B04A4A"

    def _accel_std(self, df):
        if "Acceleration" not in df.columns:
            return None
        return float(df["Acceleration"].std())

    def _update_explanation_results(self, df_a, df_b, instab_a, instab_b, drv_a, drv_b, stab_a, stab_b):
        std_a = self._accel_std(df_a)
        std_b = self._accel_std(df_b)
        if std_a is not None and std_b is not None:
            lower = drv_a if std_a <= std_b else drv_b
            self._card_accel_variance.set_result(
                f"{drv_a}: {std_a:.2f} m/s² | {drv_b}: {std_b:.2f} m/s²\nLower variance: {lower}",
                "#50A060" if lower == drv_a else "#D29845",
            )
        else:
            self._card_accel_variance.set_result("Acceleration column unavailable", "#D29845")

        events_a    = instab_a.get("summary", {}).get("Total Events", 0)
        events_b    = instab_b.get("summary", {}).get("Total Events", 0)
        threshold_a = instab_a.get("thresholds", {}).get("Acceleration Instability", 35)
        threshold_b = instab_b.get("thresholds", {}).get("Acceleration Instability", 35)
        self._card_instability_thresholds.set_result(
            f"Threshold: {threshold_a:.1f} / {threshold_b:.1f} m/s²\nEvents: {drv_a} {events_a} | {drv_b} {events_b}",
            "#B04A4A" if max(events_a, events_b) > 10 else "#D29845",
        )

        score_a = stab_a.get("overall_score", 0)
        score_b = stab_b.get("overall_score", 0)
        leader  = drv_a if score_a >= score_b else drv_b
        self._card_rolling_score.set_result(
            f"{drv_a}: {score_a:.1f}/100 | {drv_b}: {score_b:.1f}/100\nStable trace: {leader}",
            self._result_color(max(score_a, score_b)),
        )

        osc_a    = instab_a.get("summary", {}).get("Acceleration Instability", 0)
        osc_b    = instab_b.get("summary", {}).get("Acceleration Instability", 0)
        smoother = drv_a if osc_a <= osc_b else drv_b
        self._card_suspension_oscillation.set_result(
            f"{drv_a}: {osc_a} spikes | {drv_b}: {osc_b} spikes\nLower oscillation: {smoother}",
            "#50A060" if min(osc_a, osc_b) <= 3 else "#D29845",
        )

    def _draw_graphs(self, df_a, df_b, instab_a, instab_b, drv_a, drv_b, stab_a, stab_b):
        x_col = "Distance" if "Distance" in df_a.columns else "TimeSeconds"

        x_val_a = df_a[x_col].values
        x_val_b = df_b[x_col].values

        raw_axes = self._canvas.get_axes(4, 1)
        axes = raw_axes if isinstance(raw_axes, list) else [raw_axes]

        for ax in axes:
            ax.clear()

        col_a = "#00A8CC"
        col_b = "#D29845"

        interp_lines = []

        # 1. Speed Trace
        if "Speed" in df_a.columns and "Speed" in df_b.columns:
            axes[0].plot(x_val_a, df_a["Speed"].values, color=col_a, linewidth=1.5, label=f"{drv_a} Speed")
            axes[0].plot(x_val_b, df_b["Speed"].values, color=col_b, linewidth=1.5, alpha=0.8, label=f"{drv_b} Speed")

            avg_spd_a = df_a["Speed"].mean()
            avg_spd_b = df_b["Speed"].mean()
            faster = drv_a if avg_spd_a >= avg_spd_b else drv_b
            # FIX #4: "on open." → "on open corners."
            interp_lines.append(f"• [SPEED] {faster} carries higher overall cornering speed on open corners.")

        axes[0].set_title("Speed Trace Analysis", color="#B0B0B0", fontsize=10, loc="left")
        axes[0].set_ylabel("Speed (km/h)", color="#808080", fontsize=9)
        axes[0].legend(loc="upper right", frameon=False, labelcolor="#FFFFFF", fontsize=8)

        # 2. Driver Input Analysis
        if "Throttle" in df_a.columns:
            axes[1].plot(x_val_a, df_a["Throttle"].values, color="#50A060", linewidth=1.2, label=f"{drv_a} Thr")
            axes[1].plot(x_val_b, df_b["Throttle"].values, color="#3A7844", linewidth=1.2, alpha=0.8, label=f"{drv_b} Thr")

        if "Brake" in df_a.columns:
            axes[1].plot(x_val_a, df_a["Brake"].values * 100, color="#B04A4A", linewidth=0.8, alpha=0.4, label=f"{drv_a} Brk")
            axes[1].plot(x_val_b, df_b["Brake"].values * 100, color="#8B3A3A", linewidth=0.8, alpha=0.3, label=f"{drv_b} Brk")

        axes[1].set_title("Driver Input Analysis (Throttle vs Brake)", color="#B0B0B0", fontsize=10, loc="left")
        axes[1].set_ylabel("Pedal (%)", color="#808080", fontsize=9)
        axes[1].legend(loc="upper right", frameon=False, labelcolor="#FFFFFF", fontsize=8, ncol=2)

        smoother = drv_a if stab_a.get("throttle_score", 0) >= stab_b.get("throttle_score", 0) else drv_b
        interp_lines.append(f"• [INPUTS] {smoother} demonstrates smoother throttle modulation on corner exit.")

        # 3. Ride Stability Oscillation
        if "Acceleration" in df_a.columns:
            axes[2].plot(x_val_a, df_a["Acceleration"].values, color=col_a, linewidth=1.0, alpha=0.8, label=drv_a)
            axes[2].plot(x_val_b, df_b["Acceleration"].values, color=col_b, linewidth=1.0, alpha=0.8, label=drv_b)

            for (z_start, z_end) in instab_a.get("zones", {}).get("Acceleration Instability", []):
                axes[2].axvspan(z_start, z_end, alpha=0.15, color="#B04A4A", linewidth=0)
            for (z_start, z_end) in instab_b.get("zones", {}).get("Acceleration Instability", []):
                axes[2].axvspan(z_start, z_end, alpha=0.15, color="#B04A4A", linewidth=0)

        axes[2].set_title("Ride Stability Oscillation", color="#B0B0B0", fontsize=10, loc="left")
        axes[2].set_ylabel("Accel (m/s²)", color="#808080", fontsize=9)
        # FIX #3: Explicit Y-axis ticks for Ride Stability Oscillation
        axes[2].set_yticks([-60, -40, -20, 0, 20, 40, 60])
        axes[2].yaxis.set_tick_params(labelsize=8, labelcolor="#606060")

        spikes_a  = instab_a.get("summary", {}).get("Acceleration Instability", 0)
        spikes_b  = instab_b.get("summary", {}).get("Acceleration Instability", 0)
        diff_spikes = abs(spikes_a - spikes_b)
        worse_drv = drv_a if spikes_a > spikes_b else (drv_b if spikes_b > spikes_a else None)

        if worse_drv:
            # FIX #4: "exhibit a additional" → "exhibits an additional"
            interp_lines.append(
                f"• [RIDE] {worse_drv} exhibits an additional {diff_spikes} suspension instability spikes.")
        else:
            interp_lines.append("• [RIDE] Both drivers exhibit similar suspension oscillation profiles.")

        axes[2].legend(loc="upper right", frameon=False, labelcolor="#FFFFFF", fontsize=8)

        # 4. Stability Score Timeline
        def get_rolling_score(df):
            if "Acceleration" in df.columns:
                accel_std = df["Acceleration"].rolling(20, min_periods=1).std().fillna(0)
                return np.clip(100 - (accel_std / 35.0 * 100), 0, 100)
            return pd.Series([100] * len(df))

        score_a = get_rolling_score(df_a)
        score_b = get_rolling_score(df_b)

        axes[3].plot(x_val_a, score_a, color=col_a, linewidth=1.5, label=f"{drv_a} Stability")
        axes[3].plot(x_val_b, score_b, color=col_b, linewidth=1.5, alpha=0.8, label=f"{drv_b} Stability")

        axes[3].axhspan(0,   40,  color="#B04A4A", alpha=0.1)  # Unstable
        axes[3].axhspan(40,  70,  color="#D29845", alpha=0.1)  # Moderate
        axes[3].axhspan(70,  100, color="#50A060", alpha=0.1)  # Stable

        axes[3].set_title("Stability Score Timeline", color="#B0B0B0", fontsize=10, loc="left")
        axes[3].set_ylabel("Score (0-100)", color="#808080", fontsize=9)
        axes[3].set_ylim(0, 105)
        # FIX #3: Explicit Y-axis ticks for Stability Score Timeline with zone labels
        axes[3].set_yticks([0, 20, 40, 60, 70, 80, 100])
        axes[3].yaxis.set_tick_params(labelsize=8, labelcolor="#606060")
        axes[3].legend(loc="lower right", frameon=False, labelcolor="#FFFFFF", fontsize=8)

        more_stable = drv_a if stab_a.get("overall_score", 0) >= stab_b.get("overall_score", 0) else drv_b
        interp_lines.append(f"• [OVERALL] {more_stable} maintains more consistent stability across the lap.")

        self._lbl_interp_text.setText("\n\n".join(interp_lines))

        for i, ax in enumerate(axes):
            ax.set_facecolor("#060606")
            if i < len(axes) - 1:
                ax.tick_params(labelbottom=False)

        x_label = "Distance (m)" if x_col == "Distance" else "Time (s)"
        axes[-1].set_xlabel(x_label, color="#B0B0B0", fontsize=9)

        try:
            self._canvas.fig.tight_layout()
        except Exception:
            pass
        self._canvas.refresh()

        self._canvas.updateGeometry()
        self.container.setMinimumHeight(self.container.sizeHint().height())
        self.container.adjustSize()
        self.container.updateGeometry()
        self.scroll.updateGeometry()