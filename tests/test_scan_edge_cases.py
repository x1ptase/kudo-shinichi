"""Offline tests for unusual usernames, errors and site entries."""

import threading
import time
from concurrent.futures import Future
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
import requests
from urllib3.exceptions import LocationParseError

from shinichi_project.notify import QueryNotify
from shinichi_project.result import QueryStatus
from shinichi_project.shinichi import get_response, shinichi


class Server(ThreadingHTTPServer):
    request_queue_size = 128


@pytest.fixture()
def server():
    """Run a local server; yield its base URL and the (method, path) requests it received."""
    seen = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            seen.append((self.command, self.path))
            if self.path.startswith("/slow"):
                time.sleep(0.1)
            if self.path.startswith("/moved"):
                self.send_response(302)
                self.send_header("Location", "/slow/login")
            else:
                self.send_response(200)
            self.send_header("Content-Length", "0")
            self.end_headers()

        do_HEAD = do_GET

        def log_message(self, *args):
            pass

    httpd = Server(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_port}", seen
    httpd.shutdown()
    httpd.server_close()


def scan(username, sites):
    sites = {name: {"urlMain": "", "errorType": "status_code", **site} for name, site in sites.items()}
    return {name: data["status"] for name, data in shinichi(username, sites, QueryNotify(), timeout=5).items()}


@pytest.mark.parametrize("username", ["a..b", ".a", "a.", "a" * 64, ".".join(["a" * 60] * 5)])
def test_name_that_cannot_be_a_host_skips_only_that_site(server, username):
    base, _ = server
    result = scan(username, {"Host": {"url": "http://{}.example.invalid/"}, "Path": {"url": base + "/{}"}})
    assert result["Host"].status is QueryStatus.ILLEGAL
    assert result["Path"].status is QueryStatus.CLAIMED


def test_empty_username_is_illegal(server):
    base, seen = server
    assert scan("", {"Path": {"url": base + "/{}"}})["Path"].status is QueryStatus.ILLEGAL
    assert seen == []


@pytest.mark.parametrize("error,context", [
    (requests.exceptions.ConnectTimeout("t"), "Timeout Error"),
    (requests.exceptions.ReadTimeout("t"), "Timeout Error"),
    (requests.exceptions.ProxyError("p"), "Proxy Error"),
    (requests.exceptions.ConnectionError("c"), "Error Connecting"),
    (LocationParseError("bad"), "Invalid URL"),
])
def test_errors_are_named(error, context):
    future = Future()
    future.set_exception(error)
    response, error_context, _ = get_response(future, ["status_code"], "Fake")
    assert response is None
    assert error_context == context


def test_error_type_list_works_like_a_single_value(server):
    base, seen = server
    for error_type in ("response_url", ["response_url"]):
        result = scan("alice", {"Fake": {"url": base + "/moved/{}", "errorType": error_type}})
        assert result["Fake"].status is QueryStatus.AVAILABLE
    scan("alice", {"Fake": {"url": base + "/{}", "errorType": ["status_code"]}})
    assert seen == [("GET", "/moved/alice"), ("GET", "/moved/alice"), ("HEAD", "/alice")]


def test_response_time_leaves_out_the_queue(server):
    base, _ = server
    # 100 requests of 0.1 s on 20 workers: the last ones start after about 0.4 s.
    times = [result.query_time for result in scan("a", {str(i): {"url": base + "/slow/{}"} for i in range(100)}).values()]
    assert min(times) >= 0.1
    assert sorted(times)[50] < 0.25


def test_response_time_includes_redirects(server):
    base, _ = server
    assert scan("a", {"Fake": {"url": base + "/moved/{}"}})["Fake"].query_time >= 0.1
