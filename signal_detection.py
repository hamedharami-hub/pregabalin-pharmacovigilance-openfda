#!/usr/bin/env python3
"""
Comparative disproportionality (signal detection) + older-adults sub-analysis.

Phase 1 upgrade, added 2026-12-02.

IMPORTANT METHODS NOTE
----------------------
The processed dataset contains ONLY pregabalin and gabapentin primary-suspect
reports, not the full FAERS background. A classic ROR against "all other drugs
in FAERS" therefore cannot be computed from this sample alone. What is computed
here is a *comparative* (drug-vs-drug) disproportionality: for each MedDRA
Preferred Term, pregabalin is compared against gabapentin as the reference
cohort (and vice versa by symmetry, ROR_gabapentin = 1 / ROR_pregabalin).
This is a legitimate, clearly-labelled comparative signal analysis between two
closely related gabapentinoids. It must NOT be read as a FAERS-wide signal.

Outputs:
  results/signal_table.csv          full comparative ROR/PRR table (PTs with total n >= 10)
  results/soc_summary.csv           System Organ Class summary (manual SOC map, top PTs)
  results/older_adults_summary.csv  age 65+ sub-analysis tables
  figures/fig4_volcano.png
  figures/fig5_soc_heatmap.png
  figures/fig6_older_adults.png
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import chi2_contingency, fisher_exact

PROJECT = Path(__file__).resolve().parent
DATA = PROJECT / "data" / "adverse_events_sample.csv"
RESULTS = PROJECT / "results"
FIGURES = PROJECT / "figures"
RESULTS.mkdir(exist_ok=True)
FIGURES.mkdir(exist_ok=True)

PALETTE = {"Pregabalin": "#1B6B93", "Gabapentin": "#D95F02"}

# --- Manual MedDRA SOC mapping for the most frequent PTs (top ~70) ----------
# Mapping follows MedDRA primary SOC for each Preferred Term. Only PTs in this
# dictionary enter the SOC figure; coverage is reported in soc_summary.csv.
SOC_MAP = {
    "Toxicity to various agents": "Injury, poisoning and procedural complications",
    "Drug ineffective": "General disorders and administration site conditions",
    "Off label use": "Injury, poisoning and procedural complications",
    "Product use in unapproved indication": "Injury, poisoning and procedural complications",
    "Dizziness": "Nervous system disorders",
    "Fatigue": "General disorders and administration site conditions",
    "Drug abuse": "Psychiatric disorders",
    "Drug use disorder": "Psychiatric disorders",
    "Substance use disorder": "Psychiatric disorders",
    "Somnolence": "Nervous system disorders",
    "Dyspnoea": "Respiratory, thoracic and mediastinal disorders",
    "Nausea": "Gastrointestinal disorders",
    "Hyperhidrosis": "Skin and subcutaneous tissue disorders",
    "Sedation": "Nervous system disorders",
    "Nightmare": "Psychiatric disorders",
    "Condition aggravated": "General disorders and administration site conditions",
    "Completed suicide": "Psychiatric disorders",
    "Headache": "Nervous system disorders",
    "Pain": "General disorders and administration site conditions",
    "Overdose": "Injury, poisoning and procedural complications",
    "Prescribed overdose": "Injury, poisoning and procedural complications",
    "Intentional overdose": "Injury, poisoning and procedural complications",
    "Accidental overdose": "Injury, poisoning and procedural complications",
    "Withdrawal syndrome": "General disorders and administration site conditions",
    "Drug withdrawal syndrome": "General disorders and administration site conditions",
    "Drug dependence": "Psychiatric disorders",
    "Suicidal ideation": "Psychiatric disorders",
    "Suicide attempt": "Psychiatric disorders",
    "Death": "General disorders and administration site conditions",
    "Fall": "Injury, poisoning and procedural complications",
    "Lower limb fracture": "Injury, poisoning and procedural complications",
    "Fracture": "Injury, poisoning and procedural complications",
    "Confusional state": "Psychiatric disorders",
    "Disorientation": "Psychiatric disorders",
    "Memory impairment": "Nervous system disorders",
    "Amnesia": "Nervous system disorders",
    "Tremor": "Nervous system disorders",
    "Seizure": "Nervous system disorders",
    "Epilepsy": "Nervous system disorders",
    "Paraesthesia": "Nervous system disorders",
    "Hypoaesthesia": "Nervous system disorders",
    "Peripheral swelling": "General disorders and administration site conditions",
    "Oedema peripheral": "General disorders and administration site conditions",
    "Weight increased": "Investigations",
    "Diarrhoea": "Gastrointestinal disorders",
    "Vomiting": "Gastrointestinal disorders",
    "Constipation": "Gastrointestinal disorders",
    "Dry mouth": "Gastrointestinal disorders",
    "Rash": "Skin and subcutaneous tissue disorders",
    "Pruritus": "Skin and subcutaneous tissue disorders",
    "Respiratory depression": "Respiratory, thoracic and mediastinal disorders",
    "Respiratory failure": "Respiratory, thoracic and mediastinal disorders",
    "Cardiac arrest": "Cardiac disorders",
    "Hypotension": "Vascular disorders",
    "Bradycardia": "Cardiac disorders",
    "Unresponsive to stimuli": "Nervous system disorders",
    "Coma": "Nervous system disorders",
    "Loss of consciousness": "Nervous system disorders",
    "Disturbance in attention": "Psychiatric disorders",
    "Aggression": "Psychiatric disorders",
    "Anxiety": "Psychiatric disorders",
    "Depression": "Psychiatric disorders",
    "Insomnia": "Psychiatric disorders",
    "Hallucination": "Psychiatric disorders",
    "Euphoric mood": "Psychiatric disorders",
    "Feeling abnormal": "General disorders and administration site conditions",
    "Malaise": "General disorders and administration site conditions",
    "Asthenia": "General disorders and administration site conditions",
    "Gait disturbance": "General disorders and administration site conditions",
    "Balance disorder": "Nervous system disorders",
    "Muscle spasms": "Musculoskeletal and connective tissue disorders",
    "Arthralgia": "Musculoskeletal and connective tissue disorders",
    "Back pain": "Musculoskeletal and connective tissue disorders",
    "Urinary retention": "Renal and urinary disorders",
    "Acute kidney injury": "Renal and urinary disorders",
    "Exposure during pregnancy": "Injury, poisoning and procedural complications",
    "Foetal exposure during pregnancy": "Injury, poisoning and procedural complications",
    "Product prescribing issue": "Injury, poisoning and procedural complications",
    "Wrong technique in product usage process": "Injury, poisoning and procedural complications",
    "Underdose": "Injury, poisoning and procedural complications",
    "Prescribed underdose": "Injury, poisoning and procedural complications",
    "Therapy non-responder": "General disorders and administration site conditions",
    "Adverse drug reaction": "General disorders and administration site conditions",
    "Drug interaction": "General disorders and administration site conditions",
    "Intentional product misuse": "Injury, poisoning and procedural complications",
    "Product use issue": "Injury, poisoning and procedural complications",
}

FALL_FRACTURE_TERMS = ["Fall", "Fear of falling"]
SEDATION_TERMS = ["Somnolence", "Sedation", "Dizziness", "Confusional state",
                  "Disorientation", "Balance disorder", "Disturbance in attention",
                  "Memory impairment", "Loss of consciousness"]


def split_terms(v: str) -> list[str]:
    return [t.strip() for t in str(v).split(";") if t.strip()]


def bh_fdr(pvals: np.ndarray) -> np.ndarray:
    n = len(pvals)
    order = np.argsort(pvals)
    ranked = pvals[order] * n / (np.arange(n) + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(n)
    out[order] = np.clip(ranked, 0, 1)
    return out


def main() -> None:
    df = pd.read_csv(DATA, dtype={"safetyreportid": str})
    df["term_list"] = df["reactions"].fillna("").map(split_terms)
    cohorts = {d: df[df["drug"] == d] for d in ["Pregabalin", "Gabapentin"]}
    n_p, n_g = len(cohorts["Pregabalin"]), len(cohorts["Gabapentin"])

    cnt = {d: Counter(t for terms in sub["term_list"] for t in set(terms))
           for d, sub in cohorts.items()}

    rows = []
    all_terms = set(cnt["Pregabalin"]) | set(cnt["Gabapentin"])
    for term in all_terms:
        a = cnt["Pregabalin"].get(term, 0)
        c = cnt["Gabapentin"].get(term, 0)
        if a + c < 10:
            continue
        b, d = n_p - a, n_g - c
        # Haldane-Anscombe correction only when a zero cell is present
        aa, bb, cc, dd = (a, b, c, d) if min(a, b, c, d) > 0 else (a + .5, b + .5, c + .5, d + .5)
        ror = (aa * dd) / (bb * cc)
        se = math.sqrt(1 / aa + 1 / bb + 1 / cc + 1 / dd)
        lo, hi = math.exp(math.log(ror) - 1.96 * se), math.exp(math.log(ror) + 1.96 * se)
        prr = (a / (a + b)) / (c / (c + d)) if c > 0 else np.nan
        try:
            p = fisher_exact([[a, b], [c, d]])[1]
        except Exception:
            p = chi2_contingency([[a, b], [c, d]])[1]
        rows.append(dict(reaction=term, soc=SOC_MAP.get(term, "Other / unmapped"),
                         n_pregabalin=a, n_gabapentin=c, n_total=a + c,
                         pct_pregabalin=100 * a / n_p, pct_gabapentin=100 * c / n_g,
                         ror_preg_vs_gab=ror, ror_ci_low=lo, ror_ci_high=hi, prr=prr, p_value=p))
    sig = pd.DataFrame(rows).sort_values("ror_preg_vs_gab", ascending=False).reset_index(drop=True)
    sig["p_fdr"] = bh_fdr(sig["p_value"].to_numpy())
    sig["log2_ror"] = np.log2(sig["ror_preg_vs_gab"])
    sig["neglog10_fdr"] = -np.log10(sig["p_fdr"].clip(lower=1e-300))
    sig["signal_direction"] = np.where(
        (sig["ror_ci_low"] > 1) & (sig["p_fdr"] < 0.05), "Higher in pregabalin",
        np.where((sig["ror_ci_high"] < 1) & (sig["p_fdr"] < 0.05), "Higher in gabapentin", "No clear difference"))
    sig.to_csv(RESULTS / "signal_table.csv", index=False)

    # ---- Sensitivity analysis: exclude high-reaction-count outlier reports ----
    # A cluster of reports carries an implausibly long Preferred Term list
    # (median ~50 PTs per report, max 196). These bulk-style reports inflate
    # hundreds of unrelated PTs for one drug. Sensitivity cohort: n_reactions <= 20
    # (excludes 387 of 5,988 reports, 6.5%). A signal is called ROBUST only if it
    # keeps the same direction and significance in both cohorts.
    df_sens = df[df["n_reactions"] <= 20]
    cohorts_s = {d: df_sens[df_sens["drug"] == d] for d in ["Pregabalin", "Gabapentin"]}
    cnt_s = {d: Counter(t for terms in sub["term_list"] for t in set(terms))
             for d, sub in cohorts_s.items()}
    sens_rows = {}
    for term in sig["reaction"]:
        a = cnt_s["Pregabalin"].get(term, 0); c = cnt_s["Gabapentin"].get(term, 0)
        b, d_ = len(cohorts_s["Pregabalin"]) - a, len(cohorts_s["Gabapentin"]) - c
        aa, bb, cc, dd = (a, b, c, d_) if min(a, b, c, d_) > 0 else (a + .5, b + .5, c + .5, d_ + .5)
        ror_s = (aa * dd) / (bb * cc)
        se_s = math.sqrt(1 / aa + 1 / bb + 1 / cc + 1 / dd)
        try:
            p_s = fisher_exact([[a, b], [c, d_]])[1]
        except Exception:
            p_s = np.nan
        sens_rows[term] = (a, c, ror_s, math.exp(math.log(ror_s) - 1.96 * se_s),
                           math.exp(math.log(ror_s) + 1.96 * se_s), p_s)
    sig["n_preg_sens"] = sig["reaction"].map(lambda t: sens_rows[t][0])
    sig["n_gab_sens"] = sig["reaction"].map(lambda t: sens_rows[t][1])
    sig["ror_sens"] = sig["reaction"].map(lambda t: sens_rows[t][2])
    sig["ror_sens_low"] = sig["reaction"].map(lambda t: sens_rows[t][3])
    sig["ror_sens_high"] = sig["reaction"].map(lambda t: sens_rows[t][4])
    sig["p_sens"] = sig["reaction"].map(lambda t: sens_rows[t][5])
    sig["p_sens_fdr"] = bh_fdr(sig["p_sens"].fillna(1).to_numpy())
    sig["robust"] = (
        ((sig["signal_direction"] == "Higher in pregabalin") & (sig["ror_sens_low"] > 1) & (sig["p_sens_fdr"] < 0.05)) |
        ((sig["signal_direction"] == "Higher in gabapentin") & (sig["ror_sens_high"] < 1) & (sig["p_sens_fdr"] < 0.05)))
    sig.to_csv(RESULTS / "signal_table.csv", index=False)
    artefacts = sig[(sig["signal_direction"] != "No clear difference") & (~sig["robust"])]
    artefacts.to_csv(RESULTS / "artefact_watchlist.csv", index=False)
    print(f"Sensitivity cohort: {len(df_sens)} reports (excluded {len(df) - len(df_sens)} high-PT-count reports)")
    print(f"Robust signals: {int(sig['robust'].sum())} of {int((sig['signal_direction'] != 'No clear difference').sum())} significant PTs")
    print(f"Cluster-driven artefacts (significant in full, not robust): {len(artefacts)}")

    # Volcano is drawn from the SENSITIVITY cohort (cleaner, more credible)
    sig["log2_ror"] = np.log2(sig["ror_sens"])
    sig["neglog10_fdr"] = -np.log10(sig["p_sens_fdr"].clip(lower=1e-300))
    sig["signal_direction"] = np.where(
        sig["robust"] & (sig["ror_sens_low"] > 1), "Higher in pregabalin",
        np.where(sig["robust"] & (sig["ror_sens_high"] < 1), "Higher in gabapentin", "No clear difference"))

    # ---- Volcano plot ----
    plt.rcParams.update({"font.family": "DejaVu Sans", "axes.spines.top": False, "axes.spines.right": False})
    fig, ax = plt.subplots(figsize=(11, 7), dpi=150)
    colours = {"Higher in pregabalin": PALETTE["Pregabalin"], "Higher in gabapentin": PALETTE["Gabapentin"],
               "No clear difference": "#B0B0B0"}
    for label, sub in sig.groupby("signal_direction"):
        ax.scatter(sub["log2_ror"], sub["neglog10_fdr"], s=28 + sub["n_total"] * 0.25,
                   c=colours[label], alpha=0.78, label=f"{label} (n={len(sub)})", edgecolors="white", linewidths=0.4)
    ax.axvline(0, color="#888", lw=1, ls=":")
    ax.axhline(-math.log10(0.05), color="#888", lw=1, ls=":")
    _lab = sig[(sig["signal_direction"] != "No clear difference") &
               (sig[["n_preg_sens", "n_gab_sens"]].min(axis=1) >= 5)].copy()
    _lab["score"] = _lab["neglog10_fdr"] + _lab["log2_ror"].abs()
    label_rows = _lab.sort_values("score", ascending=False).head(12)
    for _, r in label_rows.iterrows():
        ax.annotate(r["reaction"], (r["log2_ror"], r["neglog10_fdr"]), fontsize=7.5,
                    xytext=(4, 4), textcoords="offset points")
    ax.set_xlabel("log2 comparative ROR  (pregabalin vs gabapentin as reference)")
    ax.set_ylabel("-log10 p-value (Benjamini-Hochberg FDR)")
    ax.set_title("Comparative disproportionality: pregabalin vs gabapentin\n"
                 "Sensitivity cohort (reports with <=20 reactions); robust signals only — not a FAERS-wide signal", fontsize=11, weight="bold")
    ax.legend(loc="upper left", fontsize=8.5, frameon=False)
    fig.tight_layout(); fig.savefig(FIGURES / "fig4_volcano.png", bbox_inches="tight"); plt.close(fig)

    # ---- SOC summary + heatmap (% of reports with >=1 PT in SOC, by drug) ----
    soc_rows = []
    for drug, sub in cohorts.items():
        by_soc = defaultdict(int)
        mapped_reports = 0
        for terms in sub["term_list"]:
            socs = {SOC_MAP[t] for t in set(terms) if t in SOC_MAP}
            if socs:
                mapped_reports += 1
            for s in socs:
                by_soc[s] += 1
        for soc, k in by_soc.items():
            soc_rows.append(dict(drug=drug, soc=soc, n_reports_with_soc=k,
                                 pct_of_drug_reports=100 * k / len(sub)))
        soc_rows.append(dict(drug=drug, soc="_coverage_mapped_reports", n_reports_with_soc=mapped_reports,
                             pct_of_drug_reports=100 * mapped_reports / len(sub)))
    soc_df = pd.DataFrame(soc_rows)
    soc_df.to_csv(RESULTS / "soc_summary.csv", index=False)
    piv = (soc_df[soc_df["soc"] != "_coverage_mapped_reports"]
           .pivot(index="soc", columns="drug", values="pct_of_drug_reports")
           .reindex(columns=["Pregabalin", "Gabapentin"]).fillna(0)
           .sort_values("Pregabalin", ascending=True))
    fig, ax = plt.subplots(figsize=(9.5, max(5.5, 0.52 * len(piv))), dpi=150)
    im = ax.imshow(piv.to_numpy(), cmap="YlOrBr", aspect="auto")
    ax.set_xticks(range(2)); ax.set_xticklabels(["Pregabalin", "Gabapentin"])
    ax.set_yticks(range(len(piv))); ax.set_yticklabels(piv.index, fontsize=8.5)
    for i in range(len(piv)):
        for j in range(2):
            ax.text(j, i, f"{piv.iloc[i, j]:.1f}%", ha="center", va="center", fontsize=8.5)
    ax.set_title("Reports with at least one mapped reaction, by MedDRA System Organ Class\n"
                 "(manual primary-SOC mapping of frequent Preferred Terms)", fontsize=10.5, weight="bold")
    fig.colorbar(im, ax=ax, shrink=0.85, label="% of drug reports")
    fig.tight_layout(); fig.savefig(FIGURES / "fig5_soc_heatmap.png", bbox_inches="tight"); plt.close(fig)

    # ---- Older adults (65+) sub-analysis ----
    older = df[df["age_group"].isin(["65-74", "75+"])]
    younger = df[df["age_group"].isin(["18-44", "45-64"])]
    out_rows = []
    def cluster_rate(sub, terms=None, contains=None):
        def hit(terms_list):
            s = set(terms_list)
            if contains:
                return any(any(k.lower() in t.lower() for k in contains) for t in s)
            return bool(s & set(terms))
        return sub["term_list"].map(hit).mean() * 100, int(sub["term_list"].map(hit).sum())
    groups = {"All ages": df, "Age 65+": older, "Age 18-64": younger}
    for gname, g in groups.items():
        for drug in ["Pregabalin", "Gabapentin"]:
            sub = g[g["drug"] == drug]
            if len(sub) == 0:
                continue
            fall_pct, fall_n = cluster_rate(sub, FALL_FRACTURE_TERMS)
            frac_pct, frac_n = cluster_rate(sub, contains=["fracture"])
            fallfrac_pct, fallfrac_n = cluster_rate(sub, FALL_FRACTURE_TERMS), None
            both = sub["term_list"].map(lambda ts: bool(set(ts) & set(FALL_FRACTURE_TERMS)) or any("fracture" in t.lower() for t in ts))
            sed_pct, sed_n = cluster_rate(sub, SEDATION_TERMS)
            out_rows.append(dict(group=gname, drug=drug, n_reports=len(sub),
                                 serious_pct=100 * sub["serious"].mean(),
                                 death_pct=100 * sub["seriousnessdeath"].mean(),
                                 hospitalization_pct=100 * sub["seriousnesshospitalization"].mean(),
                                 fall_n=fall_n, fall_pct=fall_pct,
                                 any_fracture_n=frac_n, any_fracture_pct=frac_pct,
                                 fall_or_fracture_n=int(both.sum()), fall_or_fracture_pct=100 * both.mean(),
                                 sedation_cluster_n=sed_n, sedation_cluster_pct=sed_pct,
                                 median_age=float(sub["age_years"].median())))
    older_df = pd.DataFrame(out_rows)
    older_df.to_csv(RESULTS / "older_adults_summary.csv", index=False)

    # Figure 6: older adults panels
    o = older_df[older_df["group"] == "Age 65+"].set_index("drug")
    y_ = older_df[older_df["group"] == "Age 18-64"].set_index("drug")
    metrics = [("fall_or_fracture_pct", "Fall or\nfracture"), ("sedation_cluster_pct", "Sedation /\nCNS cluster"),
               ("serious_pct", "Any\nserious"), ("hospitalization_pct", "Hospital-\nization"), ("death_pct", "Death")]
    fig, ax = plt.subplots(figsize=(11, 5.4), dpi=150)
    x = np.arange(len(metrics)); w = 0.19
    for i, (drug, colour) in enumerate(PALETTE.items()):
        for j, (src, ls) in enumerate([(o, "-"), (y_, "--")]):
            vals = [src.loc[drug, m] for m, _ in metrics]
            off = (i - 0.5) * (w + 0.02) + (j - 0.5) * w
            bars = ax.bar(x + off, vals, width=w, color=colour, alpha=1 if j == 0 else 0.45,
                          label=f"{drug} {'65+' if j == 0 else '18-64'}")
            for bar, v in zip(bars, vals):
                ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 1.2, f"{v:.1f}%", ha="center", fontsize=7)
    ax.set_xticks(x); ax.set_xticklabels([lbl for _, lbl in metrics])
    ax.set_ylabel("% of reports in age group")
    ax.set_title("Older adults (65+) vs adults 18-64: falls/fracture, sedation cluster and serious outcomes",
                 fontsize=11, weight="bold")
    ax.legend(fontsize=8.5, frameon=False, ncol=4, loc="upper left")
    ax.set_ylim(0, max(older_df["serious_pct"].max() * 1.18, 60))
    fig.tight_layout(); fig.savefig(FIGURES / "fig6_older_adults.png", bbox_inches="tight"); plt.close(fig)

    # ---- Console summary ----
    print("=" * 78)
    print("PHASE 1 — COMPARATIVE SIGNAL DETECTION (pregabalin vs gabapentin reference)")
    print("=" * 78)
    print(f"PTs analysed (total n>=10): {len(sig)}")
    print(f"Higher in pregabalin (CI>1, FDR<0.05): {(sig['signal_direction']=='Higher in pregabalin').sum()}")
    print(f"Higher in gabapentin  (CI<1, FDR<0.05): {(sig['signal_direction']=='Higher in gabapentin').sum()}")
    print("\nTop 12 ROBUST pregabalin-higher (sensitivity ROR):")
    rob_p = sig[sig["signal_direction"] == "Higher in pregabalin"].sort_values("ror_sens", ascending=False)
    for _, r in rob_p.head(12).iterrows():
        print(f"  {r['reaction']}: ROR {r['ror_sens']:.2f} ({r['ror_sens_low']:.2f}-{r['ror_sens_high']:.2f}), sens n={int(r['n_preg_sens'])} vs {int(r['n_gab_sens'])}")
    print("\nTop 12 ROBUST gabapentin-higher (sensitivity ROR):")
    rob_g = sig[sig["signal_direction"] == "Higher in gabapentin"].sort_values("ror_sens")
    for _, r in rob_g.head(12).iterrows():
        print(f"  {r['reaction']}: ROR {r['ror_sens']:.2f} ({r['ror_sens_low']:.2f}-{r['ror_sens_high']:.2f}), sens n={int(r['n_preg_sens'])} vs {int(r['n_gab_sens'])}")
    print("\nLargest cluster-driven artefacts (full-cohort ROR, not robust):")
    for _, r in artefacts.reindex(artefacts["ror_preg_vs_gab"].sort_values(ascending=False).index).head(8).iterrows():
        print(f"  {r['reaction']}: full ROR {r['ror_preg_vs_gab']:.1f}, sens ROR {r['ror_sens']:.2f}, n={int(r['n_pregabalin'])} vs {int(r['n_gabapentin'])}")
    print("\nOlder adults (65+):")
    print(older_df[older_df["group"] == "Age 65+"].to_string(index=False))
    cov = soc_df[soc_df["soc"] == "_coverage_mapped_reports"]
    print("\nSOC mapping coverage:")
    print(cov.to_string(index=False))


if __name__ == "__main__":
    main()
