#!/usr/bin/env python3
"""
Education funding per capita and population younger than 25.

Per capita = NCES NPEFS total K–12 revenue (TR, dollars) ÷ ACS population younger than 25.
Population under 25 = ACS B01003 total minus S1501 population 25 years and over (excludes age 25+).
"""
from __future__ import annotations

import sys
from pathlib import Path

from governance_sources import (
    ACS_YEAR,
    EDUCATION_FUNDING_COLUMN,
    EDUCATION_FUNDING_PER_CAPITA_COLUMN,
    NCES_FISCAL_YEAR,
    POP_UNDER_25_COLUMN,
    POP_25_PLUS_COLUMN,
    POP_COLUMN,
    resolve_csv_column,
)
from refresh_utils import (
    canonicalize_csv_headers,
    read_csv_rows,
    update_education_funding_per_capita,
    update_population_under_25,
    write_csv_rows,
)

EDU_COL_LEGACY = "Total Education Funding (in thousands)"

# Superseded headers (remove from CSV when refreshing).
LEGACY_POP_HEADERS: tuple[str, ...] = (
    f"Population aged 25 and under (ACS {ACS_YEAR} 5-year)",
    f"Education funding per capita ({NCES_FISCAL_YEAR} NCES $ / ACS {ACS_YEAR} pop age ≤25)",
)


def _dedupe_fieldnames(fieldnames: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for name in fieldnames:
        if name not in seen:
            seen.add(name)
            out.append(name)
    return out


def _drop_legacy_pop_columns(fieldnames: list[str], rows: list[dict[str, str]]) -> list[str]:
    drop = {h for h in LEGACY_POP_HEADERS if h in fieldnames}
    if not drop:
        return fieldnames
    return [f for f in fieldnames if f not in drop]


def refresh_path(csv_path: Path) -> int:
    fieldnames, rows = read_csv_rows(csv_path)
    fieldnames = _dedupe_fieldnames(_drop_legacy_pop_columns(fieldnames, rows))
    total_col = resolve_csv_column(fieldnames, POP_COLUMN, "Population (2022)")
    plus25_col = POP_25_PLUS_COLUMN
    if plus25_col not in fieldnames:
        return 0
    funding_col = resolve_csv_column(fieldnames, EDUCATION_FUNDING_COLUMN, EDU_COL_LEGACY)
    if funding_col not in fieldnames:
        return 0

    n_u25 = update_population_under_25(
        fieldnames, rows, total_col, plus25_col, POP_UNDER_25_COLUMN
    )
    n_pc = update_education_funding_per_capita(
        fieldnames,
        rows,
        funding_col,
        POP_UNDER_25_COLUMN,
        EDUCATION_FUNDING_PER_CAPITA_COLUMN,
    )
    write_csv_rows(csv_path, fieldnames, rows)
    canonicalize_csv_headers(csv_path)
    return n_u25 + n_pc


def main() -> None:
    root = Path(__file__).resolve().parent
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else root / "governence_data_enriched_acs2022.csv"
    if not path.exists():
        print(f"Missing {path}", file=sys.stderr)
        sys.exit(1)
    n = refresh_path(path)
    print(f"Education per capita / pop under 25: {n} row-updates in {path.name}")


if __name__ == "__main__":
    main()
