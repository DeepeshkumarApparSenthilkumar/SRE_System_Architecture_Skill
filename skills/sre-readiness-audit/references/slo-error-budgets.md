# Pillar 1: SLIs, SLOs & Error Budgets (`SLO-*`)

**Goal:** Ensure reliability is measurable from the user's perspective, alerts fire on user-visible SLO burn rather than noisy symptoms, and release velocity is governed by error budgets.

## Audit Checklist
1. **Service-type SLI coverage:**
   - **Request-driven APIs (RED):** Availability (`good_requests / total_requests`, excluding `4xx` client errors unless auth-infra failure) and Latency (`p95`/`p99` histogram buckets matching user UX, never averages!).
   - **Async workers / queues:** Freshness/Queue-Age (`now - enqueued_at` at processing time), Throughput, Dead-letter rate, Job completion success ratio.
   - **Data / storage pipelines:** Correctness/Completeness, Durability, Staleness/Replication lag.
2. **Existing SLO / Alert rules (`PrometheusRule`, Sloth, Pyrra, Terraform monitors):**
   - Are alerts symptom-based (SLO burn rate) vs cause-based noise (paging on 80% CPU when latency & errors are green)?
   - Do critical pages use **Multi-Window, Multi-Burn-Rate (MWMBR)** alerting (e.g., for 99.9% 30-day SLO: Page if 14.4x burn over `1h` AND `5m`, or 6x burn over `6h` AND `30m`; Ticket if 1x–3x burn over `3d`)?
   - Does every paging alert link to an existing Runbook (`runbook_url` annotation)?
3. **Error Budget Policy:**
   - Is there a documented or automated CI gate when error budget is exhausted (freeze non-reliability feature deploys, focus on reliability/rollback)?

## Deliverable Guidance
In your final PRR output, synthesize a **Tailored SLI/SLO Starter Table** grounded in the service's actual endpoints/workers observed in code (citing route/worker files), plus concrete PromQL/OTel SLI definitions and MWMBR thresholds.
