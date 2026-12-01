#!/usr/bin/env python3
"""
Exploratory pharmacovigilance analysis and illustrative seriousness classifier
comparing pregabalin and gabapentin FAERS reports from openFDA.

Author: Hamed Haramipour, PharmD
Input:  data/adverse_events_sample.csv (and data/annual_counts.csv, data/fetch_metadata.json)
Output: figures/fig1_reports_by_year.png
        figures/fig2_top_reactions_comparison.png
        figures/fig3_outcomes_and_demographics.png
        Plain-text KEY FINDINGS summary on stdout
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

# Use headless backend only when executed directly as a script
if __name__ == "__main__":
    matplotlib.use("Agg")

PROJECT_DIR = Path(__file__).resolve().parent
DATA_DIR = PROJECT_DIR / "data"
FIGURES_DIR = PROJECT_DIR / "figures"

SAMPLE_CSV = DATA_DIR / "adverse_events_sample.csv"
ANNUAL_CSV = DATA_DIR / "annual_counts.csv"
METADATA_JSON = DATA_DIR / "fetch_metadata.json"

DRUG_ORDER = ["Pregabalin", "Gabapentin"]
AGE_ORDER = ["0-17", "18-44", "45-64", "65-74", "75+", "Unknown"]
SEX_ORDER = ["Female", "Male", "Unknown"]

PALETTE = {
    "Pregabalin": "#1B6B93",  # Deep teal-blue (colorblind-safe)
    "Gabapentin": "#D95F02",  # Warm burnt orange (colorblind-safe)
}


def configure_plot_style() -> None:
    plt.rcParams.update(
        {
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "axes.edgecolor": "#CCCCCC",
            "axes.linewidth": 0.9,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": True,
            "grid.color": "#E6E6E6",
            "grid.linestyle": "--",
            "grid.linewidth": 0.7,
            "axes.axisbelow": True,
            "font.family": "DejaVu Sans",
            "font.size": 10,
            "axes.titlesize": 11.5,
            "axes.titleweight": "bold",
            "axes.labelsize": 10,
            "legend.frameon": False,
        }
    )


def load_data() -> tuple[pd.DataFrame, pd.DataFrame | None, dict]:
    if not SAMPLE_CSV.exists():
        raise FileNotFoundError(
            f"Missing processed dataset at {SAMPLE_CSV}. Run fetch_data.py first."
        )
    df = pd.read_csv(SAMPLE_CSV, dtype={"safetyreportid": str})
    df["reactions"] = df["reactions"].fillna("")
    df["age_group"] = pd.Categorical(df["age_group"], categories=AGE_ORDER, ordered=True)
    df["sex"] = pd.Categorical(df["sex"], categories=SEX_ORDER, ordered=True)
    df["receivedate_dt"] = pd.to_datetime(df["receivedate"], errors="coerce")
    df["year_month"] = df["receivedate_dt"].dt.to_period("M").astype(str)

    annual_df = pd.read_csv(ANNUAL_CSV) if ANNUAL_CSV.exists() else None
    meta = json.loads(METADATA_JSON.read_text(encoding="utf-8")) if METADATA_JSON.exists() else {}
    return df, annual_df, meta


def split_reactions(series: pd.Series) -> list[list[str]]:
    return [
        [term.strip() for term in str(val).split(";") if term.strip()]
        for val in series
    ]


def compute_top_reactions(df: pd.DataFrame, top_n: int = 15) -> dict[str, pd.DataFrame]:
    """Compute top N MedDRA Preferred Terms (count and % of reports) for each drug."""
    results: dict[str, pd.DataFrame] = {}
    for drug in DRUG_ORDER:
        sub = df[df["drug"] == drug]
        n_reports = len(sub)
        counter: Counter[str] = Counter()
        for terms in split_reactions(sub["reactions"]):
            # Terms are already deduplicated per report in fetch_data.py, but set() guarantees report-level counts
            counter.update(set(terms))
        rows = [
            {"reaction": term, "count": cnt, "pct": 100.0 * cnt / n_reports if n_reports else 0.0}
            for term, cnt in counter.most_common(top_n)
        ]
        results[drug] = pd.DataFrame(rows)
    return results


def compute_summary_tables(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Compute descriptive tables by drug: totals, year, age_group, sex, serious outcomes."""
    tables: dict[str, pd.DataFrame] = {}

    # Overall summary per drug
    overview_rows = []
    for drug in DRUG_ORDER:
        sub = df[df["drug"] == drug]
        n = len(sub)
        known_age = sub["age_years"].dropna()
        overview_rows.append(
            {
                "drug": drug,
                "n_reports": n,
                "date_min": sub["receivedate"].min(),
                "date_max": sub["receivedate"].max(),
                "age_known_n": int(len(known_age)),
                "age_median": float(known_age.median()) if len(known_age) else np.nan,
                "age_iqr_low": float(known_age.quantile(0.25)) if len(known_age) else np.nan,
                "age_iqr_high": float(known_age.quantile(0.75)) if len(known_age) else np.nan,
                "n_reactions_median": float(sub["n_reactions"].median()),
                "n_reactions_mean": float(sub["n_reactions"].mean()),
                "serious_n": int(sub["serious"].sum()),
                "serious_pct": 100.0 * sub["serious"].mean(),
                "hospitalization_n": int(sub["seriousnesshospitalization"].sum()),
                "hospitalization_pct": 100.0 * sub["seriousnesshospitalization"].mean(),
                "death_n": int(sub["seriousnessdeath"].sum()),
                "death_pct": 100.0 * sub["seriousnessdeath"].mean(),
                "lifethreatening_n": int(sub["seriousnesslifethreatening"].sum()),
                "lifethreatening_pct": 100.0 * sub["seriousnesslifethreatening"].mean(),
                "disabling_n": int(sub["seriousnessdisabling"].sum()),
                "disabling_pct": 100.0 * sub["seriousnessdisabling"].mean(),
            }
        )
    tables["overview"] = pd.DataFrame(overview_rows)

    # Sample reports by year
    tables["sample_by_year"] = (
        df.groupby(["year", "drug"], observed=False)
        .size()
        .unstack(fill_value=0)
        .reindex(columns=DRUG_ORDER, fill_value=0)
    )

    # Sample reports by year-month
    tables["sample_by_month"] = (
        df.groupby(["year_month", "drug"], observed=False)
        .size()
        .unstack(fill_value=0)
        .reindex(columns=DRUG_ORDER, fill_value=0)
        .sort_index()
    )

    # Age group counts & percentages
    age_cnt = (
        df.groupby(["age_group", "drug"], observed=False)
        .size()
        .unstack(fill_value=0)
        .reindex(index=AGE_ORDER, columns=DRUG_ORDER, fill_value=0)
    )
    age_pct = age_cnt.div(age_cnt.sum(axis=0), axis=1) * 100.0
    tables["age_counts"] = age_cnt
    tables["age_pct"] = age_pct

    # Sex counts & percentages
    sex_cnt = (
        df.groupby(["sex", "drug"], observed=False)
        .size()
        .unstack(fill_value=0)
        .reindex(index=SEX_ORDER, columns=DRUG_ORDER, fill_value=0)
    )
    sex_pct = sex_cnt.div(sex_cnt.sum(axis=0), axis=1) * 100.0
    tables["sex_counts"] = sex_cnt
    tables["sex_pct"] = sex_pct

    return tables


