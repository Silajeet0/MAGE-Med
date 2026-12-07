"""Start owned API/MCP, independent A2A and Vite; Neo4j/Ollama stay operator-owned."""

import argparse
import json
import os
import secrets
import socket
import subprocess
import sys
import time
from contextlib import ExitStack
from pathlib import Path
from uuid import uuid4

from mage_med_backend.config import Settings
from mage_med_backend.demo import ROOT, stop, worker


def environment(
    settings: Settings, api_port: int, a2a_port: int
) -> tuple[dict[str, str], dict[str, str]]:
    """The independent worker receives only its own delegation configuration."""
    mcp_key = (
        settings.mcp_signing_key.get_secret_value()
        if settings.mcp_signing_key
        else secrets.token_urlsafe(48)
    )
    a2a_key = (
        settings.a2a_signing_key.get_secret_value()
        if settings.a2a_signing_key
        else secrets.token_urlsafe(48)
    )
    backend = {
        **os.environ,
        "MAGE_MED_MCP_SIGNING_KEY": mcp_key,
        "MAGE_MED_MCP_ENDPOINT": f"http://127.0.0.1:{api_port}/mcp",
        "MAGE_MED_A2A_SIGNING_KEY": a2a_key,
        "MAGE_MED_A2A_ENDPOINT": f"http://127.0.0.1:{a2a_port}",
        "MAGE_MED_BACKEND_PORT": str(api_port),
    }
    evidence = {k: v for k, v in os.environ.items() if not k.startswith("MAGE_MED_")}
    evidence.update({k: backend[k] for k in ("MAGE_MED_A2A_SIGNING_KEY", "MAGE_MED_A2A_ENDPOINT")})
    evidence["MAGE_MED_A2A_TIMEOUT_SECONDS"] = str(settings.a2a_timeout_seconds)
    return backend, evidence


def require_free(port: int) -> None:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", port))


def frontend_environment(api_port: int) -> dict[str, str]:
    """The development UI proxy needs no clinical-store or protocol credentials."""
    return {
        **{key: value for key, value in os.environ.items() if not key.startswith("MAGE_MED_")},
        "MAGE_MED_BACKEND_PORT": str(api_port),
        "VITE_API_BASE_URL": "",
    }


def run(directory: Path, api: int, a2a: int, ui: int, duration: float | None) -> None:
    from httpx2 import Client, HTTPError

    # Validate every port before starting any service; never attach to unrelated listeners.
    for target in (api, a2a, ui):
        require_free(target)
    backend_env, evidence_env = environment(Settings(), api, a2a)
    with ExitStack() as stack:
        worker(
            stack,
            directory,
            "evidence",
            ["-m", "mage_med_a2a_evidence_agent.main"],
            evidence_env,
            f"http://127.0.0.1:{a2a}/.well-known/agent-card.json",
            startup_timeout_seconds=120,
        )
        worker(
            stack,
            directory,
            "backend",
            [
                "-m",
                "uvicorn",
                "mage_med_backend.main:app",
                "--host",
                "127.0.0.1",
                "--port",
                str(api),
                "--no-access-log",
            ],
            backend_env,
            f"http://127.0.0.1:{api}/api/v1/health/live",
            startup_timeout_seconds=120,
        )
        log = stack.enter_context((directory / "frontend.log").open("wb"))
        process = subprocess.Popen(
            [
                "node",
                str(ROOT / "node_modules/vite/bin/vite.js"),
                "--host",
                "127.0.0.1",
                "--port",
                str(ui),
                "--strictPort",
            ],
            cwd=ROOT / "apps/frontend",
            env=frontend_environment(api),
            stdout=log,
            stderr=log,
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
        )
        stack.callback(stop, process)
        deadline = time.monotonic() + 120
        with Client(trust_env=False, timeout=2) as client:
            while time.monotonic() < deadline:
                if process.poll() is not None:
                    raise RuntimeError("frontend_startup_failed")
                try:
                    if client.get(f"http://127.0.0.1:{ui}").status_code == 200:
                        break
                except HTTPError:
                    pass
                time.sleep(0.2)
            else:
                raise TimeoutError("frontend_startup_timeout")
            # Storage connectivity has its own Neo4j deadline; the short UI
            # polling timeout must not truncate a genuine cold health check.
            health = client.get(f"http://127.0.0.1:{api}/api/v1/health/ready", timeout=15)
        receipt = {
            "application": "available",
            "frontend": "available",
            "storage_connectivity": health.json(),
            "storage_http_status": health.status_code,
            "a2a": "agent_card_discovered_task_not_yet_exercised",
            "mcp": "mounted_in_api_requires_authorized_workflow_probe",
            "model_faiss_reference_mlflow": "verify_separately_with_authenticated_status_and_demo",
            "complete_workflow_verified": False,
            "urls": {"ui": f"http://127.0.0.1:{ui}", "api": f"http://127.0.0.1:{api}"},
        }
        (directory / "startup.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
        print(json.dumps(receipt), flush=True)
        print(
            "Owned services running; Ctrl+C stops only these children. "
            "External graph/model services are untouched.",
            flush=True,
        )
        until = time.monotonic() + duration if duration is not None else None
        while until is None or time.monotonic() < until:
            if process.poll() is not None:
                raise RuntimeError("frontend_exited")
            time.sleep(0.5)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--api-port", type=int, default=8000)
    parser.add_argument("--a2a-port", type=int, default=9001)
    parser.add_argument("--ui-port", type=int, default=5173)
    parser.add_argument("--run-for-seconds", type=float, help="Bounded startup/cleanup check only")
    args = parser.parse_args()
    ports = (args.api_port, args.a2a_port, args.ui_port)
    if len(set(ports)) != 3 or any(not 1024 <= p <= 65535 for p in ports):
        parser.error("three distinct unprivileged ports required")
    if args.run_for_seconds is not None and not 0 < args.run_for_seconds <= 3600:
        parser.error("duration must be finite and within (0,3600]")
    directory = (args.output or ROOT / "var/local-sessions" / str(uuid4())).resolve()
    directory.mkdir(parents=True, exist_ok=False)
    try:
        run(directory, *ports, args.run_for_seconds)
    except KeyboardInterrupt:
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
