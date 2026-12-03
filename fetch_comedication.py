#!/usr/bin/env python3
"""
Phase 2 — fetch a co-medication sample from openFDA.

The main processed dataset (fetch_data.py) keeps only reactions and outcomes,
not the other drugs listed in each report. This script fetches a fresh sample
of the most recent reports for pregabalin and gabapentin, keeps reports where
the index drug is the primary suspect (exact generic-name match,
drugcharacterization == "1"), and extracts every other listed drug, mapped to
a curated set of clinically important co-medication classes plus the top
individual co-reported generic drugs.

Output: data/comedication_sample.csv  (one row per report)
"""
from __future__ import annotations

import csv
import time
from pathlib import Path

import requests

PROJECT = Path(__file__).resolve().parent
OUT = PROJECT / "data" / "comedication_sample.csv"
BASE = "https://api.fda.gov/drug/event.json"
TARGET_RAW = 3000          # raw reports scanned per drug
PAGE = 500
PAUSE = 0.35

DRUGS = [("Pregabalin", "PREGABALIN"), ("Gabapentin", "GABAPENTIN")]

# Curated class map: generic name (upper) -> class
CLASS_MAP = {}
for name in ["OXYCODONE", "HYDROCODONE", "MORPHINE", "FENTANYL", "TRAMADOL", "CODEINE",
             "METHADONE", "BUPRENORPHINE", "HYDROMORPHONE", "OXYMORPHONE", "TAPENTADOL", "HEROIN"]:
    CLASS_MAP[name] = "Opioid"
for name in ["ALPRAZOLAM", "DIAZEPAM", "CLONAZEPAM", "LORAZEPAM", "TEMAZEPAM", "OXAZEPAM",
             "MIDAZOLAM", "CHLORDIAZEPOXIDE", "CLORAZEPATE", "TRIAZOLAM", "FLURAZEPAM"]:
    CLASS_MAP[name] = "Benzodiazepine"
for name in ["ZOLPIDEM", "ESZOPICLONE", "ZALEPLON"]:
    CLASS_MAP[name] = "Z-drug"
for name in ["SERTRALINE", "FLUOXETINE", "CITALOPRAM", "ESCITALOPRAM", "PAROXETINE", "VENLAFAXINE",
             "DULOXETINE", "AMITRIPTYLINE", "NORTRIPTYLINE", "TRAZODONE", "MIRTAZAPINE", "BUPROPION",
             "FLUVOXAMINE", "DESVENLAFAXINE", "DOXEPIN"]:
    CLASS_MAP[name] = "Antidepressant"
for name in ["QUETIAPINE", "OLANZAPINE", "RISPERIDONE", "ARIPIPRAZOLE", "HALOPERIDOL",
             "CLOZAPINE", "ZIPRASIDONE", "PALIPERIDONE", "LURASIDONE"]:
    CLASS_MAP[name] = "Antipsychotic"
for name in ["CYCLOBENZAPRINE", "METHOCARBAMOL", "BACLOFEN", "TIZANIDINE", "CARISOPRODOL", "ORPHENADRINE"]:
    CLASS_MAP[name] = "Muscle relaxant"
for name in ["CLONIDINE", "HYDROXYZINE", "PROMETHAZINE"]:
    CLASS_MAP[name] = "Other sedating agent"
CLASSES = sorted(set(CLASS_MAP.values()))


def generic_names(drug_entry: dict) -> list[str]:
    names = []
    for n in (drug_entry.get("openfda") or {}).get("generic_name") or []:
        names.append(str(n).strip().upper())
    if not names:
        mp = str(drug_entry.get("medicinalproduct", "")).strip().upper()
        if mp:
            names.append(mp)
    return names


def main() -> None:
    rows = []
    for label, generic in DRUGS:
        kept, scanned = 0, 0
        skip = 0
        while scanned < TARGET_RAW:
            url = (f"{BASE}?search=patient.drug.openfda.generic_name:\"{generic}\""
                   f"&sort=receivedate:desc&limit={PAGE}&skip={skip}")
            r = requests.get(url, timeout=60)
            if r.status_code == 404:
                break
            r.raise_for_status()
            results = r.json().get("results", [])
            if not results:
                break
            for rec in results:
                scanned += 1
                patient = rec.get("patient") or {}
                entries = patient.get("drug") or []
                is_suspect = False
                co_generics: set[str] = set()
                for e in entries:
                    names = generic_names(e)
                    if generic in names and str(e.get("drugcharacterization", "")).strip() == "1":
                        is_suspect = True
                    for n in names:
                        if n != generic:
                            co_generics.add(n)
                if not is_suspect:
                    continue
                kept += 1
                classes = sorted({CLASS_MAP[n] for n in co_generics if n in CLASS_MAP})
                rows.append({
                    "drug": label,
                    "safetyreportid": str(rec.get("safetyreportid", "")),
                    "receivedate": str(rec.get("receivedate", "")),
                    "serious": 1 if str(rec.get("serious", "")) == "1" else 0,
                    "seriousnessdeath": 1 if str(rec.get("seriousnessdeath", "")) == "1" else 0,
                    "seriousnesshospitalization": 1 if str(rec.get("seriousnesshospitalization", "")) == "1" else 0,
                    "n_co_drugs": len(co_generics),
                    "co_generics": "; ".join(sorted(co_generics)),
                    "co_classes": "; ".join(classes),
                    **{f"class_{c}": int(c in classes) for c in CLASSES},
                    "other_gabapentinoid": int(("GABAPENTIN" if generic == "PREGABALIN" else "PREGABALIN") in co_generics),
                })
            skip += PAGE
            time.sleep(PAUSE)
        print(f"{label}: scanned {scanned} raw, kept {kept} primary-suspect reports")
    fields = ["drug", "safetyreportid", "receivedate", "serious", "seriousnessdeath",
              "seriousnesshospitalization", "n_co_drugs", "co_generics", "co_classes",
              *[f"class_{c}" for c in CLASSES], "other_gabapentinoid"]
    with OUT.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    print(f"Saved {len(rows)} rows to {OUT}")


if __name__ == "__main__":
    main()
