# Finding Schema & Writing Rules

All lenses output findings conforming to `assets/findings-template.json` and rendered in the Markdown structure below.

## Markdown Finding Format

```markdown
#### FR-1 · P1 · Verified Issue — Job stays IN_PROGRESS forever on worker crash
- **Where:** `app/worker.py:12` (`claim_job`)
- **Trigger:** Worker process receives SIGKILL after claiming a job.
- **Sequence:**
  1. `claim_job` sets status `IN_PROGRESS` and commits.
  2. Worker process terminates before execution finishes.
  3. Poller only selects `PENDING` rows; job remains orphaned.
- **What happens:** Claim records no owner lease or expiration timestamp.
- **Current handling:** None found.
- **Impact:** User request stalls indefinitely and requires manual DB intervention.
- **Fix:** Add `lease_expires_at` column, renew via heartbeat, and allow `claim_job` to reclaim expired leases.
- **Trade-offs:** Adds one column and periodic lease renewal query.
- **Searched:** `IN_PROGRESS` in `app/`; `lease|expire|timeout` in `app/worker.py`.
- **Related:** DC-1
```

## Condensed Format (> 20 Total Findings)
Keep `P0` and `P1` in full format; condense `P2` and `P3` to one bullet each while preserving ID, priority, label, `file:line`, and `Searched:` (when applicable):
`- **SP-4 · P3 · Design Improvement — Unbounded list query.** `app/repo.py:44` (`list_jobs`). Returns all rows without limit, risking memory pressure as table grows. Fix: Add keyset or limit/offset pagination.`

## IDs, Labels & Priorities

- **ID prefixes:** `CF` (Conformance), `FR` (Failure & Recovery), `DC` (Data & Concurrency), `ST` (Structure), `SE` (Security), `SP` (Scale & Performance), `OP` (Operability).
- **Labels:**
  - `Verified Issue`: Directly proven by lines read in code/doc.
  - `Potential Risk`: Realistic failure under specific runtime/load/attacker conditions not yet observed.
  - `Design Improvement`: Working code with a clearly safer/cleaner alternative.
  - `Unverified`: Could not be confirmed from available files (state what is missing).
- **Priorities:**
  - `P0`: Data loss/corruption, critical security exposure, or major outage risk.
  - `P1`: Significant correctness, reliability, or operational risk.
  - `P2`: Maintainability, scalability, performance, or resilience improvement.
  - `P3`: Optimization or long-term polish.
