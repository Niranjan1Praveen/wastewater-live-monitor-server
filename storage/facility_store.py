"""
storage/facility_store.py
---------------------------
Single JSON file (data/facilities.json) storing per-facility config:
capacity_kld (required for flow-rate-relative violation logic) and an
optional display name. Registration is idempotent — re-posting updates
the existing record rather than erroring.
"""
import json
import os
import threading

_FACILITIES_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "facilities.json")

_lock = threading.Lock()


def set_facilities_file(path: str):
    """Override the facilities.json path (used by tests to point at a tmp file)."""
    global _FACILITIES_FILE
    _FACILITIES_FILE = path
    if not os.path.exists(_FACILITIES_FILE):
        os.makedirs(os.path.dirname(_FACILITIES_FILE), exist_ok=True)
        with open(_FACILITIES_FILE, "w", encoding="utf-8") as f:
            json.dump({}, f)


def _read_all() -> dict:
    if not os.path.exists(_FACILITIES_FILE):
        return {}
    with open(_FACILITIES_FILE, "r", encoding="utf-8") as f:
        content = f.read().strip()
        if not content:
            return {}
        return json.loads(content)


def _write_all(data: dict):
    os.makedirs(os.path.dirname(_FACILITIES_FILE), exist_ok=True)
    with open(_FACILITIES_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def register_facility(facility_id: str, capacity_kld: float, name: str = None) -> dict:
    with _lock:
        data = _read_all()
        record = data.get(facility_id, {})
        record["capacity_kld"] = capacity_kld
        if name:
            record["name"] = name
        elif "name" not in record:
            record["name"] = facility_id.upper()
        data[facility_id] = record
        _write_all(data)
        return record


def get_facility(facility_id: str):
    with _lock:
        data = _read_all()
        return data.get(facility_id)
