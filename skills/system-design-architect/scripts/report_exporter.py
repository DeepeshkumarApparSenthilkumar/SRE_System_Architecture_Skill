#!/usr/bin/env python3
"""Export verified architecture or SRE findings to Markdown, SARIF 2.1.0, and offline HTML.

Zero external dependencies (no CDN scripts required for HTML). Stdlib-only Python 3.9+.
"""

from __future__ import annotations

import argparse
import html
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

PRIORITY_ORDER = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}
SARIF_LEVEL = {"P0": "error", "P1": "error", "P2": "warning", "P3": "note"}


def format_where(where: list[dict[str, Any]]) -> str:
    parts: list[str] = []
    for loc in where:
        if loc.get("doc_section"):
            parts.append(f"Doc §{loc['doc_section']}")
        elif loc.get("file"):
            s = loc["line_start"]
            e = loc.get("line_end")
            rng = f"{s}-{e}" if e and e != s else str(s)
            sym = f" (`{loc['symbol']}`)" if loc.get("symbol") else ""
            parts.append(f"`{loc['file']}:{rng}`{sym}")
    return "; ".join(parts) or "Unverified"


def render_markdown(data: dict[str, Any]) -> str:
    system_name = data.get("system_name", "Target System")
    scope = data.get("scope", "Full codebase")
    design_doc = data.get("design_doc", "none")
    findings: list[dict[str, Any]] = sorted(
        data.get("findings", []),
        key=lambda x: (PRIORITY_ORDER.get(x.get("priority", "P3"), 9), str(x.get("id", ""))),
    )
    lenses_run: list[str] = data.get("lenses_run", [])
    skipped: list[dict[str, str]] = data.get("skipped", [])
    not_verified: dict[str, Any] = data.get("not_verified", {})

    # Worst issue per lens
    worst: dict[str, dict[str, Any]] = {}
    by_lens: dict[str, list[dict[str, Any]]] = {l: [] for l in lenses_run}
    for f in findings:
        lens = f.get("lens", "General")
        by_lens.setdefault(lens, []).append(f)
        cur = worst.get(lens)
        if cur is None or PRIORITY_ORDER.get(f["priority"], 9) < PRIORITY_ORDER.get(cur["priority"], 9):
            worst[lens] = f

    lines: list[str] = []
    lines.append(f"# {data.get('report_title', 'System Design & Reliability Review')}: {system_name}")
    not_insp = ", ".join(not_verified.get("areas_no_lens", [])) or "none"
    lines.append(f"**Scope:** {scope}   **Not inspected by any lens:** {not_insp}   **Design doc:** {design_doc}\n")

    lines.append("## Worst issue per lens")
    lines.append("| Lens | Worst issue | Id | Priority |")
    lines.append("| --- | --- | --- | --- |")
    for lens in sorted(by_lens.keys()):
        w = worst.get(lens)
        if w:
            lines.append(f"| {lens} | {w['title']} | {w['id']} | {w['priority']} |")
        else:
            lines.append(f"| {lens} | no findings | — | — |")
    if skipped:
        lines.append("\n**Skipped:** " + ", ".join(f"{s['lens']}: {s['reason']}" for s in skipped))
    lines.append("\n*There is no overall composite score. Each lens measures an independent risk dimension.*\n")

    if data.get("system_brief"):
        lines.append("## System in brief")
        lines.append(data["system_brief"].strip() + "\n")

    if data.get("mermaid_diagram"):
        lines.append("## Architecture & Flow Map")
        lines.append("```mermaid")
        lines.append(data["mermaid_diagram"].strip())
        lines.append("```\n")

    condensed = len(findings) > 20
    lines.append("## Findings")
    if condensed:
        lines.append("*P0 and P1 findings are shown in full; P2 and P3 findings are condensed.*\n")

    for lens in sorted(by_lens.keys()):
        items = by_lens[lens]
        if not items:
            continue
        lines.append(f"### {lens}")
        for f in items:
            if condensed and f["priority"] in ("P2", "P3"):
                lines.append(
                    f"- **{f['id']} · {f['priority']} · {f['label']} — {f['title']}.** "
                    f"{format_where(f.get('where', []))}. {f.get('what_happens', '')} Fix: {f['fix']}"
                    + (f" Searched: {f['searched']}" if f.get("searched") else "")
                )
            else:
                lines.append(f"\n#### {f['id']} · {f['priority']} · {f['label']} — {f['title']}")
                lines.append(f"- **Where:** {format_where(f.get('where', []))}")
                if f.get("trigger"):
                    lines.append(f"- **Trigger:** {f['trigger']}")
                if f.get("sequence"):
                    lines.append("- **Sequence:**")
                    for idx, step in enumerate(f["sequence"], start=1):
                        lines.append(f"  {idx}. {step}")
                if f.get("what_happens"):
                    lines.append(f"- **What happens:** {f['what_happens']}")
                if f.get("current_handling"):
                    lines.append(f"- **Current handling:** {f['current_handling']}")
                lines.append(f"- **Impact:** {f['impact']}")
                lines.append(f"- **Fix:** {f['fix']}")
                if f.get("trade_offs"):
                    lines.append(f"- **Trade-offs:** {f['trade_offs']}")
                if f.get("searched"):
                    lines.append(f"- **Searched:** {f['searched']}")
                if f.get("related"):
                    lines.append(f"- **Related:** {', '.join(f['related'])}")
        lines.append("")

    if data.get("strengths"):
        lines.append("## Existing strengths")
        for s in data["strengths"]:
            lines.append(f"- {s}")
        lines.append("")

    lines.append("## Action plan")
    for prio in ("P0", "P1", "P2", "P3"):
        p_items = [f for f in findings if f["priority"] == prio]
        if p_items:
            summary = "; ".join(f"{f['id']}: {f['title']}" for f in p_items)
            lines.append(f"- **{prio}:** {summary}")
    lines.append("")

    lines.append("## Not verified")
    lines.append(f"- **Areas no lens read:** {', '.join(not_verified.get('areas_no_lens', [])) or 'none'}")
    lines.append(f"- **Areas only some lenses read:** {', '.join(not_verified.get('areas_partial', [])) or 'none'}")
    if not_verified.get("repo_docs_unused"):
        lines.append(f"- **Repo docs found (not used as design doc):** {', '.join(not_verified['repo_docs_unused'])}")
    return "\n".join(lines).strip() + "\n"


