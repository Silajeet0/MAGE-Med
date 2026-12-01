"""Shared protocol process fixture. No in-memory transport satisfies A2A acceptance."""

import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest
from httpx2 import Client

A2A_TEST_KEY = "test-only-a2a-delegation-key-at-least-32-characters"


@pytest.fixture(scope="session")
def a2a_process(tmp_path_factory):
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    port = listener.getsockname()[1]
    listener.close()
    origin = f"http://127.0.0.1:{port}"
    directory = tmp_path_factory.mktemp("independent-a2a-process")
    with (directory / "server.log").open("wb") as log:
        process = subprocess.Popen(
            [sys.executable, "-m", "mage_med_a2a_evidence_agent.main"],
            cwd=Path(__file__).parent,
            env={
                **os.environ,
                "MAGE_MED_A2A_ENDPOINT": origin,
                "MAGE_MED_A2A_SIGNING_KEY": A2A_TEST_KEY,
            },
            stdout=log,
            stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
        try:
            with Client(trust_env=False, timeout=0.5) as client:
                for _ in range(200):
                    if process.poll() is not None:
                        raise AssertionError("independent A2A process exited during startup")
                    try:
                        if client.get(origin + "/.well-known/agent-card.json").status_code == 200:
                            break
                    except Exception:
                        pass
                    time.sleep(0.05)
                else:
                    raise AssertionError("independent A2A startup deadline exceeded")
            yield origin, A2A_TEST_KEY, process.pid
        finally:
            process.terminate()
            try:
                process.wait(timeout=8)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=4)
