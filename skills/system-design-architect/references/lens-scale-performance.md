# Lens: Scale and Performance (`SP-*`)

**Question:** What breaks or degrades first as traffic, concurrency, or data volume grows 10x–100x?

Note: Static review cannot measure latency or throughput. Label unmeasured bottlenecks `Potential Risk` and specify what to benchmark or measure in `Fix:`.

## Method
1. Identify the hot paths from the System Map (per-request handlers, high-frequency consumers, large batch jobs).
2. Trace computational, memory, I/O, and lock cost per item and per request.

## What to Look For
- **Synchronous blocking on hot path:** Heavy external API calls, LLM calls, PDF/image rendering, or email sending blocking HTTP request threads instead of async queues.
- **Unbounded concurrency & missing backpressure:** Unbounded thread/goroutine/task spawning, unbounded in-memory queues, missing queue max-depth or `429` load shedding.
- **Database bottlenecks:** N+1 queries inside loops, `SELECT *` on wide rows, queries filtering/sorting on unindexed columns (cross-check migrations/schema), unbounded queries missing pagination/limits.
- **Memory spikes:** Loading entire tables, files, or S3 objects into memory instead of streaming/chunking.
- **Pool & connection exhaustion:** Missing DB/HTTP connection pool limits, creating a new client/pool per request, holding DB connections across external I/O.
- **Horizontal scaling blockers:** In-memory sessions, local-disk state, singleton cron jobs running on every replica without distributed lock/leader election.
- **Cache stampedes & serialization:** Hot keys expiring simultaneously without jitter/singleflight, missing cache TTLs or unbounded in-process caches (OOM risk).
