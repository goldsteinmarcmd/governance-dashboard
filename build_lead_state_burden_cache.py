#!/usr/bin/env python3
"""
Build state-level LMI energy burden from DOE LEAD Tool OpenEI county files.

Downloads per-state zips (data.openei.org/files/6219/{ST}-2022-LEAD-data.zip),
extracts only the AMI Counties CSV, and aggregates households below 80% AMI
(AMI150 buckets 0-30%, 30-60%, 60-80%) — matching LEAD low-income framing.

Output: data/lead_state_lmi_energy_burden.csv (used by refresh_lead_energy_burden.py)

Run manually when LEAD vintage updates (~yearly). Not part of routine enrich.
"""
from __future__ import annotations

import csv
import io
import sys
import urllib.request
import zipfile
from pathlib import Path

from refresh_utils import USER_AGENT, write_csv_rows

LEAD_YEAR = "2022"
LEAD_DATASET_ID = "6219"
LMI_AMI_BUCKETS = frozenset({"0-30%", "30-60%", "60-80%"})

USPS_TO_STATE: dict[str, str] = {
    "AL": "Alabama",
    "AK": "Alaska",
    "AZ": "Arizona",
    "AR": "Arkansas",
    "CA": "California",
    "CO": "Colorado",
    "CT": "Connecticut",
    "DE": "Delaware",
    "FL": "Florida",
    "GA": "Georgia",
    "HI": "Hawaii",
    "ID": "Idaho",
    "IL": "Illinois",
    "IN": "Indiana",
    "IA": "Iowa",
    "KS": "Kansas",
    "KY": "Kentucky",
    "LA": "Louisiana",
    "ME": "Maine",
    "MD": "Maryland",
    "MA": "Massachusetts",
    "MI": "Michigan",
    "MN": "Minnesota",
    "MS": "Mississippi",
    "MO": "Missouri",
    "MT": "Montana",
    "NE": "Nebraska",
    "NV": "Nevada",
    "NH": "New Hampshire",
    "NJ": "New Jersey",
    "NM": "New Mexico",
    "NY": "New York",
    "NC": "North Carolina",
    "ND": "North Dakota",
    "OH": "Ohio",
    "OK": "Oklahoma",
    "OR": "Oregon",
    "PA": "Pennsylvania",
    "RI": "Rhode Island",
    "SC": "South Carolina",
    "SD": "South Dakota",
    "TN": "Tennessee",
    "TX": "Texas",
    "UT": "Utah",
    "VT": "Vermont",
    "VA": "Virginia",
    "WA": "Washington",
    "WV": "West Virginia",
    "WI": "Wisconsin",
    "WY": "Wyoming",
}


def lead_zip_url(usps: str) -> str:
    return (
        f"https://data.openei.org/files/{LEAD_DATASET_ID}/"
        f"{usps.upper()}-{LEAD_YEAR}-LEAD-data.zip"
    )


def fetch_county_ami_csv(usps: str) -> bytes | None:
    url = lead_zip_url(usps)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            blob = resp.read()
    except OSError as exc:
        print(f"  skip {usps}: download failed ({exc})", file=sys.stderr)
        return None

    suffix = f" AMI Counties {LEAD_YEAR}.csv"
    with zipfile.ZipFile(io.BytesIO(blob)) as zf:
        for name in zf.namelist():
            if name.endswith(suffix):
                return zf.read(name)
    print(f"  skip {usps}: no county AMI CSV in zip", file=sys.stderr)
    return None


def state_lmi_burden(csv_bytes: bytes) -> tuple[float | None, float]:
    """Return (burden_pct, households).

    DOE defines energy burden as average annual energy cost divided by average annual household income.
    Each average has its own household count ("ELEP UNITS" and so on), because some homes have an income
    on record but no energy cost. Dividing one total by the other instead understates the burden.
    """
    totals = dict.fromkeys(("HINCP", "ELEP", "GASP", "FULP"), 0.0)
    homes = dict.fromkeys(totals, 0.0)
    units_total = 0.0
    text = csv_bytes.decode("utf-8", errors="replace")
    for row in csv.DictReader(io.StringIO(text)):
        if (row.get("AMI150") or "").strip() not in LMI_AMI_BUCKETS:
            continue
        units_total += float(row["UNITS"])
        for k in totals:
            totals[k] += float(row[f"{k}*UNITS"])
            homes[k] += float(row[f"{k} UNITS"])
    if not all(homes.values()) or totals["HINCP"] <= 0:
        return None, units_total
    mean = {k: totals[k] / homes[k] for k in totals}
    return 100.0 * (mean["ELEP"] + mean["GASP"] + mean["FULP"]) / mean["HINCP"], units_total


def build_cache(out_path: Path, *, states: set[str] | None = None, resume: bool = True) -> int:
    existing: dict[str, dict[str, str]] = {}
    if resume and out_path.is_file():
        with out_path.open(newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                existing[norm_state_key(row.get("State", ""))] = row

    rows_by_state: dict[str, dict[str, str]] = dict(existing)
    targets = sorted(
        ((usps, state) for usps, state in USPS_TO_STATE.items() if states is None or usps in states),
        key=lambda x: x[1],
    )
    for usps, state in targets:
        if resume and state in rows_by_state:
            print(f"Skip {state} (already cached)", flush=True)
            continue
        print(f"Fetching {state} ({usps})…", flush=True)
        blob = fetch_county_ami_csv(usps)
        if blob is None:
            continue
        burden, units = state_lmi_burden(blob)
        if burden is None:
            print(f"  skip {state}: no LMI burden computed", file=sys.stderr)
            continue
        rows_by_state[state] = {
            "State": state,
            "USPS": usps,
            "LMI energy burden pct": f"{burden:.1f}",
            "LMI household units": f"{units:.0f}",
            "LEAD year": LEAD_YEAR,
            "Income definition": "AMI below 80%",
        }
        print(f"  {state}: {burden:.1f}%", flush=True)
        # Incremental write so long runs survive interruption
        fieldnames = [
            "State",
            "USPS",
            "LMI energy burden pct",
            "LMI household units",
            "LEAD year",
            "Income definition",
        ]
        out_path.parent.mkdir(parents=True, exist_ok=True)
        write_csv_rows(
            out_path,
            fieldnames,
            [rows_by_state[s] for s in sorted(rows_by_state, key=lambda x: x.replace(" ", ""))],
        )

    fieldnames = [
        "State",
        "USPS",
        "LMI energy burden pct",
        "LMI household units",
        "LEAD year",
        "Income definition",
    ]
    rows = [rows_by_state[s] for s in sorted(rows_by_state)]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    write_csv_rows(out_path, fieldnames, rows)
    return len(rows)


def norm_state_key(name: str) -> str:
    return " ".join(str(name).replace("_", " ").split())


def main() -> None:
    root = Path(__file__).resolve().parent
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else root / "data" / "lead_state_lmi_energy_burden.csv"
    states: set[str] | None = None
    if "--states" in sys.argv:
        i = sys.argv.index("--states")
        states = {s.strip().upper() for s in sys.argv[i + 1].split(",") if s.strip()}
    resume = "--no-resume" not in sys.argv
    n = build_cache(out, states=states, resume=resume)
    print(f"Wrote {n} states to {out}", flush=True)


if __name__ == "__main__":
    main()
