import os

import pytest
from PIL import Image


def create(client, path, name="P"):
    return client.post("/api/projects", json={"name": name, "path": str(path)})


@pytest.fixture
def folder(tmp_path):
    path = tmp_path / "images"
    path.mkdir()
    return path


@pytest.fixture
def home(tmp_path, monkeypatch):
    path = tmp_path / "home"
    path.mkdir()
    monkeypatch.setenv("HOME", str(path))
    return path


def test_stored_path_is_the_resolved_one(client, folder):
    r = create(client, folder)
    assert r.status_code == 201
    assert r.json()["path"] == str(folder.resolve())


def test_dots_are_removed(client, folder, tmp_path):
    (tmp_path / "other").mkdir()
    r = create(client, f"{tmp_path}/other/../images/.")
    assert r.status_code == 201
    assert r.json()["path"] == str(folder.resolve())


def test_trailing_slash_is_removed(client, folder):
    r = create(client, f"{folder}/")
    assert r.status_code == 201
    assert r.json()["path"] == str(folder.resolve())


def test_symlinks_are_followed(client, folder, tmp_path):
    link = tmp_path / "link"
    link.symlink_to(folder, target_is_directory=True)
    r = create(client, link)
    assert r.status_code == 201
    assert r.json()["path"] == str(folder.resolve())


def test_tilde_is_expanded(client, home):
    (home / "photos").mkdir()
    r = create(client, "~/photos")
    assert r.status_code == 201
    assert r.json()["path"] == str((home / "photos").resolve())


def test_tilde_alone_is_the_home_folder(client, home):
    r = create(client, "~")
    assert r.status_code == 201
    assert r.json()["path"] == str(home.resolve())


def test_listed_and_detail_show_the_resolved_path(client, folder, tmp_path):
    link = tmp_path / "link"
    link.symlink_to(folder, target_is_directory=True)
    pid = create(client, link).json()["id"]
    expected = str(folder.resolve())
    assert client.get(f"/api/projects/{pid}").json()["path"] == expected
    assert client.get("/api/projects").json()[0]["path"] == expected


def test_same_path_twice_is_path_taken(client, folder):
    first = create(client, folder, "A").json()
    r = create(client, folder, "B")
    assert r.status_code == 409
    error = r.json()["error"]
    assert error["code"] == "path_taken"
    assert error["project_id"] == first["id"]
    assert error["message"]


def test_path_taken_creates_nothing(client, folder):
    create(client, folder, "A")
    create(client, folder, "B")
    assert [p["name"] for p in client.get("/api/projects").json()] == ["A"]


def test_path_taken_through_a_symlink(client, folder, tmp_path):
    first = create(client, folder, "A").json()
    link = tmp_path / "link"
    link.symlink_to(folder, target_is_directory=True)
    r = create(client, link, "B")
    assert r.status_code == 409
    assert r.json()["error"]["project_id"] == first["id"]


def test_path_taken_through_dots_and_trailing_slash(client, folder, tmp_path):
    first = create(client, folder, "A").json()
    r = create(client, f"{tmp_path}/images/../images/", "B")
    assert r.status_code == 409
    assert r.json()["error"]["project_id"] == first["id"]


def test_path_taken_when_the_first_was_created_through_a_symlink(
    client, folder, tmp_path
):
    link = tmp_path / "link"
    link.symlink_to(folder, target_is_directory=True)
    first = create(client, link, "A").json()
    r = create(client, folder, "B")
    assert r.status_code == 409
    assert r.json()["error"]["project_id"] == first["id"]


def test_path_taken_through_tilde(client, home):
    (home / "photos").mkdir()
    first = create(client, home / "photos", "A").json()
    r = create(client, "~/photos", "B")
    assert r.status_code == 409
    assert r.json()["error"]["project_id"] == first["id"]


def test_different_folders_are_both_allowed(client, folder, tmp_path):
    other = tmp_path / "other"
    other.mkdir()
    assert create(client, folder, "A").status_code == 201
    assert create(client, other, "B").status_code == 201


def test_a_subfolder_is_not_the_same_folder(client, folder):
    sub = folder / "sub"
    sub.mkdir()
    assert create(client, folder, "A").status_code == 201
    assert create(client, sub, "B").status_code == 201


def test_a_deleted_project_frees_its_folder(client, folder):
    pid = create(client, folder, "A").json()["id"]
    assert client.delete(f"/api/projects/{pid}").status_code == 204
    assert create(client, folder, "B").status_code == 201


def test_not_found(client, tmp_path):
    r = create(client, tmp_path / "missing")
    assert r.status_code == 422
    error = r.json()["error"]
    assert error["code"] == "invalid_path" and error["reason"] == "not_found"
    assert error["message"]


def test_not_found_through_a_broken_symlink(client, tmp_path):
    link = tmp_path / "broken"
    link.symlink_to(tmp_path / "gone")
    r = create(client, link)
    assert r.status_code == 422
    assert r.json()["error"]["reason"] == "not_found"


def test_not_a_folder(client, tmp_path):
    file = tmp_path / "photo.jpg"
    file.write_bytes(b"x")
    r = create(client, file)
    assert r.status_code == 422
    error = r.json()["error"]
    assert error["code"] == "invalid_path" and error["reason"] == "not_a_folder"


def test_not_a_folder_through_a_symlink_to_a_file(client, tmp_path):
    file = tmp_path / "photo.jpg"
    file.write_bytes(b"x")
    link = tmp_path / "link"
    link.symlink_to(file)
    r = create(client, link)
    assert r.status_code == 422
    assert r.json()["error"]["reason"] == "not_a_folder"


@pytest.mark.parametrize("path", ["images", "./images", "../images", "a/b"])
def test_not_absolute(client, path):
    r = create(client, path)
    assert r.status_code == 422
    error = r.json()["error"]
    assert error["code"] == "invalid_path" and error["reason"] == "not_absolute"


@pytest.mark.skipif(os.geteuid() == 0, reason="root ignores permissions")
def test_not_readable(client, folder):
    folder.chmod(0o000)
    try:
        r = create(client, folder)
    finally:
        folder.chmod(0o755)
    assert r.status_code == 422
    error = r.json()["error"]
    assert error["code"] == "invalid_path" and error["reason"] == "not_readable"


@pytest.mark.skipif(os.geteuid() == 0, reason="root ignores permissions")
def test_not_readable_creates_nothing(client, folder):
    folder.chmod(0o000)
    try:
        create(client, folder)
    finally:
        folder.chmod(0o755)
    assert client.get("/api/projects").json() == []


def test_invalid_path_creates_nothing(client, tmp_path):
    create(client, tmp_path / "missing")
    create(client, "relative")
    assert client.get("/api/projects").json() == []


def test_blank_name_is_still_invalid_request(client, folder):
    r = client.post("/api/projects", json={"name": "  ", "path": str(folder)})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "invalid_request"


def test_missing_path_is_invalid_request(client):
    r = client.post("/api/projects", json={"name": "x"})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "invalid_request"


def test_scan_counts_images_in_any_extension_case(client, tmp_path):
    folder = tmp_path / "shots"
    folder.mkdir()
    for name, fmt in (("A.JPG", "JPEG"), ("b.Jpeg", "JPEG"), ("c.PNG", "PNG")):
        Image.new("RGB", (8, 8), "red").save(folder / name, format=fmt)
    r = create(client, folder)
    assert r.status_code == 201
    detail = client.get(f"/api/projects/{r.json()['id']}").json()
    assert sum(detail["image_counts"].values()) == 3
