"""
app.py
-------
Flask REST API for the wastewater live monitor backend. Accepts real
sensor readings pushed by the mentor's system (ETP/STP/WTP, generalized
as near-identical systems), stores them append-only, and serves
threshold-violation + Gemini-prescription analysis.

No trained ML models exist yet (no historical data to train on) — this
service is threshold/rule-based, with the LLM prescription layer's
pattern reused from the sibling `server` project.
"""
import os
import logging

from flask import Flask, request, jsonify
from flask_cors import CORS
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from config.thresholds import check_parameter_violations, WASTEWATER_THRESHOLDS
from storage import readings_store, facility_store
from storage.readings_store import VALID_FACILITY_IDS
from middleware.error_handlers import (
    register_error_handlers,
    safe_error_response,
    AppError,
    ValidationError,
    NotFoundError,
)
from agents.llm_agent import LLMAgent

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("wastewater-live-monitor")

app = Flask(__name__)
CORS(app)

limiter = Limiter(get_remote_address, app=app, default_limits=["200 per minute"])

register_error_handlers(app)

_llm_agent = None


def get_llm_agent() -> LLMAgent:
    global _llm_agent
    if _llm_agent is None:
        _llm_agent = LLMAgent()
    return _llm_agent


# Ingestion field schema — single source of truth for /ingest/schema and
# for validating/parsing incoming payloads.
INGEST_FIELDS = [
    {"name": "bod", "unit": "mg/L", "type": "number", "required": False, "description": "Biochemical Oxygen Demand"},
    {"name": "cod", "unit": "mg/L", "type": "number", "required": False, "description": "Chemical Oxygen Demand"},
    {"name": "tss", "unit": "mg/L", "type": "number", "required": False, "description": "Total Suspended Solids"},
    {"name": "tds", "unit": "mg/L", "type": "number", "required": False, "description": "Total Dissolved Solids"},
    {"name": "ph", "unit": "pH", "type": "number", "required": False, "description": "pH value (0-14 scale)"},
    {"name": "oil_grease", "unit": "mg/L", "type": "number", "required": False, "description": "Oil & Grease"},
    {"name": "ammonia", "unit": "mg/L", "type": "number", "required": False, "description": "Ammonia"},
    {"name": "conductivity", "unit": "µS/cm", "type": "number", "required": False, "description": "Electrical conductivity (proposed threshold, not externally verified)"},
    {"name": "temperature", "unit": "°C", "type": "number", "required": False, "description": "Temperature"},
    {"name": "flow_rate_kld", "unit": "KLD (kilolitres per day)", "type": "number", "required": False, "description": "Flow rate; evaluated relative to the facility's registered capacity_kld"},
]

INGEST_FIELD_NAMES = [f["name"] for f in INGEST_FIELDS]


def _normalize_facility_id(facility_id: str) -> str:
    return (facility_id or "").strip().lower()


def _validate_facility_id_or_400(facility_id: str) -> str:
    normalized = _normalize_facility_id(facility_id)
    if normalized not in VALID_FACILITY_IDS:
        raise ValidationError(
            f"Invalid facility id '{facility_id}'. Must be one of: {', '.join(VALID_FACILITY_IDS)}"
        )
    return normalized


@app.route("/health", methods=["GET"])
def health():
    gemini_configured = bool(os.environ.get("GEMINI_API_KEY"))
    return jsonify({
        "status": "ok",
        "service": "wastewater-live-monitor-server",
        "facilities": list(VALID_FACILITY_IDS),
        "gemini_configured": gemini_configured,
    }), 200


@app.route("/facilities/<facility_id>/register", methods=["POST"])
def register_facility(facility_id):
    try:
        normalized = _validate_facility_id_or_400(facility_id)
        body = request.get_json(silent=True) or {}

        capacity_kld = body.get("capacity_kld")
        if capacity_kld is None:
            raise ValidationError("capacity_kld is required")
        try:
            capacity_kld = float(capacity_kld)
        except (TypeError, ValueError):
            raise ValidationError("capacity_kld must be a number")
        if capacity_kld <= 0:
            raise ValidationError("capacity_kld must be a positive number")

        name = body.get("name")
        record = facility_store.register_facility(normalized, capacity_kld, name)
        return jsonify({"facility_id": normalized, **record}), 200
    except AppError as e:
        return safe_error_response(e)
    except Exception as e:
        return safe_error_response(e)


