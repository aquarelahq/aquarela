"""Acceptance tests for serving the web app with the aquarela command (issue #9).

Behaviour is checked in-process through the app and the folder-opening entry
point of the command. Only what needs a real process (the command line, the
exit code and the port) starts one.
"""

import os
import re
import signal
import socket
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from aquarela.app import app
from aquarela.cli import open_folder

CORE_DIR = Path(__file__).resolve().parent.parent
HOST = "127.0.0.1"
STARTUP_TIMEOUT = 60


@pytest.fixture
def database(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'serve.db'}"
    monkeypatch.setenv("AQUARELA_DATABASE_URL", url)
    return url


@pytest.fixture
def run_command(database):
    def run(folder=None):
        if folder is not None:
            open_folder(Path(folder))
        return TestClient(app)

    return run


@pytest.fixture
def folder(tmp_path):
    path = tmp_path / "photos"
    path.mkdir()
    Image.new("RGB", (40, 30), "red").save(path / "a.jpg")
    Image.new("RGB", (20, 10), "blue").save(path / "b.png")
    return path


@pytest.fixture
def served(run_command, folder):
    with run_command(folder) as client:
        yield client


def projects(client):
    response = client.get("/api/projects")
    assert response.status_code == 200
    return response.json()


def json_of(client, path):
    response = client.get(path)
    assert response.status_code == 200, f"{path} answered {response.status_code}"
    return response.json()


def test_root_serves_the_web_app_html(served):
    response = served.get("/")

    assert response.status_code == 200
    assert response.headers["content-type"].split(";")[0] == "text/html"
    assert b"<html" in response.content.lower()
    assert b'id="root"' in response.content


def test_assets_referenced_by_index_html_are_served(served):
    html = served.get("/").text

    refs = re.findall(r'(?:src|href)="([^"]+\.(?:js|css))"', html)

    assert any(ref.endswith(".js") for ref in refs)
    for ref in refs:
        assert not ref.startswith("http"), ref
        path = "/" + ref.lstrip("./")
        response = served.get(path)
        assert response.status_code == 200, path
        assert len(response.content) > 0, path
        assert response.headers["content-type"].split(";")[0] != "text/html", path


def test_api_still_works_next_to_the_web_app(served):
    response = served.get("/api/health")

    assert response.status_code == 200
    assert response.content == b"ok"
    assert isinstance(projects(served), list)


def test_api_errors_are_json_not_the_web_app(served):
    response = served.get("/api/projects/does-not-exist")

    assert response.status_code == 404
    assert response.headers["content-type"].split(";")[0] == "application/json"


def test_running_on_a_folder_creates_a_project_for_it(served, folder):
    listed = projects(served)

    assert len(listed) == 1
    assert Path(listed[0]["path"]).resolve() == folder.resolve()
    assert listed[0]["name"].strip() != ""


def test_project_created_by_the_command_has_the_folder_images(served):
    project = projects(served)[0]

    detail = json_of(served, f"/api/projects/{project['id']}")
    items = json_of(served, f"/api/projects/{project['id']}/images")["items"]

    assert detail["image_counts"]["todo"] == 2
    assert sorted(item["name"] for item in items) == ["a.jpg", "b.png"]
    response = served.get(f"/api/images/{items[0]['id']}/file")
    assert response.status_code == 200
    assert len(response.content) > 0


def test_relative_folder_argument_resolves_to_an_absolute_path(
    run_command, folder, monkeypatch
):
    monkeypatch.chdir(folder.parent)

    with run_command(folder.name) as client:
        listed = projects(client)

    assert len(listed) == 1
    assert listed[0]["path"] == str(folder.resolve())


def test_running_again_on_the_same_folder_opens_the_same_project(run_command, folder):
    with run_command(folder) as first:
        original = projects(first)

    with run_command(folder) as second:
        reopened = projects(second)
        detail = json_of(second, f"/api/projects/{reopened[0]['id']}")

    assert len(reopened) == 1
    assert reopened[0]["id"] == original[0]["id"]
    assert detail["image_counts"]["todo"] == 2


def test_reopening_a_folder_keeps_the_work_done_before(run_command, folder):
    with run_command(folder) as first:
        project = projects(first)[0]
        image = json_of(first, f"/api/projects/{project['id']}/images")["items"][0]
        patched = first.patch(f"/api/images/{image['id']}", json={"status": "done"})
        assert patched.status_code == 200

    with run_command(folder) as second:
        detail = json_of(second, f"/api/projects/{projects(second)[0]['id']}")

    assert detail["image_counts"]["done"] == 1
    assert detail["image_counts"]["todo"] == 1


