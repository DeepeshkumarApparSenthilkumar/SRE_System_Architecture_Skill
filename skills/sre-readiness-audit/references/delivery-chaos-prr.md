# Pillar 5: CI/CD, Progressive Delivery, Zero-Downtime Migrations & Chaos (`REL-*`)

**Goal:** Verify that releases, schema changes, and infrastructure disruptions can be rolled forward or rolled back safely with zero customer-facing downtime.

## Audit Checklist
1. **CI/CD & Progressive Delivery:**
   - Check deployment manifests (`.github/workflows/`, Argo Rollouts, Flagger, ECS, Helm) for progressive traffic shifting (canary/blue-green) vs all-at-once `Recreate` or unverified rollout.
   - Verify automated **pre-deploy / post-deploy smoke checks** and **automated or one-command rollback** (including image digest pinning so rollback never pulls a mutated `:latest` tag!).
   - Check CI secret scanning, dependency vulnerability checks, and container image immutability.
2. **Zero-Downtime Database Migrations (Expand-and-Contract):**
   Because old and new app versions run concurrently during rolling deploys:
   - Flag `CREATE INDEX` without `CONCURRENTLY` (Postgres write-lock outage).
   - Flag `ADD COLUMN ... NOT NULL` without a safe `DEFAULT`.
   - Flag `DROP COLUMN`, `DROP TABLE`, or `RENAME COLUMN` executed in the same release as code changes (must be 2-phase: dual-write/ignore -> deploy -> drop later).
   - Flag `lock_timeout` missing on DDL migrations (a queued `ALTER TABLE` blocks all subsequent `SELECT`/`INSERT` behind it!).
3. **Disaster Recovery (DR) & Chaos / GameDay Readiness:**
   - Check backup/restore automation (RPO/RTO defined?), multi-region or multi-AZ failover assumptions, and whether backup restores are actually tested.
   - Generate a concrete **GameDay / Chaos Experiment Matrix** (3–5 experiments grounded in this system's real dependencies, e.g., "Kill primary worker mid-lease", "Inject 5s latency on Payment API", "Drain 1 of 2 K8s nodes during load", with explicit **Hypothesis**, **Blast-Radius Guardrail**, **Abort Condition**, and **Expected Telemetry**).
