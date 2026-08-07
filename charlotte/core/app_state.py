"""
core/app_state.py
-----------------
AppStateManager — Central state container for CHARLOTTE.

ALL UI components read from this manager.
Updates flow: User action → AppStateManager.update → signal emitted → all UI refresh.
NO direct cross-widget communication allowed.
"""

from PyQt6.QtCore import QObject, pyqtSignal


class AppStateManager(QObject):
    """
    Central state manager for CHARLOTTE.
    Emits typed signals so every UI component can react
    to any state change without direct coupling.
    """

    # ── Signals ──────────────────────────────────────────────────
    season_changed      = pyqtSignal(int)
    race_changed        = pyqtSignal(str)
    session_changed     = pyqtSignal(str)
    driver_changed      = pyqtSignal(str)
    telemetry_ready     = pyqtSignal(object)   # pandas DataFrame
    analysis_ready      = pyqtSignal(dict)     # full analysis result dict
    loading_changed     = pyqtSignal(bool)     # True = loading in progress
    error_occurred      = pyqtSignal(str)      # error message string

    def __init__(self, parent=None):
        super().__init__(parent)

        # ── Default state ─────────────────────────────────────────
        self._selected_season   : int        = 2024
        self._selected_race     : str        = ""
        self._selected_session  : str        = "R"
        self._selected_driver_a : str        = "VER"
        self._selected_driver_b : str        = "HAM"
        self._telemetry_cache   : dict       = {}   # key: (season, race, session, driver)
        
        # Dual state dicts
        self._analysis_data     : dict       = {}   # key: driver_code, value: analysis_dict
        self._session_object    = None       # fastf1 Session
        self._is_loading        : bool       = False
        self._last_error        : str        = ""

    # ── Properties ────────────────────────────────────────────────

    @property
    def selected_season(self) -> int:
        return self._selected_season

    @property
    def selected_race(self) -> str:
        return self._selected_race

    @property
    def selected_session(self) -> str:
        return self._selected_session

    @property
    def selected_driver_a(self) -> str:
        return self._selected_driver_a

    @property
    def selected_driver_b(self) -> str:
        return self._selected_driver_b

    @property
    def telemetry_cache(self) -> dict:
        return self._telemetry_cache

    def get_analysis_for(self, driver_code: str) -> dict | None:
        return self._analysis_data.get(driver_code)

    @property
    def session_object(self):
        return self._session_object

    @property
    def is_loading(self) -> bool:
        return self._is_loading

    @property
    def last_error(self) -> str:
        return self._last_error

    # ── Setters / Update methods ──────────────────────────────────

    def set_season(self, year: int):
        if self._selected_season != year:
            self._selected_season = year
            self.season_changed.emit(year)

    def set_race(self, race: str):
        if self._selected_race != race:
            self._selected_race = race
            self.race_changed.emit(race)

    def set_session(self, session: str):
        if self._selected_session != session:
            self._selected_session = session
            self.session_changed.emit(session)

    def set_driver_a(self, driver: str):
        if self._selected_driver_a != driver:
            self._selected_driver_a = driver
            self.driver_changed.emit(driver)

    def set_driver_b(self, driver: str):
        if self._selected_driver_b != driver:
            self._selected_driver_b = driver
            self.driver_changed.emit(driver)

    def set_loading(self, loading: bool):
        self._is_loading = loading
        self.loading_changed.emit(loading)

    def set_error(self, msg: str):
        self._last_error = msg
        self.error_occurred.emit(msg)

    def set_telemetry(self, df, cache_key: tuple = None):
        """Store telemetry and optionally cache it."""
        if cache_key:
            self._telemetry_cache[cache_key] = df
        self.telemetry_ready.emit(df)

    def set_analysis(self, driver: str, result: dict):
        """Store complete analysis result for a driver and emit signal."""
        self._analysis_data[driver] = result
        self.analysis_ready.emit(result)

    def set_session_object(self, session):
        self._session_object = session

    def get_cached_telemetry(self, cache_key: tuple):
        return self._telemetry_cache.get(cache_key)

    def clear_analysis(self):
        self._analysis_data       = {}
        self._session_object      = None

    def has_analysis(self, driver: str) -> bool:
        return driver in self._analysis_data
