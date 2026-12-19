def test_blank_name_wins_over_a_relative_path(client):
    r = client.post("/api/projects", json={"name": " ", "path": "relative"})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "invalid_request"
