from aquarela.hosts import host_name


def test_host_is_matched_in_any_case(client):
    assert (
        client.get("/api/health", headers={"Host": "LocalHost:8080"}).status_code == 200
    )


def test_missing_host_is_rejected(client):
    assert host_name("") == ""
    r = client.get("/api/health", headers={"Host": ""})
    assert r.status_code == 400 and r.json()["error"]["code"] == "invalid_host"
