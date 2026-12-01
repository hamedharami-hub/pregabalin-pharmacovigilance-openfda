#!/usr/bin/env python3
"""
Fetch and preprocess FDA FAERS adverse-event reports for pregabalin and gabapentin
from the openFDA drug/event API.

Author: Hamed Haramipour, PharmD
Data source: openFDA / FDA FAERS (https://open.fda.gov/terms/)

Notes on openFDA API pagination without an API key:
- Unauthenticated openFDA requests enforce limit < 1000 (limit >= 1000 returns HTTP 403
  API_KEY_MISSING) and rate limits of <= 240 requests/minute (~4 req/sec) and 1,000/day.
- We paginate using limit=500 with a polite 0.35 s delay between requests (20 pages per
  drug = 10,000 most recent reports per drug), caching raw JSON pages locally under
  data/raw/ (gitignored).
- We also query openFDA's count=receivedate aggregation endpoint (2 lightweight requests)
  to obtain multi-year annual report totals for longitudinal context alongside our
  10,000-report recent sample per drug.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests

BASE_URL = "https://api.fda.gov/drug/event.json"
PROJECT_DIR = Path(__file__).resolve().parent
DATA_DIR = PROJECT_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
SAMPLE_CSV_PATH = DATA_DIR / "adverse_events_sample.csv"
ANNUAL_CSV_PATH = DATA_DIR / "annual_counts.csv"
METADATA_JSON_PATH = DATA_DIR / "fetch_metadata.json"

DRUGS = [
    ("Pregabalin", "PREGABALIN"),
    ("Gabapentin", "GABAPENTIN"),
]

TARGET_REPORTS_PER_DRUG = 10_000
PAGE_LIMIT = 500
REQUEST_SLEEP_SECONDS = 0.35
REQUEST_TIMEOUT_SECONDS = 45
MAX_RETRIES = 4

# FAERS patientonsetageunit codes -> conversion factor to years
AGE_UNIT_TO_YEARS = {
    "800": 10.0,            # Decades
    "801": 1.0,             # Years
    "802": 1.0 / 12.0,      # Months
    "803": 1.0 / 52.0,      # Weeks
    "804": 1.0 / 365.0,     # Days
    "805": 1.0 / 8760.0,    # Hours (~0 years)
}

SEX_MAP = {
    "1": "Male",
    "2": "Female",
}

ROLE_MAP = {
    "1": "Suspect",
    "2": "Concomitant",
    "3": "Interacting",
}


def build_session() -> requests.Session:
    session = requests.Session()
    session.headers.update(
        {
            "User-Agent": (
                "pregabalin-pharmacovigilance-openfda/1.0 "
                "(academic research portfolio; polite rate-limited client)"
            ),
            "Accept": "application/json",
        }
    )
    return session


def get_json_with_retry(
    session: requests.Session, params: dict[str, Any]
) -> dict[str, Any]:
    """Execute a GET request to openFDA with polite retries on transient errors."""
    last_error: Exception | None = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            resp = session.get(BASE_URL, params=params, timeout=REQUEST_TIMEOUT_SECONDS)
            if resp.status_code == 200:
                return resp.json()
            if resp.status_code == 404:
                return {"results": [], "meta": {"results": {"total": 0}}}
            if resp.status_code in (429, 500, 502, 503, 504):
                backoff = min(2.0 ** attempt, 16.0)
                print(
                    f"  [WARN] HTTP {resp.status_code} on attempt {attempt}/{MAX_RETRIES}; "
                    f"sleeping {backoff:.1f}s...",
                    file=sys.stderr,
                )
                time.sleep(backoff)
                continue
            resp.raise_for_status()
        except requests.RequestException as exc:
            last_error = exc
            backoff = min(2.0 ** attempt, 16.0)
            print(
                f"  [WARN] Request error ({exc}) on attempt {attempt}/{MAX_RETRIES}; "
                f"sleeping {backoff:.1f}s...",
                file=sys.stderr,
            )
            time.sleep(backoff)
    raise RuntimeError(f"Failed openFDA request after {MAX_RETRIES} attempts: {last_error}")


def stream_drug_pages(
    session: requests.Session,
    drug_label: str,
    generic_query: str,
    target_n: int,
    page_limit: int,
    force: bool = False,
) -> tuple[list[dict[str, Any]], Counter[str], int, int]:
    """
    Fetch and stream up to target_n most recent FAERS reports for a drug page-by-page.
    Caches raw JSON pages atomically under data/raw/ while keeping memory usage low
    by extracting suspect rows immediately and discarding raw page payloads.
    """
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    slug = drug_label.lower()
    search_expr = f'patient.drug.openfda.generic_name:"{generic_query}"'

    role_counts: Counter[str] = Counter()
    suspect_rows: list[dict[str, Any]] = []
    raw_seen = 0
    total_available = 0
    skip = 0

    while raw_seen < target_n:
        limit = min(page_limit, target_n - raw_seen)
        cache_file = RAW_DIR / f"{slug}_skip_{skip:05d}_limit_{limit}.json"

        payload = None
        source_tag = "api"
        if cache_file.exists() and not force:
            try:
                with cache_file.open("r", encoding="utf-8") as fh:
                    payload = json.load(fh)
                source_tag = "cache"
            except (json.JSONDecodeError, OSError):
                # Re-fetch if a previous interrupted run left a partial file
                cache_file.unlink(missing_ok=True)

        if payload is None:
            params = {
                "search": search_expr,
                "sort": "receivedate:desc",
                "limit": limit,
                "skip": skip,
            }
            payload = get_json_with_retry(session, params)
            tmp_file = cache_file.with_suffix(".json.tmp")
            with tmp_file.open("w", encoding="utf-8") as fh:
                json.dump(payload, fh)
            tmp_file.replace(cache_file)
            time.sleep(REQUEST_SLEEP_SECONDS)

        batch = payload.get("results", [])
        meta_total = payload.get("meta", {}).get("results", {}).get("total")
        if meta_total is not None:
            total_available = int(meta_total)

        if not batch:
            break

        remaining = target_n - raw_seen
        for rec in batch[:remaining]:
            role = classify_drug_role(rec, generic_query)
            role_counts[role] += 1
            if role == "Suspect":
                suspect_rows.append(extract_row(rec, drug_label, role))

        raw_seen += min(len(batch), remaining)
        skip += len(batch)
        print(
            f"  [{drug_label}] processed {raw_seen:,}/{target_n:,} "
            f"(suspect={len(suspect_rows):,}, skip={skip:,}, source={source_tag})",
            flush=True,
        )

        # Explicitly release page payload before next page
        del payload, batch

        if skip >= target_n or (total_available and skip >= total_available):
            break

    return suspect_rows, role_counts, raw_seen, total_available


def fetch_annual_counts(
    session: requests.Session,
    drug_label: str,
    generic_query: str,
    force: bool = False,
) -> dict[int, int]:
    """Fetch historical report counts by receive year via openFDA count=receivedate."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    cache_file = RAW_DIR / f"{drug_label.lower()}_annual_counts.json"
    search_expr = f'patient.drug.openfda.generic_name:"{generic_query}"'

    if cache_file.exists() and not force:
        with cache_file.open("r", encoding="utf-8") as fh:
            payload = json.load(fh)
    else:
        params = {
            "search": search_expr,
            "count": "receivedate",
        }
        payload = get_json_with_retry(session, params)
        with cache_file.open("w", encoding="utf-8") as fh:
            json.dump(payload, fh)
        time.sleep(REQUEST_SLEEP_SECONDS)

    by_year: dict[int, int] = defaultdict(int)
    for item in payload.get("results", []):
        day_str = str(item.get("time", ""))
        if len(day_str) >= 4 and day_str[:4].isdigit():
            yr = int(day_str[:4])
            if 2004 <= yr <= 2026:
                by_year[yr] += int(item.get("count", 0))
    return dict(sorted(by_year.items()))


