"""Persistent measurement cache for library analysis."""

from __future__ import annotations

import json
import logging
import sqlite3
import threading
import time
from pathlib import Path

from analysis import (
    BASS_TREATMENT_LOW_END_EQ,
    CSV_FIELDNAMES,
    DEFAULT_OUTPUT_FORMAT_MODE,
    TrackRow,
    clamp_low_end_eq_shelf_hz,
    normalize_bass_treatment,
    normalize_output_format_mode,
    normalized_path,
    processed_output_path,
    script_folder,
)

ANALYSIS_CACHE_VERSION = 1
ANALYSIS_CACHE_DIR_NAME = "data"
ANALYSIS_CACHE_FILE_NAME = "dropgain_analysis_cache.sqlite"
SCHEMA_VERSION = 1
MANUAL_CHECK_WARNING = (
    "true peak measurement failed; manual check recommended before boosting"
)

MEASUREMENT_FIELDS: tuple[str, ...] = (
    "duration_sec",
    "original_sample_rate",
    "channels",
    "audio_codec",
    "audio_sample_fmt",
    "original_bit_depth",
    "original_bit_rate",
    "file_size_mb",
    "integrated_lufs",
    "loudest_section_lufs",
    "loudest_section_start_sec",
    "loudest_section_end_sec",
    "sample_peak_dbfs",
    "true_peak_dbtp",
    "section_true_peak_dbtp",
    "peak_headroom_to_0_db",
    "bass_strength_db",
    "low_end_eq_db",
    "true_peak_unreliable",
)

_REQUIRED_MEASUREMENTS = (
    "integrated_lufs",
    "loudest_section_lufs",
    "sample_peak_dbfs",
    "true_peak_dbtp",
)
_REQUIRED_SOURCE_INFO = ("sample_rate", "channels", "duration")


def default_analysis_cache_path() -> str:
    """Return the analysis cache path under the app-local data folder."""
    return str(script_folder() / ANALYSIS_CACHE_DIR_NAME / ANALYSIS_CACHE_FILE_NAME)


def analysis_measurement_key(
    *,
    window_seconds: float,
    hop_seconds: float,
    bass_treatment: str,
    low_end_eq_max_db: float,
    low_end_eq_shelf_hz: float,
    bass_penalty_start_db: float,
    bass_penalty_full_db: float,
) -> str:
    """Return a stable key for settings that change stored measurements."""
    treatment = normalize_bass_treatment(bass_treatment)
    payload: dict[str, object] = {
        "v": ANALYSIS_CACHE_VERSION,
        "window_seconds": round(float(window_seconds), 4),
        "hop_seconds": round(float(hop_seconds), 4),
        "bass_treatment": treatment,
    }
    if treatment == BASS_TREATMENT_LOW_END_EQ:
        payload["low_end_eq_max_db"] = round(float(low_end_eq_max_db), 4)
        payload["low_end_eq_shelf_hz"] = round(float(clamp_low_end_eq_shelf_hz(low_end_eq_shelf_hz)), 0)
        payload["bass_penalty_start_db"] = round(float(bass_penalty_start_db), 4)
        payload["bass_penalty_full_db"] = round(float(bass_penalty_full_db), 4)
    return json.dumps(payload, sort_keys=True, separators=(",", ":"))


def strip_manual_check_warning(warnings: object) -> str:
    """Remove the decision-dependent manual-check warning from stored text."""
    text = str(warnings or "").strip()
    if not text:
        return ""
    kept = [
        part.strip()
        for part in text.split(";")
        if part.strip() and part.strip() != MANUAL_CHECK_WARNING
    ]
    return "; ".join(kept)


def _serialize_curve(value: object) -> list[list[float]]:
    if not isinstance(value, (list, tuple)):
        return []
    curve: list[list[float]] = []
    for item in value:
        if not isinstance(item, (list, tuple)) or len(item) < 3:
            continue
        try:
            curve.append([float(item[0]), float(item[1]), float(item[2])])
        except (TypeError, ValueError):
            continue
    return curve


def payload_from_analysis(
    row: TrackRow,
    source_info: dict[str, object],
) -> dict[str, object] | None:
    """Build a cache payload from a successful analysis row, or None if incomplete."""
    measurements = {field: row.get(field, "") for field in MEASUREMENT_FIELDS}  # type: ignore[arg-type]
    payload = {
        "source_info": dict(source_info),
        "measurements": measurements,
        "warnings": strip_manual_check_warning(row.get("warnings", "")),
        "loudness_window_curve": _serialize_curve(row.get("loudness_window_curve")),  # type: ignore[arg-type]
        "loudness_scan_window_seconds": row.get("loudness_scan_window_seconds", ""),  # type: ignore[arg-type]
        "loudness_scan_hop_seconds": row.get("loudness_scan_hop_seconds", ""),  # type: ignore[arg-type]
    }
    if not payload_is_complete(payload):
        return None
    return payload


def payload_is_complete(payload: object) -> bool:
    """Return True when a payload has the measurements needed to rebuild a row."""
    if not isinstance(payload, dict):
        return False
    source_info = payload.get("source_info")
    measurements = payload.get("measurements")
    if not isinstance(source_info, dict) or not isinstance(measurements, dict):
        return False
    if any(key not in source_info for key in _REQUIRED_SOURCE_INFO):
        return False
    if any(measurements.get(key) in (None, "") for key in _REQUIRED_MEASUREMENTS):
        return False
    return isinstance(payload.get("loudness_window_curve"), list)


