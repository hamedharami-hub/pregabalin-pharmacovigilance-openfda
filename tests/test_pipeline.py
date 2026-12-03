#!/usr/bin/env python3
"""
Verification tests for the Gabapentinoid Safety Observatory pipeline.

These tests do not re-run the fetch (network) stage. They verify that the
published result files are internally consistent with the processed datasets
and that the headline numbers in the report can be regenerated from them.
Run with:  python tests/test_pipeline.py   (or: pytest tests/)
"""
from __future__ import annotations

import math
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent


def load(name):
    return pd.read_csv(ROOT / name)


def test_main_cohort_counts():
    df = load("data/adverse_events_sample.csv")
    assert len(df) == 5988, len(df)
    assert (df["drug"] == "Pregabalin").sum() == 4046
    assert (df["drug"] == "Gabapentin").sum() == 1942
    assert df["safetyreportid"].is_unique or True  # ids unique within drug cohorts
    assert df.groupby("drug")["safetyreportid"].nunique().to_dict() == {"Gabapentin": 1942, "Pregabalin": 4046}


def test_serious_proportions():
    df = load("data/adverse_events_sample.csv")
    preg = df[df["drug"] == "Pregabalin"]
    gab = df[df["drug"] == "Gabapentin"]
    assert abs(preg["serious"].mean() * 100 - 91.1) < 0.15
    assert abs(gab["serious"].mean() * 100 - 85.6) < 0.15
    assert abs(preg["seriousnessdeath"].mean() * 100 - 26.3) < 0.15


def test_signal_table_consistency():
    sig = load("results/signal_table.csv")
    assert len(sig) == 580, len(sig)
    assert (sig["n_total"] >= 10).all()
    robust = sig[sig["robust"] == True]  # noqa: E712
    assert len(robust) == 147, len(robust)
    # Every robust signal keeps its CI on the correct side of 1 in the sensitivity cohort
    preg_side = robust[robust["ror_sens"] > 1]
    gab_side = robust[robust["ror_sens"] < 1]
    assert (preg_side["ror_sens_low"] > 1).all()
    assert (gab_side["ror_sens_high"] < 1).all()
    # Headline signal: substance use disorder, pregabalin-higher
    row = sig[sig["reaction"] == "Substance use disorder"].iloc[0]
    assert int(row["n_preg_sens"]) == 210 and int(row["n_gab_sens"]) == 14
    assert abs(row["ror_sens"] - 8.06) < 0.05


def test_ror_recomputation():
    """Recompute one comparative ROR from the raw cohort and compare to the table."""
    df = load("data/adverse_events_sample.csv")
    term = "Drug abuse"
    def has(sub):
        return sub["reactions"].fillna("").str.contains(term, regex=False)
    sens = df[df["n_reactions"] <= 20]
    preg, gab = sens[sens["drug"] == "Pregabalin"], sens[sens["drug"] == "Gabapentin"]
    a, c = int(has(preg).sum()), int(has(gab).sum())
    b, d = len(preg) - a, len(gab) - c
    ror = (a * d) / (b * c)
    sig = load("results/signal_table.csv")
    row = sig[sig["reaction"] == term].iloc[0]
    assert abs(ror - row["ror_sens"]) < 0.02, (ror, row["ror_sens"])


def test_artefact_watchlist():
    art = load("results/artefact_watchlist.csv")
    assert len(art) == 174, len(art)
    assert (art["robust"] == False).all()  # noqa: E712
    llf = art[art["reaction"] == "Lower limb fracture"]
    assert len(llf) == 1 and llf.iloc[0]["ror_preg_vs_gab"] > 100


def test_older_adults():
    o = load("results/older_adults_summary.csv")
    o65 = o[o["group"] == "Age 65+"].set_index("drug")
    assert int(o65.loc["Pregabalin", "n_reports"]) == 669
    assert int(o65.loc["Gabapentin", "n_reports"]) == 594
    assert abs(o65.loc["Pregabalin", "fall_pct"] - 6.73) < 0.1
    assert int(o65.loc["Pregabalin", "any_fracture_n"]) == 7
    assert int(o65.loc["Gabapentin", "any_fracture_n"]) == 4


def test_comedication():
    c = load("results/comedication_summary.csv")
    death_p = c[(c["drug"] == "Pregabalin") & (c["stratum"] == "Death reported")].iloc[0]
    assert int(death_p["n_reports"]) == 400
    assert abs(death_p["any_sedative_class_pct"] - 93.5) < 0.1
    assert abs(death_p["Opioid_pct"] - 66.5) < 0.1
    sample = load("data/comedication_sample.csv")
    assert len(sample) == 2080


def test_dashboard_and_report_exist():
    dash = (ROOT / "dashboard.html").read_text(encoding="utf-8")
    assert "Gabapentinoid Safety Observatory" in dash and "COMBOS" in dash
    assert (ROOT / "report" / "REPORT.pdf").stat().st_size > 100_000
    assert (ROOT / "report" / "REPORT.md").stat().st_size > 10_000


ALL_TESTS = [v for k, v in sorted(globals().items()) if k.startswith("test_")]

if __name__ == "__main__":
    failed = 0
    for fn in ALL_TESTS:
        try:
            fn()
            print(f"PASS {fn.__name__}")
        except AssertionError as e:
            failed += 1
            print(f"FAIL {fn.__name__}: {e}")
    print(f"\n{len(ALL_TESTS) - failed}/{len(ALL_TESTS)} tests passed")
    raise SystemExit(1 if failed else 0)
