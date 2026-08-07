"""
core/analysis_engine.py
-----------------------
AnalysisEngine — Orchestrates all backend computation for CHARLOTTE.

Fixes applied:
  - [BUG #4] _generate_charlotte_analysis: removed "You had a nervous shake..."
             style phrasing; all output is now strictly third-person engineering voice.
             Conclusion strings rewritten to address the vehicle/setup, not the driver.
"""

import sys
import os
import numpy as np
import pandas as pd

from PyQt6.QtCore import QThread, pyqtSignal, QObject

_BACKEND = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))), "backend")


def _compute_stability(df: pd.DataFrame) -> dict:
    def _std_score(series, ceiling):
        s = series.dropna()
        if s.empty:
            return 50.0
        return round(max(0.0, 100.0 * (1.0 - min(float(s.std()) / ceiling, 1.0))), 2)

    def _mean_deriv_score(series, ceiling):
        s = series.dropna().astype(float)
        if s.empty:
            return 50.0
        mean_d = float(s.diff().abs().fillna(0).mean())
        return round(max(0.0, 100.0 * (1.0 - min(mean_d / ceiling, 1.0))), 2)

    def _spike_ratio_score(series, threshold, ceiling):
        s = series.dropna().astype(float)
        if s.empty:
            return 50.0
        diff = s.diff().abs().fillna(0)
        spike_count = int((diff > threshold).sum())
        ratio = spike_count / max(len(s), 1)
        return round(max(0.0, 100.0 * (1.0 - min(ratio / ceiling, 1.0))), 2)

    s_speed = _std_score(df.get("Speed", pd.Series(dtype=float)), 80.0)
    s_thr   = _mean_deriv_score(df.get("Throttle", pd.Series(dtype=float)), 18.0)
    s_brk   = _spike_ratio_score(df.get("Brake", pd.Series(dtype=float)), 0.5, 0.10)
    s_acc   = _std_score(df.get("Acceleration", pd.Series(dtype=float)), 50.0)

    overall = round(0.30 * s_speed + 0.25 * s_thr + 0.25 * s_brk + 0.20 * s_acc, 2)

    if overall >= 90:
        rating = "Highly Stable"
    elif overall >= 70:
        rating = "Stable"
    elif overall >= 50:
        rating = "Moderately Stable"
    else:
        rating = "Unstable"

    brk_s = df.get("Brake", pd.Series(dtype=float)).dropna().astype(float)
    brk_diff = brk_s.diff().abs().fillna(0)
    spike_count = int((brk_diff > 0.5).sum())

    thr_s = df.get("Throttle", pd.Series(dtype=float)).dropna().astype(float)
    acc_s = df.get("Acceleration", pd.Series(dtype=float)).dropna()

    return {
        "speed_score":               s_speed,
        "throttle_score":            s_thr,
        "brake_score":               s_brk,
        "acceleration_score":        s_acc,
        "speed_contribution":        round(0.30 * s_speed, 2),
        "throttle_contribution":     round(0.25 * s_thr, 2),
        "brake_contribution":        round(0.25 * s_brk, 2),
        "acceleration_contribution": round(0.20 * s_acc, 2),
        "overall_score":             overall,
        "rating":                    rating,
        "weights":                   {"speed": 0.30, "throttle": 0.25,
                                      "brake": 0.25, "acceleration": 0.20},
        "raw_metrics": {
            "speed_std_kmh":       round(float(df["Speed"].std()) if "Speed" in df else 0.0, 3),
            "throttle_mean_deriv": round(float(thr_s.diff().abs().fillna(0).mean()) if not thr_s.empty else 0.0, 4),
            "brake_spike_count":   spike_count,
            "brake_spike_ratio":   round(spike_count / max(len(brk_s), 1), 6),
            "acc_std":             round(float(acc_s.std()) if not acc_s.empty else 0.0, 3),
            "acc_variance":        round(float(acc_s.var()) if not acc_s.empty else 0.0, 3),
        },
    }


