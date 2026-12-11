# Lens: Operability and Testability (`OP-*`)

**Question:** Can an on-call engineer observe, deploy, diagnose, and trust tests for this system?
**Skip when:** Pure library or one-off local script. (For deep SRE/SLO/K8s/OTel/IaC audits, recommend running the `sre-readiness-audit` skill next.)

## Method
1. Inspect logging, metrics, health/readiness endpoints, config validation, and deploy manifests.
2. Walk a "3 a.m. failure scenario" on one critical flow: could an operator trace a failed request end-to-end from logs/metrics alone?
3. Audit test suites against the System Map's critical flows and failure boundaries.

## What to Look For
- **Observability gaps:** Unstructured text logs without `request_id`/`trace_id`, swallowed exceptions with no error metric, sensitive PII/tokens logged.
- **Health checks:** Missing `/healthz` or `/readyz`, or readiness probes that don't distinguish process-alive from dependency-ready.
- **Startup config safety:** Missing fail-fast config validation at boot; dangerous production defaults (e.g., `DEBUG=true`, wildcard CORS, default passwords).
- **Lifecycle & deploys:** Missing graceful `SIGTERM` drain; blocking DB migrations without backward compatibility.
- **Test blind spots:** Critical write/auth/failure paths with zero tests, or tests that mock away the exact DB/concurrency/retry logic where bugs live. (Any "missing test" claim requires a `Searched:` line.)
