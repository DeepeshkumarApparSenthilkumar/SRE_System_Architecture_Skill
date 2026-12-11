#!/usr/bin/env python3
"""Deterministic production log triage & error clustering helper.

Redacts secrets/JWTs/emails before LLM inspection, clusters repeating error
signatures (normalizing UUIDs, timestamps, request IDs, and numbers), computes
minute-level spike timelines, and optionally correlates recent git commits.
Stdlib-only Python 3.9+.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

SECRET_REDACT_RULES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"([a-zA-Z][a-zA-Z0-9+.-]*://[^:/@\s]+:)[^@\s]+(@)"), r"\1***\2"),
    (re.compile(r"(?i)(\bBearer\s+)[A-Za-z0-9._\-+=]+"), r"\1***"),
    (re.compile(r"(?i)(\b(?:password|passwd|secret|token|api_?key|authorization)\b\s*[:=]\s*[\"']?)([^\"'\s,;}\]]+)"), r"\1***"),
    (re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"), "[REDACTED_JWT]"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "[REDACTED_AWS_KEY]"),
    (re.compile(r"\bgh[pousr]_[A-Za-z0-9_]{20,}\b"), "[REDACTED_GH_TOKEN]"),
]

PII_REDACT_RULES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "[EMAIL]"),
    (re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"), "[IP]"),
]

TS_RE = re.compile(r"(\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2})(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:?\d{2})?")
LEVEL_RE = re.compile(r"(?i)\b(FATAL|CRITICAL|ERROR|ERR|PANIC|EXCEPTION|WARN|WARNING|TIMEOUT)\b")

NORMALIZE_RULES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?"), "<TS>"),
    (re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"), "<UUID>"),
    (re.compile(r"\b0x[0-9a-fA-F]+\b"), "<HEX>"),
    (re.compile(r"\b\d{2,}\b"), "<N>"),
]


def redact_text(text: str, redact_pii: bool) -> str:
    out = text
    for pat, repl in SECRET_REDACT_RULES:
        out = pat.sub(repl, out)
    if redact_pii:
        for pat, repl in PII_REDACT_RULES:
            out = pat.sub(repl, out)
    return out


def normalize_signature(line: str) -> str:
    sig = line.strip()
    # Try JSON log line first
    if sig.startswith("{") and sig.endswith("}"):
        try:
            obj = json.loads(sig)
            msg = obj.get("error") or obj.get("err") or obj.get("msg") or obj.get("message") or sig
            lvl = obj.get("level") or obj.get("severity") or ""
            sig = f"{lvl} {msg}".strip()
        except json.JSONDecodeError:
            pass
    for pat, repl in NORMALIZE_RULES:
        sig = pat.sub(repl, sig)
    return sig[:200]


def recent_git_commits(repo_root: Path, count: int = 10) -> list[str]:
    if not (repo_root / ".git").exists():
        return []
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo_root), "log", f"-n{count}", "--date=iso", "--pretty=format:%h | %ad | %an | %s"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        return [ln.strip() for ln in proc.stdout.splitlines() if ln.strip()]
    except (OSError, subprocess.SubprocessError):
        return []


def triage_logs(
    lines: list[str],
    redact_pii: bool = True,
    repo_root: Path | None = None,
    top_n: int = 15,
) -> dict[str, Any]:
    total_lines = len(lines)
    level_counts: Counter[str] = Counter()
    sig_counts: Counter[str] = Counter()
    sig_meta: dict[str, dict[str, Any]] = {}
    timeline_errors: Counter[str] = Counter()
    timeline_all: Counter[str] = Counter()

    for idx, raw in enumerate(lines, start=1):
        clean = redact_text(raw, redact_pii=redact_pii)
        ts_m = TS_RE.search(clean)
        bucket = ts_m.group(1) if ts_m else "no-timestamp"
        timeline_all[bucket] += 1

        lvl_m = LEVEL_RE.search(clean)
        if not lvl_m:
            continue
        lvl = lvl_m.group(1).upper()
        level_counts[lvl] += 1
        if lvl in ("FATAL", "CRITICAL", "ERROR", "ERR", "PANIC", "EXCEPTION", "TIMEOUT"):
            timeline_errors[bucket] += 1

        sig = normalize_signature(clean)
        sig_counts[sig] += 1
        if sig not in sig_meta:
            sig_meta[sig] = {
                "first_line": idx,
                "first_ts": bucket,
                "last_ts": bucket,
                "sample": clean.strip()[:260],
            }
        else:
            sig_meta[sig]["last_ts"] = bucket

    clusters = [
        {
            "signature": sig,
            "count": cnt,
            "first_line": sig_meta[sig]["first_line"],
            "first_ts": sig_meta[sig]["first_ts"],
            "last_ts": sig_meta[sig]["last_ts"],
            "sample": sig_meta[sig]["sample"],
        }
        for sig, cnt in sig_counts.most_common(top_n)
    ]

    spikes = [
        {"minute": m, "error_count": cnt, "total_lines": timeline_all[m]}
        for m, cnt in sorted(timeline_errors.items())
    ]

    return {
        "total_lines": total_lines,
        "level_counts": dict(level_counts),
        "top_clusters": clusters,
        "error_timeline_by_minute": spikes[-30:],
        "recent_commits": recent_git_commits(repo_root) if repo_root else [],
    }


def format_markdown(data: dict[str, Any]) -> str:
    lines = [
        "# Incident Log Triage Summary",
        f"- **Lines analyzed:** {data['total_lines']}",
        f"- **Severity counts:** {', '.join(f'{k}={v}' for k, v in data['level_counts'].items()) or 'none'}",
        "\n## Top Error / Warning Clusters",
    ]
    for i, c in enumerate(data["top_clusters"], 1):
        lines.append(
            f"{i}. **(x{c['count']})** `{c['signature']}` — window `{c['first_ts']}`..`{c['last_ts']}` (line {c['first_line']})\n"
            f"   Sample: `{c['sample']}`"
        )
    if not data["top_clusters"]:
        lines.append("- No error/warning signatures detected.")

    if data["error_timeline_by_minute"]:
        lines.append("\n## Error Timeline (by minute)")
        for b in data["error_timeline_by_minute"]:
            lines.append(f"- `{b['minute']}`: {b['error_count']} errors / {b['total_lines']} lines")

    if data["recent_commits"]:
        lines.append("\n## Recent Git Commits (Deploy Correlation)")
        for cm in data["recent_commits"]:
            lines.append(f"- `{cm}`")

    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Cluster and redact incident logs for fast SRE triage.")
    parser.add_argument("log_file", help="Path to log file (or '-' for stdin)")
    parser.add_argument("--repo", help="Optional git repo root for recent commit correlation")
    parser.add_argument("--no-pii-redact", action="store_true", help="Keep emails/IPs (secrets are still redacted)")
    parser.add_argument("--top", type=int, default=15)
    parser.add_argument("--json", dest="json_out", help="Optional JSON output path")
    args = parser.parse_args(argv)

    if args.log_file == "-":
        raw_lines = sys.stdin.read().splitlines()
    else:
        p = Path(args.log_file)
        if not p.is_file():
            print(f"ERROR: Log file not found: {p}", file=sys.stderr)
            return 1
        raw_lines = p.read_text(encoding="utf-8", errors="replace").splitlines()

    repo = Path(args.repo) if args.repo else None
    data = triage_logs(raw_lines, redact_pii=not args.no_pii_redact, repo_root=repo, top_n=args.top)

    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(data, indent=2), encoding="utf-8")

    print(format_markdown(data))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
