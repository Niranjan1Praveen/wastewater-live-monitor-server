def test_register_facility_requires_capacity(client):
    resp = client.post("/facilities/etp/register", json={})
    assert resp.status_code == 400


def test_register_facility_invalid_id(client):
    resp = client.post("/facilities/bogus/register", json={"capacity_kld": 100})
    assert resp.status_code == 400


def test_register_and_get_facility(client):
    resp = client.post("/facilities/etp/register", json={"capacity_kld": 500, "name": "Main ETP"})
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["facility_id"] == "etp"
    assert data["capacity_kld"] == 500
    assert data["name"] == "Main ETP"

    resp2 = client.get("/facilities/etp")
    assert resp2.status_code == 200
    data2 = resp2.get_json()
    assert data2["capacity_kld"] == 500


def test_get_unregistered_facility_404(client):
    resp = client.get("/facilities/stp")
    assert resp.status_code == 404


def test_register_is_idempotent_update(client):
    client.post("/facilities/wtp/register", json={"capacity_kld": 100})
    resp = client.post("/facilities/wtp/register", json={"capacity_kld": 200})
    assert resp.status_code == 200
    assert resp.get_json()["capacity_kld"] == 200


def test_register_negative_capacity_rejected(client):
    resp = client.post("/facilities/etp/register", json={"capacity_kld": -5})
    assert resp.status_code == 400


def test_register_non_numeric_capacity_rejected(client):
    resp = client.post("/facilities/etp/register", json={"capacity_kld": "abc"})
    assert resp.status_code == 400
