def test_latest_no_readings(client):
    resp = client.get("/facilities/etp/latest")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["reading"] is None


def test_latest_after_ingest(client):
    client.post("/ingest/etp", json={"bod": 55})
    resp = client.get("/facilities/etp/latest")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["reading"]["bod"] == 55


def test_latest_invalid_facility(client):
    resp = client.get("/facilities/bogus/latest")
    assert resp.status_code == 400


def test_history_empty(client):
    resp = client.get("/facilities/stp/history")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["count"] == 0
    assert data["readings"] == []


def test_history_after_multiple_ingests(client):
    for i in range(5):
        client.post("/ingest/stp", json={"bod": 10 + i})
    resp = client.get("/facilities/stp/history")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["count"] == 5
    assert data["readings"][0]["bod"] == 10
    assert data["readings"][-1]["bod"] == 14


def test_history_limit_param(client):
    for i in range(10):
        client.post("/ingest/wtp", json={"bod": i})
    resp = client.get("/facilities/wtp/history?limit=3")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["count"] == 3
    assert data["readings"][-1]["bod"] == 9
