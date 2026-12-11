# Alert Hygiene & Toil Reduction Audit

Use this framework when auditing Prometheus/Alertmanager rules, CloudWatch/Datadog monitors, or recurring on-call pages.

## 1. Classify Every Alert
- **PAGE (Immediate Human Action):** User-facing SLO burn is active or imminent; requires human action within minutes; has a verified Runbook.
- **TICKET (Business Hours):** Approaching capacity threshold (disk 80% in 7 days, cert expiring in 14 days, slow error-budget burn) — never wake someone at 3 a.m.
- **DELETE / SILENCE:** Informational, duplicate of another alert, flapping with auto-recovery, or no clear action ("CPU > 75% for 2m" while latency & errors are green).

## 2. Anti-Patterns to Flag
1. **Paging on causes instead of symptoms:** High CPU/memory pages that don't affect SLOs train engineers to ignore pages. Replace with Multi-Window Multi-Burn-Rate SLO alerts and keep CPU/memory as dashboard diagnostics.
2. **Missing `for:` duration or hysteresis:** Single-scrape spikes trigger flaky pages.
3. **Missing `runbook_url` / `summary` / `dashboard` annotations:** On-call wastes 15 minutes figuring out what the alert means.
4. **No grouping/inhibition:** One DB outage fires 40 downstream service pages simultaneously (missing Alertmanager `inhibit_rules` or routing group).

## 3. Toil Reduction Framework
Identify any repetitive, manual, tactical operational work lacking enduring engineering value:
- **Candidate signals:** Manual DB fixes for stuck `IN_PROGRESS` jobs, manual pod restarts for memory leaks, manual certificate rotations, manual log scraping.
- **Fix hierarchy:** (1) Eliminate via code (lease expiry, graceful OOM/streaming, idempotency), (2) Self-service / automated CI/runbook script, (3) Documented executable runbook as temporary bridge.
