#!/usr/bin/env python3
"""
State-level AQI summaries from EPA AirData annual county files.

Aggregates https://aqs.epa.gov/aqsweb/airdata/annual_aqi_by_county_{year}.zip
to state-level totals (sums day counts; max/median/90th percentile across counties).

Override year with env `EPA_AQI_YEAR` (default 2024).
"""
from __future__ import annotations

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
    rename_csv_column,
    write_csv_rows,
)

try:
    from governance_sources import AQI_BASE_NAMES, AQI_COLUMNS, EPA_AQI_YEAR, epa_aqi_column, resolve_csv_column
except ImportError:
    EPA_AQI_YEAR = "2024"
    AQI_BASE_NAMES = (
        "Max AQI",
        "90th Percentile AQI",
        "Median AQI",
        "% Good Days",
        "% Moderate Days",
        "% Unhealthy for Sensitive Groups Days",
        "% Unhealthy Days",
        "% Very Unhealthy Days",
        "% Hazardous Days",
    )

    def epa_aqi_column(base: str, year: str | None = None) -> str:
        return f"{base} ({year or EPA_AQI_YEAR})"

    AQI_COLUMNS = tuple(epa_aqi_column(b) for b in AQI_BASE_NAMES)

    def resolve_csv_column(fieldnames: list[str], new_name: str, *legacy_names: str) -> str:
        if new_name in fieldnames:
            return new_name
        for leg in legacy_names:
            if leg in fieldnames:
                return leg
        return new_name


EPA_ZIP_URL = "https://aqs.epa.gov/aqsweb/airdata/annual_aqi_by_county_{year}.zip"

DAY_MAP = {
    "% Good Days": "Good Days",
    "% Moderate Days": "Moderate Days",
    "% Unhealthy for Sensitive Groups Days": "Unhealthy for Sensitive Groups Days",
    "% Unhealthy Days": "Unhealthy Days",
    "% Very Unhealthy Days": "Very Unhealthy Days",
    "% Hazardous Days": "Hazardous Days",
}


def fetch_county_aqi(year: str = EPA_AQI_YEAR) -> pd.DataFrame:
    url = EPA_ZIP_URL.format(year=year)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=120) as resp:
        zbytes = resp.read()
    with zipfile.ZipFile(BytesIO(zbytes)) as zf:
        csv_name = next(n for n in zf.namelist() if n.endswith(".csv"))
        return pd.read_csv(zf.open(csv_name))


def aggregate_state_aqi(df: pd.DataFrame) -> dict[str, dict[str, str]]:
    df = df.copy()
    df["State"] = df["State"].map(norm_state)
    numeric_cols = [
        "Days with AQI",
        "Good Days",
        "Moderate Days",
        "Unhealthy for Sensitive Groups Days",
        "Unhealthy Days",
        "Very Unhealthy Days",
        "Hazardous Days",
        "Max AQI",
        "90th Percentile AQI",
        "Median AQI",
    ]
    for c in numeric_cols:
        df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0)

    out: dict[str, dict[str, str]] = {}
    for state, grp in df.groupby("State"):
        days_total = grp["Days with AQI"].sum()
        if days_total <= 0:
            continue
        row: dict[str, str] = {}
        row["Max AQI"] = f"{grp['Max AQI'].max():.6g}"
        row["90th Percentile AQI"] = f"{grp['90th Percentile AQI'].max():.6g}"
        row["Median AQI"] = f"{grp['Median AQI'].median():.6g}"
        for pct_col, day_col in DAY_MAP.items():
            pct = 100.0 * grp[day_col].sum() / days_total
            row[pct_col] = f"{pct:.2f}%"
        out[state] = row
    return out


def refresh_path(csv_path: Path, year: str | None = None) -> int:
    yr = year or EPA_AQI_YEAR
    fieldnames, rows = read_csv_rows(csv_path)
    col_map = {
        base: resolve_csv_column(fieldnames, epa_aqi_column(base, yr), base, epa_aqi_column(base))
        for base in AQI_BASE_NAMES
    }
    if not any(fn in fieldnames for fn in col_map.values()):
        return 0
    by_state = aggregate_state_aqi(fetch_county_aqi(yr))
    n = 0
    for row in rows:
        st = norm_state(row.get("State", ""))
        metrics = by_state.get(st)
        if not metrics:
            continue
        for base, col in col_map.items():
            if col in fieldnames and base in metrics:
                row[col] = metrics[base]
        n += 1
    for base, col in col_map.items():
        canonical = epa_aqi_column(base, yr)
        if col != canonical:
            fieldnames = rename_csv_column(fieldnames, rows, col, canonical)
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
    print(f"EPA AQI ({EPA_AQI_YEAR} county rollup): {n} states updated in {path.name}")


if __name__ == "__main__":
    main()
