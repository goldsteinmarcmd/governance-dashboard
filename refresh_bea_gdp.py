#!/usr/bin/env python3
"""
U.S. Bureau of Economic Analysis (BEA) — **current-dollar GDP** by state (annual).

Requires a free **BEA API User ID** in the environment variable **`BEA_API_KEY`**
(sign up: https://apps.bea.gov/API/signup/index.cfm).

Uses Regional dataset **SAGDP2** (Gross domestic product by state; iTable category **SAGDP2N**),
LineCode **1** (All industry total), GeoFIPS `SS000` (state SS FIPS padded to 5 digits + 000).

Docs: https://apps.bea.gov/API/signup/index.cfm and
https://www.bea.gov/resources/for-developers

Updates column `State GDP (2022) (in millions)` with the requested `GDP_YEAR`
(in millions, same units as the column name implies — verify the year you pass).
"""
from __future__ import annotations

import csv
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

from refresh_utils import (
    USER_AGENT,
    bea_api_user_id,
    canonicalize_csv_headers,
    rename_csv_column,
    update_state_gdp_per_capita,
)

BEA_URL = "https://apps.bea.gov/api/data"
# Keep in sync with `governance_sources.GDP_YEAR` and `GDP_DATA_YEAR` in app.py.
GDP_YEAR_DEFAULT = "2025"
GDP_YEAR = os.environ.get("BEA_GDP_YEAR", GDP_YEAR_DEFAULT)

try:
    from governance_sources import (
        GDP_COLUMN,
        GDP_PER_CAPITA_COLUMN,
        POP_COLUMN,
        resolve_csv_column,
    )
except ImportError:
    GDP_COLUMN = "State GDP (2025) (in millions)"
    GDP_PER_CAPITA_COLUMN = "State GDP per capita (2025 BEA / ACS 2024 pop, current $)"
    POP_COLUMN = "Population (ACS 2024 5-year)"

    def resolve_csv_column(fieldnames: list[str], new_name: str, *legacy_names: str) -> str:
        if new_name in fieldnames:
            return new_name
        for leg in legacy_names:
            if leg in fieldnames:
                return leg
        return new_name


def _norm_state(s: str) -> str:
    return re.sub(r"\s+", " ", str(s).replace("_", " ").strip())


def bea_state_gdp_millions(user_id: str, year: str) -> dict[str, float]:
    """State name -> GDP in millions of current dollars (Regional **SAGDP2**, LineCode 1)."""
    q = urllib.parse.urlencode(
        {
            "UserID": user_id,
            "method": "GetData",
            "datasetname": "Regional",
            "TableName": "SAGDP2",
            "LineCode": "1",
            "GeoFIPS": "STATE",
            "Year": year,
            "ResultFormat": "json",
        }
    )
    url = f"{BEA_URL}?{q}"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=120) as resp:
        payload = json.loads(resp.read().decode())
    err = payload.get("BEAAPI", {}).get("Error") or payload.get("BEAAPI", {}).get("Results", {}).get("Error")
    if err:
        raise RuntimeError(str(err))
    rows = payload.get("BEAAPI", {}).get("Results", {}).get("Data") or []
    out: dict[str, float] = {}
    for row in rows:
        geo = str(row.get("GeoFips", ""))
        if geo in ("00000", "") or str(row.get("GeoName", "")).startswith("United States"):
            continue
        name = str(row.get("GeoName", "")).replace("*", "").strip()
        if not name:
            continue
        raw = str(row.get("DataValue", "")).replace(",", "")
        try:
            out[name] = float(raw)
        except ValueError:
            continue
    return out


def refresh_path(
    csv_path: Path,
    gdp_col: str | None = None,
    year: str | None = None,
) -> int:
    uid = bea_api_user_id()
    if not uid:
        raise RuntimeError(
            "Set BEA_API_KEY (or BEA_API_key) in the environment, .env, or BEA_API_key file; "
            "see refresh_bea_gdp.py docstring."
        )

    yr = year or GDP_YEAR
    gdp_by_state = bea_state_gdp_millions(uid, yr)
    if not gdp_by_state and yr != "2024":
        gdp_by_state = bea_state_gdp_millions(uid, "2024")
        yr = "2024"
    if not gdp_by_state:
        raise RuntimeError(f"BEA returned no state GDP rows for year {yr} (SAGDP2).")

    with csv_path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames or [])
        rows = list(reader)

    gdp_col = gdp_col or resolve_csv_column(
        fieldnames, GDP_COLUMN, "State GDP (2022) (in millions)"
    )
    if gdp_col not in fieldnames:
        raise ValueError(f"CSV missing GDP column (tried {GDP_COLUMN!r} and legacy names)")

    n = 0
    for row in rows:
        st = _norm_state(row.get("State", ""))
        if st not in gdp_by_state:
            continue
        v = gdp_by_state[st]
        row[gdp_col] = f"{v:,.0f}"
        n += 1

    target_col = f"State GDP ({yr}) (in millions)"
    if gdp_col != target_col:
        fieldnames = rename_csv_column(fieldnames, rows, gdp_col, target_col)
    gdp_col = target_col

    pop_col = resolve_csv_column(fieldnames, POP_COLUMN, "Population (2022)")
    per_cap_col = resolve_csv_column(
        fieldnames,
        GDP_PER_CAPITA_COLUMN,
        f"State GDP per capita ({yr} BEA / ACS 2024 pop, current $)",
    )
    if per_cap_col != GDP_PER_CAPITA_COLUMN:
        fieldnames = rename_csv_column(fieldnames, rows, per_cap_col, GDP_PER_CAPITA_COLUMN)
    n_pc = update_state_gdp_per_capita(fieldnames, rows, gdp_col, pop_col, GDP_PER_CAPITA_COLUMN)

    with csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    canonicalize_csv_headers(csv_path)
    return n, n_pc


def main() -> None:
    root = Path(__file__).resolve().parent
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else root / "governence_data_enriched_acs2022.csv"
    if not path.exists():
        print(f"Missing {path}", file=sys.stderr)
        sys.exit(1)
    n, n_pc = refresh_path(path)
    print(f"BEA GDP refresh: {n} states updated, {n_pc} per-capita values, {path.name}")


if __name__ == "__main__":
    main()
