# READUS-PV Reporting Checklist — Mapping for This Project

READUS-PV is the reporting guidance for disproportionality analyses of spontaneous-reporting data in pharmacovigilance. This project is a research portfolio work, not a journal submission; the checklist is used here as a completeness standard. Each item is mapped to where it is satisfied. Items that cannot be fully satisfied are marked **Partial** with the reason stated — nothing is marked complete that is not.

| # | Reporting item | Status | Where satisfied |
| --- | --- | --- | --- |
| 1 | Data source identified (database, version/access date, extraction route) | Complete | README "Methods Summary"; `report/REPORT.md` §2; `data/fetch_metadata.json` records fetch time and endpoint |
| 2 | Study population / report selection criteria stated | Complete | Primary-suspect rule, exact generic match, deduplication and dual-suspect exclusion — README; `docs/ANALYSIS_PLAN.md` §2 |
| 3 | Drug and event definitions stated (dictionary and version level) | Partial | Events are MedDRA Preferred Terms as returned by openFDA; the MedDRA version applied by FAERS at receipt is not exposed by the API and cannot be stated. SOC mapping is manual and published in `signal_detection.py` |
| 4 | Comparator / reference group defined and justified | Complete | Gabapentin as reference cohort, with the explicit limitation that no FAERS-wide background is available in this dataset — README Phase 1 methods note; Report §2 and §5 |
| 5 | Disproportionality measures named, with formulas-level description | Complete | ROR and PRR with 95% CI, Fisher exact, Haldane–Anscombe correction rule — `docs/ANALYSIS_PLAN.md` §3; `signal_detection.py` |
| 6 | Multiplicity handling stated | Complete | Benjamini–Hochberg FDR across all 580 tested PTs; threshold stated in plan §3 |
| 7 | Minimum case count for analysis stated | Complete | Combined n ≥ 10 per PT — plan §3 |
| 8 | Handling of duplicates described | Complete | Dedup by `safetyreportid` (highest version); residual duplicates under distinct IDs acknowledged as a limitation — README Limitations |
| 9 | Missing data described | Complete | Age missing 22.6–28.0%, sex missing 16.2–18.5% — README; data dictionary |
| 10 | Sensitivity / robustness analyses reported | Complete | Reaction-count sensitivity analysis (>20 reactions excluded); robust-signal definition; artefact watchlist published — Report §2–§3; `results/artefact_watchlist.csv` |
| 11 | Results presented with counts, not only ratios | Complete | Every signal row carries both drug counts; headline tables show n alongside ROR — `results/signal_table.csv`; Report tables |
| 12 | Stratified / subgroup analyses pre-specified and reported with counts | Complete | Older-adult (65+) sub-analysis with a pre-defined sedation cluster; small fracture counts reported and explicitly not interpreted — Report §3.3 |
| 13 | Limitations of spontaneous-reporting data discussed | Complete | Report §5; README Limitations (6 items, including the Phase 2 sample caveat) |
| 14 | Interpretation avoids causal and incidence claims | Complete | Binding interpretation rules in plan §5; disclaimers in README, report and dashboard |
| 15 | Reproducibility: code and data availability | Complete | Full pipeline, processed data, result tables and figure scripts in the repository; report PDF regenerates its tables from `results/` |
| 16 | Funding and competing interests stated | Complete | Report closing statement: none declared, no funding, independent work |
| 17 | Protocol / analysis plan availability | Partial | A documented analysis plan exists (`docs/ANALYSIS_PLAN.md`) but was written retrospectively on 3 Dec 2026 and is labelled as such; it is not a prospective registration |