def plot_fig1_reports_by_year(
    tables: dict[str, pd.DataFrame],
    annual_df: pd.DataFrame | None,
    save_path: Path,
) -> plt.Figure:
    """Figure 1: Historical FAERS annual report trend + monthly sampled cohort window."""
    fig, axes = plt.subplots(1, 2, figsize=(13.5, 5.2), dpi=150)

    # Panel A: Full FDA FAERS Annual Reports (all mentions)
    ax0 = axes[0]
    if annual_df is not None and not annual_df.empty:
        piv = (
            annual_df.pivot(index="year", columns="drug", values="report_count")
            .reindex(columns=DRUG_ORDER)
            .fillna(0)
        )
        years = piv.index.to_numpy()
        for drug in DRUG_ORDER:
            ax0.plot(
                years,
                piv[drug].to_numpy(),
                marker="o",
                markersize=4.5,
                linewidth=2.2,
                color=PALETTE[drug],
                label=drug,
            )
        max_yr = int(years.max())
        ax0.axvline(max_yr - 0.5, color="#888888", linestyle=":", linewidth=1.1)
        ax0.text(
            max_yr - 0.65,
            piv.to_numpy().max() * 0.94,
            f"{max_yr} YTD\n(partial year)",
            ha="right",
            va="top",
            fontsize=8.5,
            color="#555555",
        )
        ax0.yaxis.set_major_formatter(mtick.FuncFormatter(lambda x, _: f"{int(x/1000)}k" if x >= 1000 else f"{int(x)}"))
        ax0.set_xlabel("Receive Year")
        ax0.set_ylabel("Total FAERS Reports (All Roles)")
        ax0.set_title("A. Annual FDA FAERS Volume (2004–2026 YTD)")
        ax0.legend(loc="upper left")
    else:
        by_yr = tables["sample_by_year"]
        by_yr.plot(kind="bar", ax=ax0, color=[PALETTE[d] for d in DRUG_ORDER])
        ax0.set_title("A. Sampled Primary-Suspect Reports by Year")
        ax0.set_xlabel("Receive Year")
        ax0.set_ylabel("Primary-Suspect Reports")

    # Panel B: Monthly distribution of our sampled primary-suspect cohort
    ax1 = axes[1]
    by_mo = tables["sample_by_month"]
    x = np.arange(len(by_mo.index))
    width = 0.38
    ax1.bar(
        x - width / 2,
        by_mo["Pregabalin"].to_numpy(),
        width=width,
        color=PALETTE["Pregabalin"],
        label="Pregabalin",
    )
    ax1.bar(
        x + width / 2,
        by_mo["Gabapentin"].to_numpy(),
        width=width,
        color=PALETTE["Gabapentin"],
        label="Gabapentin",
    )
    ax1.set_xticks(x)
    ax1.set_xticklabels(by_mo.index, rotation=40, ha="right", fontsize=8.5)
    ax1.set_xlabel("Receive Month (YYYY-MM)")
    ax1.set_ylabel("Primary-Suspect Reports in Sample")
    ax1.set_title("B. Monthly Primary-Suspect Sample (Recent 10k Raw/Drug)")
    ax1.legend(loc="upper left")

    fig.suptitle(
        "Pregabalin vs. Gabapentin: FDA FAERS Reporting Volume Over Time",
        fontsize=13,
        fontweight="bold",
        y=1.01,
    )
    fig.tight_layout()
    fig.savefig(save_path, dpi=150, bbox_inches="tight")
    return fig


