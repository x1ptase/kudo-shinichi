"""Offline test for stopping a scan with Ctrl-C."""

import json
import os
import signal
import socket
import subprocess
import sys

import pytest


@pytest.mark.skipif(os.name == "nt", reason="SIGINT cannot be sent to one process on Windows")
def test_ctrl_c_does_not_wait_for_pending_requests(tmp_path):
    # Accepts connections at the OS level but never answers, so requests hang.
    with socket.create_server(("127.0.0.1", 0)) as server:
        server.settimeout(20)
        base = f"http://127.0.0.1:{server.getsockname()[1]}"
        site = {"urlMain": base, "url": base + "/{}", "errorType": "status_code", "username_claimed": "a"}
        sites = tmp_path / "sites.json"
        sites.write_text(json.dumps({f"Site{i}": site for i in range(30)}))

        process = subprocess.Popen(
            [sys.executable, "-m", "shinichi_project", "alice", "--json", str(sites), "--timeout", "30"],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        )
        try:
            connection, _ = server.accept()  # The scan has started.
            with connection:
                process.send_signal(signal.SIGINT)
                output, _ = process.communicate(timeout=5)
        finally:
            process.kill()
            process.wait()

    assert process.returncode == 130
    assert "Stopped." in output
    assert "Traceback" not in output
