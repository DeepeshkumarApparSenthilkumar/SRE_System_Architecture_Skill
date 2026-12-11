# Example Output: SRE Production Readiness Review (`order-service`)

**Scope:** Full SRE Production Readiness Audit (SLOs, Telemetry, Kubernetes/IaC, Capacity Math, Delivery/Chaos)

## Worst issue per SRE pillar
| Pillar | Worst issue | Id | Priority |
| --- | --- | --- | --- |
| SLIs, SLOs and Error Budgets | No SLO burn-rate alerts; paging relies on 80% CPU threshold | SLO-1 | P1 |
| Observability and Telemetry | Prometheus `http_requests_total` includes unbounded `user_id` label | OBS-1 | P0 |
| Kubernetes, Docker and IaC | Missing `preStop` hook and `PodDisruptionBudget` causes 502s on rollouts | INF-1 | P0 |
| Data Stores and Capacity Math | HPA max replicas x worker pool exceeds Postgres `max_connections` | CAP-1 | P0 |
| Delivery, Migrations and Chaos | `CREATE INDEX` migration missing `CONCURRENTLY` locks `orders` table | REL-1 | P1 |

*There is no overall composite score. Each pillar measures an independent reliability dimension.*

## Capacity & Timeout Budget Table (Sample)

| Resource / Hop | Observed Config | Worst-Case Calculation | Safe Limit / Verdict |
| --- | --- | --- | --- |
| DB Connection Pool | `maxReplicas: 10` (`k8s/hpa.yaml:14`), `workers: 4` (`Dockerfile:12`), `pool_size=10, max_overflow=5` (`src/db.py:19`) | `10 * 4 * 15 = 600` connections | Postgres `max_connections = 200` (**CAP-1 · P0 oversubscription**) |
| HTTP Timeout Chain | Ingress `30s` -> API -> Payment client (`timeout=None`, `src/payments.py:28`) | Unbounded downstream hang | Set `connect=3s, read=10s`, max 2 jittered retries on idempotent calls |

## Tailored SLI / SLO Starter

| Flow | SLI Definition | Target (30d) | Fast Page (MWMBR) | Ticket |
| --- | --- | --- | --- | --- |
| `POST /orders` | Non-5xx responses / total valid requests | `99.9%` | `14.4x` burn (1h & 5m) | `3x` burn (3d) |
| `POST /orders` Latency | Requests served `< 400ms` (`p99`) | `99.0%` | `6x` burn (6h & 30m) | `1x` burn (3d) |

## GameDay Chaos Matrix (Sample)

| Experiment | Hypothesis | Blast-Radius Guardrail | Abort Condition |
| --- | --- | --- | --- |
| Inject 10s latency on Payment API | Circuit breaker trips within 15s; `/healthz` stays 200 | Run in staging or 5% canary namespace | Checkout 5xx > 2% for > 2m |
| Drain 1 of 3 K8s nodes under 200 RPS | `preStop` sleep + PDB drains cleanly with 0 `502`s | Cordon single node only | Any HTTP 502/503 observed at ingress |
