# Comparative Safety Reporting of Pregabalin and Gabapentin in the FDA Adverse Event Reporting System: A Reproducible Disproportionality, Co-Medication and Older-Adult Analysis

**Hamed Haramipour, PharmD**
Provisional pharmacist (AHPRA), Sydney, Australia
Report version 1.0 — 3 December 2026
Code, data and dashboard: pregabalin-pharmacovigilance-openfda (GitHub)

---

## Abstract

**Background.** Pregabalin and gabapentin are widely prescribed gabapentinoids with overlapping pharmacology but different scheduling, pharmacokinetics and real-world use. Regulatory warnings (including the FDA's December 2019 warning on respiratory depression) have kept their post-marketing safety profile under active scrutiny, particularly for misuse, dependence and polysubstance toxicity.

**Objective.** To compare the reporting profiles of pregabalin and gabapentin in recent FDA FAERS data using a fully reproducible pipeline, and to test how sensitive comparative signals are to a high-reaction-count report cluster identified during data-quality checks.

**Methods.** Primary-suspect reports were extracted from the openFDA drug/event API (5,988 reports: pregabalin 4,046; gabapentin 1,942), deduplicated by safety report ID. Comparative (drug-vs-drug) disproportionality was computed for 580 MedDRA Preferred Terms (PTs) with a combined count of at least 10 (reporting odds ratio and proportional reporting ratio, Fisher exact tests, Benjamini–Hochberg false discovery rate control). Because the dataset contains only the two study drugs, gabapentin served as the reference cohort; no FAERS-wide background comparison is claimed. A pre-specified sensitivity analysis excluded reports listing more than 20 reactions; a signal was called robust only if it remained significant, in the same direction, in both cohorts. Pre-specified sub-analyses covered MedDRA System Organ Classes (manual primary-SOC mapping of frequent PTs) and adults aged 65 years and over. Co-medication was analysed in a separate sample of 2,080 primary-suspect reports (pregabalin 1,438; gabapentin 642) in which all co-listed products were mapped to curated sedative and high-risk classes.

**Results.** Pregabalin reports were younger (median age 44 vs 59 years) and more often serious (91.1% vs 85.6%), with higher reported proportions of death (26.3% vs 15.6%) and life-threatening outcomes (16.6% vs 6.5%). Of 321 PTs significant in the full cohort, only 147 (46%) were robust to the sensitivity analysis; 174 were attributable to a cluster of reports carrying implausibly long PT lists (median ~50 PTs per report), which in the raw data manufactured extreme artefacts such as a reporting odds ratio of 142.8 for lower limb fracture. Robust pregabalin-higher signals formed a coherent misuse, dependence and polysubstance pattern: respiratory depression (ROR 14.25), substance use disorder (8.06), drug dependence (4.99), drug use disorder (4.29), drug abuse (3.33), withdrawal syndrome (3.02) and toxicity to various agents (1.80). Robust gabapentin-higher signals included nightmare (ROR 0.04), sedation (0.09) and hyperhidrosis (0.21). In adults 65 years and over, falls were reported more often with pregabalin (6.7% vs 4.0%), while fracture counts were too small (7 vs 4 reports) to support any fracture conclusion. In the co-medication sample, reports with a death outcome almost always listed a sedative or high-risk co-medication (pregabalin 93.5%; gabapentin 82.9%), most often an opioid (66.5% and 50.0% respectively).

**Conclusions.** Within the limits of spontaneous reporting, the dominant reported-harm pattern for both gabapentinoids — and more strongly for pregabalin — is polysubstance toxicity and misuse-related harm rather than single-agent effects. Comparative disproportionality in FAERS is highly vulnerable to report-cluster artefacts; a simple reaction-count sensitivity analysis removed more than half of all apparent signals and should be considered a minimum data-quality step in analyses of this kind.

**Keywords:** pregabalin; gabapentin; pharmacovigilance; FAERS; disproportionality; signal detection; co-medication; older adults

---

## 1. Introduction

Gabapentinoids are ligands of the α2δ subunit of voltage-gated calcium channels, prescribed for neuropathic pain, focal epilepsy, fibromyalgia and anxiety-related conditions. Their use has expanded well beyond approved indications, and with it, reports of misuse, dependence and harm in combination with other central nervous system depressants. In December 2019 the US Food and Drug Administration warned that serious breathing difficulties can occur in patients using gabapentinoids who have respiratory risk factors or who take opioids and other CNS depressants. Australian and international observational work has linked gabapentinoid use in older people to falls and fractures, including a 2024 JAMA Network Open analysis of gabapentinoid dispensing and hip fracture.

Spontaneous reporting systems such as FAERS are the largest accessible source of post-marketing harm reports, but they are also among the easiest data sources to misread: there is no exposure denominator, reporting is stimulated by publicity and regulation, and bulk or follow-up reports can carry very long lists of coded terms that distort term-level statistics. This report was written to do two things at once: to compare the reporting profiles of pregabalin and gabapentin, and to demonstrate — on real data, with a real artefact — why data-quality sensitivity analysis is not optional in disproportionality work.

The work extends the author's PharmD thesis research on pregabalin (analytical method development, published 2023) into post-marketing drug-safety surveillance, and is released as a fully reproducible pipeline with an interactive dashboard.

## 2. Methods

**Data source and cohort.** Reports were retrieved from the openFDA drug/event API (FDA FAERS). For each drug, the 10,000 most recent reports mentioning the drug were collected; only reports in which the drug was coded as the primary suspect (drugcharacterization = 1, exact generic-name match) were retained, deduplicated by safetyreportid (highest version kept). Reports listing both drugs as suspect (n = 135) were excluded so the cohorts are mutually exclusive. The final cohort comprised 5,988 reports (pregabalin 4,046, received 19 Dec 2025 – 30 Sep 2026 in this sample; gabapentin 1,942, 1 Apr – 30 Sep 2026).

**Comparative disproportionality.** For every MedDRA Preferred Term with a combined count of at least 10, a 2×2 table (drug × term present/absent) was constructed and the reporting odds ratio (ROR) and proportional reporting ratio (PRR) computed with 95% confidence intervals, Fisher exact p-values, and Benjamini–Hochberg FDR control across all tested terms. Because the dataset contains only the two study drugs, gabapentin is the reference cohort throughout; estimates are comparative reporting measures, not FAERS-wide signals and not measures of clinical risk.

**Sensitivity analysis for report-cluster artefacts.** During quality checks, a cluster of reports was found to carry implausibly long PT lists (up to 196 terms; median ~50 in the cluster). A sensitivity cohort excluding reports with more than 20 reactions (387 reports, 6.5%) was analysed identically, and a signal was classified as **robust** only if it kept the same direction and FDR significance in both cohorts. Non-robust significant terms were retained in a separate artefact watchlist rather than deleted silently.

**System Organ Class profile.** Frequent PTs were manually mapped to their MedDRA primary System Organ Class (SOC); 79.6% of pregabalin and 74.4% of gabapentin reports contained at least one mapped term. The outcome is the percentage of each drug's reports containing at least one term from each SOC.

**Older-adult sub-analysis.** Reports with patient age group 65–74 or 75+ (pregabalin 669; gabapentin 594) were compared on falls, any fracture term, a pre-defined sedation/CNS cluster (somnolence, sedation, dizziness, confusional state, disorientation, balance disorder, disturbance in attention, memory impairment, loss of consciousness), and serious outcomes, with the 18–64 group as an internal contrast.

**Co-medication sample.** Because the main processed dataset does not retain co-listed drugs, a second sample was fetched (3,000 most recent raw reports per drug scanned; 2,080 primary-suspect reports kept, receive dates 11 Jul – 30 Sep 2026). All other listed products were mapped to curated classes — opioids, benzodiazepines, Z-drugs, antidepressants, antipsychotics, muscle relaxants, other sedating agents — plus a flag for the other gabapentinoid. Salt and dosage-form name variants were merged to base names for individual-drug tabulation.

**Illustrative model.** A logistic-regression classifier of report seriousness (from the original analysis) is reported in the repository for completeness; with a specificity of 5.5% at the default threshold against an 89.3% majority-class baseline, it is an illustration of class-imbalance pitfalls and is not interpreted as a risk model in this report.

**Reporting.** The analysis follows the READUS-PV guidance for reporting disproportionality analyses; a completed mapping checklist, the documented analysis plan, and a data dictionary accompany the code.

## 3. Results

### 3.1 Cohort

Pregabalin reports were substantially younger (median 44 years, IQR 33–63; 34.4% aged 18–44) than gabapentin reports (median 59, IQR 45–72). Sex distribution was similar (~47% female in both). Serious outcomes were reported in 91.1% of pregabalin and 85.6% of gabapentin reports; hospitalisation 36.4% vs 29.7%, death 26.3% vs 15.6%, life-threatening 16.6% vs 6.5%, disabling 10.7% vs 3.9%. These proportions describe reporting, not incidence.

### 3.2 Comparative signals and the artefact problem

580 PTs met the minimum count. In the full cohort, 321 PTs reached FDR significance. After the reaction-count sensitivity analysis, **147 signals remained robust and 174 were classified as cluster-driven artefacts**. The artefact list is instructive: terms with no plausible drug-specific mechanism — *Helicobacter infection* (full-cohort ROR 142.8), *Type 2 diabetes mellitus* (143.9), *Lower limb fracture* (142.8), *Duodenal ulcer perforation* (151.1) — appeared as the "strongest" signals in the raw analysis purely because the high-PT-count cluster sat almost entirely in one drug's sample.

The robust pregabalin-higher signals, by contrast, are clinically coherent: respiratory depression (55 vs 2 reports; ROR 14.25, 95% CI 3.47–58.47), substance use disorder (210 vs 14; 8.06), altered state of consciousness (83 vs 8; 5.40), drug dependence (105 vs 11; 4.99), miosis (62 vs 7; 4.59 — itself a marker of opioid co-toxicity), drug use disorder (224 vs 28; 4.29), drug abuse (260 vs 42; 3.33), withdrawal syndrome (70 vs 12; 3.02) and toxicity to various agents (571 vs 174; 1.80). Robust gabapentin-higher signals were nightmare (7 vs 83; ROR 0.04), sedation (18 vs 96; 0.09) and hyperhidrosis (45 vs 104; 0.21). At SOC level, the largest gaps were psychiatric disorders (30.5% vs 23.4% of reports), respiratory disorders (7.9% vs 4.3%) and musculoskeletal disorders (5.3% vs 2.3%), consistent with the term-level pattern.

### 3.3 Older adults

Among reports for patients aged 65+, falls were reported in 6.7% of pregabalin reports versus 4.0% of gabapentin reports, and fall-or-fracture in 7.0% versus 4.2%. Sedation-cluster reporting was identical (20.5% vs 20.4%). Fracture terms alone were rare in this age group (7 vs 4 reports), so no fracture conclusion is drawn; notably, the large all-ages pregabalin fracture count (162 reports) sits almost entirely in the 18–64 group inside the high-PT-count cluster — an artefact, not an older-adult finding. Death was reported in 7.2% of older pregabalin reports versus 19.4% of older gabapentin reports, a contrast that is not interpretable as comparative risk given confounding by indication, co-medication and reporting behaviour.

### 3.4 Co-medication

Across all sampled reports, at least one sedative or high-risk class was co-listed in 64.2% of pregabalin and 59.5% of gabapentin reports (opioids 35.1% and 24.9%; benzodiazepines 30.3% and 24.0%). Among reports with a death outcome, the proportions rose sharply: any sedative/high-risk class 93.5% (pregabalin, n = 400) and 82.9% (gabapentin, n = 70); opioids 66.5% and 50.0%; benzodiazepines 47.5% and 48.6%. The most frequent individual co-drugs were diazepam (16.2%), oxycodone (13.5%), tramadol (13.5%), quetiapine (13.2%) and morphine (12.9%) for pregabalin, and duloxetine (15.6%), morphine (15.4%), amitriptyline (15.1%) and venlafaxine (14.6%) for gabapentin. The other gabapentinoid was co-listed in 6.2% of pregabalin and 8.7% of gabapentin reports.

## 4. Discussion

Three conclusions are supported. First, the robust comparative pattern is one of **misuse, dependence and polysubstance toxicity concentrated in pregabalin reports**, coherent across term-level signals, SOC profile and the co-medication analysis, and consistent with pregabalin's scheduling status and the FDA's 2019 respiratory-depression warning. Second, **fatal gabapentinoid reports in FAERS are overwhelmingly polysubstance reports**; quoting FAERS death proportions as single-drug fatality rates would be a serious misreading, and this dataset shows why, numerically. Third, and methodologically the most transferable point, **more than half of the apparent signals in a naïve disproportionality run were artefacts of a single report cluster**, detectable by a one-line quality check (the distribution of reactions per report) and removable by a transparent sensitivity analysis. Any FAERS analysis that does not report the reactions-per-report distribution should be read with caution.

For practice, the findings reinforce existing guidance rather than change it: review gabapentinoid indications and dose, screen for concurrent opioids, benzodiazepines and other sedatives, plan tapering rather than abrupt cessation where dependence is possible, and give older patients specific falls counselling — while recognising that this dataset cannot quantify how large any of these risks are.

## 5. Limitations

FAERS is a passive system subject to under-reporting, stimulated reporting after warnings and litigation, and enrichment for serious outcomes. There is no exposure denominator, so nothing here is an incidence or a relative clinical risk. Confounding by indication is substantial: the two drugs are prescribed to different populations (reflected in the 15-year median age gap), and co-medication is incompletely captured. Age was missing in roughly a quarter of reports. The comparative design uses one gabapentinoid as the other's reference, which answers a narrower question than a FAERS-wide analysis. The co-medication sample is smaller, more recent and drawn separately from the main cohort; a co-listed drug shows presence in the report, not use at the time of the event. SOC mapping is manual and covers frequent terms only. The high-PT-count cluster was handled by a threshold sensitivity analysis (20 reactions); other thresholds are defensible and the classification of borderline terms could differ under them — which is precisely why both the full and sensitivity tables, and the artefact watchlist, are published.

## 6. Conclusions

A reproducible, sensitivity-checked comparison of FAERS reports finds a coherent misuse/dependence/polysubstance pattern that is stronger for pregabalin than gabapentin, an older-adult falls signal that reporting data can raise but not quantify, and a stark demonstration that report-cluster artefacts can dominate naïve signal detection. The pipeline, dashboard and full result tables are published so that every number in this report can be regenerated and challenged.

## Data and code availability

All code (fetch, analysis, signal detection, co-medication, dashboard), the processed datasets, result tables, figures, the documented analysis plan, a data dictionary and the READUS-PV mapping checklist are in the project repository. FAERS data are public via the openFDA API; FAERS records are unvalidated spontaneous reports and do not establish causality.

## Selected references

1. US Food and Drug Administration. FDA warns about serious breathing problems with seizure and nerve pain medicines gabapentin and pregabalin. Drug Safety Communication, 19 December 2019.
2. Scuri S, et al.; and Centre for Medicine Use and Safety, Monash University. Gabapentinoid dispensing and risk of hip fracture — cohort analysis, JAMA Network Open, 2024. *(Full citation verified in the supervisor dossier held with this project.)*
3. Fusar-Poli P, et al. READUS-PV: Reporting of Disproportionality Analysis in Pharmacovigilance — reporting guidance for disproportionality analyses of spontaneous reporting data.
4. openFDA. Drug Adverse Event API documentation and terms. https://open.fda.gov
5. Souri E, Haramipour H, Barazandeh Tehrani M, Shabani Ravari N, Hariri R. Spectrofluorimetric determination method for pregabalin in dosage forms using 9-fluorenylmethyl chloroformate. Iranian Journal of Pharmaceutical Sciences 2023;19(4):350–359. DOI 10.22037/ijps.v19i4.43503.

*Competing interests: none declared. Funding: none. This report is an independent research portfolio work and is not affiliated with the FDA, TGA or any university.*
