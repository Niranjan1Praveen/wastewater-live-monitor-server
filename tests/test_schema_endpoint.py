def test_schema_endpoint_no_auth_required(client):
    resp = client.get("/ingest/schema")
    assert resp.status_code == 200


def test_schema_contains_all_ten_fields(client):
    resp = client.get("/ingest/schema")
    data = resp.get_json()
    field_names = {f["name"] for f in data["fields"]}
    expected = {
        "bod", "cod", "tss", "tds", "ph", "oil_grease",
        "ammonia", "conductivity", "temperature", "flow_rate_kld",
    }
    assert expected.issubset(field_names)


def test_schema_field_shape(client):
    resp = client.get("/ingest/schema")
    data = resp.get_json()
    for f in data["fields"]:
        assert "name" in f
        assert "unit" in f
        assert "type" in f
        assert "required" in f
        assert f["required"] is False


def test_schema_lists_facility_ids(client):
    resp = client.get("/ingest/schema")
    data = resp.get_json()
    assert set(data["facility_ids"]) == {"etp", "stp", "wtp"}


def test_schema_describes_no_auth(client):
    resp = client.get("/ingest/schema")
    data = resp.get_json()
    assert data["auth"] is None
