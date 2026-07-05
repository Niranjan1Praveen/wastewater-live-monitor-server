def test_ingest_schema_public(client):
    resp = client.get("/ingest/schema")
    assert resp.status_code == 200
    data = resp.get_json()
    assert "fields" in data
    field_names = [f["name"] for f in data["fields"]]
    assert "bod" in field_names
    assert "flow_rate_kld" in field_names
    assert data["auth"] is None


def test_ingest_invalid_facility_id(client):
    resp = client.post("/ingest/bogus", json={"bod": 40})
    assert resp.status_code == 400


def test_ingest_success(client):
    resp = client.post("/ingest/etp", json={"bod": 40, "ph": 7.2})
    assert resp.status_code == 201
    data = resp.get_json()
    assert data["status"] == "ok"
    assert data["reading"]["bod"] == 40
    assert data["reading"]["ph"] == 7.2
    assert "timestamp" in data["reading"]


def test_ingest_empty_body_rejected(client):
    resp = client.post("/ingest/etp", json={})
    assert resp.status_code == 400


def test_ingest_non_numeric_field_rejected(client):
    resp = client.post("/ingest/etp", json={"bod": "not-a-number"})
    assert resp.status_code == 400


def test_ingest_unknown_fields_ignored(client):
    resp = client.post("/ingest/etp", json={"bod": 40, "some_unknown_field": 999})
    assert resp.status_code == 201
    assert "some_unknown_field" not in resp.get_json()["reading"]
