import json

from werkzeug.exceptions import HTTPException, NotFound, BadRequest

from middleware.error_handlers import (
    AppError,
    ValidationError,
    NotFoundError,
    safe_error_response,
)


def test_app_error_status_code_preserved(app):
    with app.test_request_context():
        resp, status = safe_error_response(ValidationError("bad input"))
        assert status == 400
        assert json.loads(resp.get_data())["error"] == "bad input"


def test_not_found_error_status_code_preserved(app):
    with app.test_request_context():
        resp, status = safe_error_response(NotFoundError("missing"))
        assert status == 404


def test_http_exception_status_code_preserved_not_flattened_to_500(app):
    """This is the specific bug fixed in the sibling `server` project: a
    real HTTPException (e.g. Werkzeug's own 404) must keep its real status
    code and description, not be flattened to a generic 500."""
    with app.test_request_context():
        exc = NotFound("no such resource")
        resp, status = safe_error_response(exc)
        assert status == 404
        assert json.loads(resp.get_data())["error"] == "no such resource"


def test_bad_request_http_exception_preserved(app):
    with app.test_request_context():
        exc = BadRequest("malformed json")
        resp, status = safe_error_response(exc)
        assert status == 400


def test_generic_exception_falls_back_to_500_generic_message(app):
    with app.test_request_context():
        resp, status = safe_error_response(RuntimeError("some internal detail"))
        assert status == 500
        body = json.loads(resp.get_data())
        assert body["error"] == "An internal error occurred."
        assert "some internal detail" not in body["error"]


def test_generic_exception_debug_mode_echoes_message(app, monkeypatch):
    monkeypatch.setenv("FLASK_DEBUG", "true")
    with app.test_request_context():
        resp, status = safe_error_response(RuntimeError("some internal detail"))
        body = json.loads(resp.get_data())
        assert "some internal detail" in body["error"]
    monkeypatch.setenv("FLASK_DEBUG", "false")


def test_invalid_facility_id_returns_400_not_500(client):
    resp = client.get("/facilities/bogus")
    assert resp.status_code == 400


def test_unregistered_facility_returns_404_not_500(client):
    resp = client.get("/facilities/stp")
    assert resp.status_code == 404
