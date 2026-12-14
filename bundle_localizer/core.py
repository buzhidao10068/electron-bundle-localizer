"""Safe, ordered literal replacement for user-supplied text bundles."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class Rule:
    source: str
    replacement: str
    file: str
    group: str = ""


@dataclass(frozen=True)
class RuleResult:
    index: int
    file: str
    group: str
    source: str
    replacement: str
    matches: int
    status: str


class DictionaryError(ValueError):
    """Raised when a dictionary is malformed or unsafe to use."""


def load_dictionary(path: Path) -> list[Rule]:
    """Load the documented JSON dictionary while rejecting ambiguous data."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise DictionaryError(f"cannot read dictionary: {exc}") from exc
    if not isinstance(raw, dict) or raw.get("schema_version") != 1:
        raise DictionaryError("dictionary must be an object with schema_version: 1")
    entries = raw.get("rules")
    if not isinstance(entries, list):
        raise DictionaryError("dictionary field 'rules' must be an array")

    rules: list[Rule] = []
    for number, entry in enumerate(entries, 1):
        if not isinstance(entry, dict):
            raise DictionaryError(f"rules[{number}] must be an object")
        source = entry.get("source")
        replacement = entry.get("replacement")
        file_name = entry.get("file")
        group = entry.get("group", "")
        if not isinstance(source, str) or not source:
            raise DictionaryError(f"rules[{number}].source must be a non-empty string")
        if not isinstance(replacement, str) or not replacement:
            raise DictionaryError(f"rules[{number}].replacement must be a non-empty string")
        if file_name not in ("main.js", "renderer.js"):
            raise DictionaryError(f"rules[{number}].file must be main.js or renderer.js")
        if not isinstance(group, str):
            raise DictionaryError(f"rules[{number}].group must be a string")
        rules.append(Rule(source, replacement, file_name, group))
    return rules


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def apply_rules(text: str, file_name: str, rules: list[Rule]) -> tuple[str, list[RuleResult]]:
    """Apply matching rules in dictionary order, using case-sensitive literals."""
    result = text
    records: list[RuleResult] = []
    for index, rule in enumerate(rules, 1):
        if rule.file != file_name:
            continue
        matches = result.count(rule.source)
        result = result.replace(rule.source, rule.replacement)
        records.append(RuleResult(
            index=index,
            file=file_name,
            group=rule.group,
            source=rule.source,
            replacement=rule.replacement,
            matches=matches,
            status="matched" if matches else "unmatched",
        ))
    return result, records


def analyze_rules(rules: list[Rule]) -> dict[str, Any]:
    """Report exact duplicate rules and simple substring overlaps for review."""
    duplicates: list[dict[str, Any]] = []
    overlaps: list[dict[str, Any]] = []
    seen: dict[tuple[str, str], int] = {}
    by_file: dict[str, list[tuple[int, Rule]]] = {"main.js": [], "renderer.js": []}
    for index, rule in enumerate(rules, 1):
        key = (rule.file, rule.source)
        if key in seen:
            duplicates.append({"first": seen[key], "again": index, "file": rule.file, "source": rule.source})
        else:
            seen[key] = index
        by_file[rule.file].append((index, rule))
    for file_name, indexed in by_file.items():
        for pos, (left_index, left) in enumerate(indexed):
            for right_index, right in indexed[pos + 1:]:
                if left.source != right.source and (left.source in right.source or right.source in left.source):
                    overlaps.append({"first": left_index, "second": right_index, "file": file_name,
                                     "first_source": left.source, "second_source": right.source})
    return {"duplicate_sources": duplicates, "substring_overlaps": overlaps}


def decode_bundle(data: bytes) -> tuple[str, bytes]:
    """Decode UTF-8 text, preserving a UTF-8 BOM if present in the output."""
    bom = b"\xef\xbb\xbf" if data.startswith(b"\xef\xbb\xbf") else b""
    try:
        return data[len(bom):].decode("utf-8"), bom
    except UnicodeDecodeError as exc:
        raise ValueError("bundle is not valid UTF-8; binary or other encodings are unsupported") from exc


def report_json(report: dict[str, Any]) -> str:
    return json.dumps(report, ensure_ascii=False, indent=2) + "\n"
