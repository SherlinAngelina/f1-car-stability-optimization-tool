"""
core/telemetry_adapter.py
-------------------------
TelemetryAdapter — FastF1 data acquisition layer for CHARLOTTE.

Responsibilities:
  - Load FastF1 sessions asynchronously via QThread
  - Normalise telemetry to standard DataFrame columns
  - Emit results/errors back to AppStateManager
  - Handle all FastF1 errors gracefully (no crash)
"""

import os
import numpy as np
import pandas as pd
import fastf1

from PyQt6.QtCore import QThread, pyqtSignal, QObject

# ── FastF1 cache (project root /cache) ───────────────────────────
_CACHE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))), "cache")
os.makedirs(_CACHE_DIR, exist_ok=True)
try:
    fastf1.Cache.enable_cache(_CACHE_DIR)
except Exception:
    pass  # cache already enabled or unavailable


# ─────────────────────────────────────────────────────────────────
# 2024 F1 calendar
# ─────────────────────────────────────────────────────────────────
RACES_2024 = [
    {"round": 1,  "name": "Bahrain Grand Prix",         "circuit": "Bahrain International Circuit",  "country": "Bahrain"},
    {"round": 2,  "name": "Saudi Arabian Grand Prix",   "circuit": "Jeddah Corniche Circuit",         "country": "Saudi Arabia"},
    {"round": 3,  "name": "Australian Grand Prix",      "circuit": "Albert Park Circuit",             "country": "Australia"},
    {"round": 4,  "name": "Japanese Grand Prix",        "circuit": "Suzuka International Racing Course","country": "Japan"},
    {"round": 5,  "name": "Chinese Grand Prix",         "circuit": "Shanghai International Circuit",  "country": "China"},
    {"round": 6,  "name": "Miami Grand Prix",           "circuit": "Miami International Autodrome",   "country": "USA"},
    {"round": 7,  "name": "Emilia Romagna Grand Prix",  "circuit": "Autodromo Enzo e Dino Ferrari",   "country": "Italy"},
    {"round": 8,  "name": "Monaco Grand Prix",          "circuit": "Circuit de Monaco",               "country": "Monaco"},
    {"round": 9,  "name": "Canadian Grand Prix",        "circuit": "Circuit Gilles Villeneuve",       "country": "Canada"},
    {"round": 10, "name": "Spanish Grand Prix",         "circuit": "Circuit de Barcelona-Catalunya",  "country": "Spain"},
    {"round": 11, "name": "Austrian Grand Prix",        "circuit": "Red Bull Ring",                   "country": "Austria"},
    {"round": 12, "name": "British Grand Prix",         "circuit": "Silverstone Circuit",             "country": "UK"},
    {"round": 13, "name": "Hungarian Grand Prix",       "circuit": "Hungaroring",                     "country": "Hungary"},
    {"round": 14, "name": "Belgian Grand Prix",         "circuit": "Circuit de Spa-Francorchamps",    "country": "Belgium"},
    {"round": 15, "name": "Dutch Grand Prix",           "circuit": "Circuit Zandvoort",               "country": "Netherlands"},
    {"round": 16, "name": "Italian Grand Prix",         "circuit": "Autodromo Nazionale Monza",       "country": "Italy"},
    {"round": 17, "name": "Azerbaijan Grand Prix",      "circuit": "Baku City Circuit",               "country": "Azerbaijan"},
    {"round": 18, "name": "Singapore Grand Prix",       "circuit": "Marina Bay Street Circuit",       "country": "Singapore"},
    {"round": 19, "name": "United States Grand Prix",   "circuit": "Circuit of the Americas",         "country": "USA"},
    {"round": 20, "name": "Mexico City Grand Prix",     "circuit": "Autodromo Hermanos Rodriguez",    "country": "Mexico"},
    {"round": 21, "name": "Sao Paulo Grand Prix",       "circuit": "Autodromo Jose Carlos Pace",      "country": "Brazil"},
    {"round": 22, "name": "Las Vegas Grand Prix",       "circuit": "Las Vegas Strip Circuit",         "country": "USA"},
    {"round": 23, "name": "Qatar Grand Prix",           "circuit": "Losail International Circuit",    "country": "Qatar"},
    {"round": 24, "name": "Abu Dhabi Grand Prix",       "circuit": "Yas Marina Circuit",              "country": "UAE"},
]

# 2024 F1 Grid
DRIVERS_2024 = {
    "VER": {"name": "Max Verstappen",     "team": "Red Bull Racing",   "number": 1},
    "PER": {"name": "Sergio Perez",       "team": "Red Bull Racing",   "number": 11},
    "HAM": {"name": "Lewis Hamilton",     "team": "Mercedes",          "number": 44},
    "RUS": {"name": "George Russell",     "team": "Mercedes",          "number": 63},
    "LEC": {"name": "Charles Leclerc",    "team": "Ferrari",           "number": 16},
    "SAI": {"name": "Carlos Sainz",       "team": "Ferrari",           "number": 55},
    "NOR": {"name": "Lando Norris",       "team": "McLaren",           "number": 4},
    "PIA": {"name": "Oscar Piastri",      "team": "McLaren",           "number": 81},
    "ALO": {"name": "Fernando Alonso",    "team": "Aston Martin",      "number": 14},
    "STR": {"name": "Lance Stroll",       "team": "Aston Martin",      "number": 18},
    "GAS": {"name": "Pierre Gasly",       "team": "Alpine",            "number": 10},
    "OCO": {"name": "Esteban Ocon",       "team": "Alpine",            "number": 31},
    "ALB": {"name": "Alexander Albon",    "team": "Williams",          "number": 23},
    "SAR": {"name": "Logan Sargeant",     "team": "Williams",          "number": 2},
    "BOT": {"name": "Valtteri Bottas",    "team": "Kick Sauber",       "number": 77},
    "ZHO": {"name": "Zhou Guanyu",        "team": "Kick Sauber",       "number": 24},
    "MAG": {"name": "Kevin Magnussen",    "team": "Haas",              "number": 20},
    "HUL": {"name": "Nico Hulkenberg",    "team": "Haas",              "number": 27},
    "TSU": {"name": "Yuki Tsunoda",       "team": "RB",                "number": 22},
    "RIC": {"name": "Daniel Ricciardo",   "team": "RB",                "number": 3},
    "LAW": {"name": "Liam Lawson",        "team": "RB",                "number": 40},
    "COL": {"name": "Franco Colapinto",   "team": "Williams",          "number": 43},
}

