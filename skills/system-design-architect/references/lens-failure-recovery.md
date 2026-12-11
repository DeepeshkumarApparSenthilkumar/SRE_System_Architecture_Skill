# Lens: Failure and Recovery (`FR-*`)

**Question:** What breaks when something fails halfway, and does the system recover automatically?
**Required fields:** Every `FR-*` finding MUST include `trigger` and `sequence` (3–6 concrete steps).

## Method
Walk every critical flow from the System Map at each side-effect boundary (DB write, queue publish, external RPC, state change, file write):
1. **Crash mid-flight:** Process killed (`SIGKILL`/OOM) between step A and step B. What state remains? Does anything recover it?
2. **Duplicate delivery / retries:** Request or message arrives twice, or caller retries after lost response. Is the operation idempotent?
3. **Slow or down dependencies:** Missing timeouts, unbounded retries, missing backoff+jitter, missing circuit breaker / bulkhead, retry storms across service hops.
4. **Partial failure & dual-writes:** DB commit succeeds then queue/cache/webhook fails (or vice versa). Is an outbox or compensating action present?
5. **In-progress zombies:** `IN_PROGRESS`/`RUNNING`/`LOCKED` states without lease expiry + reaper/reclaimer.
6. **Restart & shutdown:** In-memory queues lost on deploy; missing `SIGTERM` graceful drain or lock release.

## High-Signal Checks
- Search HTTP/SDK/DB clients for missing explicit timeouts (`connect` + `read` timeouts).
- Search retry loops (`while True`, backoff, `max_retries`) around non-idempotent mutations.
- Fix recommendations must name the exact mechanism (`idempotency_key`, `transactional outbox`, `lease_expires_at`, `circuit breaker`, `timeout=(3.0, 10.0)`).
