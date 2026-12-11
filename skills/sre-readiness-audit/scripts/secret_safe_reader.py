#!/usr/bin/env python3
"""Secret-safe file reader and single-file line-numbered search helper.

Cross-platform replacement for `sed` / `grep | cut` that:
1. Refuses to open `.env`, private key, or credential files.
2. Masks inline secret values before printing any line.
3. Prints 1-based line numbers from one file at a time to prevent line drift.
Stdlib-only Python 3.9+.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

IGNORE_DIRS = {
    ".git", "node_modules", "vendor", "dist", "build", "target",
    "__pycache__", ".venv", "venv", ".next", "coverage", ".terraform",
}

BLOCKED_FILE_PATTERNS = [
    re.compile(r"^\.env($|\.)", re.IGNORECASE),
    re.compile(r"\.(pem|key|p12|pfx|jks|keystore)$", re.IGNORECASE),
    re.compile(r"^id_(rsa|dsa|ecdsa|ed25519)(\.pub)?$", re.IGNORECASE),
    re.compile(r"(credentials|secrets?)\.(json|ya?ml|toml|xml|txt|ini)$", re.IGNORECASE),
]

MASK_RULES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"([a-zA-Z][a-zA-Z0-9+.-]*://[^:/@\s]+:)[^@\s]+(@)"), r"\1***\2"),
    (re.compile(r"(?i)(\bBearer\s+)[A-Za-z0-9._\-+=]+"), r"\1***"),
    (re.compile(r"(?i)(\bBasic\s+)[A-Za-z0-9+/=]+"), r"\1***"),
    (
        re.compile(
            r"(?i)(\b(?:password|passwd|secret|token|api_?key|private_?key|access_?key|client_?secret|dsn|connection_?string)\b"
            r"\s*[:=]\s*[\"']?)([^\"'\s,;}\]]+)"
        ),
        r"\1***",
    ),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "[REDACTED_AWS_KEY]"),
    (re.compile(r"\bgh[pousr]_[A-Za-z0-9_]{20,}\b"), "[REDACTED_GH_TOKEN]"),
    (re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"), "[REDACTED_SLACK_TOKEN]"),
    (re.compile(r"\bsk-(?:proj-|live-|test-)?[A-Za-z0-9_-]{20,}\b"), "[REDACTED_API_KEY]"),
    (re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"), "[REDACTED_JWT]"),
]


def is_blocked_file(path: Path) -> bool:
    name = path.name
    return any(p.search(name) for p in BLOCKED_FILE_PATTERNS)


def mask_line(text: str) -> str:
    masked = text
    for pat, repl in MASK_RULES:
        masked = pat.sub(repl, masked)
    return masked


def resolve_inside(root: Path, rel_path: str) -> Path:
    root_res = root.resolve()
    target = (root_res / rel_path).resolve()
    try:
        target.relative_to(root_res)
    except ValueError as exc:
        raise PermissionError(f"Path escapes repository root: {rel_path}") from exc
    return target


def parse_range(spec: str) -> tuple[int, int]:
    if "-" in spec:
        parts = spec.split("-", 1)
        start, end = int(parts[0]), int(parts[1])
    else:
        start = end = int(spec)
    if start < 1 or end < start:
        raise ValueError(f"Invalid line range: {spec}")
    return start, end


def cmd_read(root: Path, rel_path: str, lines_spec: str) -> int:
    try:
        target = resolve_inside(root, rel_path)
    except PermissionError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    if not target.is_file():
        print(f"ERROR: File not found: {rel_path}", file=sys.stderr)
        return 1

    if is_blocked_file(target):
        print(
            f"BLOCKED: `{rel_path}` is a credential/key file and cannot be opened. "
            "Report its existence and .gitignore status only.",
            file=sys.stderr,
        )
        return 2

    start, end = parse_range(lines_spec)
    raw_lines = target.read_text(encoding="utf-8", errors="replace").splitlines()
    total = len(raw_lines)
    end = min(end, total)
    rel_posix = target.relative_to(root.resolve()).as_posix()
    print(f"# {rel_posix} (lines {start}-{end} of {total}, masked)")
    for idx in range(start, end + 1):
        print(f"{idx:5d} | {mask_line(raw_lines[idx - 1])}")
    return 0


def cmd_search(root: Path, pattern: str, sub_path: str | None, locations_only: bool, max_hits: int) -> int:
    root_res = root.resolve()
    search_root = resolve_inside(root_res, sub_path) if sub_path else root_res
    regex = re.compile(pattern)

    files: list[Path] = []
    if search_root.is_file():
        files = [search_root]
    else:
        for dirpath, dirnames, filenames in os.walk(search_root):
            dirnames[:] = sorted(d for d in dirnames if d not in IGNORE_DIRS)
            for fname in sorted(filenames):
                files.append(Path(dirpath) / fname)

    hits = 0
    for fpath in files:
        if is_blocked_file(fpath):
            continue
        try:
            if fpath.stat().st_size > 512_000:
                continue
            with fpath.open("rb") as bf:
                if b"\x00" in bf.read(1024):
                    continue
            rel_posix = fpath.relative_to(root_res).as_posix()
            for lineno, line in enumerate(fpath.read_text(encoding="utf-8", errors="replace").splitlines(), start=1):
                if regex.search(line):
                    if locations_only:
                        print(f"{rel_posix}:{lineno}")
                    else:
                        print(f"{rel_posix}:{lineno}: {mask_line(line).strip()}")
                    hits += 1
                    if hits >= max_hits:
                        print(f"... truncated at {max_hits} hits")
                        return 0
        except OSError:
            continue

    if hits == 0:
        print(f"No matches for /{pattern}/ in {sub_path or '.'}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Secret-safe file reader and search helper.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_read = sub.add_parser("read", help="Read a line range from a file with secrets masked.")
    p_read.add_argument("repo_root")
    p_read.add_argument("rel_path")
    p_read.add_argument("--lines", default="1-120", help="Line range e.g. 1-120 or 42")

    p_search = sub.add_parser("search", help="Search files with automatic masking or locations-only mode.")
    p_search.add_argument("repo_root")
    p_search.add_argument("pattern")
    p_search.add_argument("--path", dest="sub_path", default=None)
    p_search.add_argument("--locations-only", action="store_true", help="Print only file:line (required for secret checks)")
    p_search.add_argument("--max-hits", type=int, default=80)

    args = parser.parse_args(argv)
    if args.cmd == "read":
        return cmd_read(Path(args.repo_root), args.rel_path, args.lines)
    return cmd_search(Path(args.repo_root), args.pattern, args.sub_path, args.locations_only, args.max_hits)


if __name__ == "__main__":
    raise SystemExit(main())
