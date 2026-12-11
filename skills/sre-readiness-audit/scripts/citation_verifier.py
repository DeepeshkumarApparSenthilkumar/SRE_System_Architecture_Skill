#!/usr/bin/env python3
"""Deterministic citation, schema, and secret-leak verifier for review findings.

Prevents hallucinated file paths, out-of-range line numbers, unbacked absence
claims, and accidental secret exposure. Stdlib-only Python 3.9+.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

VALID_PRIORITIES = {"P0", "P1", "P2", "P3"}
VALID_LABELS = {"Verified Issue", "Potential Risk", "Design Improvement", "Unverified"}

SECRET_LEAK_PATTERNS = [
    re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH )?PRIVATE KEY-----"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"),
    re.compile(r"\bsk-(?:proj-|live-|test-)?[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"[a-zA-Z][a-zA-Z0-9+.-]*://[^:/@\s]+:(?!\*\*\*)[^@\s]{3,}@"),
]

ABSENCE_HINTS = re.compile(r"(?i)\b(no timeout|no retry|no auth|no test|no limit|missing |none found|never expires)\b")
MD_CITE_RE = re.compile(r"`([A-Za-z0-9_./\\-]+\.[A-Za-z0-9_]+):(\d+)(?:-(\d+))?`")


def check_secret_leaks(text: str, context: str, errors: list[str]) -> None:
    for pat in SECRET_LEAK_PATTERNS:
        if pat.search(text):
            errors.append(f"{context}: Potential secret value detected in output; redact and cite file:line only.")
            break


def verify_location(
    root: Path,
    rel_file: str,
    start_line: int,
    end_line: int | None,
    symbol: str | None,
    context: str,
    errors: list[str],
    warnings: list[str],
) -> None:
    root_res = root.resolve()
    target = (root_res / rel_file).resolve()
    try:
        target.relative_to(root_res)
    except ValueError:
        errors.append(f"{context}: Path escapes repo root: `{rel_file}`")
        return

    if not target.is_file():
        errors.append(f"{context}: Cited file does not exist: `{rel_file}`")
        return

    try:
        lines = target.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError as exc:
        errors.append(f"{context}: Cannot read `{rel_file}`: {exc}")
        return

    total = len(lines)
    end = end_line if end_line is not None else start_line
    if start_line < 1 or end < start_line or end > total:
        errors.append(f"{context}: Line range {start_line}-{end} out of bounds for `{rel_file}` (1-{total}).")
        return

    if symbol:
        window_start = max(0, start_line - 6)
        window_end = min(total, end + 5)
        window_text = "\n".join(lines[window_start:window_end])
        if symbol not in window_text:
            warnings.append(
                f"{context}: Symbol `{symbol}` not found within +-5 lines of `{rel_file}:{start_line}-{end}`."
            )


def verify_findings_json(root: Path, data: dict[str, Any]) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []

    findings = data.get("findings")
    if not isinstance(findings, list):
        errors.append("Root JSON must contain a `findings` array.")
        return errors, warnings

    seen_ids: set[str] = set()
    for idx, f in enumerate(findings):
        fid = str(f.get("id", f"item[{idx}]"))
        if fid in seen_ids:
            errors.append(f"{fid}: Duplicate finding ID.")
        seen_ids.add(fid)

        if f.get("priority") not in VALID_PRIORITIES:
            errors.append(f"{fid}: Invalid priority `{f.get('priority')}` (expected P0..P3).")
        label = f.get("label")
        if label not in VALID_LABELS:
            errors.append(f"{fid}: Invalid label `{label}`.")

        for req_field in ("title", "impact", "fix"):
            if not str(f.get(req_field, "")).strip():
                errors.append(f"{fid}: Missing `{req_field}`.")

        # Secret leak check across all string fields
        check_secret_leaks(json.dumps(f), fid, errors)

        where = f.get("where")
        if label != "Unverified":
            if not isinstance(where, list) or not where:
                errors.append(f"{fid}: Non-Unverified finding requires non-empty `where` citations.")
            else:
                for loc in where:
                    rel_file = loc.get("file")
                    if not rel_file:
                        if loc.get("doc_section"):
                            continue
                        errors.append(f"{fid}: `where` entry missing `file` or `doc_section`.")
                        continue
                    try:
                        s_line = int(loc["line_start"])
                        e_line = int(loc["line_end"]) if loc.get("line_end") is not None else None
                    except (KeyError, TypeError, ValueError):
                        errors.append(f"{fid}: `where` entry for `{rel_file}` missing integer `line_start`.")
                        continue
                    verify_location(root, rel_file, s_line, e_line, loc.get("symbol"), fid, errors, warnings)

        if fid.startswith("FR-"):
            if not f.get("trigger") or not isinstance(f.get("sequence"), list) or len(f["sequence"]) < 2:
                errors.append(f"{fid}: Failure findings (FR-*) require `trigger` and `sequence` (2-6 steps).")

        combined_text = f"{f.get('title', '')} {f.get('what_happens', '')} {f.get('current_handling', '')}"
        if ABSENCE_HINTS.search(combined_text) and not str(f.get("searched", "")).strip():
            errors.append(f"{fid}: Absence claim requires `searched` field showing query terms and scope.")

    return errors, warnings


def verify_markdown(root: Path, md_text: str) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    check_secret_leaks(md_text, "markdown_report", errors)

    checked = 0
    for match in MD_CITE_RE.finditer(md_text):
        rel_file = match.group(1).replace("\\", "/")
        s_line = int(match.group(2))
        e_line = int(match.group(3)) if match.group(3) else None
        verify_location(root, rel_file, s_line, e_line, None, f"cite({rel_file}:{s_line})", errors, warnings)
        checked += 1

    if checked == 0:
        warnings.append("No `file:line` citations found in Markdown report.")
    return errors, warnings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify citations, schema, and secret safety of findings.")
    parser.add_argument("repo_root", help="Path to target repository")
    parser.add_argument("input_file", help="Path to findings.json (or report.md with --markdown)")
    parser.add_argument("--markdown", action="store_true", help="Verify inline `file:line` citations in Markdown")
    args = parser.parse_args(argv)

    root = Path(args.repo_root)
    inp = Path(args.input_file)
    if not inp.is_file():
        print(f"ERROR: Input file not found: {inp}", file=sys.stderr)
        return 1

    text = inp.read_text(encoding="utf-8", errors="replace")
    if args.markdown:
        errors, warnings = verify_markdown(root, text)
    else:
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            print(f"ERROR: Invalid JSON in {inp}: {exc}", file=sys.stderr)
            return 1
        errors, warnings = verify_findings_json(root, data)

    for w in warnings:
        print(f"WARNING: {w}", file=sys.stderr)
    for e in errors:
        print(f"ERROR: {e}", file=sys.stderr)

    if errors:
        print(f"FAILED: {len(errors)} error(s), {len(warnings)} warning(s).")
        return 1

    print(f"VERIFIED: 0 errors, {len(warnings)} warning(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
