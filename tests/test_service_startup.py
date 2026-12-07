"""Actual owned-process readiness, collision, failure and cleanup regressions."""

import json
import os
import socket
import subprocess
import sys
import time
from contextlib import ExitStack
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

import pytest
from mage_med_backend.demo import port, worker


@pytest.mark.parametrize("platform, expected_flags", [("linux", 0), ("win32", 0x08000000)])
def test_worker_creation_flags_are_available_only_on_windows(
    tmp_path, monkeypatch, platform, expected_flags
):
    import subprocess
    import sys

    class ProcessCreationReached(Exception):
        pass

    def capture_process(*args, **kwargs):
        assert kwargs["creationflags"] == expected_flags
        raise ProcessCreationReached

    if platform == "win32":
        monkeypatch.setattr(subprocess, "CREATE_NO_WINDOW", expected_flags, raising=False)
    else:
        monkeypatch.delattr(subprocess, "CREATE_NO_WINDOW", raising=False)
    monkeypatch.setattr(subprocess, "Popen", capture_process)
    with monkeypatch.context() as platform_patch:
        platform_patch.setattr(sys, "platform", platform)
        with ExitStack() as stack, pytest.raises(ProcessCreationReached):
            worker(
                stack,
                tmp_path,
                "flags",
                [],
                dict(os.environ),
                f"http://127.0.0.1:{port()}/ready",
            )


class Healthy(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()

    def log_message(self, *args):
        pass


def test_unrelated_healthy_listener_cannot_validate_owned_worker(tmp_path):
    server = ThreadingHTTPServer(("127.0.0.1", 0), Healthy)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with ExitStack() as stack, pytest.raises(RuntimeError, match="probe_port_in_use"):
            worker(
                stack,
                tmp_path,
                "probe",
                ["-c", "raise SystemExit(0)"],
                dict(os.environ),
                f"http://127.0.0.1:{server.server_port}/ready",
            )
        assert not (tmp_path / "probe.log").exists()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(5)


def test_real_child_readiness_and_exit_cleanup(tmp_path):
    target = port()
    program = (
        "from http.server import BaseHTTPRequestHandler, HTTPServer\n"
        "class H(BaseHTTPRequestHandler):\n"
        " def do_GET(self): self.send_response(200); self.end_headers()\n"
        " def log_message(self,*a): pass\n"
        f"HTTPServer(('127.0.0.1',{target}),H).serve_forever()\n"
    )
    with ExitStack() as stack:
        worker(
            stack,
            tmp_path,
            "healthy",
            ["-c", program],
            dict(os.environ),
            f"http://127.0.0.1:{target}/ready",
            startup_timeout_seconds=15,
        )
    import socket

    with socket.socket() as client:
        assert client.connect_ex(("127.0.0.1", target)) != 0


def test_real_worker_owns_server_pid_and_retains_virtualenv_packages(tmp_path, monkeypatch):
    target = port()
    receipt = tmp_path / "interpreter.json"
    owned = []
    real_popen = subprocess.Popen

    def record_process(*args, **kwargs):
        process = real_popen(*args, **kwargs)
        owned.append(process.pid)
        return process

    monkeypatch.setattr(subprocess, "Popen", record_process)
    program = (
        "import os,sys,json,pydantic\n"
        "from pathlib import Path\n"
        f"Path({str(receipt)!r}).write_text(json.dumps(dict(pid=os.getpid(),prefix=sys.prefix,pydantic=pydantic.__version__)))\n"
        "from http.server import BaseHTTPRequestHandler,HTTPServer\n"
        "class H(BaseHTTPRequestHandler):\n"
        " def do_GET(self): self.send_response(200); self.end_headers()\n"
        " def log_message(self,*a): pass\n"
        f"HTTPServer(('127.0.0.1',{target}),H).serve_forever()\n"
    )
    with ExitStack() as stack:
        worker(
            stack,
            tmp_path,
            "actual-interpreter",
            ["-c", program],
            dict(os.environ),
            f"http://127.0.0.1:{target}/ready",
            startup_timeout_seconds=15,
        )
        actual = json.loads(receipt.read_bytes())
        assert actual["pid"] == owned[0]
        assert actual["prefix"] == sys.prefix
        import pydantic

        assert actual["pydantic"] == pydantic.__version__
    with socket.socket() as client:
        assert client.connect_ex(("127.0.0.1", target)) != 0


@pytest.mark.parametrize("exits", [True, False])
def test_child_exit_and_deadline_are_explicit_and_cleaned_up(tmp_path, exits):
    started = time.monotonic()
    expected = "probe_startup_failed" if exits else "probe_startup_timeout"
    with ExitStack() as stack, pytest.raises(RuntimeError, match=expected):
        worker(
            stack,
            tmp_path,
            "probe",
            ["-c", "raise SystemExit(2)" if exits else "import time; time.sleep(60)"],
            dict(os.environ),
            f"http://127.0.0.1:{port()}/ready",
            startup_timeout_seconds=5 if exits else 0.2,
        )
    assert time.monotonic() - started < 10


@pytest.mark.parametrize("value", [0, -1, float("nan"), 121])
def test_startup_timeout_validation_precedes_process_creation(tmp_path, value):
    with ExitStack() as stack, pytest.raises(ValueError, match="worker_startup_timeout_invalid"):
        worker(
            stack,
            tmp_path,
            "probe",
            [],
            {},
            "http://127.0.0.1:1/ready",
            startup_timeout_seconds=value,
        )
    assert not (tmp_path / "probe.log").exists()


@pytest.mark.parametrize(
    "endpoint", ["http://outside.invalid:80", "https://127.0.0.1:1", "file:///tmp/x"]
)
def test_worker_cannot_probe_external_or_non_http_services(tmp_path, endpoint):
    with ExitStack() as stack, pytest.raises(ValueError, match="worker_readiness_endpoint"):
        worker(stack, tmp_path, "probe", [], {}, endpoint)
    assert not (tmp_path / "probe.log").exists()
