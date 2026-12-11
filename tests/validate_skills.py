#!/usr/bin/env python3
"""Validate all skills against agentskills.io specification and self-containment rules."""

from __future__ import annotations

import filecmp
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS_DIR = ROOT / "skills"

NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
MD_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError("Missing opening YAML frontmatter `---`")
    end_idx = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end_idx = i
            break
    if end_idx is None:
        raise ValueError("Missing closing YAML frontmatter `---`")

    fm_lines = lines[1:end_idx]
    fm: dict[str, str] = {}
    cur_key: str | None = None
    buf: list[str] = []
    for ln in fm_lines:
        if not ln.startswith((" ", "\t")) and ":" in ln:
            if cur_key is not None:
                fm[cur_key] = " ".join(buf).strip()
            k, v = ln.split(":", 1)
            cur_key = k.strip()
            v = v.strip()
            buf = [] if v in (">-", ">", "|", "|-", "") else [v.strip("\"'")]
        elif cur_key is not None:
            buf.append(ln.strip())
    if cur_key is not None:
        fm[cur_key] = " ".join(buf).strip()

    body = "\n".join(lines[end_idx + 1 :])
    return fm, body


def validate_all() -> list[str]:
    errors: list[str] = []
    if not SKILLS_DIR.is_dir():
        return [f"Missing skills directory: {SKILLS_DIR}"]

    skill_dirs = sorted(p for p in SKILLS_DIR.iterdir() if p.is_dir())
    if not skill_dirs:
        return ["No skill directories found."]

    for sdir in skill_dirs:
        skill_md = sdir / "SKILL.md"
        if not skill_md.is_file():
            errors.append(f"{sdir.name}: Missing SKILL.md")
            continue

        text = skill_md.read_text(encoding="utf-8")
        line_count = len(text.splitlines())
        if line_count > 500:
            errors.append(f"{sdir.name}/SKILL.md: {line_count} lines exceeds 500-line limit.")

        try:
            fm, body = parse_frontmatter(text)
        except ValueError as exc:
            errors.append(f"{sdir.name}/SKILL.md: {exc}")
            continue

        name = fm.get("name", "")
        desc = fm.get("description", "")
        if not name or len(name) > 64 or not NAME_RE.match(name):
            errors.append(f"{sdir.name}: Invalid frontmatter `name`: `{name}`")
        if name != sdir.name:
            errors.append(f"{sdir.name}: Frontmatter `name` (`{name}`) must match folder name.")
        if not desc or len(desc) > 1024:
            errors.append(f"{sdir.name}: `description` must be 1..1024 chars (got {len(desc)}).")

        # Check all local relative markdown links stay self-contained inside sdir
        for match in MD_LINK_RE.finditer(body):
            target = match.group(1).split("#", 1)[0].strip()
            if not target or target.startswith(("http://", "https://", "mailto:")):
                continue
            if ".." in Path(target).parts:
                errors.append(f"{sdir.name}/SKILL.md: Relative link escapes skill folder: `{target}`")
                continue
            resolved = (sdir / target).resolve()
            if not resolved.exists():
                errors.append(f"{sdir.name}/SKILL.md: Broken local link `{target}`")

    # Verify shared scripts parity so copies never drift
    sda_scripts = SKILLS_DIR / "system-design-architect" / "scripts"
    sre_scripts = SKILLS_DIR / "sre-readiness-audit" / "scripts"
    inc_scripts = SKILLS_DIR / "sre-incident-ops" / "scripts"
    for name in ("repo_scanner.py", "secret_safe_reader.py", "citation_verifier.py", "report_exporter.py"):
        if not filecmp.cmp(sda_scripts / name, sre_scripts / name, shallow=False):
            errors.append(f"Shared script drift detected for {name} between system-design-architect and sre-readiness-audit.")
    if not filecmp.cmp(sda_scripts / "secret_safe_reader.py", inc_scripts / "secret_safe_reader.py", shallow=False):
        errors.append("Shared script drift detected for secret_safe_reader.py in sre-incident-ops.")

    return errors


def main() -> int:
    errors = validate_all()
    if errors:
        for e in errors:
            print(f"ERROR: {e}", file=sys.stderr)
        return 1
    print("OK: All skills pass agentskills.io spec, self-containment, and script parity checks.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
