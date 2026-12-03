# Changelog

## v1.0.0 — 2026-12-03

First complete release of the Gabapentinoid Safety Observatory.

- **Report:** manuscript-style report (Markdown + PDF, 6 pages) in `report/`, with tables and figures generated from the pipeline outputs.
- **Credibility layer:** documented analysis plan (`docs/ANALYSIS_PLAN.md`, retrospectively documented and labelled as such, with a deviations log), data dictionary (`docs/DATA_DICTIONARY.md`), READUS-PV reporting checklist mapping (`docs/READUS_PV_CHECKLIST.md`, with Partial items stated honestly).
- **Tests:** `tests/test_pipeline.py` — 8 verification tests regenerating headline numbers from the published data and result files (all passing).
- **Citation:** `CITATION.cff` and `.zenodo.json` included so a Zenodo DOI can be minted on the first tagged GitHub release.

## v0.3.0 — 2026-12-02 (Phase 2)

- Co-medication analysis: dedicated openFDA sample (2,080 primary-suspect reports), curated sedative/high-risk class mapping, network figure (fig7) and by-outcome figure (fig8), `results/comedication_summary.csv`, `results/comedication_top_drugs.csv`.
- Interactive dashboard: self-contained `dashboard.html` (63 filter views) built by `build_dashboard.py`.

## v0.2.0 — 2026-12-02 (Phase 1)

- Comparative signal detection (`signal_detection.py`): drug-vs-drug ROR/PRR with BH-FDR for 580 PTs, volcano plot (fig4), SOC heatmap (fig5), older-adult sub-analysis (fig6).
- Data-quality finding and sensitivity analysis: high-reaction-count report cluster; 147 robust signals, 174 cluster artefacts published in `results/artefact_watchlist.csv`.

## v0.1.0 — 2026-12-01 (initial portfolio release)

- openFDA fetch pipeline with primary-suspect filtering and deduplication (5,988 reports).
- Descriptive comparison, three figures, illustrative seriousness model with honest limitations.
