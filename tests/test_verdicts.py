"""Offline tests for how responses become verdicts, using a local HTTP server."""

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from shinichi_project.notify import QueryNotify
from shinichi_project.result import QueryStatus
from shinichi_project.shinichi import shinichi

MISSING = "no such user"
CLOUDFLARE = '<span id="challenge-error-text">'


@pytest.fixture()
def check():
    """Return a function that scans one fake site for the username ``alice``.

    ``real`` and ``other`` are the (status code, body) answers for ``alice``
    and for every other name.
    """
    answers = {}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            code, body = answers["real" if self.path == "/alice" else "other"]
            self.send_response(code)
            if 300 <= code < 400:
                self.send_header("Location", "/login")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body.encode())

        do_HEAD = do_GET

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"

    def run(error_type, real, other=(404, MISSING), verify=False, **site):
        answers.update(real=real, other=other)
        if error_type == "message":
            site.setdefault("errorMsg", MISSING)
        site_data = {"Fake": {"urlMain": base, "url": base + "/{}", "errorType": error_type, **site}}
        return shinichi("alice", site_data, QueryNotify(), timeout=5, verify=verify)["Fake"]["status"]

    yield run
    server.shutdown()
    server.server_close()


@pytest.mark.parametrize("error_type", ["status_code", "message", "response_url"])
@pytest.mark.parametrize("code", [401, 403, 408, 429, 500, 503])
def test_blocked_or_failed_is_unknown(check, error_type, code):
    result = check(error_type, (code, "oops"))
    assert result.status is QueryStatus.UNKNOWN
    assert str(code) in result.context


@pytest.mark.parametrize("error_type,answer,expected", [
    ("status_code", (200, "profile"), QueryStatus.CLAIMED),
    ("status_code", (404, ""), QueryStatus.AVAILABLE),
    ("message", (200, "profile"), QueryStatus.CLAIMED),
    ("message", (200, MISSING), QueryStatus.AVAILABLE),
    ("message", (500, MISSING), QueryStatus.AVAILABLE),
    ("message", (403, CLOUDFLARE), QueryStatus.WAF),
    ("response_url", (200, "profile"), QueryStatus.CLAIMED),
    ("response_url", (302, ""), QueryStatus.AVAILABLE),
])
def test_conclusive_answers(check, error_type, answer, expected):
    assert check(error_type, answer).status is expected


@pytest.mark.parametrize("error_code", [500, [410, 500]])
def test_declared_error_code_means_available(check, error_code):
    assert check("status_code", (500, ""), errorCode=error_code).status is QueryStatus.AVAILABLE


@pytest.mark.parametrize("other,expected", [
    ((404, ""), QueryStatus.CLAIMED),
    ((200, "profile"), QueryStatus.UNKNOWN),
    ((429, ""), QueryStatus.UNKNOWN),
    ((503, ""), QueryStatus.UNKNOWN),
])
def test_verify_needs_random_names_to_be_missing(check, other, expected):
    assert check("status_code", (200, "profile"), other=other, verify=True).status is expected
