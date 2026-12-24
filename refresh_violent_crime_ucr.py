#!/usr/bin/env python3
"""
Violent crime by state, from the FBI.

Reads `data/fbi_violent_crime_{UCR_YEAR}.csv`, taken from the FBI's "Summary Reporting System
estimated crimes" file (Crime Data Explorer, Documents & Downloads: estimated_crimes_1979_2025.csv):
https://cde.ucr.cjis.gov/LATEST/webapp/#/pages/downloads

Rates use the FBI's own population for each year. The FBI estimates for agencies that did not report,
and revises earlier years. It notes limited 2025 data from Florida and North Dakota.

To move to a newer year, add the new file to `data/`, then change `UCR_YEAR` in `governance_sources.py`.
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

from governance_sources import UCR_YEAR, VIOLENT_COUNT_COLUMN, VIOLENT_RATE_COLUMN
from refresh_utils import canonicalize_csv_headers, norm_state, read_csv_rows, write_csv_rows

ROOT = Path(__file__).resolve().parent
US = "United States Total"


def load_crime(year: str = UCR_YEAR) -> dict[str, dict[str, tuple[int, float]]]:
    """state name (or US) -> {year: (violent crimes, rate per 100,000)} for `year` and the year before."""
    out = {}
    with (ROOT / "data" / f"fbi_violent_crime_{year}.csv").open(newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            out[r["State"]] = {
                y: (int(r[f"Violent crimes {y}"]), 1e5 * int(r[f"Violent crimes {y}"]) / int(r[f"Population {y}"]))
                for y in (str(int(year) - 1), year)
            }
    return out


def refresh_path(csv_path: Path) -> int:
    crime = load_crime()
    canonicalize_csv_headers(csv_path)  # rename last year's columns before filling them
    fieldnames, rows = read_csv_rows(csv_path)
    n = 0
    for row in rows:
        found = crime.get(norm_state(row.get("State", "")))
        if found:
            count, rate = found[UCR_YEAR]
            row[VIOLENT_COUNT_COLUMN], row[VIOLENT_RATE_COLUMN] = str(count), f"{rate:.1f}"
            n += 1
    write_csv_rows(csv_path, fieldnames, rows)
    return n


def main() -> None:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "governence_data_enriched_acs2022.csv"
    if not path.exists():
        print(f"Missing {path}", file=sys.stderr)
        sys.exit(1)
    print(f"Violent crime refresh: {refresh_path(path)} states updated (FBI {UCR_YEAR}), {path.name}")


if __name__ == "__main__":
    main()