def plot_fig2_top_reactions(
    top_reactions: dict[str, pd.DataFrame],
    overview: pd.DataFrame,
    save_path: Path,
) -> plt.Figure:
    """Figure 2: Side-by-side Top 15 MedDRA adverse reactions (% of primary-suspect reports)."""
    fig, axes = plt.subplots(1, 2, figsize=(14.5, 7.2), dpi=150)

    n_lookup = dict(zip(overview["drug"], overview["n_reports"]))
    global_max_pct = max(
        top_reactions["Pregabalin"]["pct"].max(),
        top_reactions["Gabapentin"]["pct"].max(),
    )
    x_upper = global_max_pct * 1.32

    for idx, drug in enumerate(DRUG_ORDER):
        ax = axes[idx]
        sub = top_reactions[drug].iloc[::-1].reset_index(drop=True)  # Ascending for top-down barh
        y = np.arange(len(sub))
        bars = ax.barh(y, sub["pct"], color=PALETTE[drug], height=0.72, alpha=0.92)
        ax.set_yticks(y)
        ax.set_yticklabels(sub["reaction"], fontsize=9.2)
        ax.set_xlim(0, x_upper)
        ax.xaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
        ax.set_xlabel("% of Primary-Suspect Reports")
        ax.set_title(
            f"{'A' if idx == 0 else 'B'}. {drug} — Top 15 Reactions (n = {n_lookup[drug]:,})"
        )
        ax.grid(axis="x", linestyle="--", alpha=0.6)
        ax.grid(axis="y", visible=False)

        for bar, (_, row) in zip(bars, sub.iterrows()):
            ax.text(
                bar.get_width() + global_max_pct * 0.02,
                bar.get_y() + bar.get_height() / 2,
                f"{row['pct']:.1f}% ({int(row['count'])})",
                va="center",
                ha="left",
                fontsize=8.3,
                color="#222222",
            )

    fig.suptitle(
        "Top 15 Reported Adverse Reactions (MedDRA Preferred Terms) in Primary-Suspect FAERS Reports",
        fontsize=13,
        fontweight="bold",
        y=1.01,
    )
    fig.tight_layout()
    fig.savefig(save_path, dpi=150, bbox_inches="tight")
    return fig


