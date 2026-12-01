# Pregabalin vs. Gabapentin Pharmacovigilance Comparison (FDA FAERS / openFDA)

## Research Question & Background

How do the demographic profiles, reported adverse-event spectra, and serious-outcome proportions compare between **pregabalin** and **gabapentin** in recent post-marketing spontaneous reports submitted to the U.S. FDA Adverse Event Reporting System (FAERS)? Pregabalin and gabapentin are structurally related gabapentinoids (ligands of the $\alpha_2\delta$ subunit of voltage-gated calcium channels) widely prescribed for neuropathic pain, focal epilepsy, fibromyalgia, and anxiety-related conditions. Despite overlapping pharmacology, the two agents differ in pharmacokinetic linearity, regulatory scheduling (pregabalin is a Schedule V controlled substance in the United States), and real-world prescribing patterns—factors that have prompted ongoing pharmacovigilance interest in CNS depression, respiratory compromise, off-label prescribing, and misuse/polysubstance toxicity. This reproducible portfolio project extends the author's PharmD thesis background in **pregabalin analytical and pharmaceutical research** into post-marketing clinical drug-safety surveillance using public openFDA data.

---

## Methods Summary

- **Data Source:** openFDA `drug/event` API (`https://api.fda.gov/drug/event.json`, exposing FDA FAERS reports), queried without an API key on **2026-12-01 (UTC)** under polite rate limiting (`0.35 s` pause between pages; `< 3 requests/sec`).
- **Sampling Strategy:** For each drug, the pipeline queried `patient.drug.openfda.generic_name:"PREGABALIN"` and `patient.drug.openfda.generic_name:"GABAPENTIN"` sorted by `receivedate:desc`, paginating until **10,000 most recent raw reports per drug** were collected. Because unauthenticated openFDA requests reject `limit >= 1000` with HTTP `403 API_KEY_MISSING`, `fetch_data.py` paginates with `limit=500` (20 pages per drug), streams each page to keep memory low, and caches raw JSON locally under `data/raw/` (gitignored). Two additional lightweight `count=receivedate` aggregation queries were executed to obtain multi-year annual FAERS totals (`2004–2026 YTD`) for historical context (`data/annual_counts.csv`).
- **Primary-Suspect Filtering:** Across matched `openfda.generic_name` entries, `drugcharacterization` was reliably populated (`1` = Suspect, `2` = Concomitant, `3` = Interacting). To reduce confounding from bystander concomitant medications—which represented **56.2%** of raw pregabalin mentions (`5,616/10,000`) and **77.7%** of raw gabapentin mentions (`7,767/10,000`)—only reports where the exact matched generic drug was coded as **Primary/Suspect (`drugcharacterization == "1"`)** were retained (`4,181` pregabalin; `2,077` gabapentin). Non-exact matches such as the prodrug *gabapentin enacarbil* (`48` raw gabapentin-query records) were excluded by exact generic-name matching.
- **Deduplication & Overlap Handling:** Within each drug cohort, records were deduplicated by `safetyreportid` retaining the highest `safetyreportversion`. An additional **135 reports** that simultaneously listed both pregabalin and gabapentin as suspect drugs were excluded so the two comparative cohorts remain mutually exclusive and no `safetyreportid` can appear across both train and test splits during modeling.
- **Processed Dataset:** `data/adverse_events_sample.csv` (`5,988` unique primary-suspect reports; `1.11 MB`), containing standardized patient age (`age_years` converted via FAERS `patientonsetageunit` codes `800–805`, implausible values outside `0–120` set missing), age groups (`0-17`, `18-44`, `45-64`, `65-74`, `75+`, `Unknown`), sex, seriousness outcome flags (`serious == "1"` vs `"2"`), deduplicated MedDRA Preferred Terms (`reactions`), and reaction count (`n_reactions`).

---

## Key Findings

All figures below come directly from the end-to-end execution of `fetch_data.py` and `analysis.py` on **2026-12-01**.

### 1. Cohort Overview & Temporal Context

| Metric | Pregabalin | Gabapentin |
| --- | ---: | ---: |
| Total FAERS reports in openFDA (all roles, 2004–2026 YTD) | 274,156 | 370,444 |
| Raw recent reports sampled | 10,000 | 10,000 |
| Primary-suspect reports (after dedup & 135 dual-suspect excluded) | **4,046** | **1,942** |
| Sampled receive-date span | 2025-12-19 to 2026-09-30 | 2026-04-01 to 2026-09-30 |
| Median patient age (known *n* = 2,914 vs. 1,503) | **44.0 yr** (IQR 33.0–63.0) | **59.0 yr** (IQR 45.0–72.0) |
| Reactions per report (median / mean) | 3.0 / 7.33 | 2.0 / 4.63 |
| Peak FAERS annual volume (all roles) | 2019 (22,949 reports) | 2019 (33,026 reports) |
| Full FAERS annual volume: 2023 / 2024 / 2025 / 2026 YTD | 11,950 / 13,557 / 13,014 / 9,581 | 21,474 / 20,769 / 21,588 / 15,356 |

