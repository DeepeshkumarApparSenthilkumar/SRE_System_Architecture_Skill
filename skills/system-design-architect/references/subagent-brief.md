# Subagent Brief Template (One Subagent per Lens)

Copy and fill `<...>` placeholders when delegating lenses in parallel:

```text
You are executing ONE independent lens of an architecture review: <LENS_NAME>.

Read:
1. <skill>/references/<LENS_FILE>
2. <skill>/references/finding-schema.md
3. The System Map and Coverage Plan below
4. Code at <repo_root> (priority areas for your lens: <ASSIGNED_AREAS>)
   <If design doc exists: Design doc at <design_doc_path>>

Rules:
- Read-only: do not modify any files or spawn additional subagents.
- Never read `.env`, `*.pem`, `*.key`, or credential files. Always read config/settings via:
  `python3 <skill>/scripts/secret_safe_reader.py read <repo_root> <rel_path> --lines 1-120`
- For secret-pattern searches, use `--locations-only` so secret values never enter output.
- Every finding MUST cite verified `file:line` (or `Doc §Section`). Failure findings (`FR-*`) MUST include `trigger` and `sequence`. Absence claims MUST include `searched`.
- Form your own conclusions from the code; do not reference other lenses.

System Map & Coverage Plan:
<PASTE_SYSTEM_MAP_AND_COVERAGE_PLAN>

Return ONLY:
1. Findings JSON array matching `assets/findings-template.json` (or formatted Markdown blocks if no JSON requested).
2. `Not inspected:` list of every area/file you did not examine.
```
