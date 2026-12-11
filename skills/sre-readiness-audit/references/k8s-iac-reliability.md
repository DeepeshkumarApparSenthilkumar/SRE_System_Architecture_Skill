# Pillar 3: Kubernetes, Containers & Terraform/IaC Reliability (`INF-*`)

**Goal:** Eliminate single points of failure, cascading evictions, 502s during deploys, and unsafe infrastructure drift.

## Audit Checklist
1. **Kubernetes Workloads (`Deployment`, `StatefulSet`, `Rollout`):**
   - **Probes:** Check `startupProbe` (slow-booting apps), `readinessProbe` (gates Service endpoints), and `livenessProbe` (must NOT depend on external DBs). Verify `timeoutSeconds` and `failureThreshold`.
   - **Zero-downtime graceful shutdown:** K8s removes pod IP from Endpoints asynchronously while sending `SIGTERM`. Check for `lifecycle.preStop` sleep (`5s–15s`) + `terminationGracePeriodSeconds` > app drain timeout! Without `preStop`, rolling deploys drop in-flight requests (`502 Bad Gateway`).
   - **Availability & Disruption:** Flag `replicas: 1`, missing `PodDisruptionBudget` (`PDB`), missing `podAntiAffinity` / `topologySpreadConstraints` across availability zones.
   - **Autoscaling & QoS:** Check `HorizontalPodAutoscaler` (`minReplicas >= 2`), CPU/memory `requests` and `limits` (flag missing memory limits -> node OOMKill; evaluate CPU throttling risk from overly tight CPU limits).
2. **Container & Supply-Chain Hardening:**
   - Flag `:latest` image tags (non-reproducible rollbacks), missing non-root `USER`, `privileged: true`, or missing `.dockerignore` (leaking `.git`/`.env` into images).
3. **Terraform & Cloud IaC:**
   - Flag local state (no remote locked backend), missing `lifecycle { prevent_destroy = true }` on stateful DBs/buckets, single-AZ databases (`multi_az = false`), unencrypted storage, or `0.0.0.0/0` ingress on DB/SSH/admin ports.
   - Check NAT/egress/subnet exhaustion risks and explicit timeouts on load balancers/API gateways.
