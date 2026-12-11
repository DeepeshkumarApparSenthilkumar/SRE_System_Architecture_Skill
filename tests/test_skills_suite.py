#!/usr/bin/env python3
"""Regression and integration tests for arch-sre-skills deterministic scripts."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SDA_SCRIPTS = ROOT / "skills" / "system-design-architect" / "scripts"
SRE_SCRIPTS = ROOT / "skills" / "sre-readiness-audit" / "scripts"
INC_SCRIPTS = ROOT / "skills" / "sre-incident-ops" / "scripts"

sys.path.insert(0, str(SDA_SCRIPTS))
sys.path.insert(0, str(SRE_SCRIPTS))
sys.path.insert(0, str(INC_SCRIPTS))
sys.path.insert(0, str(ROOT / "tests"))

import citation_verifier  # type: ignore
import log_triage  # type: ignore
import postmortem_builder  # type: ignore
import report_exporter  # type: ignore
import repo_scanner  # type: ignore
import secret_safe_reader  # type: ignore
import sre_audit_scanner  # type: ignore
import validate_skills  # type: ignore


class TestSkillSuite(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name) / "sample_service"
        (self.repo / "src" / "api").mkdir(parents=True)
        (self.repo / "k8s").mkdir(parents=True)
        (self.repo / "migrations").mkdir(parents=True)
        (self.repo / "infra").mkdir(parents=True)

        (self.repo / ".gitignore").write_text(".env\n*.key\n", encoding="utf-8")
        (self.repo / ".env").write_text("DATABASE_URL=postgres://admin:supersecret99@db:5432/app\n", encoding="utf-8")
        (self.repo / "package.json").write_text('{"name":"sample-service"}\n', encoding="utf-8")
        (self.repo / "src" / "api" / "client.py").write_text(
            "import requests\n"
            "API_TOKEN = 'ghp_1234567890abcdefghij1234567890'\n"
            "def call_partner(url):\n"
            "    return requests.get(url)\n",
            encoding="utf-8",
        )
        (self.repo / "src" / "config.py").write_text(
            "DB_DSN = 'postgres://svc:RealSecretPass123@pg.internal:5432/prod'\n"
            "POOL_SIZE = 20\n",
            encoding="utf-8",
        )
        (self.repo / "k8s" / "deployment.yaml").write_text(
            "apiVersion: apps/v1\n"
            "kind: Deployment\n"
            "spec:\n"
            "  replicas: 1\n"
            "  template:\n"
            "    spec:\n"
            "      containers:\n"
            "        - name: web\n"
            "          image: myorg/web:latest\n",
            encoding="utf-8",
        )
        (self.repo / "migrations" / "001_idx.sql").write_text(
            "CREATE INDEX idx_users_email ON users(email);\n",
            encoding="utf-8",
        )
        (self.repo / "infra" / "main.tf").write_text(
            'resource "aws_security_group" "sg" {\n'
            '  cidr_blocks = ["0.0.0.0/0"]\n'
            "}\n",
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_skills_spec_and_parity(self) -> None:
        errors = validate_skills.validate_all()
        self.assertEqual(errors, [])

    def test_repo_scanner_never_prints_secret_values(self) -> None:
        data = repo_scanner.scan_repo(self.repo)
        rendered = repo_scanner.format_markdown(data)
        self.assertNotIn("supersecret99", rendered)
        self.assertNotIn("RealSecretPass123", rendered)
        self.assertNotIn("ghp_1234567890", rendered)
        self.assertTrue(any(h["file"] == "src/api/client.py" for h in data["secret_shape_hits_locations_only"]))
        self.assertTrue(any(sf["file"] == ".env" for sf in data["sensitive_files"]))

    def test_secret_safe_reader_blocks_env_and_masks_config(self) -> None:
        rc = secret_safe_reader.cmd_read(self.repo, ".env", "1-10")
        self.assertEqual(rc, 2)

        from io import StringIO
        from contextlib import redirect_stdout

        buf = StringIO()
        with redirect_stdout(buf):
            rc2 = secret_safe_reader.cmd_read(self.repo, "src/config.py", "1-5")
        self.assertEqual(rc2, 0)
        out = buf.getvalue()
        self.assertNotIn("RealSecretPass123", out)
        self.assertIn("***", out)

    def test_citation_verifier_catches_bad_lines_and_secrets(self) -> None:
        good = {
            "system_name": "sample",
            "findings": [
                {
                    "id": "FR-1",
                    "lens": "Failure and recovery",
                    "priority": "P1",
                    "label": "Verified Issue",
                    "title": "Outbound HTTP call has no timeout",
                    "where": [{"file": "src/api/client.py", "line_start": 4, "symbol": "requests.get"}],
                    "trigger": "Partner API hangs",
                    "sequence": ["call_partner runs", "requests.get blocks indefinitely", "workers exhaust"],
                    "what_happens": "No timeout configured.",
                    "impact": "Worker pool exhaustion.",
                    "fix": "Pass timeout=(3, 10).",
                    "searched": "timeout in src/api/client.py",
                }
            ],
        }
        errs, warns = citation_verifier.verify_findings_json(self.repo, good)
        self.assertEqual(errs, [])
        self.assertEqual(warns, [])

        bad = json.loads(json.dumps(good))
        bad["findings"][0]["where"][0]["line_start"] = 999
        errs_bad, _ = citation_verifier.verify_findings_json(self.repo, bad)
        self.assertTrue(any("out of bounds" in e for e in errs_bad))

        leak = json.loads(json.dumps(good))
        leak["findings"][0]["what_happens"] = "Token is ghp_1234567890abcdefghij1234567890"
        errs_leak, _ = citation_verifier.verify_findings_json(self.repo, leak)
        self.assertTrue(any("secret" in e.lower() for e in errs_leak))

    def test_report_exporter_outputs_md_sarif_html(self) -> None:
        data = {
            "system_name": "sample",
            "lenses_run": ["Failure and recovery"],
            "findings": [
                {
                    "id": "FR-1",
                    "lens": "Failure and recovery",
                    "priority": "P1",
                    "label": "Verified Issue",
                    "title": "Missing HTTP timeout",
                    "where": [{"file": "src/api/client.py", "line_start": 4}],
                    "trigger": "Slow upstream",
                    "sequence": ["A", "B"],
                    "impact": "Threads block",
                    "fix": "Add timeout",
                }
            ],
        }
        md = report_exporter.render_markdown(data)
        sarif = report_exporter.render_sarif(data)
        html_out = report_exporter.render_html(data)
        self.assertIn("Worst issue per lens", md)
        self.assertEqual(sarif["version"], "2.1.0")
        self.assertEqual(len(sarif["runs"][0]["results"]), 1)
        self.assertIn("Missing HTTP timeout", html_out)
        self.assertNotIn("cdn.jsdelivr", html_out)

    def test_sre_audit_scanner_flags_production_risks(self) -> None:
        res = sre_audit_scanner.scan_sre_signals(self.repo)
        sigs = res["signals"]
        self.assertIn("k8s_single_replica", sigs)
        self.assertIn("k8s_missing_liveness", sigs)
        self.assertIn("k8s_latest_tag", sigs)
        self.assertIn("http_missing_timeout_hint", sigs)
        self.assertIn("migration_blocking_index", sigs)
        self.assertIn("tf_open_cidr", sigs)
        self.assertFalse(res["programmatic_coverage"]["has_k8s_pdb"])

    def test_log_triage_and_postmortem_builder(self) -> None:
        logs = [
            "2026-12-11T14:10:01Z ERROR req_id=11111111-1111-1111-1111-111111111111 user=alice@example.com Bearer eyJhbGciOiJIUzI1NiJ9.abcdefghijk.lmnopqrstuv Connection pool exhausted",
            "2026-12-11T14:10:05Z ERROR req_id=22222222-2222-2222-2222-222222222222 user=bob@example.com Bearer eyJhbGciOiJIUzI1NiJ9.zzzzzzzzzzz.yyyyyyyyyyy Connection pool exhausted",
            "2026-12-11T14:10:12Z INFO healthz ok",
        ]
        tri = log_triage.triage_logs(logs, redact_pii=True)
        self.assertEqual(tri["top_clusters"][0]["count"], 2)
        sample = tri["top_clusters"][0]["sample"]
        self.assertNotIn("alice@example.com", sample)
        self.assertNotIn("eyJhbGciOiJIUzI1NiJ9", sample)

        inc = json.loads((ROOT / "skills" / "sre-incident-ops" / "assets" / "incident-template.json").read_text(encoding="utf-8"))
        self.assertEqual(postmortem_builder.validate_incident(inc), [])
        pm_md = postmortem_builder.render_postmortem(inc)
        self.assertIn("Blameless Postmortem", pm_md)

        inc["summary"] = "The negligent engineer caused this outage."
        self.assertTrue(len(postmortem_builder.validate_incident(inc)) > 0)


if __name__ == "__main__":
    unittest.main()