def plot_fig3_outcomes_and_demographics(
    tables: dict[str, pd.DataFrame],
    save_path: Path,
) -> plt.Figure:
    """Figure 3: Serious outcomes, age-group distribution, and sex distribution by drug."""
    fig, axes = plt.subplots(1, 3, figsize=(15.5, 5.2), dpi=150)
    ov = tables["overview"].set_index("drug")

    # Panel A: Seriousness and specific severe outcome rates
    ax0 = axes[0]
    outcome_cols = [
        ("serious_pct", "Any\nSerious"),
        ("hospitalization_pct", "Hospital-\nization"),
        ("death_pct", "Death"),
        ("lifethreatening_pct", "Life-\nThreat."),
        ("disabling_pct", "Disabling"),
    ]
    x0 = np.arange(len(outcome_cols))
    w = 0.34
    gap = 0.19
    for i, drug in enumerate(DRUG_ORDER):
        vals = [ov.loc[drug, col] for col, _ in outcome_cols]
        offset = -gap if i == 0 else gap
        bars = ax0.bar(x0 + offset, vals, width=w, color=PALETTE[drug], label=drug)
        for bar, v in zip(bars, vals):
            ax0.text(
                bar.get_x() + bar.get_width() / 2,
                bar.get_height() + 1.4,
                f"{v:.1f}%",
                ha="center",
                va="bottom",
                fontsize=7.3,
            )
    ax0.set_xticks(x0)
    ax0.set_xticklabels([lbl for _, lbl in outcome_cols], fontsize=8.8)
    ax0.set_ylim(0, 108)
    ax0.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
    ax0.set_ylabel("% of Primary-Suspect Reports")
    ax0.set_title("A. Serious Outcome Rates")
    ax0.legend(loc="upper right")

    # Panel B: Age-group distribution
    ax1 = axes[1]
    age_pct = tables["age_pct"]
    x1 = np.arange(len(AGE_ORDER))
    for i, drug in enumerate(DRUG_ORDER):
        vals = age_pct[drug].to_numpy()
        offset = -gap if i == 0 else gap
        bars = ax1.bar(x1 + offset, vals, width=w, color=PALETTE[drug], label=drug)
        for bar, v in zip(bars, vals):
            ax1.text(
                bar.get_x() + bar.get_width() / 2,
                bar.get_height() + 0.8,
                f"{v:.1f}%",
                ha="center",
                va="bottom",
                fontsize=7.1,
            )
    ax1.set_xticks(x1)
    ax1.set_xticklabels(AGE_ORDER, fontsize=8.8)
    ax1.set_ylim(0, max(age_pct.to_numpy().max() * 1.22, 45))
    ax1.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
    ax1.set_xlabel("Patient Age Group (Years)")
    ax1.set_ylabel("% of Primary-Suspect Reports")
    ax1.set_title("B. Age-Group Distribution")
    ax1.legend(loc="upper left")

    # Panel C: Sex distribution
    ax2 = axes[2]
    sex_pct = tables["sex_pct"]
    x2 = np.arange(len(SEX_ORDER))
    for i, drug in enumerate(DRUG_ORDER):
        vals = sex_pct[drug].to_numpy()
        offset = -gap if i == 0 else gap
        bars = ax2.bar(x2 + offset, vals, width=w, color=PALETTE[drug], label=drug)
        for bar, v in zip(bars, vals):
            ax2.text(
                bar.get_x() + bar.get_width() / 2,
                bar.get_height() + 1.0,
                f"{v:.1f}%",
                ha="center",
                va="bottom",
                fontsize=8.2,
            )
    ax2.set_xticks(x2)
    ax2.set_xticklabels(SEX_ORDER, fontsize=9)
    ax2.set_ylim(0, max(sex_pct.to_numpy().max() * 1.22, 70))
    ax2.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
    ax2.set_xlabel("Reported Patient Sex")
    ax2.set_ylabel("% of Primary-Suspect Reports")
    ax2.set_title("C. Sex Distribution")
    ax2.legend(loc="upper right")

    fig.suptitle(
        "Pregabalin vs. Gabapentin: Serious Outcomes and Patient Demographics",
        fontsize=13,
        fontweight="bold",
        y=1.01,
    )
    fig.tight_layout()
    fig.savefig(save_path, dpi=150, bbox_inches="tight")
    return fig


