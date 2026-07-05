"""
storage/readings_store.py
--------------------------
Append-only JSON-Lines persistence for sensor readings, one file per
facility (etp/stp/wtp), plus an in-memory `_latest` cache dict for a
fast-path read on GET /facilities/<id>/latest.

Chosen over SQLite deliberately: 3 files, low volume, no schema/migration
ceremony needed at this stage of the project.
"""
import json
import os
import threading
from datetime import datetime, timezone

VALID_FACILITY_IDS = ("etp", "stp", "wtp")

# Directory holding one <facility>.jsonl file per facility. Overridable
# (e.g. by tests) via set_readings_dir().
_READINGS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "readings")

_lock = threading.Lock()
_latest = {}  # facility_id -> reading dict (most recent)


def set_readings_dir(path: str):
    """Override the readings directory (used by tests to point at a tmp dir)."""
    global _READINGS_DIR
    _READINGS_DIR = path
    os.makedirs(_READINGS_DIR, exist_ok=True)
    _latest.clear()


def _file_path(facility_id: str) -> str:
    return os.path.join(_READINGS_DIR, f"{facility_id}.jsonl")


def is_valid_facility(facility_id: str) -> bool:
    return facility_id in VALID_FACILITY_IDS


def append_reading(facility_id: str, reading: dict) -> dict:
    """Append a reading to the facility's JSONL file and update the in-memory
    latest cache. `reading` should already contain a `timestamp` key; one is
    added here if missing."""
    if "timestamp" not in reading:
        reading["timestamp"] = datetime.now(timezone.utc).isoformat()

    os.makedirs(_READINGS_DIR, exist_ok=True)
    path = _file_path(facility_id)

    with _lock:
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(reading) + "\n")
        _latest[facility_id] = reading

    return reading


def get_latest(facility_id: str):
    """Return the latest reading for a facility, checking the in-memory
    cache first, falling back to reading the last line of the JSONL file
    (e.g. after a process restart)."""
    with _lock:
        if facility_id in _latest:
            return _latest[facility_id]

    path = _file_path(facility_id)
    if not os.path.exists(path):
        return None

    last_line = None
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                last_line = line

    if last_line is None:
        return None

    reading = json.loads(last_line)
    with _lock:
        _latest[facility_id] = reading
    return reading


def get_history(facility_id: str, limit: int = 50):
    """Return up to `limit` most recent readings, newest last (chronological order)."""
    path = _file_path(facility_id)
    if not os.path.exists(path):
        return []

    lines = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                lines.append(line)

    tail = lines[-limit:] if limit > 0 else []
    return [json.loads(line) for line in tail]
