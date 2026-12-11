# Lens: Data Integrity and Concurrency (`DC-*`)

**Question:** Can stored or shared state become corrupted when operations overlap, repeat, or run out of order?
**Skip when:** Completely stateless tool/library with no persistent or shared mutable state.

## Method
Examine every write path, cache update, and state machine from the System Map:
1. **Check-then-act races (TOCTOU):** Read -> decide -> write without a transaction lock (`SELECT ... FOR UPDATE`), unique constraint, or conditional `UPDATE ... WHERE version/status = ...`.
2. **Lost updates:** Read-modify-write lacking optimistic locking (`version` / `etag`) or atomic SQL increments.
3. **Transaction scope:** Multi-table invariants committed separately; OR DB transactions held open across slow network/LLM/HTTP calls (exhausting connection pools!).
4. **State machine enforcement:** Status updates missing `WHERE status = <expected>` allowing illegal transitions (e.g., `COMPLETED -> PENDING` or double-refund).
5. **Dual-write & cache skew:** Writing DB + cache/search/queue without atomic outbox or reconciliation; reading from stale read-replicas right after write.
6. **Ordering & uniqueness:** Missing DB unique indexes backing business uniqueness; handlers assuming exactly-once or strictly in-order event delivery.
7. **Deletes & orphans:** Soft-delete vs hard-delete inconsistencies; missing foreign-key cascades or blob cleanup.

## Rules
- Never claim a race exists without first checking whether a DB unique constraint, lock, or conditional update prevents it.
