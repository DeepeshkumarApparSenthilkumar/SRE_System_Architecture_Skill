---
name: sre-readiness-audit
description: >-
  Conducts a comprehensive SRE Production Readiness Review (PRR) on any codebase,
  auditing SLIs/SLOs and error budgets, OpenTelemetry/Prometheus observability,
  Kubernetes/Docker/Terraform IaC resilience, database/queue/cache capacity math,
  zero-downtime migrations, progressive delivery, and Chaos/GameDay readiness.
  Use when preparing a service for production, hardening reliability, auditing K8s/IaC/OTel
  configurations, or building an SRE readiness plan. Do not use for general software
  architecture/code-design review (use system-design-architect) or active production
  incident triage/postmortems (use sre-incident-ops).
license: MIT
compatibility: Works with any Agent Skills coding agent. Optional Python 3.9+ stdlib scripts with pure-Markdown fallback.
metadata:
  author: arch-sre-skills
  version: "1.0.0"
  category: sre-production-readiness
---

# SRE Readiness Audit (Production Readiness Review)

Evaluate whether a service and its infrastructure can survive real production traffic, noisy neighbors, node drains, bad deploys, and dependency outages—using deterministic codebase signals, capacity math, and verified `file:line` evidence.

All paths below are relative to `<skill>` (this skill's directory).

## Workflow

### Phase 0: Preflight & Deterministic Signal Scan
1. Confirm `<repo_root>` exists; note target environment context if known (cloud provider, expected RPS/concurrency, SLO targets; otherwise state defaults/assumptions explicitly).
2. **Run both deterministic scanners** (if Python 3 is available):
   ```bash
   python3 <skill>/scripts/repo_scanner.py <repo_root> --json <work_dir>/scan.json
   python3 <skill>/scripts/sre_audit_scanner.py <repo_root> --json <work_dir>/sre_signals.json
   ```
   *(Pure-Markdown fallback: manually locate Dockerfiles, K8s/Helm/Terraform manifests, CI workflows, migrations, OTel/Prometheus/health configs, and client timeout/pool configs using native search tools.)*

### Phase 1: Production Topology & Blast-Radius Inventory
Read candidate files via `<skill>/scripts/secret_safe_reader.py` (never open `.env`, `*.pem`, `*.key`, or credential files) and summarize:
- **Runtime topology:** containers, replicas, orchestrator (K8s/ECS/Serverless/VM), regions/AZs.
- **Stateful dependencies:** primary DBs, read replicas, caches, queues/brokers, object stores.
- **Traffic & timeout chain:** ingress -> API -> internal RPCs -> DB/external APIs.
- **Telemetry & deployment pipeline:** metrics, traces, logs, alerts, CI/CD strategy.

### Phase 2: Run the 5 SRE Readiness Pillars
Audit each applicable pillar (skip inapplicable ones, e.g. skip K8s if pure AWS Lambda, and record the skip reason):

| Pillar | Reference | Focus |
| --- | --- | --- |
| 1. SLIs, SLOs & Error Budgets | [references/slo-error-budgets.md](references/slo-error-budgets.md) | Golden Signals, burn-rate alerts, error-budget policy |
| 2. Observability & Telemetry | [references/observability-otel.md](references/observability-otel.md) | OTel trace propagation, Prometheus cardinality, structured logs, probes |
| 3. Kubernetes, Docker & IaC | [references/k8s-iac-reliability.md](references/k8s-iac-reliability.md) | Probes, graceful drain (`preStop`), PDB/HPA, QoS, Terraform state/redundancy |
| 4. Data Stores & Capacity Math | [references/capacity-data-stores.md](references/capacity-data-stores.md) | Connection pool math, timeout budgets, Redis/Kafka/DB failure modes |
| 5. Delivery, Migrations & Chaos | [references/delivery-chaos-prr.md](references/delivery-chaos-prr.md) | Canary/blue-green rollback, expand-contract migrations, GameDay test plan |

- **Parallel subagents supported:** Spawn one read-only subagent per applicable pillar, passing `scan.json` + `sre_signals.json` summary and requiring `secret_safe_reader.py` for config files.
- **Single-agent fallback:** Evaluate pillars sequentially in table order.

### Phase 3: Concrete Deliverables & Verification
1. Produce structured findings matching [assets/prr-findings-template.json](assets/prr-findings-template.json) (IDs: `SLO-n`, `OBS-n`, `INF-n`, `CAP-n`, `REL-n`).
2. **Verify all citations and secret safety:**
   ```bash
   python3 <skill>/scripts/citation_verifier.py <repo_root> <work_dir>/prr_findings.json
   ```
3. **Export PRR Report + Actionable Artifacts:**
   ```bash
   python3 <skill>/scripts/report_exporter.py <work_dir>/prr_findings.json --md <work_dir>/prr_report.md
   ```
   Include in your response:
   - **Worst issue per SRE pillar** (never merge into a single score).
   - **Recommended SLI/SLO & Burn-Rate Alert Starter** tailored to the service's real routes/workers.
   - **Capacity & Timeout Budget Table** (showing actual numbers found in code vs safe bounds).
   - **Prioritized Pre-Launch / Hardening Plan (`P0`–`P3`)** + **GameDay Chaos Matrix**.
   - Offer `--html <path>` or `--sarif <path>` export if the user wants CI/dashboard artifacts, or generate ready-to-apply YAML/OTel/Runbook snippets only if asked to implement fixes.

## Rules
1. **Verify every signal:** `sre_audit_scanner.py` produces candidate hints; always confirm in the cited file before reporting.
2. **Do the math:** Never guess capacity—compute `replicas * workers * pool_size` from actual config values, or mark unknown variables `Unverified`.
3. **Secret-safe & read-only:** Never print credential values or modify the repo unless the user explicitly asks to apply remediations.
4. **Absence claims need `Searched:`:** State the pattern and scope searched before claiming an SLO, PDB, timeout, or alert is missing.
