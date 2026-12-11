#!/usr/bin/env python3
"""Deterministic repository scanner for architecture and SRE audits.

Produces a compact factual inventory, architectural role classification,
coverage plan starter, and location-only secret scan (never printing values).
Stdlib-only Python 3.9+.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

IGNORE_DIRS = {
    ".git",
    ".hg",
    ".svn",
    "node_modules",
    "vendor",
    "dist",
    "build",
    "target",
    "__pycache__",
    ".venv",
    "venv",
    "env",
    ".next",
    ".nuxt",
    "coverage",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".terraform",
    ".terragrunt-cache",
    "out",
}

SOURCE_EXTS = {
    ".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs",
    ".go", ".rs", ".java", ".kt", ".kts", ".scala",
    ".rb", ".php", ".cs", ".fs", ".cpp", ".cc", ".c", ".h", ".hpp",
    ".swift", ".ex", ".exs", ".erl", ".clj", ".sh", ".bash", ".ps1",
    ".sql", ".proto", ".graphql", ".gql",
}

CONFIG_INFRA_EXTS = {
    ".yml", ".yaml", ".json", ".toml", ".ini", ".cfg", ".conf",
    ".tf", ".tfvars", ".hcl", ".dockerfile",
}

SENSITIVE_FILE_PATTERNS = [
    re.compile(r"^\.env($|\.)", re.IGNORECASE),
    re.compile(r"\.(pem|key|p12|pfx|jks|keystore)$", re.IGNORECASE),
    re.compile(r"^id_(rsa|dsa|ecdsa|ed25519)(\.pub)?$", re.IGNORECASE),
    re.compile(r"(credentials|secrets?)\.(json|ya?ml|toml|xml|txt|ini)$", re.IGNORECASE),
]

# Patterns matched line-by-line; ONLY file:line and rule_id are ever reported.
SECRET_SHAPE_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("private-key-header", re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH )?PRIVATE KEY-----")),
    ("url-with-password", re.compile(r"[a-zA-Z][a-zA-Z0-9+.-]*://[^:/@\s]+:[^@\s*]{3,}@[^\s/]+")),
    ("aws-access-key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("github-token", re.compile(r"\bgh[pousr]_[A-Za-z0-9_]{20,}\b")),
    ("slack-token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("sk-api-key", re.compile(r"\bsk-(?:proj-|live-|test-)?[A-Za-z0-9_-]{20,}\b")),
    (
        "hardcoded-credential-assign",
        re.compile(
            r"""(?i)\b(password|passwd|api_?key|secret_?key|client_?secret|access_?token|auth_?token)\b"""
            r"""\s*[:=]\s*["'](?!\s*$|changeme|example|placeholder|dummy|test|xxx|\*{3,})([^"'\n]{8,})["']"""
        ),
    ),
]

STACK_MARKERS = {
    "package.json": "Node.js / JavaScript",
    "tsconfig.json": "TypeScript",
    "pyproject.toml": "Python (pyproject)",
    "requirements.txt": "Python (pip)",
    "go.mod": "Go",
    "Cargo.toml": "Rust",
    "pom.xml": "Java (Maven)",
    "build.gradle": "Java/Kotlin (Gradle)",
    "build.gradle.kts": "Kotlin (Gradle)",
    "Gemfile": "Ruby",
    "composer.json": "PHP",
    "Chart.yaml": "Helm",
}


def is_sensitive_filename(name: str) -> bool:
    return any(p.search(name) for p in SENSITIVE_FILE_PATTERNS)


def is_probably_binary(path: Path) -> bool:
    try:
        with path.open("rb") as fh:
            chunk = fh.read(2048)
        return b"\x00" in chunk
    except OSError:
        return True


def classify_role(rel_posix: str) -> list[str]:
    low = rel_posix.lower()
    name = Path(rel_posix).name.lower()
    roles: list[str] = []

    if re.search(r"(^|/)(main|app|server|index|cli|wsgi|asgi)\.[^/]+$", low) or any(
        seg in low for seg in ("/cmd/", "/routes/", "/router", "/controllers/", "/handlers/", "/endpoints/", "/api/")
    ):
        roles.append("entry_points")

    if any(k in low for k in ("worker", "queue", "consumer", "producer", "celery", "bull", "sidekiq", "cron", "scheduler", "job")):
        roles.append("workers_queues")

    if any(k in low for k in ("schema", "migration", "alembic", "prisma", "drizzle", "flyway", "liquibase", "/models/", "/repo", "/dao/")):
        roles.append("data_migrations")

    if any(k in low for k in ("auth", "jwt", "oauth", "oidc", "rbac", "acl", "permission", "middleware", "security")):
        roles.append("auth_security")

    if (
        name.startswith("dockerfile")
        or "compose" in name
        or low.endswith((".tf", ".tfvars", ".hcl"))
        or name in ("chart.yaml", "skaffold.yaml", "tiltfile", "kustomization.yaml")
        or any(seg in low for seg in ("/k8s/", "/kubernetes/", "/helm/", "/charts/", "/terraform/", "/infra/", "/deploy/", ".github/workflows/", ".gitlab-ci"))
    ):
        roles.append("deploy_iac")

    if any(k in low for k in ("otel", "opentelemetry", "telemetry", "prometheus", "grafana", "metrics", "tracing", "health", "ready", "logging", "logger", "alert", "slo", "runbook")):
        roles.append("observability")

    if any(seg in low for seg in ("/test/", "/tests/", "/__tests__/", "/spec/")) or name.startswith("test_") or ".test." in name or ".spec." in name or name.endswith("_test.go"):
        roles.append("tests")

    if low.endswith(".md") and (name.startswith(("readme", "architecture", "design")) or "/docs/" in f"/{low}" or "/adr/" in f"/{low}"):
        roles.append("repo_docs")

    return roles


def scan_gitignore(root: Path) -> list[str]:
    gi = root / ".gitignore"
    if not gi.is_file():
        return []
    try:
        return [
            line.strip()
            for line in gi.read_text(encoding="utf-8", errors="replace").splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]
    except OSError:
        return []


def check_gitignored(root: Path, rel_posix: str, gi_lines: list[str]) -> str:
    if not (root / ".git").exists():
        return "unknown (no .git)"
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), "check-ignore", "-q", rel_posix],
            capture_output=True,
            timeout=5,
            check=False,
        )
        return "ignored" if proc.returncode == 0 else "NOT_IGNORED"
    except (OSError, subprocess.SubprocessError):
        base = Path(rel_posix).name
        if any(base == pat or pat in rel_posix for pat in gi_lines):
            return "likely_ignored"
        return "unknown"


def get_changed_files(root: Path, ref: str) -> list[str]:
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), "diff", "--name-only", f"{ref}...HEAD"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        if proc.returncode != 0:
            proc = subprocess.run(
                ["git", "-C", str(root), "diff", "--name-only", ref],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
        return [line.strip().replace("\\", "/") for line in proc.stdout.splitlines() if line.strip()]
    except (OSError, subprocess.SubprocessError):
        return []


def scan_repo(root: Path, max_files: int = 5000, changed_since: str | None = None) -> dict[str, Any]:
    root = root.resolve()
    if not root.is_dir():
        raise FileNotFoundError(f"Codebase path does not exist or is not a directory: {root}")

    ext_counts: Counter[str] = Counter()
    area_counts: Counter[str] = Counter()
    roles: dict[str, list[str]] = defaultdict(list)
    stacks: set[str] = set()
    sensitive_files: list[dict[str, str]] = []
    secret_hits: list[dict[str, Any]] = []
    gi_lines = scan_gitignore(root)

    total_files = 0
    total_source_files = 0
    truncated = False

    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in IGNORE_DIRS and not d.startswith(".git"))
        for fname in sorted(filenames):
            total_files += 1
            if total_files > max_files:
                truncated = True
                break

            fpath = Path(dirpath) / fname
            try:
                rel = fpath.relative_to(root).as_posix()
            except ValueError:
                continue

            if fname in STACK_MARKERS:
                stacks.add(STACK_MARKERS[fname])
            if fname.startswith("Dockerfile"):
                stacks.add("Docker")
            if fname.endswith(".tf"):
                stacks.add("Terraform")

            if is_sensitive_filename(fname):
                sensitive_files.append({
                    "file": rel,
                    "gitignore": check_gitignored(root, rel, gi_lines),
                })
                continue

            ext = fpath.suffix.lower() or "<no-ext>"
            ext_counts[ext] += 1

            is_source = ext in SOURCE_EXTS
            is_cfg = ext in CONFIG_INFRA_EXTS or fname.startswith("Dockerfile")
            if is_source:
                total_source_files += 1
                top_area = rel.split("/", 1)[0] if "/" in rel else "."
                area_counts[top_area] += 1

            for role in classify_role(rel):
                if len(roles[role]) < 40:
                    roles[role].append(rel)

            if (is_source or is_cfg) and fpath.stat().st_size <= 512_000 and not is_probably_binary(fpath):
                try:
                    with fpath.open("r", encoding="utf-8", errors="replace") as fh:
                        for lineno, line in enumerate(fh, start=1):
                            for rule_id, pat in SECRET_SHAPE_RULES:
                                if pat.search(line):
                                    secret_hits.append({"file": rel, "line": lineno, "rule": rule_id})
                                    break
                except OSError:
                    pass

        if truncated:
            break

    # Build coverage plan starter
    coverage_areas: list[dict[str, Any]] = []
    denom = max(total_source_files, 1)
    for area, cnt in area_counts.most_common(20):
        pct = round((cnt / denom) * 100, 1)
        coverage_areas.append({
            "area": area,
            "source_files": cnt,
            "percent": pct,
            "requires_multi_lens": pct >= 10.0,
        })

    result: dict[str, Any] = {
        "root": root.name,
        "total_files_scanned": total_files,
        "total_source_files": total_source_files,
        "truncated": truncated,
        "large_repo_critical_path_mode": total_source_files > 300,
        "detected_stacks": sorted(stacks),
        "extensions_top": ext_counts.most_common(12),
        "areas": coverage_areas,
        "roles": dict(roles),
        "sensitive_files": sensitive_files,
        "secret_shape_hits_locations_only": secret_hits[:50],
    }

    if changed_since:
        result["changed_since"] = {
            "ref": changed_since,
            "files": get_changed_files(root, changed_since),
        }

    return result


def format_markdown(data: dict[str, Any]) -> str:
    lines: list[str] = []
    lines.append(f"# Repo Scan: `{data['root']}`")
    lines.append(
        f"- **Files scanned:** {data['total_files_scanned']} "
        f"(**Source files:** {data['total_source_files']})"
        + (" [TRUNCATED]" if data["truncated"] else "")
    )
    lines.append(f"- **Scope mode:** {'Critical paths (>300 source files)' if data['large_repo_critical_path_mode'] else 'Full codebase'}")
    lines.append(f"- **Detected stack markers:** {', '.join(data['detected_stacks']) or 'none detected'}")

    top_exts = ", ".join(f"`{ext}` ({cnt})" for ext, cnt in data["extensions_top"][:8])
    lines.append(f"- **Top extensions:** {top_exts or 'none'}")

    if "changed_since" in data:
        changed = data["changed_since"]["files"]
        lines.append(f"- **Changed since `{data['changed_since']['ref']}` ({len(changed)} files):** {', '.join(f'`{f}`' for f in changed[:15])}")

    lines.append("\n## Areas (Coverage Plan Starter)")
    for a in data["areas"][:12]:
        tag = " **[>=10%: assign >=2 lenses]**" if a["requires_multi_lens"] else ""
        lines.append(f"- `{a['area']}`: {a['source_files']} source files ({a['percent']}%){tag}")

    lines.append("\n## Architectural Role Candidates")
    for role in ("entry_points", "workers_queues", "data_migrations", "auth_security", "deploy_iac", "observability", "tests", "repo_docs"):
        items = data["roles"].get(role, [])
        if items:
            preview = ", ".join(f"`{p}`" for p in items[:10])
            more = f" (+{len(items) - 10} more)" if len(items) > 10 else ""
            lines.append(f"- **{role}:** {preview}{more}")

    lines.append("\n## Sensitive Files & Secret Shape Hits (Values Never Printed)")
    if data["sensitive_files"]:
        for sf in data["sensitive_files"][:15]:
            lines.append(f"- `{sf['file']}` (gitignore: `{sf['gitignore']}`)")
    else:
        lines.append("- Sensitive files: none found")

    hits = data["secret_shape_hits_locations_only"]
    if hits:
        for h in hits[:20]:
            lines.append(f"- `{h['file']}:{h['line']}` (`{h['rule']}`)")
    else:
        lines.append("- Secret shape hits: none found")

    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Scan repository structure safely for architecture & SRE review.")
    parser.add_argument("repo_root", help="Path to target repository")
    parser.add_argument("--json", dest="json_out", help="Optional path to write full JSON output")
    parser.add_argument("--max-files", type=int, default=5000, help="Max files to walk (default: 5000)")
    parser.add_argument("--changed-since", help="Optional git ref for delta/PR blast-radius mode")
    args = parser.parse_args(argv)

    try:
        data = scan_repo(Path(args.repo_root), max_files=args.max_files, changed_since=args.changed_since)
    except FileNotFoundError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    if args.json_out:
        out_path = Path(args.json_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    print(format_markdown(data))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
