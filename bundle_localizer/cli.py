"""Command line interface for safe preview and separate-directory output."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path
import sys
from typing import Any

from .core import DictionaryError, analyze_rules, apply_rules, decode_bundle, load_dictionary, report_json, sha256


def _write_stdout(text: str) -> None:
    """Write JSON using UTF-8 when the active stream supports reconfiguration."""
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if reconfigure is not None:
        reconfigure(encoding="utf-8")
    sys.stdout.write(text)


def _aliases(left: Path, right: Path) -> bool:
    """Return whether two paths name the same location, including hard links."""
    if left.resolve(strict=False) == right.resolve(strict=False):
        return True
    try:
        return left.exists() and right.exists() and left.samefile(right)
    except OSError:
        return False


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(
        prog="bundle-localizer",
        description="Preview ordered literal substitutions in user-supplied Electron JavaScript bundles.",
    )
    result.add_argument("--input", required=True, type=Path, help="directory containing main.js and/or renderer.js")
    result.add_argument("--dictionary", required=True, type=Path, help="user-authored JSON dictionary")
    result.add_argument("--output", type=Path, help="separate output directory; required with --write")
    result.add_argument("--write", action="store_true", help="write patched files to --output (otherwise preview only)")
    result.add_argument("--force", action="store_true", help="replace existing regular files in --output")
    result.add_argument("--report", type=Path, help="write the JSON report to this path")
    return result


def run(args: argparse.Namespace) -> int:
    input_dir = args.input.resolve()
    if not input_dir.is_dir():
        raise ValueError(f"input directory does not exist: {input_dir}")
    output_argument = args.output.absolute() if args.output else None
    if args.write and output_argument is not None and output_argument.is_symlink():
        raise ValueError("output directory must not be a symbolic link")
    output_dir = output_argument.resolve() if output_argument else None
    if args.write and output_dir is None:
        raise ValueError("--write requires --output")
    if output_dir is not None and (output_dir == input_dir or input_dir in output_dir.parents):
        raise ValueError("output directory must be separate from and outside the input directory")
    if args.force and not args.write:
        raise ValueError("--force is only meaningful with --write")
    rules = load_dictionary(args.dictionary)
    dictionary_path = args.dictionary.resolve()

    files: dict[str, Any] = {}
    planned: list[tuple[Path, bytes]] = []
    for file_name in ("main.js", "renderer.js"):
        path = input_dir / file_name
        if not path.is_file():
            continue
        original = path.read_bytes()
        text, bom = decode_bundle(original)
        transformed, results = apply_rules(text, file_name, rules)
        output_bytes = bom + transformed.encode("utf-8")
        planned.append((path, output_bytes))
        files[file_name] = {
            "input": str(path),
            "output": str(output_dir / file_name) if output_dir else None,
            "input_sha256": sha256(original),
            "output_sha256": sha256(output_bytes),
            "changed": output_bytes != original,
            "rules": [record.__dict__ for record in results],
            "matched_rule_count": sum(record.matches > 0 for record in results),
            "unmatched_rule_count": sum(record.matches == 0 for record in results),
        }
    if not files:
        raise ValueError("input directory contains neither main.js nor renderer.js")

    report: dict[str, Any] = {
        "tool": "electron-bundle-localizer",
        "schema_version": 1,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "mode": "write" if args.write else "preview",
        "dictionary": str(dictionary_path),
        "dictionary_sha256": sha256(args.dictionary.read_bytes()),
        "rule_count": len(rules),
        "rule_review": analyze_rules(rules),
        "files": files,
    }

    # Validate every destination before creating directories or writing any files.
    source_paths = [path.resolve() for path, _ in planned] + [dictionary_path]
    output_targets: list[Path] = []
    if args.write:
        assert output_dir is not None
        if output_dir.exists() and not output_dir.is_dir():
            raise ValueError(f"output path is not a directory: {output_dir}")
        for source_path, _ in planned:
            target = output_dir / source_path.name
            if target.is_symlink():
                raise ValueError(f"refusing to write through symbolic link: {target}")
            if target.exists() and not args.force:
                raise ValueError(f"output already exists (use --force to replace): {target}")
            if target.exists() and not target.is_file():
                raise ValueError(f"output path is not a regular file: {target}")
            if any(_aliases(target, source) for source in source_paths):
                raise ValueError(f"refusing to overwrite an input file or dictionary: {target}")
            output_targets.append(target)

    report_path: Path | None = None
    if args.report:
        report_argument = args.report.absolute()
        if report_argument.is_symlink():
            raise ValueError(f"report path must not be a symbolic link: {report_argument}")
        report_path = report_argument.resolve()
        if report_path.exists() and not report_path.is_file():
            raise ValueError(f"report path is not a regular file: {report_path}")
        protected_paths = source_paths + output_targets
        if any(_aliases(report_path, protected) for protected in protected_paths):
            raise ValueError("report path must not refer to an input, dictionary, or output file")

    # All user-supplied paths are checked before any output directory is created.
    if args.write:
        assert output_dir is not None
        output_dir.mkdir(parents=True, exist_ok=True)
        for source_path, data in planned:
            (output_dir / source_path.name).write_bytes(data)
    serialized = report_json(report)
    if report_path:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(serialized, encoding="utf-8", newline="\n")
    _write_stdout(serialized)
    return 0


def main(argv: list[str] | None = None) -> int:
    try:
        return run(parser().parse_args(argv))
    except (DictionaryError, OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
