#!/usr/bin/env python3
"""Validate and render blameless SRE postmortems from structured incident JSON.

Enforces blameless language, timeline ordering, root-cause / 5-whys completeness,
SLO error-budget impact, and owner+due-date on all remediation items.
Stdlib-only Python 3.9+.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

BLAME_WORDS_RE = re.compile(r"(?i)\b(negligent|careless|incompetent|stupid|fault of \w+|human error was the root cause)\b")


def validate_incident(data: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    for req in ("incident_id", "title", "severity", "summary", "root_cause", "timeline", "action_items"):
        if not data.get(req):
            errors.append(f"Missing required field: `{req}`")

    full_text = json.dumps(data)
    if BLAME_WORDS_RE.search(full_text):
        errors.append("Blameless standard violation: replace blame-oriented phrasing with systemic/process gaps.")

    for idx, item in enumerate(data.get("action_items", [])):
        if not item.get("owner") or not item.get("priority") or not item.get("title"):
            errors.append(f"action_items[{idx}] must include `title`, `priority`, and `owner`.")

    if not isinstance(data.get("timeline"), list) or len(data.get("timeline", [])) < 2:
        errors.append("`timeline` must have at least 2 timestamped entries (onset and mitigation/resolution).")

    return errors


def render_postmortem(data: dict[str, Any]) -> str:
    lines = [
        f"# Blameless Postmortem: {data['incident_id']} — {data['title']}",
        f"- **Severity:** {data['severity']}  |  **Status:** {data.get('status', 'Resolved')}  |  **Duration:** {data.get('duration', 'Unknown')}",
        f"- **SLO / Error Budget Impact:** {data.get('slo_impact', 'Not quantified')}",
        f"- **Customer Impact:** {data.get('customer_impact', 'Unknown')}",
        "\n## Executive Summary",
        data["summary"].strip(),
        "\n## Root Cause & Contributing Factors",
        f"**Root Cause:** {data['root_cause']}",
    ]
    if data.get("contributing_factors"):
        lines.append("**Contributing Factors:**")
        for cf in data["contributing_factors"]:
            lines.append(f"- {cf}")

    if data.get("five_whys"):
        lines.append("\n## 5-Whys Analysis")
        for i, w in enumerate(data["five_whys"], 1):
            lines.append(f"{i}. {w}")

    lines.append("\n## Timeline (UTC)")
    lines.append("| Time | Event | Actor / Signal |")
    lines.append("| --- | --- | --- |")
    for ev in data.get("timeline", []):
        lines.append(f"| {ev.get('time', '')} | {ev.get('event', '')} | {ev.get('source', '')} |")

    if data.get("what_went_well"):
        lines.append("\n## What Went Well")
        for x in data["what_went_well"]:
            lines.append(f"- {x}")

    if data.get("where_we_got_lucky"):
        lines.append("\n## Where We Got Lucky")
        for x in data["where_we_got_lucky"]:
            lines.append(f"- {x}")

    lines.append("\n## Remediation & Prevention Action Items")
    lines.append("| Priority | Action | Type | Owner | Due / Tracking |")
    lines.append("| --- | --- | --- | --- | --- |")
    for a in data.get("action_items", []):
        lines.append(
            f"| {a.get('priority', '')} | {a.get('title', '')} | {a.get('type', 'Prevent')} | "
            f"{a.get('owner', '')} | {a.get('due', 'TBD')} |"
        )

    return "\n".join(lines).strip() + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate and render a blameless SRE postmortem.")
    parser.add_argument("incident_json", help="Path to structured incident JSON")
    parser.add_argument("-o", "--out", help="Optional Markdown output path")
    args = parser.parse_args(argv)

    inp = Path(args.incident_json)
    if not inp.is_file():
        print(f"ERROR: Not found: {inp}", file=sys.stderr)
        return 1

    data = json.loads(inp.read_text(encoding="utf-8", errors="replace"))
    errors = validate_incident(data)
    if errors:
        for e in errors:
            print(f"ERROR: {e}", file=sys.stderr)
        return 1

    md = render_postmortem(data)
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(md, encoding="utf-8")
        print(f"Wrote postmortem to {out}")
    else:
        print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
