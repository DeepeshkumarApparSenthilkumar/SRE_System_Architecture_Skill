# AGENTS.md

Repository guidance for AI coding agents working in `arch-sre-skills`.

## Purpose

This repository ships **three self-contained, cross-agent skills** following the [Agent Skills open standard](https://agentskills.io) and compatible with `skills.sh` (`npx skills add`), Antigravity, Claude Code, Cursor, OpenAI Codex, Gemini CLI, GitHub Copilot, and Windsurf:

1. `skills/system-design-architect/` — Deep architectural & failure-mode review of any codebase (upgraded successor to `system-design-review` with deterministic Python pre-scanning, C4/Mermaid diagrams, delta/PR blast-radius mode, citation verification, SARIF, and offline HTML export).
2. `skills/sre-readiness-audit/` — Codebase Production Readiness Review (PRR) covering SLIs/SLOs, OpenTelemetry/Prometheus observability, Kubernetes/Helm/Terraform IaC, database/queue/cache capacity & failure modes, progressive delivery, zero-downtime migrations, and Chaos/GameDay plans.
3. `skills/sre-incident-ops/` — Live production incident triage (OODA), deterministic log clustering & secret-safe redaction, git deploy correlation, human-gated mitigation/rollback runbooks, alert hygiene, and blameless postmortems.

## Design Rules for Maintaining This Repo

- **Self-Contained Skills:** Each directory under `skills/<name>/` MUST remain 100% self-contained. Never link across skill directories with `../`; when installed via `npx skills add <repo> --skill <name>`, only that skill folder is copied.
- **Zero External Dependencies:** All scripts under `skills/*/scripts/` MUST use Python 3.9+ standard library only (`sys`, `os`, `re`, `json`, `pathlib`, `argparse`, `datetime`, `collections`, `html`, `subprocess`).
- **Pure-Markdown Fallback:** Every skill MUST explain how to perform its workflow natively using file/search tools when shell/Python execution is unavailable.
- **Secret-Safe by Default:** Scripts must never print raw secret values or open `.env` / private key files. Always mask credentials before printing lines.
- **Keep `SKILL.md` Concise:** Keep each `SKILL.md` under 500 lines and push deep catalogs/templates into `references/` and `assets/`.
- **Test Outside `skills/`:** Regression tests live in `tests/` so they do not bloat installed skills. Run `python -m unittest discover -s tests -v` after any change.
