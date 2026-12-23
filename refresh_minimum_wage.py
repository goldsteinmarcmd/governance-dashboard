#!/usr/bin/env python3
"""
State minimum wage (general hourly rate employers must pay covered workers).

Curated from U.S. DOL state minimum wage pages, NCSL, and published 2026 schedules.
Rates are those **in effect on Dec. 31, 2026** (mid-year increases in AK, OR and FL included).
Where a state sets regional rates, this is the general statewide rate, not the metro tier
(New York outside NYC/Long Island/Westchester; Oregon's standard rate). Employers must pay the
higher of federal ($7.25) and applicable state/local rates.

Sources: https://www.dol.gov/agencies/whd/minimum-wage/state
https://www.ncsl.org/labor-and-employment/state-minimum-wages
"""
from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

from governance_sources import MINIMUM_WAGE_COLUMN, MINIMUM_WAGE_NOTE_COLUMN, MIN_WAGE_YEAR
from refresh_utils import norm_state, read_csv_rows, write_csv_rows

EXTRA_COLS = [MINIMUM_WAGE_NOTE_COLUMN]
FEDERAL_NOTE = f"Federal minimum (${MIN_WAGE_YEAR}: $7.25); no higher statewide minimum."


@dataclass(frozen=True)
class MinimumWageInfo:
    rate: str  # dollars per hour
    note: str = ""


def _w(rate: float, note: str = "") -> MinimumWageInfo:
    return MinimumWageInfo(rate=f"{rate:.2f}", note=note)


# Rates in effect Dec. 31, 2026.
STATE_MINIMUM_WAGE: dict[str, MinimumWageInfo] = {
    "Alabama": _w(7.25, FEDERAL_NOTE),
    "Alaska": _w(
        14.00,
        "Rose from $13.00 on July 1, 2026 (2024 ballot measure); $15.00 on July 1, 2027.",
    ),
    "Arizona": _w(15.15, "Indexed to CPI."),
    "Arkansas": _w(11.00),
    "California": _w(16.90, "Statewide; many cities/counties set higher local minimums."),
    "Colorado": _w(15.16, "Indexed to CPI; local ordinances may be higher."),
    "Connecticut": _w(16.94),
    "Delaware": _w(15.00),
    "Florida": _w(15.00, "Rose from $14.00 on Sept. 30, 2026 (2020 ballot measure)."),
    "Georgia": _w(
        7.25,
        "State statutory $5.15 for some non-FLSA employers; FLSA-covered workers $7.25.",
    ),
    "Hawaii": _w(16.00),
    "Idaho": _w(7.25, FEDERAL_NOTE),
    "Illinois": _w(15.00, "Chicago and Cook County have higher local rates."),
    "Indiana": _w(7.25, FEDERAL_NOTE),
    "Iowa": _w(7.25, FEDERAL_NOTE),
    "Kansas": _w(7.25, FEDERAL_NOTE),
    "Kentucky": _w(7.25, FEDERAL_NOTE),
    "Louisiana": _w(7.25, FEDERAL_NOTE),
    "Maine": _w(15.10, "Indexed to CPI."),
    "Maryland": _w(15.00, "Montgomery County and other locals may be higher."),
    "Massachusetts": _w(15.00),
    "Michigan": _w(13.73, "Scheduled increases under state law."),
    "Minnesota": _w(11.41, "Large-employer rate; small employers may differ."),
    "Mississippi": _w(7.25, FEDERAL_NOTE),
    "Missouri": _w(15.00),
    "Montana": _w(10.85, "Indexed to CPI; no tip credit on state minimum."),
    "Nebraska": _w(15.00),
    "Nevada": _w(12.00, "No tip credit if health benefits not offered."),
    "New Hampshire": _w(7.25, FEDERAL_NOTE),
    "New Jersey": _w(
        15.92,
        "Employers with 6+ employees; employers with fewer than 6 employees: $15.23/hr.",
    ),
    "New Mexico": _w(12.00, "Santa Fe and other locals may be higher."),
    "New York": _w(
        16.00,
        "General statewide rate; NYC, Long Island & Westchester $17.00/hr.",
    ),
    "North Carolina": _w(7.25, FEDERAL_NOTE),
    "North Dakota": _w(7.25, FEDERAL_NOTE),
    "Ohio": _w(11.00, "Indexed to CPI for employers with gross receipts over threshold."),
    "Oklahoma": _w(7.25, FEDERAL_NOTE),
    "Oregon": _w(
        15.55,
        "Standard rate since July 1, 2026; Portland metro $16.80/hr; non-urban counties $14.55/hr.",
    ),
    "Pennsylvania": _w(7.25, FEDERAL_NOTE),
    "Rhode Island": _w(16.00),
    "South Carolina": _w(7.25, FEDERAL_NOTE),
    "South Dakota": _w(11.85, "Indexed to CPI."),
    "Tennessee": _w(7.25, FEDERAL_NOTE),
    "Texas": _w(7.25, FEDERAL_NOTE),
    "Utah": _w(7.25, FEDERAL_NOTE),
    "Vermont": _w(14.42, "Indexed to CPI."),
    "Virginia": _w(12.77, "Rises to $13.75 on Jan. 1, 2027 and $15.00 on Jan. 1, 2028 (signed April 2026)."),
    "Washington": _w(17.13, "Highest statewide rate; Seattle and other cities higher."),
    "West Virginia": _w(8.75, "Applies when employer has 6+ non-exempt employees."),
    "Wisconsin": _w(7.25, FEDERAL_NOTE),
    "Wyoming": _w(
        7.25,
        "State statutory $5.15 for some non-FLSA employers; FLSA-covered workers $7.25.",
    ),
}


