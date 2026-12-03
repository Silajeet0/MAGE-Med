"""Regenerate frontend read DTOs from the application OpenAPI; no services queried."""

import json
import subprocess
from pathlib import Path

from mage_med_backend.config import Settings
from mage_med_backend.main import create_app

ROOT = Path(__file__).resolve().parents[1]
s = create_app(Settings()).openapi()["components"]["schemas"]
seen = set()


def typ(v):
    if "$ref" in v:
        name = v["$ref"].split("/")[-1]
        seen.add(name)
        return name.replace("-", "_")
    if "const" in v:
        return json.dumps(v["const"])
    if "enum" in v:
        return " | ".join(json.dumps(x) for x in v["enum"])
    if "anyOf" in v:
        return " | ".join(typ(x) for x in v["anyOf"])
    t = v.get("type")
    if t == "array":
        return "(" + typ(v.get("items", {})) + ")[]"
    if t == "object":
        return "Record<string, unknown>"
    return {
        "string": "string",
        "integer": "number",
        "number": "number",
        "boolean": "boolean",
        "null": "null",
    }.get(t, "unknown")


roots = {
    "PatientPage",
    "PatientDetail",
    "TimelinePage",
    "NotePage",
    "SourceProvenance",
    "ImportPage",
}
pending = sorted(roots)
done = set()
out = ["// Generated from the local FastAPI OpenAPI schema. See scripts/generate_ui_contracts.py."]
while pending:
    n = pending.pop(0)
    if n in done:
        continue
    done.add(n)
    v = s[n]
    name = n.replace("-", "_")
    if v.get("type") == "object" and "properties" in v:
        out.append("export interface " + name + " {")
        for k, p in v["properties"].items():
            out.append(
                "  "
                + json.dumps(k)
                + ("" if k in v.get("required", []) else "?")
                + ": "
                + typ(p)
                + ";"
            )
        out.append("}")
    else:
        out.append("export type " + name + " = " + typ(v) + ";")
    pending.extend(sorted(seen - done))
target = ROOT / "apps/frontend/src/api/schema.ts"
formatted = subprocess.run(
    ["node", str(ROOT / "node_modules/prettier/bin/prettier.cjs"), "--stdin-filepath", "schema.ts"],
    input="\n".join(out) + "\n",
    text=True,
    capture_output=True,
    check=True,
).stdout
target.write_text(formatted, encoding="utf-8", newline="\n")
