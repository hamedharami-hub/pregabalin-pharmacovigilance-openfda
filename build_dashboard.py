#!/usr/bin/env python3
"""
Build a self-contained interactive dashboard (dashboard.html).

No server and no external libraries: all aggregations are pre-computed here
from the processed dataset and the Phase 1 signal table, embedded as JSON,
and rendered with plain JavaScript. Filters: drug, age group, seriousness.
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import pandas as pd

PROJECT = Path(__file__).resolve().parent
df = pd.read_csv(PROJECT / "data" / "adverse_events_sample.csv")
df["term_list"] = df["reactions"].fillna("").map(lambda v: [t.strip() for t in v.split(";") if t.strip()])

DRUG_OPTS = ["Both", "Pregabalin", "Gabapentin"]
AGE_OPTS = ["All", "0-17", "18-44", "45-64", "65-74", "75+", "Unknown"]
SER_OPTS = ["All", "Serious", "Non-serious"]

combos = {}
for d in DRUG_OPTS:
    for a in AGE_OPTS:
        for s in SER_OPTS:
            sub = df if d == "Both" else df[df["drug"] == d]
            if a != "All":
                sub = sub[sub["age_group"] == a]
            if s == "Serious":
                sub = sub[sub["serious"] == 1]
            elif s == "Non-serious":
                sub = sub[sub["serious"] == 0]
            cnt = Counter(t for terms in sub["term_list"] for t in set(terms))
            top = [{"reaction": k, "count": v, "pct": round(100 * v / len(sub), 1) if len(sub) else 0}
                   for k, v in cnt.most_common(12)]
            combos[f"{d}|{a}|{s}"] = {
                "n": int(len(sub)),
                "serious_pct": round(100 * sub["serious"].mean(), 1) if len(sub) else 0,
                "death_pct": round(100 * sub["seriousnessdeath"].mean(), 1) if len(sub) else 0,
                "hosp_pct": round(100 * sub["seriousnesshospitalization"].mean(), 1) if len(sub) else 0,
                "median_age": (float(sub["age_years"].median()) if sub["age_years"].notna().any() else None),
                "top": top,
            }

sig = pd.read_csv(PROJECT / "results" / "signal_table.csv")
rob = sig[sig["robust"] == True].copy()  # noqa: E712
rob_p = rob[rob["ror_sens"] > 1].sort_values("ror_sens", ascending=False)
rob_g = rob[rob["ror_sens"] < 1].sort_values("ror_sens")
def sig_rows(frame, k=10):
    return [{"reaction": r.reaction, "n_p": int(r.n_preg_sens), "n_g": int(r.n_gab_sens),
             "ror": round(float(r.ror_sens), 2), "lo": round(float(r.ror_sens_low), 2),
             "hi": round(float(r.ror_sens_high), 2)} for r in frame.head(k).itertuples()]
signals = {"preg": sig_rows(rob_p), "gab": sig_rows(rob_g)}

older = pd.read_csv(PROJECT / "results" / "older_adults_summary.csv")
older_rows = older.to_dict(orient="records")

HTML = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Gabapentinoid Safety Observatory — Pregabalin vs Gabapentin (FAERS / openFDA)</title>
<style>
:root{--preg:#1B6B93;--gab:#D95F02;--ink:#1a1a1a;--mut:#666;--line:#e3e3e3;--bg:#fff;--card:#f7f9fa}
@media (prefers-color-scheme: dark){:root{--ink:#eee;--mut:#aaa;--line:#333;--bg:#000;--card:#111}}
*{box-sizing:border-box}body{margin:0;font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;background:var(--bg);color:var(--ink)}
.wrap{max-width:1180px;margin:0 auto;padding:10px 14px 30px}
h1{font-size:21px;margin:8px 0 2px}h2{font-size:16px;margin:20px 0 8px}
.sub{color:var(--mut);font-size:13px;margin:0 0 10px}
.controls{display:flex;gap:10px;flex-wrap:wrap;margin:10px 0}
.controls label{font-size:12.5px;color:var(--mut);display:flex;flex-direction:column;gap:4px}
select{font-size:14px;padding:6px 8px;border:1px solid var(--line);border-radius:8px;background:var(--card);color:var(--ink)}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:8px;margin:8px 0}
.kpi{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 12px}
.kpi b{font-size:20px;display:block}.kpi span{font-size:12px;color:var(--mut)}
.bar-row{display:grid;grid-template-columns:minmax(150px,260px) 1fr 86px;gap:8px;align-items:center;margin:4px 0;font-size:13px}
.bar-track{background:var(--card);border:1px solid var(--line);border-radius:6px;height:18px;overflow:hidden}
.bar-fill{height:100%;background:var(--preg)}
table{border-collapse:collapse;width:100%;font-size:13px}
th,td{border-bottom:1px solid var(--line);padding:6px 8px;text-align:left}
th{color:var(--mut);font-weight:600}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:16px}@media(max-width:760px){.grid2{grid-template-columns:1fr}}
.note{font-size:12.5px;color:var(--mut);line-height:1.55}
img{max-width:100%;border:1px solid var(--line);border-radius:10px}
.tag{display:inline-block;padding:1px 8px;border-radius:99px;font-size:11.5px;border:1px solid var(--line);background:var(--card)}
</style></head><body><div class="wrap">
<h1>Gabapentinoid Safety Observatory</h1>
<p class="sub">Pregabalin vs gabapentin in FDA FAERS spontaneous reports (openFDA) — Hamed Haramipour, PharmD.
Descriptive and comparative-disproportionality analysis of primary-suspect reports. FAERS reports do not establish causality and have no exposure denominator.</p>

<div class="controls">
<label>Drug <select id="f-drug"><option>Both</option><option>Pregabalin</option><option>Gabapentin</option></select></label>
<label>Age group <select id="f-age"><option>All</option><option>0-17</option><option>18-44</option><option>45-64</option><option>65-74</option><option>75+</option><option>Unknown</option></select></label>
<label>Seriousness <select id="f-ser"><option>All</option><option>Serious</option><option>Non-serious</option></select></label>
</div>
<div class="kpis">
<div class="kpi"><b id="k-n">–</b><span>reports in view</span></div>
<div class="kpi"><b id="k-ser">–</b><span>serious reports</span></div>
<div class="kpi"><b id="k-death">–</b><span>death reported</span></div>
<div class="kpi"><b id="k-hosp">–</b><span>hospitalisation reported</span></div>
<div class="kpi"><b id="k-age">–</b><span>median age (years)</span></div>
</div>
<h2>Top reported reactions in this view</h2>
<div id="bars"></div>

<h2>Robust comparative signals <span class="tag">sensitivity-verified</span></h2>
<p class="note">Comparative reporting odds ratios, pregabalin vs gabapentin as reference, from the sensitivity cohort
(reports with more than 20 reactions excluded). A signal is shown only if it stayed significant in both the full and
sensitivity cohorts — 174 cluster-driven artefacts were removed by this step. Full methods and the artefact list are in the repository.</p>
<div class="grid2">
<div><h2 style="margin-top:4px;color:var(--preg)">Higher in pregabalin</h2><table id="t-preg"></table></div>
<div><h2 style="margin-top:4px;color:var(--gab)">Higher in gabapentin</h2><table id="t-gab"></table></div>
</div>

<h2>Older adults (65+) at a glance</h2>
<table id="t-older"></table>
<p class="note">Falls are reported more often in older pregabalin reports (6.7% vs 4.0%), but fracture counts in this
age group are too small (7 vs 4) for any fracture claim; the large all-ages pregabalin fracture count sits inside a
high-reaction-count report cluster in younger adults and is treated as an artefact. Sedation-cluster reporting is
identical (20.5% vs 20.4%).</p>

<h2>Figures</h2>
<div class="grid2">
<img src="figures/fig4_volcano.png" alt="Volcano plot of comparative signals">
<img src="figures/fig5_soc_heatmap.png" alt="System Organ Class heatmap">
<img src="figures/fig7_comedication_network.png" alt="Co-medication network">
<img src="figures/fig8_comedication_by_outcome.png" alt="Co-medication classes by outcome">
</div>
<p class="note" style="margin-top:14px">Data: openFDA drug/event API (FDA FAERS), fetched 2026-12-01 (main cohort) — see repository README for sampling,
primary-suspect filtering, deduplication and limitations. Co-medication sample: see fetch_comedication.py.</p>
</div>
<script>
const COMBOS = __COMBOS__, SIGNALS = __SIGNALS__, OLDER = __OLDER__;
const $ = id => document.getElementById(id);
function render(){
  const key = [$('f-drug').value, $('f-age').value, $('f-ser').value].join('|');
  const c = COMBOS[key];
  $('k-n').textContent = c.n.toLocaleString();
  $('k-ser').textContent = c.serious_pct + '%';
  $('k-death').textContent = c.death_pct + '%';
  $('k-hosp').textContent = c.hosp_pct + '%';
  $('k-age').textContent = c.median_age === null ? '–' : c.median_age;
  const drug = $('f-drug').value;
  const colour = drug === 'Gabapentin' ? 'var(--gab)' : 'var(--preg)';
  const max = Math.max(...c.top.map(r => r.pct), 1);
  $('bars').innerHTML = c.top.map(r =>
    `<div class="bar-row"><div>${r.reaction}</div><div class="bar-track"><div class="bar-fill" style="width:${(100*r.pct/max).toFixed(1)}%;background:${colour}"></div></div><div>${r.pct}% (${r.count.toLocaleString()})</div></div>`).join('') || '<p class="note">No reports in this view.</p>';
}
function sigTable(id, rows){
  $(id).innerHTML = '<tr><th>Reaction</th><th>n preg / gab</th><th>ROR (95% CI)</th></tr>' +
    rows.map(r => `<tr><td>${r.reaction}</td><td>${r.n_p} / ${r.n_g}</td><td>${r.ror} (${r.lo}–${r.hi})</td></tr>`).join('');
}
function olderTable(){
  const rows = OLDER.filter(r => r.group === 'Age 65+');
  $('t-older').innerHTML = '<tr><th>Drug</th><th>Reports</th><th>Fall</th><th>Fall or fracture</th><th>Sedation cluster</th><th>Hospitalisation</th><th>Death</th></tr>' +
    rows.map(r => `<tr><td>${r.drug}</td><td>${r.n_reports}</td><td>${r.fall_pct.toFixed(1)}%</td><td>${r.fall_or_fracture_pct.toFixed(1)}%</td><td>${r.sedation_cluster_pct.toFixed(1)}%</td><td>${r.hospitalization_pct.toFixed(1)}%</td><td>${r.death_pct.toFixed(1)}%</td></tr>`).join('');
}
['f-drug','f-age','f-ser'].forEach(id => $(id).addEventListener('change', render));
render(); sigTable('t-preg', SIGNALS.preg); sigTable('t-gab', SIGNALS.gab); olderTable();
</script></body></html>
"""

out = (HTML.replace("__COMBOS__", json.dumps(combos))
           .replace("__SIGNALS__", json.dumps(signals))
           .replace("__OLDER__", json.dumps(older_rows)))
dest = PROJECT / "dashboard.html"
dest.write_text(out, encoding="utf-8")
print(f"Wrote {dest} ({len(out)/1024:.0f} KB), {len(combos)} filter combinations")
