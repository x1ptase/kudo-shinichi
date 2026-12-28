"""Offline tests for the HEAD to GET fallback and for bot-check detection."""

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from shinichi_project.notify import QueryNotify
from shinichi_project.result import QueryStatus
from shinichi_project.shinichi import shinichi


@pytest.fixture()
def check():
    """Return a function that scans one fake site for ``alice``, plus the requests seen."""
    state = {}
    seen = []

    class Handler(BaseHTTPRequestHandler):
        def respond(self):
            seen.append((self.command, self.path))
            code, body, headers = state["head" if self.command == "HEAD" else "get"](self.path)
            self.send_response(code)
            for name, value in headers.items():
                self.send_header(name, value)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body.encode())

        do_GET = do_HEAD = respond

        def log_message(self, *args):
            pass

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True).start()
    base = f"http://127.0.0.1:{httpd.server_port}"

    def run(head, get, error_type="status_code", **site):
        state.update(head=head, get=get)
        seen.clear()
        data = {"Fake": {"urlMain": base, "url": base + "/{}", "errorType": error_type, **site}}
        if error_type == "message":
            data["Fake"].setdefault("errorMsg", "no such user")
        return shinichi("alice", data, QueryNotify(), timeout=5)["Fake"]["status"].status

    yield run, seen
    httpd.shutdown()
    httpd.server_close()


def by_name(path):
    return (200, "", {}) if path.endswith("alice") else (404, "", {})


@pytest.mark.parametrize("code", [405, 501])
def test_head_refused_falls_back_to_get(check, code):
    run, seen = check
    assert run(lambda path: (code, "", {}), by_name) is QueryStatus.CLAIMED
    assert [method for method, _ in seen] == ["HEAD", "GET"]


def test_fallback_still_sees_a_missing_user(check):
    run, _ = check
    assert run(lambda path: (405, "", {}), lambda path: (404, "", {})) is QueryStatus.AVAILABLE


def test_no_second_request_when_head_works(check):
    run, seen = check
    assert run(by_name, by_name) is QueryStatus.CLAIMED
    assert [method for method, _ in seen] == ["HEAD"]


def test_no_fallback_when_the_site_asks_for_a_method(check):
    run, seen = check
    assert run(lambda path: (405, "", {}), by_name, request_method="HEAD") is QueryStatus.AVAILABLE
    assert [method for method, _ in seen] == ["HEAD"]


@pytest.mark.parametrize("page", [
    'name="jsc_token"',
    "fetch('/validate-captcha', {",
    "<title>Client Challenge</title>",
    "window.POW_CHALLENGE_DATA=",
    "<h1>Just a moment...</h1>",
    "<title>Security Verification</title>",
    'onload="onCaptchaScriptLoaded()"',
    "SlardarWAF",
])
@pytest.mark.parametrize("code", [200, 202, 403])
def test_bot_check_page_is_blocked(check, page, code):
    run, _ = check
    assert run(lambda path: (code, page, {}), lambda path: (code, page, {}), error_type="message") is QueryStatus.WAF


@pytest.mark.parametrize("error_type", ["status_code", "message"])
def test_cloudflare_header_is_blocked(check, error_type):
    run, _ = check
    page = (200, "profile", {"cf-mitigated": "challenge"})
    assert run(lambda path: page, lambda path: page, error_type=error_type) is QueryStatus.WAF