def classify_drug_role(record: dict[str, Any], generic_query: str) -> str:
    """
    Determine the highest-priority FAERS drugcharacterization for entries whose
    openfda.generic_name exactly matches generic_query (case-insensitive).

    Priority: 1 (Suspect) > 3 (Interacting) > 2 (Concomitant) > Unknown.
    """
    drugs = record.get("patient", {}).get("drug", []) or []
    matched_codes: set[str] = set()
    for entry in drugs:
        openfda = entry.get("openfda") or {}
        generic_names = openfda.get("generic_name") or []
        if any(str(gn).strip().upper() == generic_query for gn in generic_names):
            code = str(entry.get("drugcharacterization", "")).strip()
            if code:
                matched_codes.add(code)

    if "1" in matched_codes:
        return "Suspect"
    if "3" in matched_codes:
        return "Interacting"
    if "2" in matched_codes:
        return "Concomitant"
    return "Unknown"


def parse_age_years(patient: dict[str, Any]) -> float | None:
    """Convert FAERS patientonsetage + patientonsetageunit to years."""
    raw_age = patient.get("patientonsetage")
    raw_unit = str(patient.get("patientonsetageunit", "")).strip()
    if raw_age is None or str(raw_age).strip() == "":
        return None
    try:
        val = float(raw_age)
    except (TypeError, ValueError):
        return None

    factor = AGE_UNIT_TO_YEARS.get(raw_unit)
    if factor is None:
        return None

    age_yrs = val * factor
    # Filter biologically implausible values (negative or >120 years)
    if age_yrs < 0 or age_yrs > 120:
        return None
    return round(age_yrs, 2)


