"""Start real API/protocol/UI workers and exercise the dashboard in Chrome."""

import json
import os
import secrets
import subprocess
import time
from contextlib import ExitStack
from urllib.parse import urlsplit
from uuid import UUID, uuid4

from httpx2 import Client
from mage_med_backend.auth import AuthService
from mage_med_backend.config import Settings
from mage_med_backend.database import create_sqlite_engine
from mage_med_backend.importing import FhirImportService
from mage_med_backend.retrieval.store import RetrievalStore

from scripts.run_clinical_demo import ROOT, load_case, port, prepare, stop, worker
from scripts.start_local import frontend_environment


def main():
    directory = ROOT / "var/browser-smoke" / str(uuid4())
    directory.mkdir(parents=True)
    report = {"status": "blocked", "synthetic": True, "test_doubles": False}
    try:
        case = load_case()
        settings = Settings(
            database_url=f"sqlite:///{directory / 'app.sqlite'}",
            embedding_index_root=directory / "indexes",
        )
        if os.environ.get("MAGE_MED_RELEASE_DEMO") == "1" and (
            os.environ.get("MAGE_MED_RELEASE_ISOLATED_GRAPH") != "1"
            or urlsplit(settings.neo4j_uri).port != 27687
        ):
            raise RuntimeError("release_demo_requires_disposable_graph_on_27687")
        prepared = prepare(settings, case)
        report["preparation"] = prepared
        backend_port, a2a_port, ui_port, debug_port = port(), port(), port(), port()
        password = secrets.token_urlsafe(48)
        engine = create_sqlite_engine(settings.database_url)
        reference_mode = os.environ.get("MAGE_MED_BROWSER_REFERENCE") == "1"
        if reference_mode:
            from mage_med_backend.embeddings import create_embedding_provider
            from mage_med_backend.embeddings.service import EmbeddingService
            from mage_med_backend.reference.graph import ReferenceGraphService
            from mage_med_backend.reference.service import ReferenceCorpusService
            from mage_med_contracts.embeddings import EmbeddingScope
            from mage_med_knowledge_graph import create_neo4j_driver
            from mage_med_knowledge_graph.reference import ReferenceGraphRepository

            embeddings = EmbeddingService(
                engine, create_embedding_provider(settings), settings.embedding_index_root
            )
            corpus = ReferenceCorpusService(engine, embeddings)
            corpus.import_package(ROOT / "data/reference/medlineplus-diabetes/1.0.0/manifest.json")
            report["reference_index"] = embeddings.build(
                EmbeddingScope(
                    kind="reference", corpus_id="medlineplus-diabetes", corpus_version="1.0.0"
                )
            ).model_dump(mode="json")
            graph_driver = create_neo4j_driver(
                uri=settings.neo4j_uri,
                username=settings.neo4j_username,
                password=settings.neo4j_password,
                timeout_seconds=5,
            )
            try:
                report["reference_graph"] = (
                    ReferenceGraphService(
                        corpus,
                        ReferenceGraphRepository(graph_driver, database=settings.neo4j_database),
                    )
                    .synchronize_reference(
                        "medlineplus-diabetes", "1.0.0", patient_id=UUID(case["patient_id"])
                    )
                    .model_dump(mode="json")
                )
            finally:
                graph_driver.close()
        foreign_import = FhirImportService(engine, max_bytes=1048576).import_bytes(
            json.dumps(
                {
                    "resourceType": "Patient",
                    "id": "synthetic-ui-isolation",
                    "name": [{"given": ["SYNTHETIC"], "family": "UI_ISOLATION"}],
                }
            ).encode(),
            original_filename="synthetic-ui-isolation.json",
            source_locator="synthetic://browser/isolation",
            dataset_id="browser-isolation-patient",
            dataset_version="1.0.0",
            synthetic_seed=20261202,
        )
        foreign_patient = next(
            r.normalized_id for r in foreign_import.resources if r.resource_type == "Patient"
        )
        assert foreign_patient is not None
        AuthService(engine).create_user(
            "browser-reviewer", password, "Admin", [UUID(case["patient_id"])]
        )
        AuthService(engine).create_user(
            "browser-restricted", password, "Clinician", [UUID(case["patient_id"])]
        )
        base = f"http://127.0.0.1:{backend_port}"
        a2a = f"http://127.0.0.1:{a2a_port}"
        env = {
            **os.environ,
            "MAGE_MED_DATABASE_URL": settings.database_url,
            "MAGE_MED_RUNTIME_MLFLOW_DATABASE": str(directory / "mlflow.db"),
            "MAGE_MED_RUNTIME_MLFLOW_ARTIFACTS": str(directory / "mlflow-artifacts"),
            "MAGE_MED_EMBEDDING_INDEX_ROOT": str(settings.embedding_index_root),
            "MAGE_MED_EMBEDDING_CACHE_ROOT": str(settings.embedding_cache_root.resolve()),
            "MAGE_MED_MCP_SIGNING_KEY": secrets.token_urlsafe(48),
            "MAGE_MED_MCP_ENDPOINT": base + "/mcp",
            "MAGE_MED_MCP_TIMEOUT_SECONDS": "120",
            "MAGE_MED_A2A_ENDPOINT": a2a,
            "MAGE_MED_A2A_SIGNING_KEY": secrets.token_urlsafe(48),
            "MAGE_MED_A2A_TIMEOUT_SECONDS": "180",
        }
        evidence_env = {
            key: value for key, value in os.environ.items() if not key.startswith("MAGE_MED_")
        }
        evidence_env.update(
            {
                key: env[key]
                for key in (
                    "MAGE_MED_A2A_ENDPOINT",
                    "MAGE_MED_A2A_SIGNING_KEY",
                    "MAGE_MED_A2A_TIMEOUT_SECONDS",
                )
            }
        )
        with ExitStack() as stack:
            worker(
                stack,
                directory,
                "a2a",
                ["-m", "mage_med_a2a_evidence_agent.main"],
                evidence_env,
                a2a + "/.well-known/agent-card.json",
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
                    str(backend_port),
                    "--no-access-log",
                ],
                env,
                base + "/api/v1/health/live",
                startup_timeout_seconds=120,
            )
            log = stack.enter_context((directory / "vite.log").open("wb"))
            ui = subprocess.Popen(
                [
                    "node",
                    str(ROOT / "node_modules/vite/bin/vite.js"),
                    "--host",
                    "127.0.0.1",
                    "--port",
                    str(ui_port),
                    "--strictPort",
                ],
                cwd=ROOT / "apps/frontend",
                env=frontend_environment(backend_port),
                stdout=log,
                stderr=log,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
            stack.callback(stop, ui)
            with Client(trust_env=False, timeout=1) as ready:
                for _ in range(100):
                    try:
                        if ready.get(f"http://127.0.0.1:{ui_port}").status_code == 200:
                            break
                    except Exception:
                        pass
                    time.sleep(0.1)
                else:
                    raise RuntimeError("ui_startup_timeout")
            report["status"] = "failed"
            result = subprocess.run(
                ["node", str(ROOT / "scripts/dashboard_browser_smoke.mjs")],
                input=json.dumps(
                    {
                        "url": f"http://127.0.0.1:{ui_port}",
                        "username": "browser-reviewer",
                        "password": password,
                        "patient": case["patient_id"],
                        "foreignPatient": str(foreign_patient),
                        "restrictedUsername": "browser-restricted",
                        "question": "Summarize HbA1c with reference context."
                        if reference_mode
                        else case["question"],
                        "reference": reference_mode,
                        "directory": str(directory),
                        "debugPort": debug_port,
                        "chrome": os.environ.get("MAGE_MED_CHROME_BIN"),
                    }
                ),
                text=True,
                capture_output=True,
                timeout=700,
            )
            browser = json.loads(result.stdout.strip().splitlines()[-1])
            report["browser"] = browser
            if result.returncode:
                raise RuntimeError("browser_failed")
            with Client(base_url=base, trust_env=False, timeout=120) as client:
                token = client.post(
                    "/api/v1/auth/login",
                    json={"username": "browser-reviewer", "password": password},
                ).json()["access_token"]
                headers = {
                    "Authorization": "Bearer " + token,
                    "X-Patient-Scope": case["patient_id"],
                }
                runs = client.get(
                    f"/api/v1/patients/{case['patient_id']}/runs", headers=headers
                ).json()["items"]
                assert len(runs) == 1 and runs[0]["status"] == "COMPLETED"
                run = runs[0]["context"]["workflow_id"]
                view = client.get(
                    f"/api/v1/patients/{case['patient_id']}/runs/{run}", headers=headers
                ).json()
                assert view["review"]["status"] == "accepted" and view["review_packet"]
                if reference_mode:
                    packet = view["review_packet"]
                    assert packet["evidence_package"]["external_reference_evidence"]
                    assert (
                        packet["verification"]["reference_report"]["reference_integrity"]
                        == "passed"
                    )
                    report["reference_chunks"] = len(
                        packet["evidence_package"]["external_reference_evidence"]
                    )
                    events = client.get(
                        f"/api/v1/patients/{case['patient_id']}/runs/{run}/trace", headers=headers
                    ).json()
                    assert sum(e["event"] == "mcp_server_call" for e in events) == 6
                    assert any(e["event"] == "a2a_completed" for e in events)
                    report["actual_mcp_server_calls"] = 6
                    report["generation_metrics"] = packet["generation"]["metrics"]
                history = client.get(
                    f"/api/v1/patients/{case['patient_id']}/runs/{run}/review-history",
                    headers=headers,
                ).json()
                assert len(history) == 1 and history[0]["decision"] == "APPROVE"
                assert (
                    RetrievalStore(engine).snapshot(UUID(case["patient_id"])).fingerprint
                    == prepared["source_fingerprint"]
                )
                report.update(
                    status="passed",
                    workflow_id=run,
                    source_fingerprint_unchanged=True,
                    review_events=len(history),
                    model=view["review_packet"]["generation"]["model_info"]["model"],
                )
                if os.environ.get("MAGE_MED_RELEASE_DEMO") == "1":
                    if not reference_mode:
                        raise RuntimeError("release_demo_requires_reference_mode")
                    from scripts.release_demo_checks import check

                    report["release"] = check(
                        directory,
                        client,
                        headers,
                        case["patient_id"],
                        run,
                        view,
                        case["as_of"],
                        password,
                        str(foreign_patient),
                    )
                    assert (
                        RetrievalStore(engine).snapshot(UUID(case["patient_id"])).fingerprint
                        == prepared["source_fingerprint"]
                    )
        engine.dispose()
    except Exception as exc:
        if report["status"] == "passed":
            report["status"] = "failed"
        report["failure_type"] = type(exc).__name__
        if isinstance(exc, RuntimeError) and str(exc).replace("_", "").isalnum():
            report["failure_code"] = str(exc)
    (directory / "report.json").write_text(json.dumps(report, indent=2))
    print(json.dumps({"status": report["status"], "report": str(directory / "report.json")}))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
