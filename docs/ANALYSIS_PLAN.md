# Documented Analysis Plan — Gabapentinoid Safety Observatory

**Version:** 1.0 — documented 3 December 2026
**Status and honesty note:** This plan was written down in full on 3 December 2026, after the Phase 1–2 analyses had been run (1–2 December 2026). It is therefore a *documented* analysis plan, not a prospective pre-registration, and it is labelled as such everywhere it is cited. Its purpose is to fix, in writing, the exact analytic choices that produced the published numbers, to log every deviation and post-hoc decision openly, and to govern any future re-runs and extensions: from this version onward, changes to the choices below require a version increment here **before** the changed analysis is run.

## 1. Research questions

1. How do the demographic profiles, reported reaction spectra and serious-outcome proportions of pregabalin and gabapentin primary-suspect FAERS reports compare?
2. Which MedDRA Preferred Terms (PTs) show comparative disproportionality between the two drugs, and which of those signals survive a data-quality sensitivity analysis?
3. In adults aged 65+, how do falls, fractures, sedation-cluster terms and serious outcomes compare?
4. In a dedicated sample, how often are sedative and other high-risk drug classes co-listed, overall and within serious / death-outcome strata?

## 2. Data and cohort definitions

- Source: openFDA `drug/event` API (FDA FAERS), unauthenticated, polite rate limiting.
- Main cohort: 10,000 most recent reports per drug mentioning the generic name; keep exact generic-name matches coded primary suspect (`drugcharacterization == "1"`); deduplicate by `safetyreportid` keeping the highest `safetyreportversion`; exclude reports listing both drugs as suspect (mutually exclusive cohorts).
- Co-medication cohort: 3,000 most recent raw reports per drug scanned with the same primary-suspect rule; all co-listed products retained.
- No exposure denominator exists; all outputs are reporting measures.

## 3. Analytic choices (fixed for v1.0)

- Minimum PT count for disproportionality testing: combined n ≥ 10.
- Effect measures: reporting odds ratio (ROR) and proportional reporting ratio (PRR), gabapentin as reference; Haldane–Anscombe 0.5 correction only when a 2×2 cell is zero.
- Testing: two-sided Fisher exact; Benjamini–Hochberg FDR across all tested PTs; significance threshold FDR < 0.05 with the 95% CI excluding 1.
- **Sensitivity analysis (the key data-quality step):** repeat all signal testing after excluding reports with `n_reactions > 20`. A signal is **robust** only if direction and FDR significance agree in the full and sensitivity cohorts. Non-robust significant PTs are published in `results/artefact_watchlist.csv`, never silently dropped.
- SOC profile: manual primary-SOC mapping of frequent PTs (dictionary in `signal_detection.py`); coverage must be reported with any SOC figure.
- Older adults: age groups 65–74 and 75+ combined; pre-defined sedation cluster (somnolence, sedation, dizziness, confusional state, disorientation, balance disorder, disturbance in attention, memory impairment, loss of consciousness); fracture = any PT containing "fracture"; fall = PT "Fall" or "Fear of falling".
- Co-medication classes: curated generic-name class map in `fetch_comedication.py` (opioids, benzodiazepines, Z-drugs, antidepressants, antipsychotics, muscle relaxants, other sedating agents); individual-drug tabulation merges salt/dosage-form name variants to base names.
- The seriousness logistic model is exploratory/illustrative only and is never used for risk claims.

## 4. Deviations and post-hoc decisions log

| Date | Decision | Reason |
| --- | --- | --- |
| 2026-12-02 | Sensitivity threshold set at >20 reactions per report | Chosen after inspecting the reactions-per-report distribution, which showed a distinct high-count cluster (median ~50 PTs/report). Threshold and its post-hoc origin are disclosed in the report. |
| 2026-12-02 | Gabapentin used as the reference cohort | The processed dataset contains only the two study drugs; a FAERS-wide background ROR is not computable from it and is not claimed. |
| 2026-12-02 | Co-medication analysed in a separate, smaller sample | The main processed dataset does not retain co-listed drugs; re-fetching the full main cohort for this field was disproportionate. Sample definition is stated wherever its numbers are used. |
| 2026-12-02 | Volcano plot drawn from the sensitivity cohort with robust signals only | The full-cohort plot is dominated by cluster artefacts and would mislead at a glance. |
| 2026-12-03 | This plan documented retrospectively | Transparency: the plan formalises choices already executed; future versions will be written before re-runs. |

## 5. Interpretation rules (binding on all outputs)

- Never present a reporting proportion as an incidence or a fatality rate.
- Never present a comparative ROR as a FAERS-wide signal or as clinical relative risk.
- Never draw a fracture conclusion from the older-adult stratum of this dataset (counts 7 vs 4).
- Every figure that depends on the SOC map or the sensitivity cohort must say so in its caption.
