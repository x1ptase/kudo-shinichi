"""Offline tests for usernames with characters that mean something in URLs or paths."""

import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from shinichi_project.export import output_path, write_txt
from shinichi_project.notify import QueryNotify
from shinichi_project.result import QueryStatus
from shinichi_project.shinichi import shinichi


@pytest.fixture()
def server():
    """Run a local server; yield its base URL and the list of (path, body) it received."""
    seen = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            seen.append((self.path, body.decode()))
            self.send_response(200)
            self.send_header("Content-Length", "0")
            self.end_headers()

        do_HEAD = do_POST = do_GET

        def log_message(self, *args):
            pass

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_port}", seen
    httpd.shutdown()
    httpd.server_close()


def scan(username, **site):
    site_data = {"Fake": {"urlMain": "", "errorType": "status_code", **site}}
    return shinichi(username, site_data, QueryNotify(), timeout=5)["Fake"]


@pytest.mark.parametrize("username,encoded", [
    ("john_doe-1.x", "john_doe-1.x"),
    ("john doe", "john%20doe"),
    ("a?b#c/../d", "a%3Fb%23c%2F..%2Fd"),
    ("a&b=c+d", "a%26b%3Dc%2Bd"),
    ("100%", "100%25"),
    ("Émile", "%C3%89mile"),
])
def test_username_is_encoded_in_urls(server, username, encoded):
    base, seen = server
    result = scan(username, url=base + "/u/{}")
    assert result["url_user"] == f"{base}/u/{encoded}"
    scan(username, url=base + "/u/{}", urlProbe=base + "/api?name={}")
    assert [path for path, _ in seen] == [f"/u/{encoded}", f"/api?name={encoded}"]


def test_payload_keeps_username_as_typed(server):
    base, seen = server
    scan("a/b c", url=base + "/{}", urlProbe=base + "/api", request_method="POST", request_payload={"name": "{}"})
    assert seen == [("/api", '{"name": "a/b c"}')]


@pytest.mark.parametrize("field", ["url", "urlProbe"])
def test_username_cannot_change_the_host(server, field):
    base, seen = server
    site = {"url": base + "/{}", field: "http://{}.example.invalid/"}
    # Without the check this would contact the local server instead of the site.
    result = scan(base.removeprefix("http://") + "/x", **site)
    assert result["status"].status is QueryStatus.ILLEGAL
    assert seen == []


def test_output_file_stays_in_folder(tmp_path):
    path = output_path("../a/b:c", "txt", str(tmp_path))
    write_txt(path, {})
    assert os.listdir(tmp_path) == ["..%2Fa%2Fb%3Ac.txt"]


def test_plain_username_keeps_its_file_name():
    assert output_path("john.doe", "csv") == "john.doe.csv"
