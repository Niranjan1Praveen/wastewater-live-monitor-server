def test_health_ok(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["status"] == "ok"
    assert set(data["facilities"]) == {"etp", "stp", "wtp"}
    assert "gemini_configured" in data