def bin_age_group(age_years: float | None) -> str:
    """Map age in years to standard pharmacovigilance age bins."""
    if age_years is None:
        return "Unknown"
    if age_years < 18:
        return "0-17"
    if age_years < 45:
        return "18-44"
    if age_years < 65:
        return "45-64"
    if age_years < 75:
        return "65-74"
    return "75+"


def parse_receivedate(raw_date: Any) -> tuple[str, int | None]:
    """Convert YYYYMMDD string to (YYYY-MM-DD, year)."""
    s = str(raw_date or "").strip()
    if len(s) == 8 and s.isdigit():
        return f"{s[:4]}-{s[4:6]}-{s[6:8]}", int(s[:4])
    if len(s) >= 4 and s[:4].isdigit():
        return s, int(s[:4])
    return "", None


def flag_is_yes(record: dict[str, Any], field: str) -> int:
    """In FAERS/openFDA, seriousness flags use '1' for Yes and '2' (or absent) for No."""
    return 1 if str(record.get(field, "")).strip() == "1" else 0


def parse_version(raw_ver: Any) -> int:
    try:
        return int(str(raw_ver).strip())
    except (TypeError, ValueError):
        return 0


def extract_row(record: dict[str, Any], drug_label: str, drug_role: str) -> dict[str, Any]:
    """Extract a clean tabular row from one FAERS JSON report."""
    patient = record.get("patient") or {}
    receivedate_iso, year = parse_receivedate(record.get("receivedate"))
    sex_code = str(patient.get("patientsex", "")).strip()
    sex = SEX_MAP.get(sex_code, "Unknown")
    age_years = parse_age_years(patient)
    age_group = bin_age_group(age_years)

    # Collect unique MedDRA Preferred Terms preserving order
    raw_reactions = patient.get("reaction") or []
    seen_terms: set[str] = set()
    clean_terms: list[str] = []
    for rx in raw_reactions:
        pt = str(rx.get("reactionmeddrapt", "")).strip()
        if pt:
            key = pt.upper()
            if key not in seen_terms:
                seen_terms.add(key)
                clean_terms.append(pt)

    return {
        "drug": drug_label,
        "safetyreportid": str(record.get("safetyreportid", "")).strip(),
        "safetyreportversion": parse_version(record.get("safetyreportversion")),
        "drug_role": drug_role,
        "receivedate": receivedate_iso,
        "year": year if year is not None else "",
        "sex": sex,
        "age_years": "" if age_years is None else f"{age_years:.2f}",
        "age_group": age_group,
        "serious": flag_is_yes(record, "serious"),
        "seriousnessdeath": flag_is_yes(record, "seriousnessdeath"),
        "seriousnesslifethreatening": flag_is_yes(record, "seriousnesslifethreatening"),
        "seriousnesshospitalization": flag_is_yes(record, "seriousnesshospitalization"),
        "seriousnessdisabling": flag_is_yes(record, "seriousnessdisabling"),
        "n_reactions": len(clean_terms),
        "reactions": "; ".join(clean_terms),
    }


