"""Command-line entry point for local MAGE-Med workflows."""

import argparse
import asyncio
import json
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

from mage_med_contracts import FhirImportReport, NoteType, SourceFormat, TextImportReport
from mage_med_knowledge_graph import Neo4jGraphRepository, create_neo4j_driver

from mage_med_backend.clinical_data import ClinicalDataService
from mage_med_backend.config import Settings
from mage_med_backend.database import create_sqlite_engine
from mage_med_backend.embeddings import create_embedding_provider
from mage_med_backend.graph_sync import GraphSyncError, GraphSyncService
from mage_med_backend.importing import (
    ClinicalTextService,
    FhirImportRejected,
    FhirImportService,
    TextImportRejected,
)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="mage-med")
    subparsers = parser.add_subparsers(dest="command", required=True)
    user_parser = subparsers.add_parser(
        "create-user", help="Provision a local account; password is prompted"
    )
    user_parser.add_argument("--username", required=True)
    user_parser.add_argument("--role", required=True, choices=["Clinician", "Researcher", "Admin"])
    user_parser.add_argument("--patient-id", action="append", type=UUID, default=[])
    mcp_parser = subparsers.add_parser(
        "mcp-inspect", help="Inspect five MCP tools by running the real bounded workflow"
    )
    mcp_parser.add_argument("--patient-id", required=True, type=UUID)
    mcp_parser.add_argument("--as-of", default=None)
    mcp_parser.add_argument("--output", type=Path, default=Path("var/mcp-inspection.json"))
    subparsers.add_parser(
        "cache-embedding-model", help="Explicitly download pinned pretrained safe weights"
    )
    import_parser = subparsers.add_parser("import-fhir", help="Import local FHIR R4 JSON")
    import_parser.add_argument("path", type=Path)
    import_parser.add_argument("--dataset-id", default="local-fhir-r4")
    import_parser.add_argument("--dataset-version", default="1")
    import_parser.add_argument("--synthetic-seed", type=int)
    text_parser = subparsers.add_parser(
        "import-text", help="Import local TXT, CSV, or JSON clinical notes"
    )
    text_parser.add_argument("path", type=Path)
    text_parser.add_argument("--dataset-id", default="local-clinical-text")
    text_parser.add_argument("--dataset-version", default="1")
    text_parser.add_argument("--synthetic", action="store_true")
    text_parser.add_argument("--synthetic-seed", type=int)
    text_parser.add_argument("--allow-unlinked", action="store_true")
    text_parser.add_argument("--note-id")
    text_parser.add_argument("--patient-id")
    text_parser.add_argument("--encounter-id")
    text_parser.add_argument("--note-type", choices=[item.value for item in NoteType])
    text_parser.add_argument("--title")
    text_parser.add_argument("--source-label")
    text_parser.add_argument("--authored-at")
    quality_parser = subparsers.add_parser(
        "data-quality-report", help="Print a human-readable SQLite data quality report"
    )
    quality_parser.add_argument("--dataset-id")
    graph_parser = subparsers.add_parser(
        "graph-sync", help="Synchronize canonical SQLite patient records into Neo4j"
    )
    graph_parser.add_argument("--patient-id", type=UUID)
    graph_parser.add_argument(
        "--rebuild",
        action="store_true",
        help="Explicitly report this atomic replacement as a rebuild",
    )
    reference = subparsers.add_parser(
        "import-reference-corpus", help="Validate/import a versioned local reference package"
    )
    reference.add_argument("path", type=Path)
    reference_index = subparsers.add_parser(
        "index-reference-corpus", help="Build/reload the existing FAISS reference index"
    )
    reference_index.add_argument("corpus_id")
    reference_index.add_argument("corpus_version")
    for name, help_text in (
        ("reference-graph-sync", "Rebuild a corpus-scoped reference projection"),
        ("reference-paths", "Read source-verified patient-to-reference graph paths"),
    ):
        reference_graph_parser = subparsers.add_parser(name, help=help_text)
        reference_graph_parser.add_argument("corpus_id")
        reference_graph_parser.add_argument("corpus_version")
        reference_graph_parser.add_argument(
            "--patient-id", type=UUID, required=name == "reference-paths"
        )
        if name == "reference-paths":
            reference_graph_parser.add_argument("--limit", type=int, default=25)
    return parser


