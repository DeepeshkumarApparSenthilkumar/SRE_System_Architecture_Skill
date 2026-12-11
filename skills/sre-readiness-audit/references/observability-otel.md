# Pillar 2: Observability & Telemetry Audit (`OBS-*`)

**Goal:** Guarantee that at 3 a.m., an on-call engineer can detect, correlate, and isolate a production fault across service hops without guessing or deploying debug prints.

## Audit Checklist
1. **OpenTelemetry & Distributed Tracing:**
   - Is W3C `traceparent` / baggage propagated across **both** outbound HTTP/gRPC clients AND async message headers (Kafka, SQS, RabbitMQ, Celery, BullMQ)?
   - Are spans created for external dependencies, DB queries, and background jobs with `span.set_status(ERROR)` + `record_exception()`?
   - Is tail/head sampling configured appropriately (100% errors/slow traces kept, normal traffic sampled)?
2. **Prometheus & Metrics Hygiene:**
   - Check metric labels! **Flag high-cardinality label explosions** (`user_id`, `tenant_id`, `request_id`, `order_id`, raw URL path with IDs instead of route template `/users/:id`) — these OOM Prometheus!
   - Verify histograms have explicit buckets aligned to SLO thresholds (avoid client-side quantiles or missing `/metrics` protection).
   - Check USE metrics (CPU, memory, goroutines/event-loop lag, DB pool active/idle/wait time, queue depth).
3. **Structured Logging & Context:**
   - Flag raw `print()` / `console.log()` / unstructured string logs on request/worker paths.
   - Verify every log line emits JSON with `timestamp`, `level`, `service`, `trace_id`, `span_id`, `request_id`, and `error.type` (never raw stack-only blobs or PII/JWTs/passwords).
4. **Health, Readiness & Startup Endpoints:**
   - `/healthz` (liveness): fast, in-process check only! **Flag liveness probes that ping the primary DB** (a transient DB blip will cause Kubernetes to restart-loop healthy pods, turning a blip into a total outage!).
   - `/readyz` (readiness): checks required dependencies (DB pool, cache, broker) with short bounded timeouts so traffic stops routing to degraded pods.