def deduplicate_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    Deduplicate reports by safetyreportid, retaining the highest safetyreportversion
    (with receivedate as a tie-breaker).
    """
    best_by_id: dict[str, dict[str, Any]] = {}
    for row in rows:
        sid = row["safetyreportid"]
        if not sid:
            continue
        prev = best_by_id.get(sid)
        if prev is None:
            best_by_id[sid] = row
        else:
            cur_key = (int(row["safetyreportversion"]), str(row["receivedate"]))
            prev_key = (int(prev["safetyreportversion"]), str(prev["receivedate"]))
            if cur_key > prev_key:
                best_by_id[sid] = row
    return list(best_by_id.values())


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Fetch pregabalin and gabapentin FAERS reports from openFDA."
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Re-fetch raw JSON pages from openFDA instead of using data/raw/ cache.",
    )
    parser.add_argument(
        "--target",
        type=int,
        default=TARGET_REPORTS_PER_DRUG,
        help=f"Target raw reports to fetch per drug (default: {TARGET_REPORTS_PER_DRUG}).",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=PAGE_LIMIT,
        help=f"Records per API page (default: {PAGE_LIMIT}; openFDA unauthenticated requires < 1000).",
    )
    args = parser.parse_args()

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    session = build_session()

    all_rows_by_drug: dict[str, list[dict[str, Any]]] = {}
    annual_rows: list[dict[str, Any]] = []
    metadata: dict[str, Any] = {
        "fetched_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "api_endpoint": BASE_URL,
        "target_reports_per_drug": args.target,
        "page_limit": args.limit,
        "primary_suspect_filter": "drugcharacterization == '1' on exact openfda.generic_name match",
        "drugs": {},
    }

    for drug_label, generic_query in DRUGS:
        print(f"\n=== Fetching {drug_label} ({generic_query}) ===", flush=True)
        suspect_rows, role_counts, raw_fetched, total_available = stream_drug_pages(
            session=session,
            drug_label=drug_label,
            generic_query=generic_query,
            target_n=args.target,
            page_limit=args.limit,
            force=args.force,
        )

        deduped_rows = deduplicate_rows(suspect_rows)
        all_rows_by_drug[drug_label] = deduped_rows

        dates = [r["receivedate"] for r in deduped_rows if r["receivedate"]]
        min_date = min(dates) if dates else ""
        max_date = max(dates) if dates else ""

        print(
            f"  [{drug_label}] raw={raw_fetched:,}, role_breakdown={dict(role_counts)}, "
            f"suspect={len(suspect_rows):,}, after_dedup={len(deduped_rows):,}, "
            f"date_span={min_date}..{max_date}",
            flush=True,
        )

        # Fetch full multi-year annual counts via count=receivedate
        annual_dict = fetch_annual_counts(
            session=session,
            drug_label=drug_label,
            generic_query=generic_query,
            force=args.force,
        )
        for yr, cnt in annual_dict.items():
            annual_rows.append({"drug": drug_label, "year": yr, "report_count": cnt})

        metadata["drugs"][drug_label] = {
            "total_in_openfda": total_available,
            "raw_fetched": raw_fetched,
            "role_breakdown": dict(role_counts),
            "primary_suspect_before_dedup": len(suspect_rows),
            "primary_suspect_after_dedup": len(deduped_rows),
            "date_min": min_date,
            "date_max": max_date,
        }

    # Check cross-drug overlap (reports where BOTH pregabalin and gabapentin are suspect)
    preg_ids = {r["safetyreportid"] for r in all_rows_by_drug["Pregabalin"]}
    gaba_ids = {r["safetyreportid"] for r in all_rows_by_drug["Gabapentin"]}
    overlap_ids = preg_ids & gaba_ids
    print(f"\nCross-drug overlap (both drugs listed as suspect in same report): {len(overlap_ids):,}")
    metadata["cross_drug_overlap_safetyreportids"] = len(overlap_ids)

    # Combine rows, excluding dual-suspect overlap records so each safetyreportid appears once
    # cleanly in comparative statistics and modeling (avoiding duplicate IDs across train/test).
    combined_rows: list[dict[str, Any]] = []
    for drug_label, _ in DRUGS:
        kept = [r for r in all_rows_by_drug[drug_label] if r["safetyreportid"] not in overlap_ids]
        metadata["drugs"][drug_label]["final_rows_excluding_dual_suspect"] = len(kept)
        combined_rows.extend(kept)

    # Sort deterministically by drug then receivedate descending then safetyreportid
    combined_rows.sort(
        key=lambda r: (r["drug"], r["receivedate"], r["safetyreportid"]),
        reverse=False,
    )

    fieldnames = [
        "drug",
        "safetyreportid",
        "safetyreportversion",
        "drug_role",
        "receivedate",
        "year",
        "sex",
        "age_years",
        "age_group",
        "serious",
        "seriousnessdeath",
        "seriousnesslifethreatening",
        "seriousnesshospitalization",
        "seriousnessdisabling",
        "n_reactions",
        "reactions",
    ]

    with SAMPLE_CSV_PATH.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(combined_rows)

    with ANNUAL_CSV_PATH.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=["drug", "year", "report_count"])
        writer.writeheader()
        writer.writerows(annual_rows)

    csv_size_mb = SAMPLE_CSV_PATH.stat().st_size / (1024 * 1024)
    metadata["sample_csv_rows"] = len(combined_rows)
    metadata["sample_csv_size_mb"] = round(csv_size_mb, 3)

    with METADATA_JSON_PATH.open("w", encoding="utf-8") as fh:
        json.dump(metadata, fh, indent=2)

    print("\n=== Final Processed Dataset Summary ===")
    for drug_label, _ in DRUGS:
        n_final = metadata["drugs"][drug_label]["final_rows_excluding_dual_suspect"]
        print(f"  {drug_label}: {n_final:,} unique primary-suspect reports")
    print(f"  Total rows: {len(combined_rows):,}")
    print(f"  Saved CSV: {SAMPLE_CSV_PATH} ({csv_size_mb:.2f} MB)")
    print(f"  Saved annual counts: {ANNUAL_CSV_PATH}")
    print(f"  Saved metadata: {METADATA_JSON_PATH}")


if __name__ == "__main__":
    main()