def render_sarif(data: dict[str, Any]) -> dict[str, Any]:
    rules: list[dict[str, Any]] = []
    results: list[dict[str, Any]] = []
    seen_rules: set[str] = set()

    for f in data.get("findings", []):
        rid = str(f["id"])
        if rid not in seen_rules:
            seen_rules.add(rid)
            rules.append({
                "id": rid,
                "name": f.get("lens", "Review").replace(" ", ""),
                "shortDescription": {"text": f["title"]},
                "fullDescription": {"text": f.get("impact", f["title"])},
                "defaultConfiguration": {"level": SARIF_LEVEL.get(f["priority"], "warning")},
                "properties": {"priority": f["priority"], "label": f["label"], "lens": f.get("lens", "")},
            })

        locations: list[dict[str, Any]] = []
        for loc in f.get("where", []):
            if loc.get("file"):
                region: dict[str, Any] = {"startLine": int(loc["line_start"])}
                if loc.get("line_end"):
                    region["endLine"] = int(loc["line_end"])
                locations.append({
                    "physicalLocation": {
                        "artifactLocation": {"uri": loc["file"]},
                        "region": region,
                    }
                })

        results.append({
            "ruleId": rid,
            "level": SARIF_LEVEL.get(f["priority"], "warning"),
            "message": {"text": f"[{f['priority']} · {f['label']}] {f['title']}\nImpact: {f['impact']}\nFix: {f['fix']}"},
            "locations": locations,
        })

    return {
        "$schema": "https://raw.githubusercontent.com/oasis-tcs/sarif-spec/master/Schemata/sarif-schema-2.1.0.json",
        "version": "2.1.0",
        "runs": [{
            "tool": {
                "driver": {
                    "name": data.get("tool_name", "arch-sre-skills"),
                    "version": "1.0.0",
                    "rules": rules,
                }
            },
            "results": results,
        }],
    }