def test_two_different_folders_get_two_projects(run_command, folder, tmp_path):
    other = tmp_path / "other"
    other.mkdir()
    Image.new("RGB", (8, 8), "green").save(other / "c.jpg")
    with run_command(folder):
        pass

    with run_command(other) as client:
        listed = projects(client)

    assert len(listed) == 2
    assert {Path(p["path"]).resolve() for p in listed} == {
        folder.resolve(),
        other.resolve(),
    }


def test_command_without_a_folder_still_serves_the_api(run_command):
    with run_command() as client:
        response = client.get("/api/health")

        assert response.status_code == 200
        assert response.content == b"ok"
        assert projects(client) == []


def test_command_without_a_folder_still_serves_the_web_app(run_command):
    with run_command() as client:
        response = client.get("/")

    assert response.status_code == 200
    assert response.headers["content-type"].split(";")[0] == "text/html"
    assert b"<html" in response.content.lower()


def test_new_project_is_named_after_its_folder(served, folder):
    assert projects(served)[0]["name"] == folder.name


def test_unknown_non_api_path_falls_back_to_the_web_app(served):
    response = served.get("/some/client/route")

    assert response.status_code == 200
    assert response.headers["content-type"].split(";")[0] == "text/html"
    assert response.content == served.get("/").content


def test_unknown_api_path_still_answers_a_json_error(served):
    response = served.get("/api/no-such-endpoint")

    assert response.status_code == 404
    assert response.headers["content-type"].split(";")[0] == "application/json"


def test_reopening_a_folder_does_not_scan_it_again(run_command, folder):
    with run_command(folder):
        pass
    Image.new("RGB", (5, 5), "black").save(folder / "late.jpg")

    with run_command(folder) as client:
        project = projects(client)[0]
        names = [
            item["name"]
            for item in json_of(client, f"/api/projects/{project['id']}/images")[
                "items"
            ]
        ]

    assert sorted(names) == ["a.jpg", "b.png"]


def pick_free_port():
    with socket.socket() as sock:
        sock.bind((HOST, 0))
        return sock.getsockname()[1]


def port_is_free(port):
    with socket.socket() as sock:
        return sock.connect_ex((HOST, port)) != 0


def command(args, port):
    return ["uv", "run", "aquarela", *args, "--port", str(port), "--no-browser"]


@pytest.fixture
def process_env(database):
    return {**os.environ}


def test_command_line_serves_a_relative_folder_on_the_given_port(
    folder, process_env, tmp_path
):
    port = pick_free_port()
    log = tmp_path / "server.log"
    relative = os.path.relpath(folder, CORE_DIR)
    with log.open("wb") as sink:
        process = subprocess.Popen(
            command([relative], port),
            cwd=CORE_DIR,
            env=process_env,
            stdout=sink,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            start_new_session=True,
        )
    try:
        deadline = time.monotonic() + STARTUP_TIMEOUT
        body = None
        while time.monotonic() < deadline and body is None:
            assert process.poll() is None, log.read_text(errors="replace")
            try:
                with urllib.request.urlopen(
                    f"http://{HOST}:{port}/api/projects", timeout=5
                ) as response:
                    assert response.status == 200
                    body = response.read()
            except (OSError, urllib.error.URLError):
                time.sleep(0.25)
        assert body is not None, log.read_text(errors="replace")
        with urllib.request.urlopen(f"http://{HOST}:{port}/", timeout=5) as page:
            assert page.status == 200
            assert b'id="root"' in page.read()
        assert str(folder.resolve()).encode() in body
    finally:
        if process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGTERM)
                process.wait(timeout=10)
            except (ProcessLookupError, subprocess.TimeoutExpired):
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait()


def test_missing_folder_exits_non_zero_without_serving(process_env, tmp_path):
    port = pick_free_port()

    result = subprocess.run(
        command([str(tmp_path / "nope")], port),
        cwd=CORE_DIR,
        env=process_env,
        check=False,
        capture_output=True,
        text=True,
        timeout=STARTUP_TIMEOUT,
        stdin=subprocess.DEVNULL,
    )

    assert result.returncode != 0
    assert str(tmp_path / "nope") in result.stdout + result.stderr
    assert port_is_free(port)