def fit_seriousness_model(df: pd.DataFrame) -> dict:
    """
    Fit an illustrative logistic regression predicting serious (1) vs non-serious (0)
    reports using drug, age_group, sex, n_reactions, and indicators for the 10 most
    common reactions overall.
    """
    # Identify the 10 most common MedDRA reactions across the full dataset
    overall_counter: Counter[str] = Counter()
    parsed_rx = split_reactions(df["reactions"])
    for terms in parsed_rx:
        overall_counter.update(set(terms))
    top10_terms = [term for term, _ in overall_counter.most_common(10)]

    model_df = pd.DataFrame(
        {
            "drug": df["drug"].astype(str),
            "age_group": df["age_group"].astype(str),
            "sex": df["sex"].astype(str),
            "n_reactions": df["n_reactions"].astype(float),
        }
    )

    rx_cols: list[str] = []
    for term in top10_terms:
        col_name = f"rx__{term}"
        model_df[col_name] = [1 if term in terms else 0 for terms in parsed_rx]
        rx_cols.append(col_name)

    y = df["serious"].astype(int).to_numpy()

    X_train, X_test, y_train, y_test = train_test_split(
        model_df,
        y,
        test_size=0.20,
        random_state=42,
        stratify=y,
    )

    preprocessor = ColumnTransformer(
        transformers=[
            ("num", StandardScaler(), ["n_reactions"]),
            (
                "cat",
                OneHotEncoder(drop="first", handle_unknown="ignore", sparse_output=False),
                ["drug", "age_group", "sex"],
            ),
            ("rx", "passthrough", rx_cols),
        ]
    )

    clf = Pipeline(
        steps=[
            ("prep", preprocessor),
            ("lr", LogisticRegression(max_iter=1000, random_state=42)),
        ]
    )

    clf.fit(X_train, y_train)
    y_prob = clf.predict_proba(X_test)[:, 1]
    y_pred = clf.predict(X_test)

    roc_auc = float(roc_auc_score(y_test, y_prob))
    acc = float(accuracy_score(y_test, y_pred))
    majority_acc = float(max(y_test.mean(), 1.0 - y_test.mean()))
    prec = float(precision_score(y_test, y_pred, zero_division=0))
    rec = float(recall_score(y_test, y_pred, zero_division=0))
    f1 = float(f1_score(y_test, y_pred, zero_division=0))
    tn, fp, fn, tp = confusion_matrix(y_test, y_pred).ravel()
    spec = float(tn / (tn + fp)) if (tn + fp) else 0.0

    # Extract readable feature names and coefficients
    cat_names = list(
        clf.named_steps["prep"].named_transformers_["cat"].get_feature_names_out(
            ["drug", "age_group", "sex"]
        )
    )
    feature_names = ["n_reactions (std)"] + cat_names + [c.replace("rx__", "Reaction: ") for c in rx_cols]
    coefs = clf.named_steps["lr"].coef_[0]
    coef_df = (
        pd.DataFrame(
            {
                "feature": feature_names,
                "log_odds": coefs,
                "odds_ratio": np.exp(coefs),
            }
        )
        .sort_values("log_odds", ascending=False)
        .reset_index(drop=True)
    )

    return {
        "n_train": int(len(X_train)),
        "n_test": int(len(X_test)),
        "test_serious_rate": float(y_test.mean() * 100.0),
        "top10_reactions_overall": top10_terms,
        "roc_auc": roc_auc,
        "accuracy": acc,
        "majority_baseline_accuracy": majority_acc,
        "precision": prec,
        "recall_sensitivity": rec,
        "specificity": spec,
        "f1": f1,
        "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
        "coefficients": coef_df,
    }


