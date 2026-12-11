# Blameless Postmortem: INC-2026-001 — Short factual incident title
- **Severity:** SEV-2  |  **Status:** Resolved  |  **Duration:** 42 minutes
- **SLO / Error Budget Impact:** Consumed 18% of 30-day 99.9% availability error budget
- **Customer Impact:** Approximately 12% of checkout requests returned HTTP 503 between 14:10 and 14:52 UTC.

## Executive Summary
Two-to-three sentence blameless summary of what happened, why it occurred, and how service was restored.

## Root Cause & Contributing Factors
**Root Cause:** Systemic technical root cause grounded in verified logs and code.
**Contributing Factors:**
- Missing HTTP client timeout on upstream call (`src/client.py:42`).
- Absence of automated canary rollback gate on 5xx spike.

## 5-Whys Analysis
1. Why did checkout return 503? Worker threads exhausted waiting on payment gateway.
2. Why did threads exhaust? Payment client had no read timeout (`src/client.py:42`).
3. Why was there no timeout? Shared HTTP helper omitted default timeout.
4. Why wasn't it caught pre-release? Integration tests mocked the HTTP client without latency injection.
5. Why did recovery take 42m? Alerts paged on pod CPU rather than fast SLO burn.

## Timeline (UTC)
| Time | Event | Actor / Signal |
| --- | --- | --- |
| 2026-12-11T14:05:00Z | Upstream payment provider latency spiked from 120ms to 45s | External provider status / metrics |
| 2026-12-11T14:10:00Z | API worker pool saturated; HTTP 503 rate exceeded 5% | Ingress logs |
| 2026-12-11T14:32:00Z | On-call identified hung threads and disabled payment feature flag / rolled back | On-call engineer |
| 2026-12-11T14:52:00Z | Error rate returned to <0.05%; incident declared resolved | SLO dashboard |

## What Went Well
- Feature flag allowed fast mitigation without full redeploy.

## Where We Got Lucky
- Traffic was off-peak; peak load would have exhausted DB pool as well.

## Remediation & Prevention Action Items
| Priority | Action | Type | Owner | Due / Tracking |
| --- | --- | --- | --- | --- |
| P0 | Enforce connect=3s, read=10s timeout on all outbound HTTP clients (`src/client.py:42`) | Prevent | @platform-team | 2026-12-18 |
| P1 | Add 1h/5m MWMBR 5xx SLO burn-rate alert | Detect | @sre-team | 2026-12-22 |