def render_html(data: dict[str, Any]) -> str:
    findings: list[dict[str, Any]] = sorted(
        data.get("findings", []),
        key=lambda x: (PRIORITY_ORDER.get(x.get("priority", "P3"), 9), str(x.get("id", ""))),
    )
    prio_counts = Counter(f.get("priority", "P3") for f in findings)
    lenses = sorted({f.get("lens", "General") for f in findings})
    title = html.escape(f"{data.get('report_title', 'Architecture & SRE Review')}: {data.get('system_name', 'System')}")
    brief = html.escape(data.get("system_brief", ""))
    mermaid = html.escape(data.get("mermaid_diagram", ""))
    safe_json = json.dumps(findings).replace("</", "<\\/")

    lens_opts = "\n".join(f'<option value="{html.escape(l)}">{html.escape(l)}</option>' for l in lenses)
    mermaid_block = (
        f'<section class="card"><h2>Architecture / Flow Diagram (Mermaid)</h2><pre class="code">{mermaid}</pre></section>'
        if mermaid else ""
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title>
<style>
  :root {{ --bg:#0f172a; --card:#1e293b; --muted:#94a3b8; --text:#f8fafc; --border:#334155; --p0:#ef4444; --p1:#f97316; --p2:#eab308; --p3:#38bdf8; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif; background:var(--bg); color:var(--text); line-height:1.5; }}
  header {{ padding:24px 32px; border-bottom:1px solid var(--border); background:#0b1222; }}
  h1 {{ margin:0 0 8px; font-size:1.5rem; }}
  .meta {{ color:var(--muted); font-size:0.9rem; }}
  main {{ max-width:1100px; margin:0 auto; padding:24px; display:grid; gap:16px; }}
  .kpis {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(140px,1fr)); gap:12px; }}
  .kpi {{ background:var(--card); border:1px solid var(--border); border-radius:10px; padding:14px; }}
  .kpi .num {{ font-size:1.8rem; font-weight:700; }}
  .filters {{ display:flex; flex-wrap:wrap; gap:10px; align-items:center; background:var(--card); padding:12px 16px; border-radius:10px; border:1px solid var(--border); }}
  select,input {{ background:#0f172a; color:var(--text); border:1px solid var(--border); border-radius:6px; padding:6px 10px; }}
  .card {{ background:var(--card); border:1px solid var(--border); border-radius:10px; padding:16px; }}
  .finding {{ border-left:4px solid var(--p2); }}
  .finding.P0 {{ border-left-color:var(--p0); }} .finding.P1 {{ border-left-color:var(--p1); }} .finding.P3 {{ border-left-color:var(--p3); }}
  .badge {{ display:inline-block; padding:2px 8px; border-radius:999px; font-size:0.75rem; font-weight:700; margin-right:6px; background:#334155; }}
  .badge.P0 {{ background:var(--p0); color:#fff; }} .badge.P1 {{ background:var(--p1); color:#fff; }} .badge.P2 {{ background:var(--p2); color:#000; }} .badge.P3 {{ background:var(--p3); color:#000; }}
  .code {{ background:#0b1222; padding:12px; border-radius:8px; overflow:auto; font-size:0.85rem; }}
  .row {{ margin:6px 0; font-size:0.93rem; }}
  .lbl {{ color:var(--muted); font-weight:600; }}
</style>
</head>
<body>
<header>
  <h1>{title}</h1>
  <div class="meta">Scope: {html.escape(data.get('scope', 'Full codebase'))} &middot; Offline Interactive Report</div>
</header>
<main>
  <section class="kpis">
    <div class="kpi"><div class="num">{len(findings)}</div><div>Total Findings</div></div>
    <div class="kpi"><div class="num" style="color:var(--p0)">{prio_counts['P0']}</div><div>P0 Critical</div></div>
    <div class="kpi"><div class="num" style="color:var(--p1)">{prio_counts['P1']}</div><div>P1 High</div></div>
    <div class="kpi"><div class="num" style="color:var(--p2)">{prio_counts['P2']}</div><div>P2 Medium</div></div>
    <div class="kpi"><div class="num" style="color:var(--p3)">{prio_counts['P3']}</div><div>P3 Low</div></div>
  </section>
  {f'<section class="card"><h2>System in Brief</h2><p>{brief}</p></section>' if brief else ''}
  {mermaid_block}
  <section class="filters">
    <label>Lens <select id="lensFilter"><option value="">All</option>{lens_opts}</select></label>
    <label>Priority <select id="prioFilter"><option value="">All</option><option>P0</option><option>P1</option><option>P2</option><option>P3</option></select></label>
    <label>Search <input id="qFilter" type="search" placeholder="Filter title, file, fix..."></label>
  </section>
  <section id="list" style="display:grid;gap:12px;"></section>
</main>
<script>
const FINDINGS = {safe_json};
const listEl = document.getElementById('list');
const lensEl = document.getElementById('lensFilter');
const prioEl = document.getElementById('prioFilter');
const qEl = document.getElementById('qFilter');
function esc(s) {{ return String(s||'').replace(/[&<>"]/g, c => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}}[c])); }}
function fmtWhere(w) {{
  return (w||[]).map(l => l.doc_section ? 'Doc §'+l.doc_section : (l.file + ':' + l.line_start + (l.line_end && l.line_end!==l.line_start ? '-'+l.line_end : '') + (l.symbol ? ' ('+l.symbol+')' : ''))).join('; ');
}}
function render() {{
  const lf = lensEl.value, pf = prioEl.value, q = qEl.value.toLowerCase();
  const items = FINDINGS.filter(f => (!lf || f.lens===lf) && (!pf || f.priority===pf) && (!q || JSON.stringify(f).toLowerCase().includes(q)));
  listEl.innerHTML = items.map(f => `
    <article class="card finding ${{esc(f.priority)}}">
      <div><span class="badge ${{esc(f.priority)}}">${{esc(f.priority)}}</span><span class="badge">${{esc(f.id)}}</span><span class="badge">${{esc(f.label)}}</span><span class="badge">${{esc(f.lens)}}</span></div>
      <h3 style="margin:8px 0 6px">${{esc(f.title)}}</h3>
      <div class="row"><span class="lbl">Where:</span> <code>${{esc(fmtWhere(f.where))}}</code></div>
      ${{f.trigger ? `<div class="row"><span class="lbl">Trigger:</span> ${{esc(f.trigger)}}</div>` : ''}}
      ${{f.sequence && f.sequence.length ? `<div class="row"><span class="lbl">Sequence:</span><ol style="margin:4px 0 4px 20px">${{f.sequence.map(s=>`<li>${{esc(s)}}</li>`).join('')}}</ol></div>` : ''}}
      ${{f.what_happens ? `<div class="row"><span class="lbl">What happens:</span> ${{esc(f.what_happens)}}</div>` : ''}}
      <div class="row"><span class="lbl">Impact:</span> ${{esc(f.impact)}}</div>
      <div class="row"><span class="lbl">Fix:</span> ${{esc(f.fix)}}</div>
      ${{f.searched ? `<div class="row"><span class="lbl">Searched:</span> <code>${{esc(f.searched)}}</code></div>` : ''}}
    </article>`).join('') || '<div class="card">No findings match the current filter.</div>';
}}
[lensEl, prioEl, qEl].forEach(el => el.addEventListener('input', render));
render();
</script>
</body>
</html>"""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Export verified findings to Markdown, SARIF, and offline HTML.")
    parser.add_argument("findings_json", help="Path to validated findings.json")
    parser.add_argument("--md", dest="md_out", help="Write Markdown report")
    parser.add_argument("--sarif", dest="sarif_out", help="Write SARIF 2.1.0 report")
    parser.add_argument("--html", dest="html_out", help="Write offline HTML report")
    args = parser.parse_args(argv)

    inp = Path(args.findings_json)
    if not inp.is_file():
        print(f"ERROR: Not found: {inp}", file=sys.stderr)
        return 1
    data = json.loads(inp.read_text(encoding="utf-8", errors="replace"))

    if args.md_out:
        p = Path(args.md_out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(render_markdown(data), encoding="utf-8")
    if args.sarif_out:
        p = Path(args.sarif_out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(render_sarif(data), indent=2), encoding="utf-8")
    if args.html_out:
        p = Path(args.html_out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(render_html(data), encoding="utf-8")

    if not any([args.md_out, args.sarif_out, args.html_out]):
        print(render_markdown(data))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
