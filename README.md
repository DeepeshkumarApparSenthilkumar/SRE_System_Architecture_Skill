# SRE System Architecture Skill (`SRE_System_Architecture_Skill`)

A universal, open-standard **Agent Skills** suite ([agentskills.io](https://agentskills.io) & [`skills.sh`](https://skills.sh)) for **System Design Architecture Review**, **SRE Production Readiness Audits**, and **Live Production Incident Operations**—designed to plug into any codebase and any AI coding agent.

## Included Skills

| Skill | Purpose | When to Use |
| --- | --- | --- |
| [`system-design-architect`](skills/system-design-architect/SKILL.md) | Whole-system architecture & failure-mode review with deterministic pre-scanning, C4/Mermaid diagrams, delta PR blast-radius mode, citation verification, SARIF & offline HTML export. | Architecture reviews, design-doc conformance, pre-merge blast-radius analysis. |
| [`sre-readiness-audit`](skills/sre-readiness-audit/SKILL.md) | End-to-end SRE Production Readiness Review (PRR): SLIs/SLOs & burn-rate alerts, OpenTelemetry/Prometheus hygiene, Kubernetes/Docker/Terraform reliability, DB/queue/cache capacity math, zero-downtime migrations, and GameDay Chaos plans. | Preparing services for production, hardening infra/OTel/K8s, capacity & SLO design. |
| [`sre-incident-ops`](skills/sre-incident-ops/SKILL.md) | Live production incident triage (OODA), secret/PII-safe log clustering, git deploy correlation, human-gated mitigation/rollback steps, runbook generation, alert hygiene, and blameless postmortems. | Active outages, error spikes, CrashLoopBackOff debugging, runbooks, postmortems. |

## Why This Suite Exists

Pure-Markdown review skills work well conceptually, but on real repositories they burn 600k–1M+ tokens doing manual file counting, `grep`/`sed` loops, and citation re-checks—and POSIX-only `sed`/`cut` commands break on Windows.

`arch-sre-skills` uses a **Hybrid Deterministic Architecture**:
- **Zero-dependency Python 3.9+ stdlib scripts (`scripts/`)** handle mechanical scanning, secret-safe file reading, log clustering, citation verification, SARIF 2.1.0, and offline HTML dashboards—cutting token usage dramatically and blocking hallucinated `file:line` citations before output.
- **Pure-Markdown fallback** built into every `SKILL.md` so shell-less or restricted coding agents still run cleanly.
- **100% self-contained skill folders** with no cross-skill `../` dependencies, so installing a single skill works out of the box.

---

## Installation (Any Coding Agent)

### Option 1: Universal CLI via `skills.sh` (Recommended)

```bash
# Install all 3 skills across your detected coding agents
npx skills add DeepeshkumarApparSenthilkumar/SRE_System_Architecture_Skill

# Or target a specific agent / skill
npx skills add DeepeshkumarApparSenthilkumar/SRE_System_Architecture_Skill --skill system-design-architect --agent cursor
npx skills add DeepeshkumarApparSenthilkumar/SRE_System_Architecture_Skill --skill sre-readiness-audit --agent claude-code
npx skills add DeepeshkumarApparSenthilkumar/SRE_System_Architecture_Skill --skill sre-incident-ops --agent codex
```

### Option 2: Antigravity Plugin (All 3 Skills Together)
Copy or symlink this repository root (which contains `plugin.json` and `skills/`) into:
- Workspace-scoped: `.agents/plugins/arch-sre-skills/`
- Global: `~/.gemini/config/plugins/arch-sre-skills/`

### Option 3: Manual Copy per Coding Tool
Copy any folder inside `skills/` (`system-design-architect`, `sre-readiness-audit`, `sre-incident-ops`) into your tool's skill directory:

| Coding Tool | Project-Level Path | Global Path |
| --- | --- | --- |
| **Antigravity / Universal** | `.agents/skills/` | `~/.gemini/config/skills/` or `~/.agents/skills/` |
| **Claude Code** | `.claude/skills/` | `~/.claude/skills/` |
| **Cursor** | `.cursor/skills/` | `~/.cursor/skills/` |
| **OpenAI Codex** | `.codex/skills/` | `~/.codex/skills/` |
| **Gemini CLI** | `.gemini/skills/` | `~/.gemini/skills/` |
| **GitHub Copilot** | `.github/skills/` | `~/.copilot/skills/` |

---

## Example Prompts

- **Architecture Review:**
  > Use `system-design-architect` to review `.` and check conformance against `docs/architecture.md`. Give me findings and a Mermaid diagram.
- **Delta / PR Blast Radius:**
  > Use `system-design-architect` in delta mode (`--changed-since origin/main`) to review architectural risks introduced by this branch.
- **SRE Production Readiness Review (PRR):**
  > Use `sre-readiness-audit` to audit this repo for SLOs, OpenTelemetry, Kubernetes probes/PDB/drain, DB connection pool math, and zero-downtime migrations.
- **Live Production Incident Triage:**
  > Use `sre-incident-ops` to analyze `logs/prod-outage.log` against this repo, correlate recent commits, and propose read-only checks and human-gated rollbacks.
- **Blameless Postmortem:**
  > Use `sre-incident-ops` to generate a validated blameless postmortem from this outage timeline and error-budget impact.

## Development & Verification

Run the specification validator and full regression test suite (Python 3.9+, zero dependencies):

```bash
python tests/validate_skills.py
python -m unittest discover -s tests -v
```
