import threading
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from aquarela import cli
from aquarela.app import app

STATUSES = {"todo", "in_progress", "in_review", "done"}


@pytest.fixture
def database(tmp_path, monkeypatch):
    monkeypatch.setenv("AQUARELA_DATABASE_URL", f"sqlite:///{tmp_path / 'home.db'}")


@pytest.fixture
def client(database):
    with TestClient(app, base_url="http://localhost") as c:
        yield c


def make_folder(root, name, images):
    folder = root / name
    folder.mkdir()
    for i in range(images):
        Image.new("RGB", (8, 6), "red").save(folder / f"{i}.png")
    return folder


def create(client, name, folder):
    r = client.post("/api/projects", json={"name": name, "path": str(folder)})
    assert r.status_code == 201
    return r.json()


def listed(client):
    r = client.get("/api/projects")
    assert r.status_code == 200
    return r.json()


def test_list_is_empty_without_projects(client):
    assert listed(client) == []


def test_list_carries_counts_with_every_status(client, tmp_path):
    create(client, "Cats", make_folder(tmp_path, "cats", 3))
    create(client, "Dogs", make_folder(tmp_path, "dogs", 2))
    create(client, "Empty", make_folder(tmp_path, "empty", 0))
    items = listed(client)
    assert [p["name"] for p in items] == ["Cats", "Dogs", "Empty"]
    assert [p["image_counts"] for p in items] == [
        {"todo": 3, "in_progress": 0, "in_review": 0, "done": 0},
        {"todo": 2, "in_progress": 0, "in_review": 0, "done": 0},
        {"todo": 0, "in_progress": 0, "in_review": 0, "done": 0},
    ]
    assert all(set(p["image_counts"]) == STATUSES for p in items)


def test_list_counts_follow_status_changes(client, tmp_path):
    cats = create(client, "Cats", make_folder(tmp_path, "cats", 4))
    dogs = create(client, "Dogs", make_folder(tmp_path, "dogs", 2))
    images = client.get(f"/api/projects/{cats['id']}/images").json()["items"]
    for image, status in zip(images, ["done", "done", "in_review"]):
        r = client.patch(f"/api/images/{image['id']}", json={"status": status})
        assert r.status_code == 200
    by_id = {p["id"]: p["image_counts"] for p in listed(client)}
    assert by_id[cats["id"]] == {
        "todo": 1,
        "in_progress": 0,
        "in_review": 1,
        "done": 2,
    }
    assert by_id[dogs["id"]]["todo"] == 2


def test_list_counts_match_the_detail(client, tmp_path):
    cats = create(client, "Cats", make_folder(tmp_path, "cats", 3))
    first = client.get(f"/api/projects/{cats['id']}/images").json()["items"][0]
    client.patch(f"/api/images/{first['id']}", json={"status": "in_progress"})
    detail = client.get(f"/api/projects/{cats['id']}").json()
    assert listed(client)[0] == detail


def test_list_keeps_project_fields(client, tmp_path):
    folder = make_folder(tmp_path, "cats", 1)
    created = create(client, "Cats", folder)
    item = listed(client)[0]
    assert item["id"] == created["id"]
    assert item["name"] == "Cats"
    assert Path(item["path"]) == folder
    assert {"created_at", "updated_at"} <= set(item)


def test_list_drops_deleted_project(client, tmp_path):
    cats = create(client, "Cats", make_folder(tmp_path, "cats", 1))
    create(client, "Dogs", make_folder(tmp_path, "dogs", 1))
    assert client.delete(f"/api/projects/{cats['id']}").status_code == 204
    assert [p["name"] for p in listed(client)] == ["Dogs"]


@pytest.fixture
def opened(database, monkeypatch):
    urls = []

    class Immediate:
        def __init__(self, interval, function, args=(), kwargs=None):
            self.function = function
            self.args = args
            self.kwargs = kwargs or {}
            self.daemon = True

        def start(self):
            self.function(*self.args, **self.kwargs)

        def cancel(self):
            pass

    monkeypatch.setattr(cli.webbrowser, "open", lambda url, *a, **k: urls.append(url))
    monkeypatch.setattr(cli.uvicorn, "run", lambda *a, **k: None)
    monkeypatch.setattr(threading, "Timer", Immediate)
    return urls


def test_open_folder_returns_the_project_id(client, tmp_path):
    folder = make_folder(tmp_path, "cats", 2)
    pid = cli.open_folder(folder)
    items = listed(client)
    assert [p["id"] for p in items] == [pid]
    assert Path(items[0]["path"]) == folder


def test_open_folder_twice_returns_the_same_id(client, tmp_path):
    folder = make_folder(tmp_path, "cats", 2)
    assert cli.open_folder(folder) == cli.open_folder(folder)
    assert len(listed(client)) == 1


def test_open_folder_returns_distinct_ids_per_folder(client, tmp_path):
    a = cli.open_folder(make_folder(tmp_path, "cats", 1))
    b = cli.open_folder(make_folder(tmp_path, "dogs", 1))
    assert a != b
    assert {p["id"] for p in listed(client)} == {a, b}


def test_command_with_folder_opens_that_project(client, tmp_path, opened):
    cats = make_folder(tmp_path, "cats", 1)
    dogs = make_folder(tmp_path, "dogs", 1)
    cli.main([str(cats), "--port", "8123"])
    cli.main([str(dogs), "--port", "8123"])
    ids = {Path(p["path"]).name: p["id"] for p in listed(client)}
    assert opened == [
        f"http://127.0.0.1:8123/projects/{ids['cats']}",
        f"http://127.0.0.1:8123/projects/{ids['dogs']}",
    ]


def test_command_without_folder_opens_the_home(client, opened):
    cli.main(["--port", "8123"])
    assert [u.rstrip("/") for u in opened] == ["http://127.0.0.1:8123"]
    assert listed(client) == []


def test_command_with_folder_and_no_browser_opens_nothing(client, tmp_path, opened):
    cli.main([str(make_folder(tmp_path, "cats", 1)), "--no-browser", "--port", "8123"])
    assert opened == []
    assert len(listed(client)) == 1
