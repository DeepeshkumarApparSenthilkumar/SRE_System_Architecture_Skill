# Runbook: <ALERT_OR_FAILURE_NAME>

- **Service:** `<service-name>`  |  **Owner / Team:** `<team>`  |  **Severity:** `SEV-1 / SEV-2`
- **SLO Impacted:** `<e.g., 99.9% HTTP Availability / p99 < 400ms>`
- **Code Entry Points:** `<file:line>`
- **Dashboards / Logs:** `<link or query>`

## 1. What This Alert Means
One-sentence plain-English explanation of the user-facing symptom and likely failure mode.

## 2. Immediate Triage (Read-Only, 2 Minutes)
1. Check service health & recent pods/instances:
   ```bash
   kubectl get pods -l app=<service-name> -n <namespace>
   kubectl logs -l app=<service-name> -n <namespace> --tail=100
   ```
2. Check whether a deploy or config change occurred in the last 2 hours:
   ```bash
   git log -n 5 --oneline
   ```
3. Check key dependency signals (DB connections, queue depth, downstream 5xx).

## 3. Mitigation Steps (Human-Gated, Reversible First)
- **If correlated with recent deploy:**
  - *Pre-check:* Verify previous revision is healthy (`kubectl rollout history deployment/<service-name> -n <namespace>`).
  - *Execute:* `kubectl rollout undo deployment/<service-name> -n <namespace>`
  - *Verify:* Error rate drops below SLO burn threshold within 5 minutes.
- **If traffic spike / saturation:**
  - *Execute:* Scale replicas or enable rate-limit / feature-flag degradation (`<exact flag/env>`).
  - *Rollback mitigation:* Restore previous replica count / flag state once load subsides.

## 4. Escalation & Communication
- Escalate to `<secondary-oncall / DB owner>` if mitigation does not restore SLO within 15 minutes.
- Open incident channel `#inc-<id>` and post 15-minute status updates.
