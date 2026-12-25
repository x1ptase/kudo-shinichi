"""Offline tests for the progress counter."""

import io
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from shinichi_project.notify import QueryNotify, QueryNotifyPrint
from shinichi_project.shinichi import shinichi


class Recorder(QueryNotify):
    def __init__(self):
        super().__init__()
        self.calls = []

    def progress(self, stage, done, total):
        self.calls.append((stage, done, total))


@pytest.fixture()
def base():
    """Run a local server where only ``alice`` exists, and only under /hit/."""

    class Handler(BaseHTTPRequestHandler):
        def do_HEAD(self):
            self.send_response(200 if self.path == "/hit/alice" else 404)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, *args):
            pass

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_port}"
    httpd.shutdown()
    httpd.server_close()


def make_sites(base):
    common = {"urlMain": base, "errorType": "status_code"}
    return {
        "Hit": {**common, "url": base + "/hit/{}"},
        "Miss1": {**common, "url": base + "/miss/{}"},
        "Miss2": {**common, "url": base + "/miss/{}"},
        "Illegal": {**common, "url": base + "/miss/{}", "regexCheck": "^[0-9]+$"},
    }


def test_progress_counts_only_contacted_sites(base):
    notify = Recorder()
    shinichi("alice", make_sites(base), notify, timeout=5, verify=True)
    assert notify.calls == [
        ("Checking sites", 1, 3),
        ("Checking sites", 2, 3),
        ("Checking sites", 3, 3),
        ("Verifying hits, round 1 of 2", 1, 1),
        ("Verifying hits, round 2 of 2", 1, 1),
    ]


def test_no_progress_when_results_print_one_by_one(base):
    notify = Recorder()
    shinichi("alice", make_sites(base), notify, timeout=5, verify=False)
    assert notify.calls == []


@pytest.mark.parametrize("is_terminal", [True, False])
def test_counter_is_shown_only_in_a_terminal(monkeypatch, capsys, is_terminal):
    stderr = io.StringIO()
    stderr.isatty = lambda: is_terminal
    monkeypatch.setattr("sys.stderr", stderr)
    notify = QueryNotifyPrint()
    notify.progress("Checking sites", 1, 2)
    notify.progress("Checking sites", 2, 2)
    expected = "\rChecking sites: 1/2\r" + " " * len("Checking sites: 2/2") + "\r"
    assert stderr.getvalue() == (expected if is_terminal else "")
    assert capsys.readouterr().out == ""