def _detect_instability(df: pd.DataFrame) -> dict:
    x_col = "Distance" if "Distance" in df.columns else "TimeSeconds"

    def _merge_zones(flagged_df, gap=10):
        if flagged_df.empty:
            return []
        indices = flagged_df.index.tolist()
        zones = []
        grp_start = grp_prev = indices[0]
        for idx in indices[1:]:
            if idx - grp_prev <= gap:
                grp_prev = idx
            else:
                zones.append((float(flagged_df.loc[grp_start, x_col]),
                               float(flagged_df.loc[grp_prev, x_col])))
                grp_start = grp_prev = idx
        zones.append((float(flagged_df.loc[grp_start, x_col]),
                       float(flagged_df.loc[grp_prev, x_col])))
        return zones

    speed = df["Speed"].copy() if "Speed" in df.columns else pd.Series(dtype=float)
    speed_events = pd.DataFrame()
    speed_zones  = []
    if not speed.empty:
        rolling_max = speed.rolling(20, min_periods=1).max().shift(1).fillna(speed)
        drop = rolling_max - speed
        mask = drop > 25.0
        speed_events = df[mask].copy()
        speed_events["EventType"] = "Speed Instability"
        speed_zones = _merge_zones(speed_events)

    brake_events = pd.DataFrame()
    brake_zones  = []
    if "Brake" in df.columns:
        brk  = df["Brake"].astype(float)
        diff = brk.diff().abs().fillna(0)
        mask = diff > 0.7
        brake_events = df[mask].copy()
        brake_events["EventType"] = "Aggressive Braking"
        brake_zones = _merge_zones(brake_events)

    throttle_events = pd.DataFrame()
    throttle_zones  = []
    if "Throttle" in df.columns:
        thr = df["Throttle"].copy()
        rolling_std = thr.rolling(15, min_periods=1).std().fillna(0)
        mask = rolling_std > 12.0
        throttle_events = df[mask].copy()
        throttle_events["EventType"] = "Throttle Oscillation"
        throttle_zones = _merge_zones(throttle_events)

    acc_events = pd.DataFrame()
    acc_zones  = []
    if "Acceleration" in df.columns:
        acc  = df["Acceleration"].abs()
        mask = acc > 35.0
        acc_events = df[mask].copy()
        acc_events["EventType"] = "Acceleration Instability"
        acc_zones = _merge_zones(acc_events)

    summary = {
        "Speed Instability":        len(speed_events),
        "Aggressive Braking":       len(brake_events),
        "Throttle Oscillation":     len(throttle_events),
        "Acceleration Instability": len(acc_events),
        "Total Events":             len(speed_events) + len(brake_events) +
                                    len(throttle_events) + len(acc_events),
    }

    zones = {
        "Speed Instability":        speed_zones,
        "Aggressive Braking":       brake_zones,
        "Throttle Oscillation":     throttle_zones,
        "Acceleration Instability": acc_zones,
    }

    SEVERITY_MAP = {
        "Speed Instability":        {"high": 10, "medium": 3},
        "Aggressive Braking":       {"high": 8,  "medium": 2},
        "Throttle Oscillation":     {"high": 15, "medium": 5},
        "Acceleration Instability": {"high": 8,  "medium": 2},
    }
    COLORS = {
        "Speed Instability":        "#FF9F0A",
        "Aggressive Braking":       "#FF3B30",
        "Throttle Oscillation":     "#A78BFA",
        "Acceleration Instability": "#FF9F0A",
    }
    MESSAGES = {
        "Speed Instability":        "Sudden speed drops — possible aero stall or traction loss.",
        "Aggressive Braking":       "Harsh braking inputs — risk of wheel lock-up and rear instability.",
        "Throttle Oscillation":     "Throttle oscillations — compromising corner exit traction.",
        "Acceleration Instability": "Extreme G-force events — suspension or diff setup issue.",
    }

    alerts = []
    for etype, count in summary.items():
        if etype == "Total Events":
            continue
        t = SEVERITY_MAP.get(etype, {"high": 10, "medium": 3})
        severity = "HIGH" if count >= t["high"] else ("MEDIUM" if count >= t["medium"] else "LOW")
        alerts.append({
            "event_type": etype,
            "count":      count,
            "zone_count": len(zones.get(etype, [])),
            "severity":   severity,
            "color":      COLORS.get(etype, "#FFFFFF"),
            "message":    MESSAGES.get(etype, "Instability event detected."),
        })

    alerts.sort(key=lambda a: {"HIGH": 0, "MEDIUM": 1, "LOW": 2}.get(a["severity"], 3))

    return {
        "events":  pd.concat([x for x in [speed_events, brake_events,
                                           throttle_events, acc_events]
                               if not x.empty], ignore_index=True)
               if any(not x.empty for x in [speed_events, brake_events,
                                             throttle_events, acc_events])
               else pd.DataFrame(),
        "zones":   zones,
        "summary": summary,
        "alerts":  alerts,
    }


