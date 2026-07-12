#!/usr/bin/env python3
"""
Physicians per 100,000 residents from CDC NCHS *Health, United States* (2018 table).

Source: https://www.ncbi.nlm.nih.gov/books/NBK569310/table/ch2.tab16/
"""
from __future__ import annotations

import sys
import urllib.request
from io import BytesIO
from pathlib import Path

import pandas as pd

from refresh_utils import (
    USER_AGENT,
    canonicalize_csv_headers,
    norm_state,
    read_csv_rows,
    rename_csv_column,
    write_csv_rows,
)

try:
    from governance_sources import PHYSICIANS_COLUMN, resolve_csv_column
except ImportError:
    PHYSICIANS_COLUMN = "Number of Doctors per 100,000 resident population (CDC 2018)"

    def resolve_csv_column(fieldnames: list[str], new_name: str, *legacy_names: str) -> str:
        if new_name in fieldnames:
            return new_name
        for leg in legacy_names:
            if leg in fieldnames:
                return leg
        return new_name


CDC_PHYSICIANS_URL = (
    "https://www.ncbi.nlm.nih.gov/books/NBK569310/table/ch2.tab16/?report=objectonly"
)


def fetch_physicians_per_100k() -> dict[str, float]:
    req = urllib.request.Request(CDC_PHYSICIANS_URL, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=90) as resp:
        html = resp.read()
    tables = pd.read_html(BytesIO(html))
    df = tables[0]
    df.columns = [str(c).strip() for c in df.columns]
    area_col = next((c for c in df.columns if "area" in c.lower()), df.columns[0])
    val_col = next((c for c in df.columns if "100" in c or "population" in c.lower()), df.columns[-1])
    out: dict[str, float] = {}
    for _, row in df.iterrows():
        area = norm_state(row[area_col])
        if area in ("United States", ""):
            continue
        try:
            out[area] = float(row[val_col])
        except (TypeError, ValueError):
            continue
    return out


def refresh_path(csv_path: Path) -> int:
    fieldnames, rows = read_csv_rows(csv_path)
    phys_col = resolve_csv_column(
        fieldnames,
        PHYSICIANS_COLUMN,
        "Number of Doctors per 100,000 resident population",
    )
    if phys_col not in fieldnames:
        return 0
    rates = fetch_physicians_per_100k()
    n = 0
    for row in rows:
        st = norm_state(row.get("State", ""))
        rate = rates.get(st)
        if rate is None:
            continue
        row[phys_col] = f"{rate:.2f}"
        n += 1
    if phys_col != PHYSICIANS_COLUMN:
        fieldnames = rename_csv_column(fieldnames, rows, phys_col, PHYSICIANS_COLUMN)
    write_csv_rows(csv_path, fieldnames, rows)
    canonicalize_csv_headers(csv_path)
    return n


def main() -> None:
    root = Path(__file__).resolve().parent
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else root / "governence_data_enriched_acs2022.csv"
    if not path.exists():
        print(f"Missing {path}", file=sys.stderr)
        sys.exit(1)
    n = refresh_path(path)
    print(f"Physicians (CDC 2018 per 100k): {n} states updated in {path.name}")


if __name__ == "__main__":
    main()
