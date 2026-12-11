# Example Output: System Design Architecture Review (`order-service`)

**Scope:** Full codebase (`src/`, `migrations/`, `k8s/`)   **Not inspected by any lens:** `scripts/dev_seed.py`   **Design doc:** none

## Worst issue per lens
| Lens | Worst issue | Id | Priority |
| --- | --- | --- | --- |
| Failure and recovery | Payment webhook job stays `IN_PROGRESS` forever if worker crashes | FR-1 | P0 |
| Data and concurrency | Concurrent refunds pass balance check before update commits | DC-1 | P0 |
| Security | Tenant ID read from request body instead of verified JWT claim | SE-1 | P1 |
| Scale and performance | `list_orders` loads unbounded rows without pagination | SP-1 | P2 |
| Structure | Pricing rules duplicated across API handler and billing worker | ST-1 | P2 |
| Operability | Liveness probe pings primary Postgres database | OP-1 | P1 |

**Skipped:** Conformance: No design document provided.

*There is no overall composite score. Each lens measures an independent risk dimension.*

## Architecture & Flow Map

```mermaid
flowchart LR
  Client["Client / Gateway"] --> API["FastAPI (`src/api/orders.py`)"]
  API -->|"TX: INSERT order"| DB[("PostgreSQL")]
  API -->|"Enqueue (no outbox)"| Queue[["Redis Queue"]]
  Queue --> Worker["Order Worker (`src/workers/fulfill.py`)"]
  Worker -->|"POST /charge [timeout: no]"| Stripe["Payment API"]
```

## Selected Findings (Sample)

### Failure and recovery

#### FR-1 · P0 · Verified Issue — Payment webhook job stays `IN_PROGRESS` forever if worker crashes
- **Where:** `src/workers/fulfill.py:42-58` (`claim_next_job`)
- **Trigger:** Worker pod receives `SIGKILL` / OOMKill after claiming a job and before marking it `COMPLETED`.
- **Sequence:**
  1. `claim_next_job` updates row status to `IN_PROGRESS` and commits (`src/workers/fulfill.py:49`).
  2. Worker calls payment API without a timeout (`src/workers/fulfill.py:63`).
  3. Pod is evicted; no lease expiry exists, so poller (`WHERE status = 'PENDING'`) never re-claims the job.
- **What happens:** Job claims record no `lease_expires_at` or worker owner heartbeat.
- **Current handling:** None found.
- **Impact:** Paid orders silently stall until manually repaired via SQL.
- **Fix:** Add `lease_expires_at` + heartbeat renewal and allow `claim_next_job` to reclaim rows where `status = 'IN_PROGRESS' AND lease_expires_at < NOW()`.
- **Searched:** `IN_PROGRESS` in `src/`; `lease|expire|reclaim` in `src/workers/`.
