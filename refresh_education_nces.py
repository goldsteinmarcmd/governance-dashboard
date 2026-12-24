#!/usr/bin/env python3
"""
Total public K–12 education revenue by state from NCES NPEFS (National Public Education Financial Survey).

Uses column **TR** (total revenues from all sources), stored in **thousands of dollars**
to match `Total Education Funding (in thousands)`.

Default fiscal year: 2023 (NCES provisional v1a). Override with env `NCES_FISCAL_YEAR`.
"""
from __future__ import annotations

import os
import sys
import urllib.request
import zipfile
from io import BytesIO
from pathlib import Path

import pandas as pd

from refresh_utils import (
    USER_AGENT,
    canonicalize_csv_headers,
    norm_state,
    read_csv_rows,
    resolve_csv_column,
    write_csv_rows,
)

try:
    from governance_sources import EDUCATION_FUNDING_COLUMN, NCES_FISCAL_YEAR
except ImportError:
    NCES_FISCAL_YEAR = os.environ.get("NCES_FISCAL_YEAR", "2023")
    EDUCATION_FUNDING_COLUMN = f"Total Education Funding ({NCES_FISCAL_YEAR}) (in thousands)"

EDU_COL_LEGACY = "Total Education Funding (in thousands)"
# Provisional files (see https://nces.ed.gov/ccd/stfis_rev.asp): zipped Excel, or tab-separated text from FY23
NCES_URL_BY_YEAR: dict[str, str] = {
    "2023": "https://nces.ed.gov/ccd/Data/txt/stfis23_1a.txt",
    "2022": "https://nces.ed.gov/ccd/Data/zip/stfis22_1a_xls.zip",
    "2021": "https://nces.ed.gov/ccd/Data/zip/stfis21_1a_xls.zip",
    "2020": "https://nces.ed.gov/ccd/Data/zip/stfis20_1a_xls.zip",
}


def fetch_total_revenue_thousands(fiscal_year: str = NCES_FISCAL_YEAR) -> dict[str, int]:
    url = NCES_URL_BY_YEAR.get(fiscal_year)
    if not url:
        raise ValueError(f"No NCES NPEFS file URL for fiscal year {fiscal_year}")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=120) as resp:
        blob = resp.read()
    if url.endswith(".txt"):
        df = pd.read_csv(BytesIO(blob), sep="\t", encoding="latin-1")
    else:
        with zipfile.ZipFile(BytesIO(blob)) as zf:
            xlsx = next(n for n in zf.namelist() if n.lower().endswith((".xlsx", ".xls")))
            df = pd.read_excel(zf.open(xlsx))
    out: dict[str, int] = {}
    for _, row in df.iterrows():
        st = norm_state(row.get("STNAME", ""))
        if not st:
            continue
        tr = row.get("TR")
        if tr in (-1, -2, None) or (isinstance(tr, float) and pd.isna(tr)):
            continue
        try:
            val = int(float(tr))
        except (TypeError, ValueError):
            continue
        if val <= 0:
            continue
        # NPEFS TR is in dollars; dashboard column is thousands.
        out[st] = val // 1000
    return out


def refresh_path(csv_path: Path, fiscal_year: str | None = None) -> int:
    canonicalize_csv_headers(csv_path)  # rename last year's columns before filling them
    fieldnames, rows = read_csv_rows(csv_path)
    edu_col = resolve_csv_column(fieldnames, EDUCATION_FUNDING_COLUMN, EDU_COL_LEGACY)
    if edu_col not in fieldnames:
        return 0
    funding = fetch_total_revenue_thousands(fiscal_year or NCES_FISCAL_YEAR)
    n = 0
    for row in rows:
        st = norm_state(row.get("State", ""))
        val = funding.get(st)
        if val is None:
            continue
        row[edu_col] = f"{val:,}"
        n += 1
    from refresh_utils import rename_csv_column

    if edu_col != EDUCATION_FUNDING_COLUMN:
        fieldnames = rename_csv_column(fieldnames, rows, edu_col, EDUCATION_FUNDING_COLUMN)
    write_csv_rows(csv_path, fieldnames, rows)
    canonicalize_csv_headers(csv_path)
    try:
        import refresh_education_per_capita

        refresh_education_per_capita.refresh_path(csv_path)
    except Exception:
        pass
    return n


def main() -> None:
    root = Path(__file__).resolve().parent
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else root / "governence_data_enriched_acs2022.csv"
    if not path.exists():
        print(f"Missing {path}", file=sys.stderr)
        sys.exit(1)
    n = refresh_path(path)
    print(f"Education funding (NCES NPEFS FY{NCES_FISCAL_YEAR}): {n} states updated in {path.name}")


if __name__ == "__main__":
    main()