def lookup_minimum_wage(state: str) -> MinimumWageInfo:
    st = norm_state(state)
    if st in STATE_MINIMUM_WAGE:
        return STATE_MINIMUM_WAGE[st]
    return _w(7.25, FEDERAL_NOTE)


def ensure_columns(fieldnames: list[str]) -> list[str]:
    cols = [MINIMUM_WAGE_COLUMN, *EXTRA_COLS]
    if MINIMUM_WAGE_COLUMN in fieldnames:
        anchor = MINIMUM_WAGE_COLUMN
        to_add = EXTRA_COLS
    elif "Paid Vacation Program Detail" in fieldnames:
        anchor = "Paid Vacation Program Detail"
        to_add = cols
    elif "Parental Leave Program Detail" in fieldnames:
        anchor = "Parental Leave Program Detail"
        to_add = cols
    else:
        return fieldnames + [c for c in cols if c not in fieldnames]
    insert_at = fieldnames.index(anchor) + 1
    out = list(fieldnames)
    for col in reversed(to_add):
        if col not in out:
            out.insert(insert_at, col)
    return out


def apply_row(row: dict[str, str], info: MinimumWageInfo) -> None:
    row[MINIMUM_WAGE_COLUMN] = info.rate
    row[MINIMUM_WAGE_NOTE_COLUMN] = info.note


def refresh_path(csv_path: Path) -> int:
    fieldnames, rows = read_csv_rows(csv_path)
    fieldnames = ensure_columns(fieldnames)
    n = 0
    for row in rows:
        st = norm_state(row.get("State", ""))
        if not st:
            continue
        apply_row(row, lookup_minimum_wage(st))
        n += 1
    write_csv_rows(csv_path, fieldnames, rows)
    return n


def main() -> None:
    root = Path(__file__).resolve().parent
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else root / "governence_data_enriched_acs2022.csv"
    if not path.exists():
        print(f"Missing {path}", file=sys.stderr)
        sys.exit(1)
    n = refresh_path(path)
    print(f"Minimum wage ({MIN_WAGE_YEAR}): {n} states updated in {path.name}")


if __name__ == "__main__":
    main()