SESSIONS = {
    "R":   "Race",
    "Q":   "Qualifying",
    "FP1": "Free Practice 1",
    "FP2": "Free Practice 2",
    "FP3": "Free Practice 3",
    "S":   "Sprint",
}


# ─────────────────────────────────────────────────────────────────
# Worker Thread
# ─────────────────────────────────────────────────────────────────
class TelemetryWorker(QThread):
    """
    Background thread that loads FastF1 data and emits results.
    Never crashes the main thread.
    """

    finished  = pyqtSignal(object, object)   # (telemetry_df, session)
    error     = pyqtSignal(str)

    def __init__(self, year: int, race: str, session_type: str, driver_a: str, driver_b: str):
        super().__init__()
        self.year         = year
        self.race         = race
        self.session_type = session_type
        self.driver_a     = driver_a
        self.driver_b     = driver_b

    def run(self):
        try:
            session = fastf1.get_session(self.year, self.race, self.session_type)
            session.load(telemetry=True, laps=True, weather=False)

            result_dfs = {}
            for drv in [self.driver_a, self.driver_b]:
                if not drv:
                    continue
                laps = session.laps.pick_drivers(drv)
                if laps.empty:
                    continue
                fastest = laps.pick_fastest()
                tel = fastest.get_telemetry()
                if tel is None or tel.empty:
                    continue
                df = _normalise_telemetry(tel, drv)
                result_dfs[drv] = df

            if not result_dfs:
                self.error.emit("Telemetry unavailable for selected drivers.")
                return

            self.finished.emit(result_dfs, session)

        except Exception as exc:
            self.error.emit(str(exc))


# ─────────────────────────────────────────────────────────────────
# Telemetry Normalisation
# ─────────────────────────────────────────────────────────────────
def _normalise_telemetry(tel, driver: str) -> pd.DataFrame:
    """
    Normalise raw FastF1 telemetry to standard columns.
    Returns a clean DataFrame ready for analysis modules.
    """
    cols = ["Time", "Speed", "Throttle", "Brake", "RPM", "nGear", "Distance", "DRS", "X", "Y", "Z"]
    available = [c for c in cols if c in tel.columns]
    df = tel[available].copy()

    # Time → seconds
    if "Time" in df.columns:
        try:
            df["TimeSeconds"] = df["Time"].dt.total_seconds()
        except Exception:
            df["TimeSeconds"] = range(len(df))

    # Numeric coercion
    for col in ["Speed", "Throttle", "RPM", "nGear", "Distance"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    # Brake to float 0/1
    if "Brake" in df.columns:
        df["Brake"] = df["Brake"].astype(float)

    # Longitudinal acceleration (m/s²) derived from speed
    if "Speed" in df.columns and "TimeSeconds" in df.columns:
        speed_ms = df["Speed"].values / 3.6
        time_s   = df["TimeSeconds"].values
        df["Acceleration"] = np.gradient(speed_ms, time_s)

    df.dropna(subset=["Speed"], inplace=True)
    df.reset_index(drop=True, inplace=True)
    df["Driver"] = driver
    return df


# ─────────────────────────────────────────────────────────────────
# TelemetryAdapter (manages workers, caches)
# ─────────────────────────────────────────────────────────────────
class TelemetryAdapter(QObject):
    """
    Manages telemetry loading workers and interfaces with AppStateManager.
    """
    loading_started = pyqtSignal()
    loading_done    = pyqtSignal(dict, object)   # (df_dict, session)
    loading_error   = pyqtSignal(str)

    def __init__(self, state_manager, parent=None):
        super().__init__(parent)
        self.state = state_manager
        self._worker: TelemetryWorker | None = None

    def load(self, year: int, race: str, session_type: str, driver_a: str, driver_b: str):
        """Launch a background worker to load telemetry."""
        cache_key = (year, race, session_type, driver_a, driver_b)
        cached = self.state.get_cached_telemetry(cache_key)
        if cached is not None:
            self.loading_done.emit(cached, self.state.session_object)
            return

        # Cancel previous worker
        if self._worker and self._worker.isRunning():
            self._worker.terminate()
            self._worker.wait(500)

        self._worker = TelemetryWorker(year, race, session_type, driver_a, driver_b)
        self._worker.finished.connect(
            lambda dfs, sess: self._on_done(dfs, sess, cache_key))
        self._worker.error.connect(self._on_error)
        self.loading_started.emit()
        self._worker.start()

    def _on_done(self, dfs: dict, session, cache_key):
        self.state._telemetry_cache[cache_key] = dfs
        for drv, df in dfs.items():
            self.state.set_telemetry(df, None) # Or we can modify set_telemetry
        self.state.set_session_object(session)
        self.loading_done.emit(dfs, session)

    def _on_error(self, msg: str):
        self.loading_error.emit(msg)
