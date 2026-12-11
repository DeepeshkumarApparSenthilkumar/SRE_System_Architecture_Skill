# Live Incident Triage Playbook (OODA)

## 1. Observe (Stop Guessing, Establish Facts)
- **What is the user-facing symptom?** (5xx rate, latency p99, queue backlog, failed webhooks, login outage)
- **Blast radius:** Which endpoints, tenants, regions, or pods are affected vs healthy?
- **Exact onset time (UTC):** When did the first error spike or SLO burn start?
- **What changed just before onset?** (App deploy, Helm/Terraform change, DB migration, feature flag toggle, upstream cert/DNS/quota, traffic spike)

## 2. Orient (Read-Only Triage Checks)
Suggest strictly **read-only** commands tailored to the user's stack before proposing changes:
- **Kubernetes:** `kubectl get pods -n <ns>`, `kubectl describe pod <pod> -n <ns>`, `kubectl logs <pod> -n <ns> --previous --tail=200`, `kubectl get events -n <ns> --sort-by=.lastTimestamp`
- **Git / Deploy:** `git log --since="6 hours ago" --oneline`, `git diff <prev_sha>..<curr_sha> --stat`
- **Database (Postgres):** check active/blocked queries (`pg_stat_activity`), lock waits, connection count vs `max_connections` (never run `SELECT *` on user tables).

## 3. Decide (Hypothesis Matrix)
Present top 2–3 ranked hypotheses:
- **H1 (Most likely):** Symptom matches onset + code path `file:line`. *Confirm via:* `<read-only check>`.
- **H2 (Alternative):** Downstream dependency / resource saturation. *Confirm via:* `<read-only check>`.

## 4. Act (Human-Gated Mitigation Options)
Always separate **Immediate Reversible Mitigation** from **Permanent Fix**:

| Mitigation | Pre-Check | Exact Command (Human Executes) | Success Signal | Revert Command |
| --- | --- | --- | --- | --- |
| Roll back recent deploy | Confirm onset matches deploy SHA | `kubectl rollout undo deployment/<name> -n <ns>` | 5xx returns to baseline in 2–5m | `kubectl rollout undo --to-revision=<N>` |
| Scale replicas / shed load | CPU/worker saturation without DB lock | `kubectl scale deployment/<name> --replicas=<N> -n <ns>` | Queue lag / latency drops | Scale back to previous `<M>` |
| Disable feature flag | Error isolated to flag path | Toggle `<flag_key>` off in config/flag UI | Error signature disappears | Re-enable after patch |

## Common Production Failure Fingerprints
- **OOMKilled (`Exit Code 137`):** Unbounded query/upload in memory or tight container memory limit.
- **`502 Bad Gateway` during deploy:** Missing `preStop` sleep / graceful drain (`SIGTERM` race with Endpoints removal).
- **`QueuePool limit overflow` / `too many clients`:** Long external call inside DB transaction or pool oversubscription (`replicas * workers * pool > max_connections`).
- **CrashLoopBackOff on startup:** Bad config/secret env var, failed readiness/liveness dependency check at boot, or stuck migration lock.
