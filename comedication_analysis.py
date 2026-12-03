#!/usr/bin/env python3
"""
Phase 2 — co-medication analysis and network figure.

Input:  data/comedication_sample.csv  (from fetch_comedication.py)
Output: results/comedication_summary.csv
        results/comedication_top_drugs.csv
        figures/fig7_comedication_network.png
        figures/fig8_comedication_by_outcome.png
"""
from __future__ import annotations

import math
from collections import Counter
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

PROJECT = Path(__file__).resolve().parent
DATA = PROJECT / "data" / "comedication_sample.csv"
RESULTS = PROJECT / "results"
FIGURES = PROJECT / "figures"
RESULTS.mkdir(exist_ok=True)
FIGURES.mkdir(exist_ok=True)
PALETTE = {"Pregabalin": "#1B6B93", "Gabapentin": "#D95F02"}
CLASS_COLS = None  # filled at runtime


def main() -> None:
    df = pd.read_csv(DATA, dtype={"safetyreportid": str})
    class_cols = [c for c in df.columns if c.startswith("class_")]
    classes = [c[6:] for c in class_cols]

    rows = []
    for drug in ["Pregabalin", "Gabapentin"]:
        sub = df[df["drug"] == drug]
        for outcome_name, mask in [("All reports", np.ones(len(sub), bool)),
                                   ("Serious", sub["serious"] == 1),
                                   ("Death reported", sub["seriousnessdeath"] == 1),
                                   ("Hospitalised", sub["seriousnesshospitalization"] == 1)]:
            s = sub[mask]
            if len(s) == 0:
                continue
            row = {"drug": drug, "stratum": outcome_name, "n_reports": len(s),
                   "any_listed_co_drug_pct": 100 * (s["n_co_drugs"] > 0).mean(),
                   "median_co_drugs": float(s["n_co_drugs"].median()),
                   "any_sedative_class_pct": 100 * (s[class_cols].sum(axis=1) > 0).mean(),
                   "other_gabapentinoid_pct": 100 * s["other_gabapentinoid"].mean()}
            for c, cl in zip(class_cols, classes):
                row[f"{cl}_pct"] = 100 * s[c].mean()
            rows.append(row)
    summary = pd.DataFrame(rows)
    summary.to_csv(RESULTS / "comedication_summary.csv", index=False)

    # Top individual co-reported generics per drug.
    # FAERS lists the same product under several name variants (salt forms and
    # dosage-form suffixes, e.g. "DULOXETINE" / "DULOXETINE HYDROCHLORIDE" /
    # "ACETAMINOPHEN 500MG TABLET"). Normalise by cutting a name at the first
    # salt / dosage-form token so variants merge into one base name.
    import re
    STOP = {"HYDROCHLORIDE", "TABLET", "TABLETS", "CAPSULE", "CAPSULES", "ORAL", "SOLUTION",
            "EXTENDED", "RELEASE", "FILM", "COATED", "INJECTION", "SODIUM", "SULFATE",
            "MESYLATE", "FUMARATE", "MALEATE", "TARTRATE", "PHOSPHATE", "SUCCINATE"}

    def base_name(name: str) -> str:
        toks = re.sub(r"[^A-Z0-9 ]", " ", name.upper()).split()
        out = []
        for t in toks:
            if t in STOP or any(ch.isdigit() for ch in t):
                break
            out.append(t)
        return " ".join(out) or name.upper()

    top_rows = []
    for drug in ["Pregabalin", "Gabapentin"]:
        sub = df[df["drug"] == drug]
        cnt = Counter()
        for v in sub["co_generics"].fillna(""):
            cnt.update({base_name(t.strip()) for t in v.split(";") if t.strip()})
        for name, k in cnt.most_common(25):
            top_rows.append({"drug": drug, "co_generic": name, "n_reports": k,
                             "pct_of_drug_reports": 100 * k / len(sub)})
    pd.DataFrame(top_rows).to_csv(RESULTS / "comedication_top_drugs.csv", index=False)

    # ---- Figure 8: sedative-class co-reporting by outcome stratum ----
    plt.rcParams.update({"font.family": "DejaVu Sans", "axes.spines.top": False, "axes.spines.right": False})
    allr = summary[summary["stratum"] == "All reports"].set_index("drug")
    death = summary[summary["stratum"] == "Death reported"].set_index("drug")
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.2), dpi=150, sharey=True)
    for ax, src, title in [(axes[0], allr, "A. All reports"), (axes[1], death, "B. Reports with death outcome")]:
        x = np.arange(len(classes)); w = 0.36
        for i, drug in enumerate(["Pregabalin", "Gabapentin"]):
            vals = [src.loc[drug, f"{cl}_pct"] for cl in classes]
            bars = ax.bar(x + (i - .5) * w, vals, width=w, color=PALETTE[drug], label=drug)
            for bar, v in zip(bars, vals):
                ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.7, f"{v:.0f}%", ha="center", fontsize=7.5)
        ax.set_xticks(x); ax.set_xticklabels([c.replace(" ", "\n") for c in classes], fontsize=8)
        ax.set_title(title, fontsize=10.5, weight="bold")
        ax.set_ylabel("% of reports listing the class")
        ax.legend(frameon=False, fontsize=9)
    fig.suptitle("Sedative and high-risk co-medication classes co-reported with gabapentinoids (openFDA sample)",
                 fontsize=11.5, weight="bold")
    fig.tight_layout(); fig.savefig(FIGURES / "fig8_comedication_by_outcome.png", bbox_inches="tight"); plt.close(fig)

    # ---- Figure 7: network — index drug -> classes -> top individual drugs ----
    # Circular layout drawn manually (no networkx dependency).
    fig, ax = plt.subplots(figsize=(12, 8), dpi=150)
    ax.axis("off")
    centres = {"Pregabalin": np.array([-3.4, 0.0]), "Gabapentin": np.array([3.4, 0.0])}
    # class nodes on a shared middle column arrangement
    class_pos = {}
    for i, cl in enumerate(classes):
        class_pos[cl] = np.array([0.0, 2.6 - i * 0.75])
    # edges drug->class weighted by % in all reports
    for drug, cx in centres.items():
        for cl in classes:
            pct = float(allr.loc[drug, f"{cl}_pct"])
            if pct < 1:
                continue
            p = class_pos[cl]
            ax.plot([cx[0], p[0]], [cx[1], p[1]], color=PALETTE[drug], lw=0.6 + pct / 6,
                    alpha=0.35, zorder=1)
            mid = (cx + p) / 2
            ax.text(mid[0], mid[1] + 0.09, f"{pct:.0f}%", fontsize=7.5, ha="center", color=PALETTE[drug])
    for drug, cx in centres.items():
        ax.scatter([cx[0]], [cx[1]], s=2600, color=PALETTE[drug], zorder=3, edgecolors="white", linewidths=1.5)
        ax.text(cx[0], cx[1], drug, fontsize=10.5, weight="bold", color="white", ha="center", va="center", zorder=4)
    for cl, p in class_pos.items():
        ax.scatter([p[0]], [p[1]], s=820, color="#444444", zorder=3, edgecolors="white", linewidths=1.2)
        ax.text(p[0], p[1] - 0.34, cl, fontsize=8.5, ha="center", color="#222222")
    ax.set_title("Co-medication network: share of primary-suspect reports listing each sedative / high-risk class\n"
                 "Edge width and label = % of that drug's reports (all-reports stratum, co-medication sample)",
                 fontsize=11, weight="bold")
    fig.tight_layout(); fig.savefig(FIGURES / "fig7_comedication_network.png", bbox_inches="tight"); plt.close(fig)

    print("=" * 78)
    print("PHASE 2 — CO-MEDICATION (sample from fetch_comedication.py)")
    print("=" * 78)
    print(f"Sample: {len(df)} primary-suspect reports "
          f"(pregabalin {(df['drug']=='Pregabalin').sum()}, gabapentin {(df['drug']=='Gabapentin').sum()})")
    print(f"Date span: {df['receivedate'].min()} to {df['receivedate'].max()}")
    cols = ["drug", "stratum", "n_reports", "any_sedative_class_pct", "Opioid_pct",
            "Benzodiazepine_pct", "other_gabapentinoid_pct", "median_co_drugs"]
    print(summary[cols].to_string(index=False))
    print("\nTop co-reported generics:")
    t = pd.DataFrame(top_rows)
    for drug in ["Pregabalin", "Gabapentin"]:
        print(f"[{drug}] " + ", ".join(f"{r.co_generic.title()} {r.pct_of_drug_reports:.1f}%"
                                       for r in t[t["drug"] == drug].head(10).itertuples()))


if __name__ == "__main__":
    main()
