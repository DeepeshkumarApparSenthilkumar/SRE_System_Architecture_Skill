---
name: system-design-architect
description: >-
  Reviews a software system's end-to-end architecture, failure modes, data integrity,
  concurrency, security boundaries, scaling limits, and design-doc conformance with
  deterministic pre-scanning, C4/Mermaid diagrams, and verified file:line citations.
  Use when asked to review system architecture, audit design weaknesses, analyze
  PR/branch architectural blast radius, or compare a design doc against code.
  Do not use for production SRE/SLO/Kubernetes/IaC readiness audits (use sre-readiness-audit)
  or live incident triage and postmortems (use sre-incident-ops).
license: MIT
compatibility: Works with any Agent Skills coding agent. Optional Python 3.9+ stdlib scripts with pure-Markdown fallback.
metadata:
  author: arch-sre-skills
  version: "1.0.0"
  category: architecture-review
---

# System Design Architect

Review any codebase the way a staff architect and production owner would: build a factual system map first, split analysis into independent **lenses** that never blend into one fake score, verify every `file:line` citation deterministically, and export prioritized findings.

All paths below are relative to `<skill>` (this skill's directory).

## Modes

| Mode | When to use | Scope |
| --- | --- | --- |
| **Full Review** | Default whole-system architecture review | All applicable lenses |
| **Quick Review** | User asks for fast/low-cost pass | Failure & Recovery, Data & Concurrency, Security only |
| **Delta / Blast-Radius** | User passes a branch/ref (`--changed-since <ref>`) | Changed files + direct callers/schemas/contracts |
| **Conformance** | User explicitly supplies a design doc / RFC / ADR | Checks code against doc claims (`CF-*`) |

## Workflow

Execute phases in order. Do not start Phase 2 until Phase 1 is complete.

### Phase 0: Preflight & Deterministic Scan
1. Confirm `<repo_root>` exists and is non-empty; stop and ask if missing or ambiguous.
2. If the user provided a design doc, read all of it. Never treat unsolicited `README.md`, `docs/`, or `adr/` as the design doc (cite them as repo evidence only).
3. **Run the deterministic scanner** (if Python 3 is available):
   ```bash
   python3 <skill>/scripts/repo_scanner.py <repo_root> --json <work_dir>/scan.json
   ```
   *(On Windows, use `python` if `python3` is absent. For Delta mode, add `--changed-since <ref>`. If no shell is available, perform manual inventory using native file-search tools and note fallback mode.)*
4. Select applicable lenses from the table below; record skipped lenses and reasons.

### Phase 1: Factual System Map, Diagram & Coverage Plan
Using `scan.json` and reading entry points, workers, data stores, and critical flows via `<skill>/scripts/secret_safe_reader.py`:
1. Write a concise factual **System Map** (Summary, Components with paths, 3–5 traced Critical Flows with `file:line` including error paths, Data Stores, State Machines, Background Work, External Dependencies with timeout/retry status). Prefix any guess with `Inferred:`.
2. Build a **C4 Container / Flow Mermaid diagram** following [references/diagram-guide.md](references/diagram-guide.md).
3. Build a **Coverage Plan**: assign every area `>= 10%` of source files and every critical path to **at least two lenses**. List intentionally excluded areas under `Not covered`.

### Phase 2: Run Independent Lenses

| Lens | Reference | Core Question | Run when |
| --- | --- | --- | --- |
| Conformance (`CF`) | [references/lens-conformance.md](references/lens-conformance.md) | Does code match the design doc? | User gave design doc |
| Failure & Recovery (`FR`) | [references/lens-failure-recovery.md](references/lens-failure-recovery.md) | What breaks mid-flight & how does it recover? | Always (unless pure library) |
| Data & Concurrency (`DC`) | [references/lens-data-concurrency.md](references/lens-data-concurrency.md) | Can state corrupt under overlap or retries? | System stores/shares state |
| Structure (`ST`) | [references/lens-structure.md](references/lens-structure.md) | Can engineers change & test it safely? | Always |
| Security (`SE`) | [references/lens-security.md](references/lens-security.md) | Who can do what & where is trust assumed? | Outside input or user data |
| Scale & Performance (`SP`) | [references/lens-scale-performance.md](references/lens-scale-performance.md) | What saturates or slows down first? | Always |
| Operability (`OP`) | [references/lens-operability.md](references/lens-operability.md) | Can you observe, deploy & test critical flows? | Long-running service |

- **Parallel subagents supported:** Spawn one read-only subagent per active lens using [references/subagent-brief.md](references/subagent-brief.md). Lenses never read another lens's findings and never spawn nested subagents.
- **Single-agent fallback:** Run lenses sequentially in table order, recording each lens's findings and `Not inspected:` list before starting the next.

### Phase 3: Verify & Export Report
1. Assemble structured findings using [assets/findings-template.json](assets/findings-template.json) and [references/finding-schema.md](references/finding-schema.md).
2. **Verify every citation and secret-safety rule deterministically** before reporting:
   ```bash
   python3 <skill>/scripts/citation_verifier.py <repo_root> <work_dir>/findings.json
   ```
   Fix or drop any finding that fails verification. (Pure-Markdown fallback: re-open every cited file/line manually, except secret hits which must only be re-checked via location-only search.)
3. **Export the report:**
   ```bash
   python3 <skill>/scripts/report_exporter.py <work_dir>/findings.json --md <work_dir>/report.md
   ```
   Print the report in chat (do not merge lenses into one overall score; show **Worst issue per lens** + **Mermaid diagram** + **Prioritized Action Plan** + **Not verified**). Only generate `--html <path>` or `--sarif <path>` if requested (or offer once at the end).

## Non-Negotiable Rules
1. **Evidence or silence:** Every finding cites `file:line` (or `Doc §Section`). No citation, no finding.
2. **Absence claims require proof:** "No timeout/auth/test" must include `Searched:` terms and scope.
3. **Secret-safe always:** Never open `.env`, `*.pem`, `*.key`, or credential files; never print secret values. Use `secret_safe_reader.py` for config/settings files.
4. **Read-only:** Never modify target codebase files or install packages into the target repo.
5. **Prefer small fixes:** Propose targeted, incremental fixes before rewrites or new infrastructure.
