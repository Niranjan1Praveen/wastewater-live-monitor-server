"""
tests/conftest.py
------------------
Shared pytest fixtures. Points facility_store and readings_store at
temporary files/dirs so tests never touch the real data/ directory,
and provides a Flask test client.
"""
import os
import sys
import json

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

os.environ.pop("GEMINI_API_KEY", None)  # force template fallback in tests

from storage import facility_store, readings_store


@pytest.fixture()
def tmp_storage(tmp_path, monkeypatch):
    facilities_file = tmp_path / "facilities.json"
    facilities_file.write_text("{}", encoding="utf-8")
    readings_dir = tmp_path / "readings"
    readings_dir.mkdir()

    facility_store.set_facilities_file(str(facilities_file))
    readings_store.set_readings_dir(str(readings_dir))

    yield {"facilities_file": str(facilities_file), "readings_dir": str(readings_dir)}


@pytest.fixture()
def app(tmp_storage):
    import app as app_module
    app_module.app.config.update(TESTING=True)
    yield app_module.app


@pytest.fixture()
def client(app):
    return app.test_client()