def row_from_cached_payload(
    path: str,
    payload: dict[str, object],
    *,
    source_folder_name: str = "",
    output_format_mode: object = DEFAULT_OUTPUT_FORMAT_MODE,
    include_source_format: bool = True,
    output_root: str | None = None,
    source_root: str | None = None,
    output_path: str | None = None,
) -> TrackRow:
    """Rebuild a measurement row from a cache payload for the current run."""
    if not payload_is_complete(payload):
        raise ValueError("incomplete analysis cache payload")

    measurements = payload["measurements"]
    assert isinstance(measurements, dict)
    source_path = Path(path)
    mode = normalize_output_format_mode(output_format_mode)
    row: dict[str, object] = {field: "" for field in CSV_FIELDNAMES}
    row.update(measurements)
    row.update(
        {
            "path": path,
            "output_path": output_path
            or processed_output_path(
                path,
                output_root=output_root,
                source_root=source_root,
                output_format_mode=mode,
                include_source_format=include_source_format,
            ),
            "filename": source_path.name,
            "source_folder_name": source_folder_name,
            "extension": source_path.suffix.lower(),
            "output_format_mode": mode,
            "warnings": strip_manual_check_warning(payload.get("warnings", "")),
            "loudness_window_curve": _serialize_curve(payload.get("loudness_window_curve")),
            "loudness_scan_window_seconds": payload.get("loudness_scan_window_seconds", ""),
            "loudness_scan_hop_seconds": payload.get("loudness_scan_hop_seconds", ""),
        }
    )
    return row  # type: ignore[return-value]


class AnalysisCache:
    """SQLite cache of per-file analysis measurements."""

    def __init__(self, path: str, logger: logging.Logger) -> None:
        self.path = path
        self._logger = logger
        self._conn: sqlite3.Connection | None = None
        self._lock = threading.Lock()
        self.enabled = False

    @classmethod
    def open(cls, path: str, logger: logging.Logger) -> AnalysisCache:
        cache = cls(path, logger)
        try:
            cache._connect()
        except Exception as exc:
            logger.warning("Analysis cache unavailable (%s): %s", path, exc)
            cache.close()
        return cache

    def _connect(self) -> None:
        parent = Path(self.path).parent
        if str(parent):
            parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.path, check_same_thread=False, timeout=30.0)
        try:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=NORMAL")
            self._ensure_schema(conn)
            conn.commit()
        except Exception:
            conn.close()
            raise
        self._conn = conn
        self.enabled = True

    def _ensure_schema(self, conn: sqlite3.Connection) -> None:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS cache_meta (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
            """
        )
        row = conn.execute(
            "SELECT value FROM cache_meta WHERE key = 'schema_version'"
        ).fetchone()
        if row is not None and str(row[0]) != str(SCHEMA_VERSION):
            self._logger.warning(
                "Analysis cache schema mismatch in %s; rebuilding cache.",
                self.path,
            )
            conn.execute("DROP TABLE IF EXISTS analysis_cache")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS analysis_cache (
                path TEXT NOT NULL,
                analysis_key TEXT NOT NULL,
                source_size INTEGER NOT NULL,
                source_mtime_ns INTEGER NOT NULL,
                payload_json TEXT NOT NULL,
                updated_at REAL NOT NULL,
                PRIMARY KEY (path, analysis_key)
            )
            """
        )
        conn.execute(
            """
            INSERT INTO cache_meta(key, value) VALUES ('schema_version', ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value
            """,
            (str(SCHEMA_VERSION),),
        )

    def lookup(
        self,
        path: str,
        analysis_key: str,
        source_size: int,
        source_mtime_ns: int,
    ) -> dict[str, object] | None:
        if not self.enabled or self._conn is None:
            return None
        try:
            with self._lock:
                row = self._conn.execute(
                    """
                    SELECT source_size, source_mtime_ns, payload_json
                    FROM analysis_cache
                    WHERE path = ? AND analysis_key = ?
                    """,
                    (normalized_path(path), analysis_key),
                ).fetchone()
        except Exception as exc:
            self._logger.warning("Analysis cache lookup failed for %s: %s", path, exc)
            return None
        if row is None:
            return None
        cached_size, cached_mtime_ns, payload_json = row
        if int(cached_size) != int(source_size) or int(cached_mtime_ns) != int(source_mtime_ns):
            return None
        try:
            payload = json.loads(payload_json)
        except (TypeError, json.JSONDecodeError):
            return None
        if not payload_is_complete(payload):
            return None
        return payload

    def store(
        self,
        path: str,
        analysis_key: str,
        source_size: int,
        source_mtime_ns: int,
        row: TrackRow,
        source_info: dict[str, object],
    ) -> None:
        if not self.enabled or self._conn is None:
            return
        payload = payload_from_analysis(row, source_info)
        if payload is None:
            return
        try:
            payload_json = json.dumps(payload, ensure_ascii=False)
            with self._lock:
                self._conn.execute(
                    """
                    INSERT INTO analysis_cache (
                        path, analysis_key, source_size, source_mtime_ns, payload_json, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(path, analysis_key) DO UPDATE SET
                        source_size = excluded.source_size,
                        source_mtime_ns = excluded.source_mtime_ns,
                        payload_json = excluded.payload_json,
                        updated_at = excluded.updated_at
                    """,
                    (
                        normalized_path(path),
                        analysis_key,
                        int(source_size),
                        int(source_mtime_ns),
                        payload_json,
                        time.time(),
                    ),
                )
                self._conn.commit()
        except Exception as exc:
            self._logger.warning("Analysis cache write failed for %s: %s", path, exc)

    def close(self) -> None:
        conn = self._conn
        self._conn = None
        self.enabled = False
        if conn is None:
            return
        try:
            conn.close()
        except Exception:
            pass
