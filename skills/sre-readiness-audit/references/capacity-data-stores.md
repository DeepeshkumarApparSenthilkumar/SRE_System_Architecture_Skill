# Pillar 4: Databases, Queues, Caches & Capacity Math (`CAP-*`)

**Goal:** Prove with concrete configuration arithmetic that pools, timeouts, queues, and caches fail gracefully under load spikes rather than cascading into retry storms and connection exhaustion.

## Audit Checklist
1. **Connection Pool Saturation Math:**
   - Extract `max_replicas` (HPA), `workers_per_pod`, and `pool_size` + `max_overflow` from code/IaC.
   - Compute `worst_case_connections = max_replicas * workers_per_pod * (pool_size + max_overflow)`.
   - Compare against DB `max_connections` (or PgBouncer pool limit). Flag oversubscription or missing `pool_recycle` / `pool_pre_ping` / `acquire_timeout`!
2. **Multiplicative Retry & Timeout Chain:**
   - Trace timeouts across hops: `Ingress -> API -> Downstream Service -> DB`.
   - Flag **retry amplification** (`3` retries at layer A x `3` retries at layer B = `9x` traffic during brownout!) or downstream timeouts exceeding upstream timeouts (wasted work after caller disconnects).
   - Verify bounded exponential backoff + full jitter + circuit breaker / load shedding (`503`/`429`).
3. **Databases (Postgres / MySQL / DynamoDB / Mongo):**
   - Check `statement_timeout` / `lock_timeout` / `idle_in_transaction_session_timeout`.
   - Check read-replica lag handling (don't read-your-own-writes from async replica).
   - Check connection leak risks (unclosed cursors/sessions on exception).
4. **Queues & Brokers (Kafka / RabbitMQ / SQS / Celery / BullMQ):**
   - Check Dead-Letter Queue (DLQ) + `maxReceiveCount` / max retries (prevent infinite poison-pill crash loops!).
   - Check visibility timeout / `max_poll_interval_ms` vs actual job runtime (prevent duplicate concurrent execution!).
   - Check consumer concurrency limits & backpressure.
5. **Caches (Redis / Memcached):**
   - Check `maxmemory-policy`, connection/command timeouts, fallback behavior if Redis is down (fail-open vs fail-closed!), and thundering-herd protection (TTL jitter, singleflight/coalescing).

## Deliverable Guidance
Always include a **Capacity & Timeout Budget Table** listing observed config values (`file:line`) and computed worst-case totals.
