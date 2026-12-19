import os

import pytest


@pytest.fixture
def home(tmp_path, monkeypatch):
    path = tmp_path / "home"
    path.mkdir()
    monkeypatch.setenv("HOME", str(path))
    return path


def test_extension_case_is_ignored(client, tmp_path):
    (tmp_path / "A.JPG").write_bytes(b"x")
    (tmp_path / "b.Png").write_bytes(b"x")
    body = client.get("/api/folders", params={"path": str(tmp_path)}).json()
    assert body["image_count"] == 2


def test_empty_path_lists_the_home_folder(client, home):
    body = client.get("/api/folders", params={"path": ""}).json()
    assert body["path"] == str(home.resolve())


def test_broken_symlink_is_left_out(client, tmp_path):
    (tmp_path / "gone").symlink_to(tmp_path / "missing")
    (tmp_path / "real").mkdir()
    body = client.get("/api/folders", params={"path": str(tmp_path)}).json()
    assert [f["name"] for f in body["folders"]] == ["real"]


@pytest.mark.skipif(os.geteuid() == 0, reason="root ignores permissions")
def test_unreadable_home_is_not_readable(client, home):
    home.chmod(0o000)
    try:
        r = client.get("/api/folders")
    finally:
        home.chmod(0o755)
    assert r.status_code == 422
    assert r.json()["error"]["reason"] == "not_readable"
