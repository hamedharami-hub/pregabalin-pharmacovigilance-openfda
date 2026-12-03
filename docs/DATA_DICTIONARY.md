# Data Dictionary

## `data/adverse_events_sample.csv` — main cohort (5,988 rows)

| Column | Meaning | Source / derivation |
| --- | --- | --- |
| `drug` | Index drug cohort: `Pregabalin` or `Gabapentin` | Query that retrieved the report |
| `safetyreportid` | FAERS report identifier | `safetyreportid` |
| `safetyreportversion` | Report version; highest version kept at deduplication | `safetyreportversion` |
| `drug_role` | Role of the index drug; all rows are `Suspect` after filtering | `drugcharacterization == "1"` on exact generic match |
| `receivedate` | Date FDA received the report (ISO) | `receivedate` |
| `year` | Calendar year of `receivedate` | Derived |
| `sex` | `Female` / `Male` / `Unknown` | `patientsex` (1 = male, 2 = female in FAERS coding as mapped in `fetch_data.py`) |
| `age_years` | Patient age converted to years; blank if not convertible | `patientonsetage` + `patientonsetageunit` (800–805); values outside 0–120 set missing |
| `age_group` | `0-17`, `18-44`, `45-64`, `65-74`, `75+`, `Unknown` | Binned from `age_years` |
| `serious` | 1 if the report is classified serious | `serious == "1"` |
| `seriousnessdeath` | 1 if death was an outcome of the report | FAERS seriousness flag |
| `seriousnesslifethreatening` | 1 if a life-threatening outcome was reported | FAERS seriousness flag |
| `seriousnesshospitalization` | 1 if hospitalisation was reported | FAERS seriousness flag |
| `seriousnessdisabling` | 1 if a disabling outcome was reported | FAERS seriousness flag |
| `n_reactions` | Number of distinct MedDRA Preferred Terms in the report | Count of deduplicated PTs |
| `reactions` | Semicolon-separated distinct MedDRA Preferred Terms | `reactionmeddrapt`, deduplicated per report |

## `data/annual_counts.csv`
Annual FAERS report counts (all roles) per drug, 2004–2026 YTD, from openFDA `count=receivedate` aggregations. Columns: `drug`, `year`, `report_count`.

## `data/comedication_sample.csv` — Phase 2 sample (2,080 rows)

| Column | Meaning |
| --- | --- |
| `drug`, `safetyreportid`, `receivedate` | As above (`receivedate` in YYYYMMDD form as returned for this fetch) |
| `serious`, `seriousnessdeath`, `seriousnesshospitalization` | As above |
| `n_co_drugs` | Number of distinct co-listed product names (before name-variant merging) |
| `co_generics` | Semicolon-separated co-listed generic/product names, excluding the index drug |
| `co_classes` | Semicolon-separated curated classes matched (see `fetch_comedication.py`) |
| `class_<ClassName>` | 1 if at least one co-listed drug belongs to that class |
| `other_gabapentinoid` | 1 if the other study drug is co-listed in the report |

## `results/signal_table.csv` — one row per tested PT (580 rows)

`reaction`, `soc` (manual primary SOC or "Other / unmapped"), `n_pregabalin`, `n_gabapentin`, `n_total`, `pct_pregabalin`, `pct_gabapentin`, `ror_preg_vs_gab` with `ror_ci_low` / `ror_ci_high`, `prr`, `p_value`, `p_fdr`, then the sensitivity-cohort equivalents (`n_preg_sens`, `n_gab_sens`, `ror_sens`, `ror_sens_low`, `ror_sens_high`, `p_sens`, `p_sens_fdr`), `robust` (true only if direction + FDR significance agree in both cohorts), `log2_ror` and `neglog10_fdr` (sensitivity cohort, used for the volcano plot), `signal_direction`.

## `results/artefact_watchlist.csv`
Same schema as `signal_table.csv`, restricted to PTs that were FDR-significant in the full cohort but **not** robust — i.e. attributable to the high-reaction-count report cluster.

## `results/soc_summary.csv`
Per drug and SOC: `n_reports_with_soc`, `pct_of_drug_reports`. The special row `soc = _coverage_mapped_reports` gives the number/percentage of reports containing at least one mapped PT (mapping coverage).

## `results/older_adults_summary.csv`
Per age stratum (`All ages`, `Age 65+`, `Age 18-64`) and drug: report count, serious/death/hospitalisation percentages, fall and fracture counts and percentages, fall-or-fracture combined, sedation-cluster count and percentage, median age.

## `results/comedication_summary.csv`
Per drug and outcome stratum (`All reports`, `Serious`, `Death reported`, `Hospitalised`): report count, percentage with any listed co-drug, median co-drug count, percentage with any sedative class, percentage with the other gabapentinoid, and one `<Class>_pct` column per curated class.

## `results/comedication_top_drugs.csv`
Top 25 co-listed base names per drug (salt/dosage-form variants merged): `drug`, `co_generic`, `n_reports`, `pct_of_drug_reports`.