def main() -> None:
    """Run a bounded CLI workflow and emit a JSON report."""

    args = _build_parser().parse_args()
    settings = Settings()
    if args.command == "create-user":
        import getpass

        from mage_med_backend.auth import AuthService

        password = getpass.getpass("Local password (12+ characters): ")
        if password != getpass.getpass("Confirm password: "):
            raise SystemExit("password confirmation does not match")
        engine = create_sqlite_engine(settings.database_url)
        try:
            user = AuthService(engine).create_user(
                args.username, password, args.role, args.patient_id
            )
            print(user.model_dump_json())
        finally:
            engine.dispose()
        return
    if args.command == "mcp-inspect":
        from mage_med_backend.harness.mcp_inspect import inspect_mcp

        try:
            as_of = datetime.fromisoformat(args.as_of) if args.as_of else datetime.now(UTC)
            if as_of.tzinfo is None:
                raise ValueError("as-of requires a timezone")
            mcp_report = asyncio.run(inspect_mcp(settings, args.patient_id, as_of))
        except (ValueError, LookupError) as exc:
            raise SystemExit(
                "MCP inspection requires a valid scoped patient and timestamp"
            ) from exc
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(mcp_report, indent=2), encoding="utf-8")
        print(
            json.dumps(
                {key: value for key, value in mcp_report.items() if key not in {"tools", "trace"}}
            )
        )
        if mcp_report["status"] != "run":
            raise SystemExit(1)
        return
    if args.command == "cache-embedding-model":
        from mage_med_retrieval.embedding import EmbeddingUnavailable

        try:
            provider = create_embedding_provider(settings)
            provider.cache_weights()
        except EmbeddingUnavailable as exc:
            raise SystemExit(str(exc)) from exc
        print(provider.status().model_dump_json())
        return
    engine = create_sqlite_engine(settings.database_url)
    if args.command in {"reference-graph-sync", "reference-paths"}:
        from mage_med_ingestion.reference_corpus import CorpusError
        from mage_med_knowledge_graph import GraphScopeError
        from mage_med_knowledge_graph.reference import ReferenceGraphRepository
        from neo4j.exceptions import Neo4jError, ServiceUnavailable, SessionExpired

        from mage_med_backend.embeddings.service import EmbeddingService
        from mage_med_backend.reference.graph import ReferenceGraphService
        from mage_med_backend.reference.service import ReferenceCorpusService

        driver = create_neo4j_driver(
            uri=settings.neo4j_uri,
            username=settings.neo4j_username,
            password=settings.neo4j_password,
            timeout_seconds=settings.neo4j_timeout_seconds,
        )
        references = ReferenceCorpusService(
            engine,
            EmbeddingService(
                engine, create_embedding_provider(settings), settings.embedding_index_root
            ),
        )
        graph = ReferenceGraphService(
            references, ReferenceGraphRepository(driver, database=settings.neo4j_database)
        )
        try:
            if args.command == "reference-graph-sync":
                print(
                    graph.synchronize_reference(
                        args.corpus_id, args.corpus_version, patient_id=args.patient_id
                    ).model_dump_json()
                )
            else:
                print(
                    json.dumps(
                        [
                            p.model_dump(mode="json")
                            for p in graph.cross_tier_paths(
                                args.patient_id,
                                args.corpus_id,
                                args.corpus_version,
                                limit=args.limit,
                            )
                        ]
                    )
                )
        except (CorpusError, GraphScopeError, ValueError) as exc:
            raise SystemExit(str(exc)) from exc
        except LookupError as exc:
            raise SystemExit("patient_or_reference_scope_not_found") from exc
        except (Neo4jError, ServiceUnavailable, SessionExpired) as exc:
            raise SystemExit("reference_graph_unavailable_or_invalid") from exc
        finally:
            driver.close()
            engine.dispose()
        return
    if args.command in {"import-reference-corpus", "index-reference-corpus"}:
        from mage_med_contracts.embeddings import EmbeddingScope
        from mage_med_ingestion.reference_corpus import CorpusError
        from mage_med_retrieval.embedding import EmbeddingUnavailable
        from mage_med_retrieval.index import IndexUnavailable

        from mage_med_backend.embeddings.service import EmbeddingService
        from mage_med_backend.reference.service import ReferenceCorpusService

        embedding = EmbeddingService(
            engine, create_embedding_provider(settings), settings.embedding_index_root
        )
        corpus = ReferenceCorpusService(engine, embedding)
        try:
            if args.command == "import-reference-corpus":
                print(corpus.import_package(args.path).model_dump_json())
            else:
                corpus.load(args.corpus_id, args.corpus_version)
                result = embedding.build(
                    EmbeddingScope(
                        kind="reference",
                        corpus_id=args.corpus_id,
                        corpus_version=args.corpus_version,
                    )
                )
                print(
                    json.dumps(
                        {
                            "index_id": str(result.manifest.index_id),
                            "vectors": result.manifest.vector_count,
                            "reused": result.reused,
                            "model_revision": result.manifest.model.revision,
                            "corpus_version": result.manifest.scope.corpus_version,
                            "faiss_sha256": result.manifest.faiss_sha256,
                        }
                    )
                )
        except (CorpusError, EmbeddingUnavailable, IndexUnavailable) as exc:
            raise SystemExit(str(exc)) from exc
        finally:
            engine.dispose()
        return
    if args.command == "data-quality-report":
        try:
            print(ClinicalDataService(engine).data_quality_report(args.dataset_id).human_readable)
        finally:
            engine.dispose()
        return
    if args.command == "graph-sync":
        driver = create_neo4j_driver(
            uri=settings.neo4j_uri,
            username=settings.neo4j_username,
            password=settings.neo4j_password,
            timeout_seconds=settings.neo4j_timeout_seconds,
        )
        try:
            graph_report = GraphSyncService(
                engine,
                Neo4jGraphRepository(driver, database=settings.neo4j_database),
            ).synchronize(patient_id=args.patient_id, rebuild=args.rebuild)
        except GraphSyncError as exc:
            raise SystemExit(str(exc)) from exc
        finally:
            driver.close()
            engine.dispose()
        print(json.dumps(graph_report.model_dump(mode="json"), indent=2, sort_keys=True))
        return
    path: Path = args.path
    if not path.is_file():
        raise SystemExit("import input must be an existing local file")
    max_bytes = (
        settings.fhir_max_upload_bytes
        if args.command == "import-fhir"
        else settings.clinical_text_max_upload_bytes
    )
    if path.stat().st_size > max_bytes:
        raise SystemExit("import input exceeds the configured size limit")
    content = path.read_bytes()
    report: FhirImportReport | TextImportReport
    try:
        if args.command == "import-fhir":
            if path.suffix.lower() != ".json":
                raise SystemExit("FHIR input must use a .json extension")
            report = FhirImportService(
                engine,
                max_bytes=settings.fhir_max_upload_bytes,
                text_import_root=settings.clinical_text_import_root,
                max_note_bytes=settings.clinical_text_max_note_bytes,
                chunk_characters=settings.clinical_text_chunk_characters,
                chunk_overlap=settings.clinical_text_chunk_overlap,
            ).import_bytes(
                content,
                original_filename=path.name,
                source_locator=str(path.resolve()),
                dataset_id=args.dataset_id,
                dataset_version=args.dataset_version,
                synthetic_seed=args.synthetic_seed,
                actor_id="local-cli",
            )
        elif args.command == "import-text":
            try:
                source_format = SourceFormat(path.suffix.lower().removeprefix("."))
            except ValueError as exc:
                raise SystemExit("Clinical text input must be TXT, CSV, or JSON") from exc
            defaults = None
            if source_format is SourceFormat.TXT:
                defaults = {
                    "id": args.note_id,
                    "patient_id": args.patient_id,
                    "encounter_id": args.encounter_id,
                    "note_type": args.note_type or NoteType.CLINICAL_NARRATIVE.value,
                    "title": args.title,
                    "source_label": args.source_label,
                    "authored_at": args.authored_at,
                }
            report = ClinicalTextService(
                engine,
                max_upload_bytes=settings.clinical_text_max_upload_bytes,
                max_note_bytes=settings.clinical_text_max_note_bytes,
                max_notes=settings.clinical_text_max_notes,
                chunk_characters=settings.clinical_text_chunk_characters,
                chunk_overlap=settings.clinical_text_chunk_overlap,
            ).import_bytes(
                content,
                source_format=source_format,
                original_filename=path.name,
                source_locator=str(path.resolve()),
                dataset_id=args.dataset_id,
                dataset_version=args.dataset_version,
                synthetic=args.synthetic,
                synthetic_seed=args.synthetic_seed,
                actor_id="local-cli",
                txt_defaults=defaults,
                allow_unlinked=args.allow_unlinked,
            )
        else:
            raise SystemExit(2)
    except (FhirImportRejected, TextImportRejected) as exc:
        raise SystemExit(str(exc)) from exc
    finally:
        engine.dispose()
    print(json.dumps(report.model_dump(mode="json"), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
