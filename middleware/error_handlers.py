"""
middleware/error_handlers.py
-----------------------------
Typed-exception taxonomy plus a sanitizing helper for all routes. Every
route on this API, including /ingest/<id>, is anonymous-reachable — no
authentication is required to push readings.

Usage:
    from middleware.error_handlers import register_error_handlers, safe_error_response, AppError, ValidationError
    register_error_handlers(app)   # global safety net for uncaught exceptions
    ...
    except Exception as e:
        return safe_error_response(e)

IMPORTANT: safe_error_response() checks isinstance(e, HTTPException) BEFORE
falling back to a generic 500. This preserves real HTTPException status
codes (e.g. a 400 BadRequest from request.get_json() on malformed input)
rather than flattening every error to 500 — this was a bug found and fixed
in the sibling `server` project, and is replicated correctly here.
"""
import os
import logging

from flask import jsonify
from werkzeug.exceptions import HTTPException

logger = logging.getLogger("wastewater-live-monitor")


class AppError(Exception):
    """Base class for typed application errors with an HTTP status code."""
    status_code = 500

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class ValidationError(AppError):
    """Malformed or missing request input."""
    status_code = 400


class NotFoundError(AppError):
    """Requested resource (e.g. facility) does not exist."""
    status_code = 404


class UpstreamAPIError(AppError):
    """A call to an external service (e.g. Gemini) failed."""
    status_code = 502


def _debug_enabled() -> bool:
    return os.environ.get("FLASK_DEBUG", "false").lower() == "true"


def safe_error_response(e: Exception, status: int = 500):
    """
    Log the full exception server-side, but only echo the raw message to
    the client when FLASK_DEBUG is enabled — otherwise return a generic
    message so internals (file paths, stack traces, library errors)
    aren't exposed to callers.

    HTTPException instances already carry a correct, client-safe status
    code and message — those are passed through as-is rather than being
    flattened to a generic 500.
    """
    logger.error("Unhandled error: %s", e, exc_info=True)
    if isinstance(e, AppError):
        return jsonify({"error": e.message}), e.status_code
    if isinstance(e, HTTPException):
        return jsonify({"error": e.description}), e.code
    if _debug_enabled():
        return jsonify({"error": str(e)}), status
    return jsonify({"error": "An internal error occurred."}), status


def register_error_handlers(app):
    """Global safety net for any exception that escapes a route's own
    try/except (e.g. raised before the try block, or in middleware)."""

    @app.errorhandler(AppError)
    def _handle_app_error(e: AppError):
        logger.warning("%s: %s", type(e).__name__, e.message)
        return jsonify({"error": e.message}), e.status_code

    @app.errorhandler(HTTPException)
    def _handle_http_exception(e: HTTPException):
        # Let Flask/Werkzeug's own well-formed HTTP errors (404, 405, ...)
        # pass through unchanged — only non-HTTP exceptions need sanitizing.
        return e

    @app.errorhandler(Exception)
    def _handle_uncaught(e: Exception):
        return safe_error_response(e)