def _generate_recommendations(stability: dict, instability_summary: dict) -> list:
    SCORE_RECS = {
        "speed_score": {
            "high": [
                ("HIGH", "Aerodynamics",
                 "Improve corner exit consistency and traction.",
                 "Speed consistency critically low. Increase rear wing angle for downforce. "
                 "Inspect tyre pressures — compound degradation causes speed drops."),
                ("HIGH", "Suspension",
                 "Increase rear ride height to reduce aerodynamic instability.",
                 "Severe speed variation detected. Rear aero platform likely unstable under load."),
            ],
            "medium": [
                ("MEDIUM", "Aerodynamics",
                 "Minor aero trim adjustment recommended.",
                 "Moderate speed inconsistency. Fine-tune rear wing and tyre warm-up procedure."),
            ],
        },
        "throttle_score": {
            "high": [
                ("HIGH", "Drivetrain",
                 "Improve throttle smoothness to enhance traction control.",
                 "Throttle smoothness critically low. Soften ECU throttle-map response to "
                 "reduce power delivery spikes and wheelspin."),
                ("HIGH", "Driver Technique",
                 "Progressive throttle application required — avoid on/off cycling.",
                 "Throttle oscillations detected at high frequency. Apply throttle progressively "
                 "from apex to prevent rear traction loss."),
            ],
            "medium": [
                ("MEDIUM", "Drivetrain",
                 "Review throttle map for smoother mid-corner power delivery.",
                 "Mild throttle oscillation pattern. Adjust torque delivery curve."),
            ],
        },
        "brake_score": {
            "high": [
                ("HIGH", "Brakes",
                 "Reduce aggressive braking; adjust brake bias or pressure.",
                 "Brake modulation critically low. Reduce front brake bias and lower max brake "
                 "pressure to prevent rear lock-ups."),
                ("HIGH", "Driver Technique",
                 "Apply brakes progressively — trail-brake technique recommended.",
                 "Repeated abrupt braking events detected. Smooth progressive braking reduces pitch "
                 "and maintains rear axle stability."),
            ],
            "medium": [
                ("MEDIUM", "Brakes",
                 "Fine-tune brake bias to improve modulation under heavy braking.",
                 "Moderate braking irregularities. Adjust balance bar by 1-2 clicks rearward."),
            ],
        },
        "acceleration_score": {
            "high": [
                ("HIGH", "Suspension",
                 "Optimize suspension damping to reduce oscillations.",
                 "Acceleration stability critically low. High G-force variance detected. "
                 "Review differential ramp angles and stiffen anti-roll bars."),
                ("HIGH", "Aerodynamics",
                 "Increase front wing angle to improve balance under acceleration.",
                 "Vehicle instability under acceleration — front-rear aero imbalance suspected."),
            ],
            "medium": [
                ("MEDIUM", "Drivetrain",
                 "Adjust engine braking levels to smooth acceleration transitions.",
                 "Moderate acceleration irregularities. Review power-unit torque maps."),
            ],
        },
    }

    EVENT_RECS = {
        "Throttle Oscillation": {
            "high": [("HIGH", "Drivetrain",
                      "Improve throttle smoothness to enhance traction control.",
                      "High throttle oscillation frequency. Reprogram ECU throttle mapping for "
                      "smoother torque delivery.")],
            "medium": [("MEDIUM", "Driver Technique",
                        "Simulator training recommended to improve throttle technique.",
                        "Elevated throttle oscillation events. Focus on smooth progressive application.")],
        },
        "Aggressive Braking": {
            "high": [("HIGH", "Brakes",
                      "Reduce aggressive braking; adjust brake bias or pressure.",
                      "High brake spike frequency. Reduce braking force and adjust bias toward rear.")],
            "medium": [("MEDIUM", "Driver Technique",
                        "Coaching recommended — progressively ease into braking zones.",
                        "Elevated brake spike events. Trail-braking technique recommended.")],
        },
        "Speed Instability": {
            "high": [("HIGH", "Aerodynamics",
                      "Improve corner exit consistency and traction.",
                      "Repeated sudden speed drops detected. Inspect floor/diffuser for aero stall events. "
                      "Monitor tyre wear — grip loss likely.")],
            "medium": [("MEDIUM", "Aerodynamics",
                        "Monitor tyre degradation — grip loss may be causing speed drops.",
                        "Moderate speed drop events. Check tyre pressures and compound life.")],
        },
        "Acceleration Instability": {
            "high": [("HIGH", "Suspension",
                      "Optimize suspension damping to reduce oscillations.",
                      "High acceleration anomaly count. Stiffen anti-roll bars to reduce body roll. "
                      "Review differential power-on ramp angle.")],
            "medium": [("MEDIUM", "Drivetrain",
                        "Review power-unit torque delivery maps.",
                        "Moderate acceleration anomalies. Adjust torque curves to smooth power delivery.")],
        },
    }

    EVENT_THRESHOLDS = {
        "Speed Instability":        {"high": 10, "medium": 3},
        "Aggressive Braking":       {"high": 8,  "medium": 2},
        "Throttle Oscillation":     {"high": 15, "medium": 5},
        "Acceleration Instability": {"high": 8,  "medium": 2},
    }

    recommendations = []
    seen = set()
    rule_map = {"speed_score": 4, "throttle_score": 1,
                "brake_score": 2, "acceleration_score": 3}

    def _add(prio, cat, msg, detail, rule):
        if msg not in seen:
            seen.add(msg)
            recommendations.append({
                "priority": prio, "category": cat,
                "message":  msg,  "detail":   detail,
                "rule":     rule,
                "subsystem": _map_subsystem(cat),
            })

    def _level_score(score):
        return "high" if score < 50 else ("medium" if score < 70 else "none")

    for key, rule_num in rule_map.items():
        score = stability.get(key, 100)
        level = _level_score(score)
        if level == "none":
            continue
        for prio, cat, msg, detail in SCORE_RECS.get(key, {}).get(level, []):
            _add(prio, cat, msg, f"{detail} (Score: {score:.1f}/100)", f"Rule {rule_num}")

    for etype, count in instability_summary.items():
        if etype == "Total Events":
            continue
        t = EVENT_THRESHOLDS.get(etype, {"high": 10, "medium": 3})
        level = "high" if count >= t["high"] else ("medium" if count >= t["medium"] else "none")
        if level == "none":
            continue
        for prio, cat, msg, detail in EVENT_RECS.get(etype, {}).get(level, []):
            _add(prio, cat, msg, f"{detail} (Events: {count})", "event")

    if not recommendations:
        _add("LOW", "General", "Vehicle setup appears well balanced.",
             "All stability metrics within acceptable ranges. Continue monitoring for "
             "tyre degradation effects and balance shifts.", "none")

    recommendations.sort(key=lambda r: {"HIGH": 0, "MEDIUM": 1, "LOW": 2}.get(r["priority"], 3))
    return recommendations