- In our fixed 10,000-report recent sample, pregabalin primary-suspect reports spanned **2025 (`n = 170`)** and **2026 (`n = 3,876`)**, whereas gabapentin's higher total FAERS volume filled all 10,000 raw records within **2026 (`n = 1,942` primary-suspect reports from April–September 2026)**.
- Historically across all FAERS roles, both drugs climbed sharply through **2019** (coinciding with heightened regulatory attention culminating in the FDA's December 2019 gabapentinoid respiratory-depression warning) before stabilizing at roughly 12,000–13,600 reports/year for pregabalin and 20,800–21,600 reports/year for gabapentin during 2023–2025.

![Pregabalin vs. Gabapentin FAERS reporting volume over time](figures/fig1_reports_by_year.png)

### 2. Top Reported Adverse Reactions (MedDRA Preferred Terms)

- **Pregabalin (`n = 4,046`):** Led by *Toxicity to various agents* (**14.2%**, `n = 574`), *Drug ineffective* (**7.7%**, `n = 312`), *Off label use* (**6.9%**, `n = 280`), *Dizziness* (**6.7%**, `n = 271`), and *Fatigue* (**6.6%**, `n = 269`). Notably, misuse- and substance-related Preferred Terms appeared prominently inside the Top 15—*Drug abuse* (**6.5%**, `n = 262`), *Drug use disorder* (**5.5%**, `n = 224`), and *Substance use disorder* (**5.2%**, `n = 210`)—alongside *Somnolence* (**5.9%**, `n = 240`) and *Dyspnoea* (**5.6%**, `n = 226`).
- **Gabapentin (`n = 1,942`):** Led by *Drug ineffective* (**12.4%**, `n = 240`), *Off label use* (**12.1%**, `n = 235`), *Toxicity to various agents* (**9.0%**, `n = 174`), *Product use in unapproved indication* (**8.9%**, `n = 173`), and *Nausea* (**7.1%**, `n = 137`), followed by *Hyperhidrosis* (**5.7%**, `n = 111`), *Somnolence* (**5.6%**, `n = 109`), *Sedation* (**4.9%**, `n = 96`), *Nightmare* (**4.6%**, `n = 90`), *Condition aggravated* (**4.5%**, `n = 88`), and *Completed suicide* (**4.2%**, `n = 82`).

![Top 15 MedDRA adverse reactions comparison](figures/fig2_top_reactions_comparison.png)

### 3. Serious Outcomes & Patient Demographics

| Outcome / Demographic | Pregabalin (`n = 4,046`) | Gabapentin (`n = 1,942`) |
| --- | ---: | ---: |
| **Any Serious Outcome** | **91.1%** (3,687) | **85.6%** (1,662) |
| Hospitalization | **36.4%** (1,472) | **29.7%** (577) |
| Death | **26.3%** (1,064) | **15.6%** (302) |
| Life-Threatening | **16.6%** (673) | **6.5%** (126) |
| Disabling | **10.7%** (432) | **3.9%** (75) |
| Age `0-17` / `18-44` / `45-64` | 3.4% / **34.4%** / 17.7% | 4.3% / 14.2% / **28.4%** |
| Age `65-74` / `75+` / `Unknown` | 6.2% / 10.4% / 28.0% | **13.9%** / **16.7%** / 22.6% |
| Sex: Female / Male / Unknown | 47.5% / 36.3% / 16.2% | 46.3% / 35.2% / 18.5% |

- Pregabalin primary-suspect reports skewed substantially younger (**34.4%** aged `18–44`, median `44.0 yr`) than gabapentin (**59.0%** aged `45+`, median `59.0 yr`), while sex distributions were closely balanced across both drugs (~46–48% female, ~35–36% male).
- Severe outcome flags—including hospitalization (`36.4%` vs `29.7%`), death (`26.3%` vs `15.6%`), and life-threatening events (`16.6%` vs `6.5%`)—were reported at higher proportions in pregabalin primary-suspect reports, likely reflecting the larger share of polysubstance toxicity and misuse-related reports in that sample rather than direct single-agent comparative toxicity.

![Serious outcome rates and demographic distributions](figures/fig3_outcomes_and_demographics.png)

---

## Illustrative Seriousness Model (`scikit-learn` Logistic Regression)

To explore which report-level attributes correlate with a report being classified as **serious (`1`)** vs. **non-serious (`0`)**, a `scikit-learn` logistic regression pipeline was trained on an **80/20 stratified split** (`Train n = 4,790`, `Test n = 1,198`, `random_state = 42`) using `drug`, `age_group`, `sex`, standardized `n_reactions`, and binary indicators for the 10 most frequent MedDRA reactions overall (*Toxicity to various agents*, *Drug ineffective*, *Off label use*, *Somnolence*, *Fatigue*, *Nausea*, *Dizziness*, *Product use in unapproved indication*, *Headache*, and *Drug abuse*).

- **Test-Set Discrimination & Classification:**
  - **ROC-AUC:** `0.818`
  - **Accuracy:** `89.8%` (compared with an **89.3%** majority-class baseline due to heavy class imbalance: `89.3%` of test reports were serious)
  - **Precision / Recall / Specificity / F1 (for `serious = 1`):** `89.8%` / `99.9%` / `5.5%` / `0.946`
  - **Confusion Matrix (`n = 1,198` test reports):** `TN = 7`, `FP = 121`, `FN = 1`, `TP = 1,069`
- **Exploratory Feature Associations (Adjusted Odds Ratios):**
  - Positive correlates of seriousness included higher standardized reaction count (`n_reactions`, `OR = 43.97`, reflecting multi-symptom/polysubstance cases), *Drug abuse* (`OR = 10.92`), *Toxicity to various agents* (`OR = 3.23`), *Product use in unapproved indication* (`OR = 1.62`), and pregabalin vs. gabapentin (`OR = 1.50`).
  - Negative correlates (more common in non-serious reports) included unknown age group (`OR = 0.27`) and routine tolerability terms such as *Headache* (`OR = 0.28`), *Dizziness* (`OR = 0.34`), *Somnolence* (`OR = 0.43`), and *Fatigue* (`OR = 0.44`).

At the default `0.50` threshold, strong class imbalance yields near-100% sensitivity (`99.9%`) but very low specificity (`5.5%`), underscoring why ROC-AUC (`0.818`) and baseline-aware evaluation are essential when interpreting imbalanced pharmacovigilance data.

---

## Limitations

1. **Spontaneous-Reporting Biases:** FAERS is a passive surveillance database subject to under-reporting, stimulated/notoriety reporting following regulatory warnings, and strong enrichment for expedited serious outcomes (explaining the 85–91% serious-report proportions observed here).
2. **No Exposure Denominator or Incidence:** OpenFDA provides numerator counts only—without patient-level prescribing volume or duration of exposure, reporting proportions cannot be interpreted as incidence rates or relative clinical risk.
3. **Confounding by Indication & Polysubstance Exposure:** Pregabalin and gabapentin are prescribed across overlapping but distinct clinical populations and frequently co-occur with opioids, benzodiazepines, or psychiatric medications; high death and *Toxicity to various agents* rates frequently reflect multi-drug overdose scenarios rather than monotherapy toxicity.
4. **Incomplete Metadata & Residual Duplicates:** Patient age was missing in 22.6–28.0% of reports and sex in 16.2–18.5%. While deduplicating by `safetyreportid` removes versioned updates, duplicate submissions entered under distinct report IDs (e.g., separate manufacturer and consumer reports) cannot be fully eliminated without case-narrative linkage.
5. **Unequal Calendar Windows & Illustrative Modeling:** Sampling the 10,000 most recent reports per drug covers ~9.4 months for pregabalin (`2025-12-19` to `2026-09-30`) versus ~6.0 months for gabapentin (`2026-04-01` to `2026-09-30`). The logistic regression model is strictly an **exploratory, illustrative summary of FAERS reporting correlates** and is **not** a validated clinical risk-prediction tool.

---

## How to Reproduce

```bash
# 1. Create and activate a virtual environment (or use your existing Python 3.10+ venv)
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# 2. Fetch recent FAERS reports from openFDA and build data/adverse_events_sample.csv
python fetch_data.py

# 3. Run the analysis, regenerate all 3 figures, and print the KEY FINDINGS block
python analysis.py

# 4. (Optional) Re-execute the Jupyter notebook headlessly with embedded outputs
jupyter nbconvert --to notebook --execute --inplace analysis.ipynb
```

---

## Data Source & Regulatory Disclaimer

Data are obtained from the **openFDA** Drug Adverse Event API (FDA FAERS): [https://open.fda.gov/terms/](https://open.fda.gov/terms/). Per FDA and openFDA guidance, FAERS records represent **unvalidated spontaneous adverse-event reports** and do **not** establish a causal relationship between a drug product and any reported adverse event. Do not rely on openFDA data or this exploratory analysis to make clinical or medical-care decisions.

---

**Author:** Hamed Haramipour, PharmD — pharmacist and researcher.
