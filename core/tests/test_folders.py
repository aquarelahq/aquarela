import os

import pytest


@pytest.fixture
def home(tmp_path, monkeypatch):
    path = tmp_path / "home"
    path.mkdir()
    monkeypatch.setenv("HOME", str(path))
    return path


@pytest.fixture
def root(tmp_path):
    path = tmp_path / "data"
    path.mkdir()
    return path


def ls(client, path=None):
    params = {} if path is None else {"path": str(path)}
    return client.get("/api/folders", params=params)


def names(body):
    return [f["name"] for f in body["folders"]]


def test_shape(client, root):
    (root / "cats").mkdir()
    r = ls(client, root)
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {
        "path",
        "parent",
        "image_count",
        "project_id",
        "folders",
        "truncated",
    }
    assert body["path"] == str(root.resolve())
    assert body["parent"] == str(root.resolve().parent)
    assert body["image_count"] == 0
    assert body["project_id"] is None
    assert body["truncated"] is False
    assert body["folders"] == [
        {
            "name": "cats",
            "path": str((root / "cats").resolve()),
            "project_id": None,
        }
    ]


def test_without_path_lists_the_home_folder(client, home):
    (home / "pics").mkdir()
    body = ls(client).json()
    assert body["path"] == str(home.resolve())
    assert names(body) == ["pics"]


def test_tilde_path(client, home):
    (home / "pics").mkdir()
    body = ls(client, "~").json()
    assert body["path"] == str(home.resolve())
    assert names(body) == ["pics"]


def test_tilde_subpath(client, home):
    (home / "pics" / "a").mkdir(parents=True)
    body = ls(client, "~/pics").json()
    assert body["path"] == str((home / "pics").resolve())
    assert names(body) == ["a"]


def test_path_is_returned_resolved(client, root):
    (root / "a").mkdir()
    (root / "b").mkdir()
    body = ls(client, f"{root}/a/../b/").json()
    assert body["path"] == str((root / "b").resolve())
    assert body["parent"] == str(root.resolve())


def test_parent_is_the_resolved_parent(client, root):
    (root / "a").mkdir()
    body = ls(client, root / "a").json()
    assert body["parent"] == str(root.resolve())


def test_parent_of_root_is_null(client):
    r = ls(client, "/")
    assert r.status_code == 200
    body = r.json()
    assert body["path"] == "/"
    assert body["parent"] is None


def test_only_folders_never_files(client, root):
    (root / "dir").mkdir()
    (root / "notes.txt").write_text("x")
    (root / "a.png").write_bytes(b"x")
    assert names(ls(client, root).json()) == ["dir"]


def test_hidden_folders_are_left_out(client, root):
    (root / ".git").mkdir()
    (root / ".cache").mkdir()
    (root / "visible").mkdir()
    assert names(ls(client, root).json()) == ["visible"]


def test_sorted_by_name_ignoring_case(client, root):
    for name in ["banana", "Apple", "cherry", "apple2", "Zed", "alpha"]:
        (root / name).mkdir()
    assert names(ls(client, root).json()) == [
        "alpha",
        "Apple",
        "apple2",
        "banana",
        "cherry",
        "Zed",
    ]


def test_symlink_to_a_folder_keeps_its_name_and_target_path(client, root, tmp_path):
    target = tmp_path / "elsewhere" / "real"
    target.mkdir(parents=True)
    (root / "shortcut").symlink_to(target, target_is_directory=True)
    body = ls(client, root).json()
    assert body["folders"] == [
        {
            "name": "shortcut",
            "path": str(target.resolve()),
            "project_id": None,
        }
    ]


def test_listing_through_a_symlink_returns_the_resolved_path(client, root, tmp_path):
    (root / "inner").mkdir()
    link = tmp_path / "link"
    link.symlink_to(root, target_is_directory=True)
    body = ls(client, link).json()
    assert body["path"] == str(root.resolve())
    assert names(body) == ["inner"]


def test_symlink_to_a_file_is_not_a_folder(client, root):
    (root / "f.txt").write_text("x")
    (root / "link").symlink_to(root / "f.txt")
    assert names(ls(client, root).json()) == []


def test_empty_folder(client, root):
    body = ls(client, root).json()
    assert body["folders"] == []
    assert body["truncated"] is False
    assert body["image_count"] == 0


@pytest.mark.parametrize("name", ["a.jpg", "a.jpeg", "a.png"])
def test_image_count_counts_supported_extensions(client, root, name):
    (root / name).write_bytes(b"not really an image")
    assert ls(client, root).json()["image_count"] == 1


def test_image_count_is_by_extension_without_opening(client, root):
    (root / "a.jpg").write_bytes(b"")
    (root / "b.jpeg").write_bytes(b"garbage")
    (root / "c.png").write_bytes(b"garbage")
    (root / "d.gif").write_bytes(b"x")
    (root / "e.txt").write_bytes(b"x")
    (root / "f.webp").write_bytes(b"x")
    assert ls(client, root).json()["image_count"] == 3


def test_image_count_skips_hidden_files(client, root):
    (root / ".hidden.jpg").write_bytes(b"x")
    (root / "shown.jpg").write_bytes(b"x")
    assert ls(client, root).json()["image_count"] == 1