def _map_subsystem(category: str) -> str:
    mapping = {
        "Aerodynamics":     "floor",
        "Suspension":       "front_suspension",
        "Brakes":           "brakes",
        "Drivetrain":       "rear_tyres",
        "Driver Technique": "diffuser",
        "General":          "diffuser",
    }
    return mapping.get(category, "diffuser")


def _generate_charlotte_analysis(stability: dict, instability: dict,
                                  recommendations: list, driver: str) -> str:
    """
    Generate CHARLOTTE AI engineer-style analysis text.

    FIX #4: All output is strictly third-person, vehicle/setup-focused engineering voice.
    Removed any second-person phrasing ("you had", "you exhibited", etc.).
    Corrected: "The vehicle exhibited a momentary instability event" replaces
    informal driver-addressed language.
    """
    score   = stability.get("overall_score", 0)
    rating  = stability.get("rating", "Unknown")
    total_e = instability.get("summary", {}).get("Total Events", 0)
    recs    = [r for r in recommendations if r["priority"] == "HIGH"]

    lines = [
        f"CHARLOTTE STABILITY REPORT — {driver}",
        "─" * 50,
        "",
        "OVERALL ASSESSMENT",
        f"  Stability Score: {score:.1f}/100  [{rating}]",
        f"  Total Instability Events: {total_e}",
        "",
        "COMPONENT BREAKDOWN",
        f"  Speed Consistency:   {stability.get('speed_score', 0):.1f}/100",
        f"  Throttle Smoothness: {stability.get('throttle_score', 0):.1f}/100",
        f"  Brake Modulation:    {stability.get('brake_score', 0):.1f}/100",
        f"  Acceleration Stab.:  {stability.get('acceleration_score', 0):.1f}/100",
        "",
    ]

    summary = instability.get("summary", {})
    lines.append("INSTABILITY DETECTION")
    for etype, count in summary.items():
        if etype == "Total Events":
            continue
        lines.append(f"  {etype:<30} {count:>4} events")
    lines.append("")

    if recs:
        lines.append("PRIORITY ENGINEERING ACTIONS")
        for i, rec in enumerate(recs[:4], 1):
            lines.append(f"  [{i}] {rec['category'].upper()}")
            lines.append(f"      Issue:  {rec['message']}")
            lines.append(f"      Detail: {rec['detail'][:120]}{'...' if len(rec['detail']) > 120 else ''}")
            lines.append("")

    # FIX #4: Conclusions are strictly engineering/vehicle-focused.
    # Removed: "You had a nervous shake...", any second-person phrasing.
    if score >= 80:
        conclusion = (
            "Vehicle operating within stable parameters. Minor optimisations recommended "
            "for peak performance extraction. Current setup trajectory is acceptable."
        )
    elif score >= 60:
        conclusion = (
            f"Moderate instability detected across {total_e} events. "
            "Setup adjustments required before the next session. "
            "Address highest-priority items listed above."
        )
    else:
        conclusion = (
            f"Significant instability profile — {total_e} events detected across multiple subsystems. "
            "The vehicle exhibited instability events requiring immediate engineering intervention. "
            "Priority: suspension damping and throttle map calibration."
        )

    lines += ["CHARLOTTE ASSESSMENT", f"  {conclusion}", ""]
    return "\n".join(lines)


