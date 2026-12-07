"""Read-only release inventory and preservation checks; never export clinical rows."""

import argparse
import hashlib
import json
import sqlite3
import subprocess
from pathlib import Path
from typing import Any

from mage_med_backend.config import Settings

ROOT = Path(__file__).resolve().parents[1]


def file_digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def snapshot() -> dict[str, Any]:
    files = {}
    for base in ("var/evaluation", "var/embedding_indexes", "data/reference", "data/synthetic"):
        for path in (ROOT / base).rglob("*"):
            if path.is_file() and "__pycache__" not in path.parts:
                files[path.relative_to(ROOT).as_posix()] = file_digest(path)
    tables = {}
    database = Path(Settings().database_url.removeprefix("sqlite:///")).resolve()
    if database.is_file():
        with sqlite3.connect(database.as_uri() + "?mode=ro", uri=True) as connection:
            names = connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
            ).fetchall()
            for (name,) in names:
                quoted = '"' + name.replace('"', '""') + '"'
                rows = sorted(
                    json.dumps(row, default=str, ensure_ascii=True)
                    for row in connection.execute("SELECT * FROM " + quoted)
                )
                tables[name] = {
                    "rows": len(rows),
                    "sha256": hashlib.sha256("\n".join(rows).encode()).hexdigest(),
                }
    return {"files": files, "operator_tables": tables}


def hygiene() -> dict[str, Any]:
    paths = (
        subprocess.run(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
            cwd=ROOT,
            capture_output=True,
            check=True,
        )
        .stdout.decode()
        .split("\0")
    )
    forbidden = []
    for name in filter(None, paths):
        path = Path(name)
        if (
            name.startswith(("var/", "node_modules/", ".venv/"))
            or (path.name.startswith(".env") and path.name != ".env.example")
            or path.suffix.lower()
            in {".db", ".sqlite", ".faiss", ".gguf", ".safetensors", ".pem", ".key"}
        ):
            forbidden.append(name)
    return {
        "source_paths": len([p for p in paths if p]),
        "forbidden_paths": forbidden,
        "scope": "path_inventory_not_a_comprehensive_secret_or_clinical_data_classifier",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--compare", action="store_true")
    args = parser.parse_args()
    current = snapshot()
    inventory = hygiene()
    if args.compare:
        original = json.loads(args.baseline.read_bytes())
        changed_files = [k for k, v in original["files"].items() if current["files"].get(k) != v]
        changed_tables = [
            k
            for k, v in original["operator_tables"].items()
            if current["operator_tables"].get(k) != v
        ]
        result = {
            "status": "passed"
            if not changed_files and not changed_tables and not inventory["forbidden_paths"]
            else "failed",
            "files_checked": len(original["files"]),
            "changed_files": changed_files,
            "operator_tables_checked": len(original["operator_tables"]),
            "changed_operator_tables": changed_tables,
            "hygiene": inventory,
        }
        args.baseline.with_name("preservation-result.json").write_text(json.dumps(result, indent=2))
        print(json.dumps(result))
        return 0 if result["status"] == "passed" else 1
    args.baseline.parent.mkdir(parents=True, exist_ok=True)
    with args.baseline.open("x", encoding="utf-8") as stream:
        json.dump(current, stream, indent=2)
    print(
        json.dumps(
            {
                "status": "captured",
                "files": len(current["files"]),
                "operator_tables": len(current["operator_tables"]),
                "hygiene": inventory,
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
