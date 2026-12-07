"""Release process ownership and credential boundaries; no model substitutes."""

import json
import socket
import sqlite3
from pathlib import Path
from types import SimpleNamespace

import pytest
from mage_med_backend.config import Settings

from scripts import release_audit, start_local


def test_startup_refuses_unrelated_listener_before_starting_any_child(tmp_path):
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        target = listener.getsockname()[1]
        with pytest.raises(OSError):
            start_local.run(tmp_path, target, target + 1, target + 2, 0.1)
        assert not list(tmp_path.iterdir())


def test_independent_worker_does_not_inherit_backend_store_or_tool_secret(monkeypatch):
    monkeypatch.setenv("MAGE_MED_DATABASE_URL", "sqlite:///private-clinical.db")
    monkeypatch.setenv("MAGE_MED_MCP_SIGNING_KEY", "PRIVATE_TOOL_KEY_CANARY" * 3)
    backend, remote = start_local.environment(Settings(), 18000, 19001)
    assert "MAGE_MED_DATABASE_URL" not in remote and "MAGE_MED_MCP_SIGNING_KEY" not in remote
    assert remote["MAGE_MED_A2A_SIGNING_KEY"] == backend["MAGE_MED_A2A_SIGNING_KEY"]
    assert "PRIVATE_TOOL_KEY_CANARY" not in json.dumps(remote)


def test_frontend_proxy_does_not_receive_backend_credentials(monkeypatch):
    monkeypatch.setenv("MAGE_MED_DATABASE_URL", "sqlite:///private.db")
    monkeypatch.setenv("MAGE_MED_MCP_SIGNING_KEY", "PRIVATE_FRONTEND_CANARY")
    monkeypatch.setenv("MAGE_MED_A2A_SIGNING_KEY", "PRIVATE_FRONTEND_CANARY")
    environment = start_local.frontend_environment(18000)
    assert {k for k in environment if k.startswith("MAGE_MED_")} == {"MAGE_MED_BACKEND_PORT"}
    assert "PRIVATE_FRONTEND_CANARY" not in json.dumps(environment)
    assert environment["MAGE_MED_BACKEND_PORT"] == "18000"
    assert environment["VITE_API_BASE_URL"] == ""


def test_preservation_receipt_contains_hashes_not_clinical_rows(tmp_path, monkeypatch):
    database = tmp_path / "operator.sqlite"
    with sqlite3.connect(database) as connection:
        connection.execute("CREATE TABLE notes (body TEXT)")
        connection.execute("INSERT INTO notes VALUES ('PRIVATE_NOTE_CANARY')")
    monkeypatch.setattr(release_audit, "ROOT", tmp_path)
    monkeypatch.setattr(
        release_audit, "Settings", lambda: SimpleNamespace(database_url=f"sqlite:///{database}")
    )
    first = release_audit.snapshot()
    assert first == release_audit.snapshot()
    assert first["operator_tables"]["notes"]["rows"] == 1
    assert "PRIVATE_NOTE_CANARY" not in json.dumps(first)


def test_release_browser_refuses_operator_graph_before_import(tmp_path, monkeypatch, capsys):
    from scripts import browser_dashboard_smoke as browser

    monkeypatch.setenv("MAGE_MED_RELEASE_DEMO", "1")
    monkeypatch.delenv("MAGE_MED_RELEASE_ISOLATED_GRAPH", raising=False)
    monkeypatch.setattr(browser, "ROOT", tmp_path)
    monkeypatch.setattr(
        browser, "Settings", lambda **kwargs: SimpleNamespace(neo4j_uri="bolt://127.0.0.1:7687")
    )

    def forbidden(*args):
        raise AssertionError("operator graph must never reach import/projection")

    monkeypatch.setattr(browser, "prepare", forbidden)
    assert browser.main() == 1
    receipt = json.loads(capsys.readouterr().out)
    body = json.loads(Path(receipt["report"]).read_bytes())
    assert body["failure_code"] == "release_demo_requires_disposable_graph_on_27687"
