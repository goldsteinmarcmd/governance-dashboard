#!/usr/bin/env python3
"""
People in state prisons and local jails, from the Bureau of Justice Statistics (BJS).

Reads `data/bjs_incarceration_2024.csv`, which combines:
- Prisoners in 2023, tables 2 and 14 (December 31, 2023): https://bjs.ojp.gov/document/p23st.zip
- Jail Inmates in 2024, table 2, a full census of jails (June 28, 2024): https://bjs.ojp.gov/document/ji24st.zip
- Census Bureau population estimates for July 1, 2024 (NST-EST2025)

Incarcerated = prisoners - prisoners held in local jails + everyone held in local jails, so nobody is
counted twice. Alaska, Connecticut, Delaware, Hawaii, Rhode Island and Vermont run one combined system,
and their prisoner count already includes jails. West Virginia's regional jails are in neither BJS table;
its jail figure is Vera's 2023 count (4,500), so that state is an estimate. Federal prisons are left out.

The sum of all states matches BJS's own national total less federal prisoners to within 0.2%.
This replaced Vera's state file in December 2026: its 2023 jail counts miss whole counties (570,000
people nationally against 664,200 in BJS's report).
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

from refresh_utils import norm_state, read_csv_rows, write_csv_rows

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "data" / "bjs_incarceration_2024.csv"
TOTAL, RATE = "Incarcerated Total", "Incarceration Rate"


def load_incarceration() -> dict[str, tuple[int, float]]:
    """state name -> (people incarcerated, percent of residents)."""
    out = {}
    with SOURCE.open(newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            n = (
                int(r["Prisoners Dec 31 2023"])
                - int(r["Of those held in local jails"])
                + int(r["Local jail inmates June 2024"])
            )
            out[r["State"]] = (n, 100 * n / int(r["Population July 1 2024"]))
    return out


def refresh_path(csv_path: Path) -> int:
    data = load_incarceration()
    fieldnames, rows = read_csv_rows(csv_path)
    n = 0
    for row in rows:
        found = data.get(norm_state(row.get("State", "")))
        if found:
            row[TOTAL], row[RATE] = f"{found[0]:,}", f"{found[1]:.3f}%"
            n += 1
    write_csv_rows(csv_path, fieldnames, rows)
    return n


def main() -> None:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "governence_data_enriched_acs2022.csv"
    if not path.exists():
        print(f"Missing {path}", file=sys.stderr)
        sys.exit(1)
    print(f"Incarceration refresh: {refresh_path(path)} states updated (BJS), {path.name}")


if __name__ == "__main__":
    main()
