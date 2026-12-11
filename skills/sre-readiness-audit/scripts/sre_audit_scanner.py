#!/usr/bin/env python3
"""Deterministic SRE Production Readiness scanner for any codebase.

Scans IaC (Docker/K8s/Helm/Terraform), observability/OTel/Prometheus signals,
HTTP/DB timeout & pool configs, migration safety, and CI/CD delivery pipelines.
Never prints secret values. Stdlib-only Python 3.9+.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

IGNORE_DIRS = {
    ".git", "node_modules", "vendor", "dist", "build", "target",
    "__pycache__", ".venv", "venv", ".next", "coverage", ".terraform",
}

BLOCKED_FILE_RE = re.compile(r"(^\.env($|\.)|\.(pem|key|p12|pfx)$|credentials|secrets?\.)", re.IGNORECASE)


def walk_files(root: Path, max_files: int = 5000) -> list[Path]:
    out: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in IGNORE_DIRS)
        for fname in sorted(filenames):
            if len(out) >= max_files:
                return out
            p = Path(dirpath) / fname
            if BLOCKED_FILE_RE.search(fname):
                continue
            try:
                if p.stat().st_size > 512_000:
                    continue
                with p.open("rb") as bf:
                    if b"\x00" in bf.read(1024):
                        continue
            except OSError:
                continue
            out.append(p)
    return out


def scan_sre_signals(root: Path, max_files: int = 5000) -> dict[str, Any]:
    root = root.resolve()
    if not root.is_dir():
        raise FileNotFoundError(f"Codebase path not found: {root}")

    files = walk_files(root, max_files=max_files)
    signals: dict[str, list[dict[str, Any]]] = defaultdict(list)
    inventory: dict[str, list[str]] = defaultdict(list)

    has_pdb = False
    has_hpa = False
    has_slo_or_alerts = False
    has_otel = False
    has_prom = False
    has_canary_or_bluegreen = False
    has_rollback_step = False

    for fpath in files:
        rel = fpath.relative_to(root).as_posix()
        low = rel.lower()
        name = fpath.name.lower()
        try:
            lines = fpath.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        text = "\n".join(lines)

        # 1. Kubernetes / Helm / Compose / Docker checks
        if name.startswith("dockerfile"):
            inventory["dockerfiles"].append(rel)
            for idx, ln in enumerate(lines, 1):
                if re.match(r"^\s*FROM\s+\S+:latest\b", ln, re.IGNORECASE):
                    signals["container_latest_tag"].append({"file": rel, "line": idx, "detail": "Uses :latest base image tag"})
            if not re.search(r"^\s*USER\s+(?!root\b|0\b)\S+", text, re.MULTILINE | re.IGNORECASE):
                signals["container_no_nonroot_user"].append({"file": rel, "line": 1, "detail": "No non-root USER instruction found in Dockerfile"})
            if not re.search(r"^\s*HEALTHCHECK\b", text, re.MULTILINE | re.IGNORECASE):
                signals["container_no_healthcheck"].append({"file": rel, "line": 1, "detail": "No HEALTHCHECK instruction in Dockerfile"})

        if low.endswith((".yml", ".yaml")):
            if "kind: PodDisruptionBudget" in text:
                has_pdb = True
                inventory["k8s_pdb"].append(rel)
            if "kind: HorizontalPodAutoscaler" in text:
                has_hpa = True
                inventory["k8s_hpa"].append(rel)
            if "kind: PrometheusRule" in text or "ServiceLevelObjective" in text or "burnrate" in text.lower():
                has_slo_or_alerts = True
                inventory["slo_alerts"].append(rel)
            if "kind: Rollout" in text or "canary:" in text.lower() or "bluegreen" in text.lower():
                has_canary_or_bluegreen = True

            if re.search(r"kind:\s*(Deployment|StatefulSet|DaemonSet)\b", text):
                inventory["k8s_workloads"].append(rel)
                if "livenessProbe:" not in text:
                    signals["k8s_missing_liveness"].append({"file": rel, "line": 1, "detail": "Missing livenessProbe"})
                if "readinessProbe:" not in text:
                    signals["k8s_missing_readiness"].append({"file": rel, "line": 1, "detail": "Missing readinessProbe"})
                if "limits:" not in text or "requests:" not in text:
                    signals["k8s_missing_resources"].append({"file": rel, "line": 1, "detail": "Missing CPU/memory requests or limits"})
                if "preStop:" not in text and "terminationGracePeriodSeconds:" not in text:
                    signals["k8s_missing_graceful_shutdown"].append({"file": rel, "line": 1, "detail": "No preStop hook or terminationGracePeriodSeconds"})
                for idx, ln in enumerate(lines, 1):
                    if re.search(r"^\s*replicas:\s*1\b", ln):
                        signals["k8s_single_replica"].append({"file": rel, "line": idx, "detail": "replicas: 1 (single point of failure)"})
                    if re.search(r"image:\s*\S+:latest\b", ln):
                        signals["k8s_latest_tag"].append({"file": rel, "line": idx, "detail": "Container image uses :latest tag"})
                    if re.search(r"privileged:\s*true\b", ln):
                        signals["k8s_privileged"].append({"file": rel, "line": idx, "detail": "privileged: true container"})

        # 2. Terraform checks
        if low.endswith(".tf"):
            inventory["terraform"].append(rel)
            for idx, ln in enumerate(lines, 1):
                if "0.0.0.0/0" in ln:
                    signals["tf_open_cidr"].append({"file": rel, "line": idx, "detail": "0.0.0.0/0 CIDR block found"})
                if "prevent_destroy" in ln:
                    inventory["tf_prevent_destroy"].append(f"{rel}:{idx}")

        # 3. CI/CD workflows
        if ".github/workflows/" in low or name in (".gitlab-ci.yml", "jenkinsfile"):
            inventory["cicd"].append(rel)
            if re.search(r"rollback|revert|argo\s+rollouts", text, re.IGNORECASE):
                has_rollback_step = True
            if re.search(r"canary|blue[-_]?green|traffic[-_]?shift", text, re.IGNORECASE):
                has_canary_or_bluegreen = True

        # 4. Observability signals
        if re.search(r"opentelemetry|@opentelemetry|otel|jaeger|zipkin|traceparent", text, re.IGNORECASE):
            has_otel = True
            inventory["otel_files"].append(rel)
        if re.search(r"prometheus_client|prom-client|prometheus/client_golang|micrometer|/metrics", text):
            has_prom = True
            inventory["metrics_files"].append(rel)

        # 5. Resilience: HTTP calls without timeouts & pool/concurrency hints
        if low.endswith((".py", ".js", ".ts", ".go", ".java", ".rb")):
            is_test = any(seg in low for seg in ("/test", "/tests/", "__tests__", ".test.", ".spec.", "_test.go"))
            if not is_test:
                for idx, ln in enumerate(lines, 1):
                    if re.search(r"\brequests\.(get|post|put|delete|patch|request)\(", ln) and "timeout" not in ln:
                        signals["http_missing_timeout_hint"].append({"file": rel, "line": idx, "detail": "Python requests call without inline timeout="})
                    if re.search(r"\b(pool_size|max_overflow|max_connections|maxPoolSize|maxOpenConns|concurrency|workers)\b\s*[:=]", ln):
                        signals["capacity_pool_configs"].append({"file": rel, "line": idx, "detail": "Pool/concurrency config"})

        # 6. Database migrations safety
        if low.endswith(".sql") or "migration" in low or "alembic" in low:
            inventory["migrations"].append(rel)
            for idx, ln in enumerate(lines, 1):
                if re.search(r"(?i)\bCREATE\s+(?:UNIQUE\s+)?INDEX\b(?!\s+CONCURRENTLY\b)", ln):
                    signals["migration_blocking_index"].append({"file": rel, "line": idx, "detail": "CREATE INDEX without CONCURRENTLY (table lock risk on Postgres)"})
                if re.search(r"(?i)\bDROP\s+(TABLE|COLUMN)\b", ln):
                    signals["migration_destructive_drop"].append({"file": rel, "line": idx, "detail": "Destructive DROP TABLE/COLUMN in migration"})
                if re.search(r"(?i)\bADD\s+COLUMN\b.*\bNOT\s+NULL\b(?!.*\bDEFAULT\b)", ln):
                    signals["migration_not_null_no_default"].append({"file": rel, "line": idx, "detail": "ADD COLUMN NOT NULL without DEFAULT"})

    # Cap noisy lists for token efficiency
    capped_signals = {k: v[:25] for k, v in signals.items()}
    return {
        "root": root.name,
        "files_scanned": len(files),
        "inventory": {k: v[:25] for k, v in inventory.items()},
        "programmatic_coverage": {
            "has_k8s_pdb": has_pdb,
            "has_k8s_hpa": has_hpa,
            "has_slo_or_alert_rules": has_slo_or_alerts,
            "has_opentelemetry": has_otel,
            "has_prometheus_metrics": has_prom,
            "has_progressive_delivery": has_canary_or_bluegreen,
            "has_ci_rollback_step": has_rollback_step,
        },
        "signals": capped_signals,
    }


def format_markdown(data: dict[str, Any]) -> str:
    cov = data["programmatic_coverage"]
    lines = [
        f"# SRE Readiness Signal Scan: `{data['root']}`",
        f"- **Files scanned:** {data['files_scanned']}",
        "## Platform & Telemetry Presence",
        f"- **OpenTelemetry:** {'yes' if cov['has_opentelemetry'] else 'not detected'}",
        f"- **Prometheus / Metrics:** {'yes' if cov['has_prometheus_metrics'] else 'not detected'}",
        f"- **SLO / Alert rules:** {'yes' if cov['has_slo_or_alert_rules'] else 'not detected'}",
        f"- **K8s PDB / HPA:** PDB={'yes' if cov['has_k8s_pdb'] else 'no'}, HPA={'yes' if cov['has_k8s_hpa'] else 'no'}",
        f"- **Progressive delivery (Canary/Blue-Green):** {'yes' if cov['has_progressive_delivery'] else 'not detected'}",
        f"- **CI rollback automation:** {'yes' if cov['has_ci_rollback_step'] else 'not detected'}",
        "\n## Detected Signals (Verify lines before reporting)",
    ]
    if not data["signals"]:
        lines.append("- No static SRE signals flagged.")
    for sig, hits in sorted(data["signals"].items()):
        lines.append(f"- **{sig}** ({len(hits)}): " + ", ".join(f"`{h['file']}:{h['line']}`" for h in hits[:8]))
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Scan repository for SRE production readiness signals.")
    parser.add_argument("repo_root", help="Path to target repository")
    parser.add_argument("--json", dest="json_out", help="Optional path to write JSON output")
    parser.add_argument("--max-files", type=int, default=5000)
    args = parser.parse_args(argv)

    try:
        data = scan_sre_signals(Path(args.repo_root), max_files=args.max_files)
    except FileNotFoundError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(data, indent=2), encoding="utf-8")

    print(format_markdown(data))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
