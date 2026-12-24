#!/usr/bin/env python3
"""
Merge DOE LEAD state LMI energy burden into governance CSV.

Reads bundled cache: data/lead_state_lmi_energy_burden.csv
(build via build_lead_state_burden_cache.py when LEAD vintage updates)

Burden = average electric + gas + other fuel cost / average income for households below 80% AMI
(DOE's definition), aggregated from LEAD county AMI files (ACS 2018–2022 calibrated to EIA utility data).
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

from governance_sources import (
    LEAD_ENERGY_BURDEN_COLUMN,
    LEAD_ENERGY_BURDEN_VS_US_COLUMN,
    LEAD_ENERGY_BURDEN_COLUMNS,
    LEAD_ENERGY_BURDEN_YEAR,
)
from refresh_utils import norm_state, read_csv_rows, write_csv_rows

DEFAULT_CACHE = Path(__file__).resolve().parent / "data" / "lead_state_lmi_energy_burden.csv"


def load_burden_cache(path: Path) -> dict[str, float]:
    if not path.is_file():
        raise FileNotFoundError(
            f"Missing {path}. Run: python3 build_lead_state_burden_cache.py"
        )
    out: dict[str, float] = {}
    with path.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            st = norm_state(row.get("State", ""))
            try:
                out[st] = float(row["LMI energy burden pct"])
            except (KeyError, TypeError, ValueError):
                continue
    return out


def ensure_columns(fieldnames: list[str]) -> list[str]:
    cols = list(LEAD_ENERGY_BURDEN_COLUMNS)
    if LEAD_ENERGY_BURDEN_COLUMN in fieldnames:
        anchor = LEAD_ENERGY_BURDEN_COLUMN
        to_add = [c for c in cols if c != anchor]
    elif "Residential electricity price" in " ".join(fieldnames):
        anchor = next(c for c in fieldnames if c.startswith("Residential electricity price"))
        to_add = cols
    else:
        return fieldnames + [c for c in cols if c not in fieldnames]

    out = list(fieldnames)
    insert_at = out.index(anchor) + 1
    for col in reversed(to_add):
        if col not in out:
            out.insert(insert_at, col)
    return out


def refresh_path(csv_path: Path, cache_path: Path | None = None) -> int:
    cache = cache_path or DEFAULT_CACHE
    burdens = load_burden_cache(cache)
    if not burdens:
        raise RuntimeError(f"No LEAD burden rows in {cache}")

    fieldnames, rows = read_csv_rows(csv_path)
    fieldnames = ensure_columns(fieldnames)

    values = list(burdens.values())
    us_avg = sum(values) / len(values) if values else None

    n = 0
    for row in rows:
        st = norm_state(row.get("State", ""))
        burden = burdens.get(st)
        if burden is None:
            continue
        row[LEAD_ENERGY_BURDEN_COLUMN] = f"{burden:.1f}"
        if us_avg and us_avg > 0:
            pct_diff = 100.0 * (burden - us_avg) / us_avg
            row[LEAD_ENERGY_BURDEN_VS_US_COLUMN] = f"{pct_diff:+.1f}%"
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
    print(
        f"LEAD LMI energy burden ({LEAD_ENERGY_BURDEN_YEAR}, AMI <80%): "
        f"{n} states updated in {path.name}"
    )


if __name__ == "__main__":
    main()
