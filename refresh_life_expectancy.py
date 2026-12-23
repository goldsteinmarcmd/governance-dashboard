#!/usr/bin/env python3
"""
Life expectancy at birth (overall, male, female), from CDC NCHS.

Reads `data/cdc_life_expectancy_{LE_YEAR}.csv`, taken from the data file behind CDC's
"U.S. Life Expectancy by State and Sex" map (2024 figures published November 30, 2026):
https://www.cdc.gov/nchs/data-visualization/state-life-expectancy/2024.htm

To move to a newer year, add the new file to `data/`, then change `LE_YEAR` in
`governance_sources.py`.
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

from governance_sources import LE_COLUMNS, LE_YEAR
from refresh_utils import canonicalize_csv_headers, norm_state, read_csv_rows, write_csv_rows

ROOT = Path(__file__).resolve().parent


def load_le(year: str = LE_YEAR) -> dict[str, tuple[str, str, str]]:
    """state name -> (overall, male, female)."""
    path = ROOT / "data" / f"cdc_life_expectancy_{year}.csv"
    with path.open(newline="", encoding="utf-8") as f:
        return {r["State"]: (r["Overall"], r["Male"], r["Female"]) for r in csv.DictReader(f)}


def refresh_path(csv_path: Path) -> int:
    le = load_le()
    canonicalize_csv_headers(csv_path)  # rename last year's column before filling it
    fieldnames, rows = read_csv_rows(csv_path)
    n = 0
    for row in rows:
        values = le.get(norm_state(row.get("State", "")))
        if values:
            row.update(zip(LE_COLUMNS, values))
            n += 1
    write_csv_rows(csv_path, fieldnames, rows)
    return n


def main() -> None:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "governence_data_enriched_acs2022.csv"
    if not path.exists():
        print(f"Missing {path}", file=sys.stderr)
        sys.exit(1)
    print(f"Life expectancy refresh: {refresh_path(path)} states updated (CDC {LE_YEAR}), {path.name}")


if __name__ == "__main__":
    main()