@app.route("/facilities/<facility_id>", methods=["GET"])
def get_facility(facility_id):
    try:
        normalized = _validate_facility_id_or_400(facility_id)
        record = facility_store.get_facility(normalized)
        if record is None:
            raise NotFoundError(f"Facility '{normalized}' is not registered yet")
        return jsonify({"facility_id": normalized, **record}), 200
    except AppError as e:
        return safe_error_response(e)
    except Exception as e:
        return safe_error_response(e)


@app.route("/ingest/schema", methods=["GET"])
def ingest_schema():
    return jsonify({
        "facility_ids": list(VALID_FACILITY_IDS),
        "fields": INGEST_FIELDS,
        "auth": None,
        "endpoint": "POST /ingest/<facility_id>",
        "notes": "Any subset of fields may be sent on each request; sampling cadence is fully flexible. No authentication is required to POST readings.",
    }), 200


@app.route("/ingest/<facility_id>", methods=["POST"])
def ingest(facility_id):
    try:
        normalized = _validate_facility_id_or_400(facility_id)
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            raise ValidationError("Request body must be a JSON object")

        reading = {}
        for field_name in INGEST_FIELD_NAMES:
            if field_name in body and body[field_name] is not None:
                try:
                    reading[field_name] = float(body[field_name])
                except (TypeError, ValueError):
                    raise ValidationError(f"Field '{field_name}' must be a number")

        if not reading:
            raise ValidationError("Request body must include at least one known field")

        stored = readings_store.append_reading(normalized, reading)
        return jsonify({"status": "ok", "facility_id": normalized, "reading": stored}), 201
    except AppError as e:
        return safe_error_response(e)
    except Exception as e:
        return safe_error_response(e)


@app.route("/facilities/<facility_id>/latest", methods=["GET"])
def latest(facility_id):
    try:
        normalized = _validate_facility_id_or_400(facility_id)
        reading = readings_store.get_latest(normalized)
        if reading is None:
            return jsonify({"facility_id": normalized, "reading": None, "message": "No readings yet"}), 200
        return jsonify({"facility_id": normalized, "reading": reading}), 200
    except AppError as e:
        return safe_error_response(e)
    except Exception as e:
        return safe_error_response(e)


@app.route("/facilities/<facility_id>/history", methods=["GET"])
def history(facility_id):
    try:
        normalized = _validate_facility_id_or_400(facility_id)
        limit = request.args.get("limit", default=50, type=int)
        if limit is None or limit <= 0:
            limit = 50
        limit = min(limit, 500)
        readings = readings_store.get_history(normalized, limit)
        return jsonify({"facility_id": normalized, "count": len(readings), "readings": readings}), 200
    except AppError as e:
        return safe_error_response(e)
    except Exception as e:
        return safe_error_response(e)


@app.route("/analyze/<facility_id>", methods=["POST"])
def analyze(facility_id):
    try:
        normalized = _validate_facility_id_or_400(facility_id)
        body = request.get_json(silent=True) or {}
        sample = body.get("sample")
        if not isinstance(sample, dict) or not sample:
            raise ValidationError("Request body must include a non-empty 'sample' object")

        facility_record = facility_store.get_facility(normalized)
        capacity_kld = facility_record.get("capacity_kld") if facility_record else None

        violations = check_parameter_violations(sample, capacity_kld=capacity_kld)

        analysis_result = {
            "facility_id": normalized,
            "raw_data": sample,
            "violations": violations,
        }

        llm_response = get_llm_agent().generate_insights(analysis_result, facility_id=normalized)
        insights = get_llm_agent().to_json(llm_response)

        return jsonify({
            "facility_id": normalized,
            "sample": sample,
            "capacity_kld": capacity_kld,
            "violations": violations,
            "violation_count": len(violations),
            "insights": insights,
        }), 200
    except AppError as e:
        return safe_error_response(e)
    except Exception as e:
        return safe_error_response(e)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5051))
    app.run(host="0.0.0.0", port=port, debug=os.environ.get("FLASK_DEBUG", "false").lower() == "true")
