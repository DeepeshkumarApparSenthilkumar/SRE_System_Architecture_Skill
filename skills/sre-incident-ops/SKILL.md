---
name: sre-incident-ops
description: >-
  Guides live production incident triage, log clustering, deploy correlation, safe
  human-gated mitigation and rollback planning, executable runbook authoring, alert
  fatigue/toil reduction, and blameless postmortems. Use during active outages, error
  spikes, Kubernetes/DB/queue production debugging, writing operational runbooks, or
  drafting incident postmortems. Do not use for whole-codebase architecture reviews
  (use system-design-architect) or pre-launch SRE readiness audits (use sre-readiness-audit).
license: MIT
compatibility: Works with any Agent Skills coding agent. Optional Python 3.9+ stdlib scripts with pure-Markdown fallback.
metadata:
  author: arch-sre-skills
  version: "1.0.0"
  category: sre-incident-operations
---

# SRE Incident Ops

Help on-call and SRE teams restore production fast, safely, and blamelessly—separating **immediate blast-radius mitigation** from **long-term root-cause fixes**, redacting secrets/PII before analysis, and grounding every hypothesis in logs, deploy diffs, and `file:line` code paths.

All paths below are relative to `<skill>` (this skill's directory).

## Select Mode

| Mode | Trigger | Reference / Script |
| --- | --- | --- |
| **A. Live Triage & RCA** | Outage, 5xx spike, pod crashloop, latency surge, log dump | `scripts/log_triage.py` + [references/triage-playbook.md](references/triage-playbook.md) |
| **B. Runbook Authoring** | Create or update an operational runbook for an alert/service | [assets/runbook-template.md](assets/runbook-template.md) |
| **C. Alert & Toil Audit** | Noisy paging, alert fatigue, recurring manual ops work | [references/alert-toil-hygiene.md](references/alert-toil-hygiene.md) |
| **D. Blameless Postmortem** | Incident resolved; produce RCA + 5-Whys + action items | `scripts/postmortem_builder.py` + [assets/incident-template.json](assets/incident-template.json) |

## Mode A: Live Incident Triage Workflow (OODA)

1. **Cluster & Redact Logs Deterministically** (if log file or stream is provided):
   ```bash
   python3 <skill>/scripts/log_triage.py <log_file> --repo <repo_root> --json <work_dir>/triage.json
   ```
   *(Redacts JWTs, API keys, passwords, emails, and IPs automatically, clusters duplicate stack traces, pinpoints onset minute, and lists recent `git log` commits. Pure-Markdown fallback: manually group recurring error strings and never echo secret/PII tokens.)*
2. **Correlate Code & Recent Changes:**
   - Map top error signatures to exact `file:line` call sites via `<skill>/scripts/secret_safe_reader.py`.
   - Compare incident onset timestamp against recent commits, config changes, dependency rollouts, or traffic shifts.
3. **Rank Hypotheses (`H1`, `H2`, `H3`):**
   - For each hypothesis, list **Supporting evidence**, **Disconfirming / missing evidence**, and **Read-only check to confirm/rule out**.
4. **Propose Mitigation Before Root-Cause Fix:**
   Follow [references/triage-playbook.md](references/triage-playbook.md): provide **Read-Only Diagnostic Commands** first, then **Human-Gated Mitigation Options** (rollback, feature flag off, traffic shift, scale-up, pool/cache relief), each with **Pre-check**, **Exact Command**, **Verify Recovery**, and **Rollback of Mitigation**.

## Mode B: Executable Runbook Authoring
Use [assets/runbook-template.md](assets/runbook-template.md). Every runbook must be grounded in actual service names, endpoints, metrics, K8s/cloud labels, and config keys verified in `<repo_root>`, and must include explicit **Escalation**, **Read-only Triage**, **Safe Mitigation**, and **Verification** sections.

## Mode C: Alert Hygiene & Toil Reduction
Follow [references/alert-toil-hygiene.md](references/alert-toil-hygiene.md) to classify alerts (`Page` vs `Ticket` vs `Delete`), replace symptom-blind CPU/memory pages with SLO burn-rate alerts, and turn repeated manual interventions into automated runbooks or code fixes.

## Mode D: Blameless Postmortem Workflow
1. Populate structured incident data matching [assets/incident-template.json](assets/incident-template.json) (timeline in UTC, SLO/error-budget burn, 5-Whys, contributing systemic factors, and owner+priority on every action item).
2. **Validate blameless phrasing & completeness and render Markdown:**
   ```bash
   python3 <skill>/scripts/postmortem_builder.py <work_dir>/incident.json -o <work_dir>/postmortem.md
   ```

## Non-Negotiable Production Safety Rules
1. **Never execute mutating production commands autonomously.** Never run `kubectl delete/rollout/scale`, `terraform apply`, `psql` writes, or force-pushes on production without explicit human confirmation. Present them clearly as **Human-Gated Proposals**.
2. **Mitigate first, fix second:** During an active outage, prioritize fast reversible relief (rollback, disable flag, drain bad region) over risky live code patches.
3. **Secret-safe & PII-safe:** Never print tokens, passwords, session cookies, or unredacted user PII from production logs.
4. **Blameless always:** Focus postmortems on missing guardrails, unclear signals, and systemic failure modes—never individual blame.