def print_key_findings(
    tables: dict[str, pd.DataFrame],
    top_reactions: dict[str, pd.DataFrame],
    annual_df: pd.DataFrame | None,
    model_res: dict,
    meta: dict,
) -> None:
    ov = tables["overview"].set_index("drug")

    print("\n" + "=" * 78)
    print("KEY FINDINGS")
    print("=" * 78)

    if meta:
        print(f"Data fetch timestamp: {meta.get('fetched_utc', 'N/A')}")
        print(
            f"Raw openFDA sample: {meta.get('target_reports_per_drug', 10000):,} most recent "
            f"reports fetched per drug (page limit={meta.get('page_limit', 500)})"
        )
        print(
            f"Cross-drug overlap excluded (both drugs listed as suspect): "
            f"{meta.get('cross_drug_overlap_safetyreportids', 0):,} reports"
        )

    print("\n1. Cohort Overview (Primary-Suspect, Deduplicated by safetyreportid):")
    for drug in DRUG_ORDER:
        r = ov.loc[drug]
        total_fda = meta.get("drugs", {}).get(drug, {}).get("total_in_openfda")
        total_str = f" | Total in openFDA (all roles): {total_fda:,}" if total_fda else ""
        print(
            f"   - {drug}: {int(r['n_reports']):,} unique primary-suspect reports "
            f"({r['date_min']} to {r['date_max']}){total_str}"
        )
        print(
            f"     Median age (known n={int(r['age_known_n']):,}): {r['age_median']:.1f} yr "
            f"(IQR {r['age_iqr_low']:.1f}-{r['age_iqr_high']:.1f}) | "
            f"Reactions/report: median {r['n_reactions_median']:.1f}, mean {r['n_reactions_mean']:.2f}"
        )

    print("\n2. Reports by Year:")
    print("   Sampled primary-suspect cohort by receive year:")
    for yr, row in tables["sample_by_year"].iterrows():
        print(f"   - {yr}: Pregabalin={int(row['Pregabalin']):,}, Gabapentin={int(row['Gabapentin']):,}")
    if annual_df is not None and not annual_df.empty:
        piv = annual_df.pivot(index="year", columns="drug", values="report_count").reindex(columns=DRUG_ORDER).fillna(0)
        p_peak_yr = int(piv["Pregabalin"].idxmax())
        g_peak_yr = int(piv["Gabapentin"].idxmax())
        print(
            f"   Full FDA FAERS annual volume (all roles, 2004-2026 YTD): "
            f"Pregabalin peaked in {p_peak_yr} ({int(piv.loc[p_peak_yr, 'Pregabalin']):,} reports); "
            f"Gabapentin peaked in {g_peak_yr} ({int(piv.loc[g_peak_yr, 'Gabapentin']):,} reports)."
        )
        for yr in (2023, 2024, 2025, 2026):
            if yr in piv.index:
                suffix = " (YTD)" if yr == 2026 else ""
                print(
                    f"   - FAERS {yr}{suffix}: Pregabalin={int(piv.loc[yr, 'Pregabalin']):,}, "
                    f"Gabapentin={int(piv.loc[yr, 'Gabapentin']):,}"
                )

    print("\n3. Seriousness and Severe Outcomes (% of Primary-Suspect Reports):")
    for drug in DRUG_ORDER:
        r = ov.loc[drug]
        print(
            f"   - {drug}: Serious={r['serious_pct']:.1f}% ({int(r['serious_n']):,}) | "
            f"Hospitalization={r['hospitalization_pct']:.1f}% ({int(r['hospitalization_n']):,}) | "
            f"Death={r['death_pct']:.1f}% ({int(r['death_n']):,}) | "
            f"Life-threatening={r['lifethreatening_pct']:.1f}% ({int(r['lifethreatening_n']):,}) | "
            f"Disabling={r['disabling_pct']:.1f}% ({int(r['disabling_n']):,})"
        )

    print("\n4. Demographics (Age Group & Sex, % of Primary-Suspect Reports):")
    for drug in DRUG_ORDER:
        age_str = ", ".join(
            f"{ag}: {tables['age_pct'].loc[ag, drug]:.1f}% ({int(tables['age_counts'].loc[ag, drug])})"
            for ag in AGE_ORDER
        )
        sex_str = ", ".join(
            f"{sx}: {tables['sex_pct'].loc[sx, drug]:.1f}% ({int(tables['sex_counts'].loc[sx, drug])})"
            for sx in SEX_ORDER
        )
        print(f"   - {drug} Age: {age_str}")
        print(f"   - {drug} Sex: {sex_str}")

    print("\n5. Top 15 Adverse Reactions per Drug (MedDRA PT, count and % of drug reports):")
    for drug in DRUG_ORDER:
        print(f"   [{drug}]")
        for rank, (_, row) in enumerate(top_reactions[drug].iterrows(), start=1):
            print(f"     {rank:2d}. {row['reaction']}: {int(row['count']):,} ({row['pct']:.1f}%)")

    cm = model_res["confusion_matrix"]
    print("\n6. Illustrative Logistic Regression Predicting Serious Report (1 vs 0):")
    print(
        f"   - Split: Train n={model_res['n_train']:,} / Test n={model_res['n_test']:,} "
        f"(80/20 stratified, random_state=42; test serious rate={model_res['test_serious_rate']:.1f}%)"
    )
    print(f"   - Top 10 overall reactions used as features: {', '.join(model_res['top10_reactions_overall'])}")
    print(
        f"   - Test ROC-AUC: {model_res['roc_auc']:.3f} | "
        f"Accuracy: {model_res['accuracy'] * 100:.1f}% "
        f"(majority-class baseline: {model_res['majority_baseline_accuracy'] * 100:.1f}%)"
    )
    print(
        f"   - Precision (serious=1): {model_res['precision'] * 100:.1f}% | "
        f"Recall/Sensitivity: {model_res['recall_sensitivity'] * 100:.1f}% | "
        f"Specificity: {model_res['specificity'] * 100:.1f}% | "
        f"F1: {model_res['f1']:.3f}"
    )
    print(
        f"   - Confusion matrix (test set): TN={cm['tn']}, FP={cm['fp']}, FN={cm['fn']}, TP={cm['tp']}"
    )
    print("   - Strongest positive associations with seriousness (odds ratio):")
    for _, row in model_res["coefficients"].head(5).iterrows():
        print(f"     + {row['feature']}: OR={row['odds_ratio']:.2f} (log-odds={row['log_odds']:+.3f})")
    print("   - Strongest negative associations with seriousness (odds ratio):")
    for _, row in model_res["coefficients"].tail(5).iloc[::-1].iterrows():
        print(f"     - {row['feature']}: OR={row['odds_ratio']:.2f} (log-odds={row['log_odds']:+.3f})")

    print("=" * 78)


def run_analysis(show_plots: bool = False) -> dict:
    """Run the full analysis pipeline, save figures, and print KEY FINDINGS."""
    configure_plot_style()
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)

    df, annual_df, meta = load_data()
    tables = compute_summary_tables(df)
    top_reactions = compute_top_reactions(df, top_n=15)

    fig1 = plot_fig1_reports_by_year(tables, annual_df, FIGURES_DIR / "fig1_reports_by_year.png")
    fig2 = plot_fig2_top_reactions(
        top_reactions, tables["overview"], FIGURES_DIR / "fig2_top_reactions_comparison.png"
    )
    fig3 = plot_fig3_outcomes_and_demographics(
        tables, FIGURES_DIR / "fig3_outcomes_and_demographics.png"
    )

    if show_plots:
        plt.show()
    else:
        plt.close(fig1)
        plt.close(fig2)
        plt.close(fig3)

    model_res = fit_seriousness_model(df)
    print_key_findings(tables, top_reactions, annual_df, model_res, meta)

    return {
        "df": df,
        "annual_df": annual_df,
        "meta": meta,
        "tables": tables,
        "top_reactions": top_reactions,
        "model": model_res,
    }


if __name__ == "__main__":
    run_analysis(show_plots=False)