# ─────────────────────────────────────────────────────────────────
# Worker Thread
# ─────────────────────────────────────────────────────────────────
class AnalysisWorker(QThread):
    finished = pyqtSignal(dict)
    error    = pyqtSignal(str)

    def __init__(self, dfs: dict):
        super().__init__()
        self.dfs = dfs

    def run(self):
        try:
            results = {}
            for driver, df in self.dfs.items():
                stability       = _compute_stability(df)
                instability     = _detect_instability(df)
                recommendations = _generate_recommendations(
                    stability, instability.get("summary", {}))
                charlotte_text  = _generate_charlotte_analysis(
                    stability, instability, recommendations, driver)

                results[driver] = {
                    "stability":       stability,
                    "instability":     instability,
                    "recommendations": recommendations,
                    "charlotte_text":  charlotte_text,
                    "telemetry_df":    df,
                    "driver":          driver,
                }
            self.finished.emit(results)
        except Exception as exc:
            self.error.emit(str(exc))


class AnalysisEngine(QObject):
    analysis_ready = pyqtSignal(dict)
    analysis_error = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._worker = None

    def run(self, dfs: dict):
        if self._worker and self._worker.isRunning():
            self._worker.terminate()
            self._worker.wait(300)

        self._worker = AnalysisWorker(dfs)
        self._worker.finished.connect(self.analysis_ready)
        self._worker.error.connect(self.analysis_error)
        self._worker.start()