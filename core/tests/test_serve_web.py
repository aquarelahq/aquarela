"""Acceptance tests for serving the web app with the aquarela command (issue #9).

The command runs as a real subprocess and every check goes through HTTP.
"""

import json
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
from PIL import Image

CORE_DIR = Path(__file__).resolve().parent.parent
HOST = "127.0.0.1"
ACTIVE = {"port": 0}
STARTUP_TIMEOUT = 60


def base_url():
    return f"http://{HOST}:{ACTIVE['port']}"


def pick_free_port():
    with socket.socket() as sock:
        sock.bind((HOST, 0))
        return sock.getsockname()[1]


def fetch(path):
    try:
        with urllib.request.urlopen(f"{base_url()}{path}", timeout=10) as response:
            return response.status, response.headers, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.headers, error.read()


def fetch_json(path):
    status, _, body = fetch(path)
    assert status == 200, f"{path} answered {status}"
    return json.loads(body)


def port_is_free():
    with socket.socket() as sock:
        return sock.connect_ex((HOST, ACTIVE["port"])) != 0


class Server:
    def __init__(self, args, env, log_path):
        self.log_path = log_path
        self.log = os.open(log_path, os.O_WRONLY | os.O_CREAT)
        self.process = subprocess.Popen(
            [
                "uv",
                "run",
                "aquarela",
                *args,
                "--port",
                str(ACTIVE["port"]),
                "--no-browser",
            ],
            cwd=CORE_DIR,
            env=env,
            stdout=self.log,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            start_new_session=True,
        )

    def wait_until_ready(self):
        deadline = time.monotonic() + STARTUP_TIMEOUT
        while time.monotonic() < deadline:
            if self.process.poll() is not None:
                pytest.fail(f"aquarela exited early:\n{self.output()}")
            try:
                status, _, _ = fetch("/api/health")
            except OSError:
                status = None
            if status == 200:
                return
            time.sleep(0.25)
        pytest.fail(f"aquarela was not ready in time:\n{self.output()}")

    def output(self):
        return Path(self.log_path).read_text(errors="replace")

    def stop(self):
        if self.process.poll() is None:
            try:
                os.killpg(self.process.pid, signal.SIGTERM)
                self.process.wait(timeout=10)
            except (ProcessLookupError, subprocess.TimeoutExpired):
                try:
                    os.killpg(self.process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                self.process.wait()
        if self.log is not None:
            os.close(self.log)
            self.log = None
        deadline = time.monotonic() + 10
        while not port_is_free() and time.monotonic() < deadline:
            time.sleep(0.1)


@pytest.fixture
def start_aquarela(tmp_path, request):
    ACTIVE["port"] = pick_free_port()
    env = {
        **os.environ,
        "AQUARELA_DATABASE_URL": f"sqlite:///{tmp_path / 'serve.db'}",
    }
    servers = []

    def start(*args):
        log_path = tmp_path / f"server-{len(servers)}.log"
        server = Server([str(a) for a in args], env, log_path)
        servers.append(server)
        server.wait_until_ready()
        return server

    request.addfinalizer(lambda: [server.stop() for server in servers])
    return start


@pytest.fixture
def folder(tmp_path):
    path = tmp_path / "photos"
    path.mkdir()
    Image.new("RGB", (40, 30), "red").save(path / "a.jpg")
    Image.new("RGB", (20, 10), "blue").save(path / "b.png")
    return path


def projects():
    return fetch_json("/api/projects")


def test_root_serves_the_web_app_html(start_aquarela, folder):
    start_aquarela(folder)

    status, headers, body = fetch("/")

    assert status == 200
    assert headers.get_content_type() == "text/html"
    assert b"<html" in body.lower()
    assert b'id="root"' in body


def test_assets_referenced_by_index_html_are_served(start_aquarela, folder):
    start_aquarela(folder)
    _, _, body = fetch("/")
    html = body.decode()

    refs = re.findall(r'(?:src|href)="([^"]+\.(?:js|css))"', html)

    assert any(ref.endswith(".js") for ref in refs)
    for ref in refs:
        assert not ref.startswith("http"), ref
        path = "/" + ref.lstrip("./")
        status, headers, content = fetch(path)
        assert status == 200, path
        assert len(content) > 0, path
        assert headers.get_content_type() != "text/html", path


def test_api_still_works_next_to_the_web_app(start_aquarela, folder):
    start_aquarela(folder)

    status, _, body = fetch("/api/health")

    assert status == 200
    assert body == b"ok"
    assert isinstance(projects(), list)


def test_api_errors_are_json_not_the_web_app(start_aquarela, folder):
    start_aquarela(folder)

    status, headers, _ = fetch("/api/projects/does-not-exist")

    assert status == 404
    assert headers.get_content_type() == "application/json"


def test_running_on_a_folder_creates_a_project_for_it(start_aquarela, folder):
    start_aquarela(folder)

    listed = projects()

    assert len(listed) == 1
    assert Path(listed[0]["path"]).resolve() == folder.resolve()
    assert listed[0]["name"].strip() != ""


def test_project_created_by_the_command_has_the_folder_images(start_aquarela, folder):
    start_aquarela(folder)
    project = projects()[0]

    detail = fetch_json(f"/api/projects/{project['id']}")
    items = fetch_json(f"/api/projects/{project['id']}/images")["items"]

    assert detail["image_counts"]["todo"] == 2
    assert sorted(item["name"] for item in items) == ["a.jpg", "b.png"]
    status, _, content = fetch(f"/api/images/{items[0]['id']}/file")
    assert status == 200
    assert len(content) > 0


def test_relative_folder_argument_resolves_to_an_absolute_path(start_aquarela, folder):
    relative = os.path.relpath(folder, CORE_DIR)

    start_aquarela(relative)

    listed = projects()
    assert len(listed) == 1
    assert listed[0]["path"] == str(folder.resolve())


def test_running_again_on_the_same_folder_opens_the_same_project(
    start_aquarela, folder
):
    first = start_aquarela(folder)
    original = projects()
    first.stop()

    start_aquarela(folder)

    reopened = projects()
    assert len(reopened) == 1
    assert reopened[0]["id"] == original[0]["id"]
    detail = fetch_json(f"/api/projects/{reopened[0]['id']}")
    assert detail["image_counts"]["todo"] == 2


def test_reopening_a_folder_keeps_the_work_done_before(start_aquarela, folder):
    first = start_aquarela(folder)
    project = projects()[0]
    image = fetch_json(f"/api/projects/{project['id']}/images")["items"][0]
    request = urllib.request.Request(
        f"{base_url()}/api/images/{image['id']}",
        data=json.dumps({"status": "done"}).encode(),
        headers={"Content-Type": "application/json"},
        method="PATCH",
    )
    urllib.request.urlopen(request, timeout=10).close()
    first.stop()

    start_aquarela(folder)

    detail = fetch_json(f"/api/projects/{projects()[0]['id']}")
    assert detail["image_counts"]["done"] == 1
    assert detail["image_counts"]["todo"] == 1


def test_two_different_folders_get_two_projects(start_aquarela, folder, tmp_path):
    other = tmp_path / "other"
    other.mkdir()
    Image.new("RGB", (8, 8), "green").save(other / "c.jpg")
    first = start_aquarela(folder)
    first.stop()

    start_aquarela(other)

    listed = projects()
    assert len(listed) == 2
    assert {Path(p["path"]).resolve() for p in listed} == {
        folder.resolve(),
        other.resolve(),
    }


def test_command_without_a_folder_still_serves_the_api(start_aquarela):
    start_aquarela()

    status, _, body = fetch("/api/health")

    assert status == 200
    assert body == b"ok"
    assert projects() == []


def test_command_without_a_folder_still_serves_the_web_app(start_aquarela):
    start_aquarela()

    status, headers, body = fetch("/")

    assert status == 200
    assert headers.get_content_type() == "text/html"
    assert b"<html" in body.lower()


def test_new_project_is_named_after_its_folder(start_aquarela, folder):
    start_aquarela(folder)

    assert projects()[0]["name"] == folder.name


def test_unknown_non_api_path_falls_back_to_the_web_app(start_aquarela, folder):
    start_aquarela(folder)

    status, headers, body = fetch("/some/client/route")

    assert status == 200
    assert headers.get_content_type() == "text/html"
    assert body == fetch("/")[2]


def test_unknown_api_path_still_answers_a_json_error(start_aquarela, folder):
    start_aquarela(folder)

    status, headers, _ = fetch("/api/no-such-endpoint")

    assert status == 404
    assert headers.get_content_type() == "application/json"


def test_missing_folder_exits_non_zero_without_serving(tmp_path):
    ACTIVE["port"] = pick_free_port()
    env = {
        **os.environ,
        "AQUARELA_DATABASE_URL": f"sqlite:///{tmp_path / 'missing.db'}",
    }

    result = subprocess.run(
        [
            "uv",
            "run",
            "aquarela",
            str(tmp_path / "nope"),
            "--port",
            str(ACTIVE["port"]),
            "--no-browser",
        ],
        cwd=CORE_DIR,
        env=env,
        check=False,
        capture_output=True,
        text=True,
        timeout=STARTUP_TIMEOUT,
        stdin=subprocess.DEVNULL,
    )

    assert result.returncode != 0
    assert str(tmp_path / "nope") in result.stdout + result.stderr
    assert port_is_free()


def test_reopening_a_folder_does_not_scan_it_again(start_aquarela, folder):
    first = start_aquarela(folder)
    first.stop()
    Image.new("RGB", (5, 5), "black").save(folder / "late.jpg")

    start_aquarela(folder)

    project = projects()[0]
    names = [
        item["name"]
        for item in fetch_json(f"/api/projects/{project['id']}/images")["items"]
    ]
    assert sorted(names) == ["a.jpg", "b.png"]
