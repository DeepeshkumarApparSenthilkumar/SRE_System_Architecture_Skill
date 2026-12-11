# Lens: Conformance (`CF-*`)

**Question:** Does the code match the explicitly provided design document / RFC / ADR, and is the document itself sound?
**Run only when** the user explicitly supplied a design document. Otherwise skip and record `Conformance: no design document provided`.

## Method
1. Read the entire design document; extract concrete claims with exact section names (`Doc §<section>`): components, ownership, data/state transitions, failure/retry guarantees, limits/defaults, and API shapes.
2. Verify each claim against code using `secret_safe_reader.py`:
   - **Matches:** no finding.
   - **Differs:** code implements different behavior or defaults.
   - **Missing in code:** doc promises behavior/guardrail with no implementation (requires `Searched:`).
   - **Missing in doc:** significant runtime behavior, state, or external dependency absent from the doc.
3. Audit the design document itself for silent gaps (missing failure modes, unaddressed races, unbounded limits).

## Rules
- Every `CF-*` finding must cite both `Doc §<section>` and the implementing `file:line` (or `Searched:` if missing in code).
- Do not treat unsolicited repo `README.md` or `docs/` as the design document.
