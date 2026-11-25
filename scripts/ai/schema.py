"""Validate data against the subset of JSON Schema the reply schemas use, with readable messages.

Supported keywords: type (a name or a list of names), properties, required, items, enum, minimum. Unknown keywords
are ignored, so a schema file stays valid JSON Schema for other tools.
"""
from __future__ import annotations

import json
from pathlib import Path

SCHEMAS = Path(__file__).with_name("schemas")
TYPES = {"object": dict, "array": list, "string": str, "boolean": bool, "null": type(None)}


def load(name: str) -> dict:
    return json.loads((SCHEMAS / f"{name}.json").read_text("utf-8"))


def _is(value, kind: str) -> bool:
    if kind == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if kind == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    return isinstance(value, TYPES[kind])


def errors(data, schema: dict, where: str = "reply") -> list[str]:
    """Every way `data` breaks `schema`, as 'where: problem' lines ([] when it is valid)."""
    out = []
    kinds = schema.get("type")
    if kinds:
        kinds = [kinds] if isinstance(kinds, str) else kinds
        if not any(_is(data, k) for k in kinds):
            return [f"{where}: expected {' or '.join(kinds)}, got {type(data).__name__}"]
    if "enum" in schema and data not in schema["enum"]:
        out.append(f"{where}: {data!r} is not one of {', '.join(map(str, schema['enum']))}")
    if "minimum" in schema and _is(data, "number") and data < schema["minimum"]:
        out.append(f"{where}: {data} is below {schema['minimum']}")
    if isinstance(data, dict):
        out += [f"{where}: missing '{k}'" for k in schema.get("required", []) if k not in data]
        for k, sub in schema.get("properties", {}).items():
            if k in data:
                out += errors(data[k], sub, f"{where}.{k}")
    if isinstance(data, list) and "items" in schema:
        for i, item in enumerate(data):
            out += errors(item, schema["items"], f"{where}[{i}]")
    return out