def test_image_count_skips_subfolders_content(client, root):
    (root / "sub").mkdir()
    (root / "sub" / "deep.jpg").write_bytes(b"x")
    (root / "top.png").write_bytes(b"x")
    body = ls(client, root).json()
    assert body["image_count"] == 1
    assert "image_count" not in body["folders"][0]


def test_folder_named_like_an_image_is_not_counted(client, root):
    (root / "trick.jpg").mkdir()
    assert ls(client, root).json()["image_count"] == 0


def test_project_id_of_the_listed_folder(client, root):
    pid = client.post("/api/projects", json={"name": "P", "path": str(root)}).json()[
        "id"
    ]
    assert ls(client, root).json()["project_id"] == pid


def test_project_id_of_a_subfolder(client, root):
    (root / "cats").mkdir()
    (root / "dogs").mkdir()
    pid = client.post(
        "/api/projects", json={"name": "Cats", "path": str(root / "cats")}
    ).json()["id"]
    folders = {f["name"]: f for f in ls(client, root).json()["folders"]}
    assert folders["cats"]["project_id"] == pid
    assert folders["dogs"]["project_id"] is None
    assert ls(client, root).json()["project_id"] is None


def test_project_id_matches_a_symlink_to_a_project_folder(client, root, tmp_path):
    target = tmp_path / "elsewhere"
    target.mkdir()
    pid = client.post("/api/projects", json={"name": "P", "path": str(target)}).json()[
        "id"
    ]
    (root / "shortcut").symlink_to(target, target_is_directory=True)
    folders = ls(client, root).json()["folders"]
    assert folders[0]["name"] == "shortcut"
    assert folders[0]["project_id"] == pid


def test_project_id_matches_listing_through_a_symlink(client, root, tmp_path):
    pid = client.post("/api/projects", json={"name": "P", "path": str(root)}).json()[
        "id"
    ]
    link = tmp_path / "link"
    link.symlink_to(root, target_is_directory=True)
    assert ls(client, link).json()["project_id"] == pid


def test_exactly_1000_folders_is_not_truncated(client, root):
    for i in range(1000):
        (root / f"d{i:04d}").mkdir()
    body = ls(client, root).json()
    assert len(body["folders"]) == 1000
    assert body["truncated"] is False


def test_more_than_1000_folders_is_truncated_to_the_first_by_order(client, root):
    for i in range(1001):
        (root / f"d{i:04d}").mkdir()
    body = ls(client, root).json()
    assert body["truncated"] is True
    assert names(body) == [f"d{i:04d}" for i in range(1000)]


def test_truncation_orders_ignoring_case_before_cutting(client, root):
    for i in range(1000):
        (root / f"m{i:04d}").mkdir()
    (root / "A-first").mkdir()
    (root / "z-last").mkdir()
    body = ls(client, root).json()
    assert body["truncated"] is True
    assert body["folders"][0]["name"] == "A-first"
    assert "z-last" not in names(body)


def test_hidden_folders_do_not_count_toward_the_limit(client, root):
    for i in range(1000):
        (root / f"d{i:04d}").mkdir()
    (root / ".hidden").mkdir()
    body = ls(client, root).json()
    assert len(body["folders"]) == 1000
    assert body["truncated"] is False


def test_not_found(client, tmp_path):
    r = ls(client, tmp_path / "missing")
    assert r.status_code == 422
    error = r.json()["error"]
    assert error["code"] == "invalid_path" and error["reason"] == "not_found"
    assert error["message"]


def test_not_a_folder(client, root):
    (root / "a.png").write_bytes(b"x")
    r = ls(client, root / "a.png")
    assert r.status_code == 422
    error = r.json()["error"]
    assert error["code"] == "invalid_path" and error["reason"] == "not_a_folder"


@pytest.mark.parametrize("path", ["data", "./data", "../data"])
def test_not_absolute(client, path):
    r = client.get("/api/folders", params={"path": path})
    assert r.status_code == 422
    error = r.json()["error"]
    assert error["code"] == "invalid_path" and error["reason"] == "not_absolute"


@pytest.mark.skipif(os.geteuid() == 0, reason="root ignores permissions")
def test_not_readable(client, root):
    locked = root / "locked"
    locked.mkdir()
    locked.chmod(0o000)
    try:
        r = ls(client, locked)
    finally:
        locked.chmod(0o755)
    assert r.status_code == 422
    error = r.json()["error"]
    assert error["code"] == "invalid_path" and error["reason"] == "not_readable"


def snapshot(root):
    return sorted(str(p.relative_to(root)) for p in root.rglob("*"))


def test_it_never_writes_to_disk_or_database(client, root):
    (root / "a").mkdir()
    (root / "b.jpg").write_bytes(b"x")
    before = snapshot(root)
    for _ in range(2):
        assert ls(client, root).status_code == 200
        assert ls(client, root / "a").status_code == 200
        assert ls(client, root / "missing").status_code == 422
    assert snapshot(root) == before
    assert client.get("/api/projects").json() == []


@pytest.mark.parametrize("method", ["post", "put", "patch", "delete"])
def test_only_get_is_allowed(client, root, method):
    r = getattr(client, method)("/api/folders", params={"path": str(root)})
    assert r.status_code == 405


def test_bad_host_is_rejected(client, root):
    r = client.get(
        "/api/folders", params={"path": str(root)}, headers={"Host": "evil.com"}
    )
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "invalid_host"
