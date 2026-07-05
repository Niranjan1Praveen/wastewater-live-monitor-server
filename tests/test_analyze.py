def test_analyze_requires_sample(client):
    resp = client.post("/analyze/etp", json={})
    assert resp.status_code == 400


def test_analyze_invalid_facility(client):
    resp = client.post("/analyze/bogus", json={"sample": {"bod": 40}})
    assert resp.status_code == 400


def test_analyze_normal_sample_no_violations(client):
    resp = client.post("/analyze/etp", json={"sample": {"bod": 10, "ph": 7.0}})
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["violation_count"] == 0
    assert data["violations"] == []
    assert "insights" in data
    assert "summary" in data["insights"]


def test_analyze_critical_bod_violation(client):
    resp = client.post("/analyze/etp", json={"sample": {"bod": 600}})
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["violation_count"] >= 1
    assert any(v["severity"] == "critical" for v in data["violations"])


def test_analyze_ph_violation(client):
    resp = client.post("/analyze/stp", json={"sample": {"ph": 2.0}})
    assert resp.status_code == 200
    data = resp.get_json()
    assert any(v["parameter"] == "pH" for v in data["violations"])


def test_analyze_flow_rate_capacity_relative(client):
    client.post("/facilities/wtp/register", json={"capacity_kld": 100})
    resp = client.post("/analyze/wtp", json={"sample": {"flow_rate_kld": 150}})
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["capacity_kld"] == 100
    assert any(v["parameter"] == "Flow Rate (KLD)" and v["severity"] == "critical" for v in data["violations"])


def test_analyze_flow_rate_skipped_without_registration(client):
    resp = client.post("/analyze/etp", json={"sample": {"flow_rate_kld": 99999}})
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["capacity_kld"] is None
    assert not any(v["parameter"] == "Flow Rate (KLD)" for v in data["violations"])


def test_analyze_uses_template_fallback_insights(client):
    resp = client.post("/analyze/etp", json={"sample": {"bod": 700, "cod": 1200}})
    assert resp.status_code == 200
    data = resp.get_json()
    insights = data["insights"]
    assert insights["severity_level"] in ("low", "medium", "high", "critical")
    assert isinstance(insights["key_findings"], list)
    assert isinstance(insights["recommendations"], list)
