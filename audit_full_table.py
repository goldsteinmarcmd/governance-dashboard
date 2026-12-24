#!/usr/bin/env python3
"""Compare governence_data_enriched_acs2022.csv to Full table display logic."""
from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

from governance_sources import (
    ACS_YEAR,
    BROADBAND_COLUMN,
    CHILD_POV_COLUMN,
    DUPLICATE_COLUMNS_TO_HIDE,
    EDUCATION_FUNDING_COLUMN,
    EPA_AQI_YEAR,
    GDP_COLUMN,
    GINI_COLUMN,
    LE_YEAR,
    LEGACY_COLUMN_RENAMES,
    MEDIAN_INCOME_COLUMN,
    NCES_FISCAL_YEAR,
    NO_INTERNET_COLUMN,
    PHYSICIANS_COLUMN,
    POVERTY_RATE_COLUMN,
    POP_COLUMN,
    RENT30_COLUMN,
    RENT50_COLUMN,
    SNAP_COLUMN,
    TABLE_METADATA_COLUMNS_TO_HIDE,
    UNINSURED_RATE_COLUMN,
    VIOLENT_COUNT_COLUMN,
    VIOLENT_RATE_COLUMN,
    epa_aqi_column,
)

ROOT = Path(__file__).resolve().parent
CSV = ROOT / "governence_data_enriched_acs2022.csv"

TABLE_FORMAT_DOLLAR = frozenset(
    {
        MEDIAN_INCOME_COLUMN,
        "Median Income",
        GDP_COLUMN,
        EDUCATION_FUNDING_COLUMN,
    }
)
TABLE_FORMAT_PERCENT = frozenset(
    {
        POVERTY_RATE_COLUMN,
        UNINSURED_RATE_COLUMN,
        RENT30_COLUMN,
        RENT50_COLUMN,
        CHILD_POV_COLUMN,
        SNAP_COLUMN,
        BROADBAND_COLUMN,
        NO_INTERNET_COLUMN,
    }
) | frozenset(epa_aqi_column(c) for c in ("% Good Days", "% Moderate Days"))
TABLE_FORMAT_GINI = frozenset({GINI_COLUMN, "Gini Coefficient 2019"})
TABLE_FORMAT_INTEGER = frozenset(
    {
        POP_COLUMN,
        "Population (2022)",
        "Uninsured population ACS (count)",
        "Population over the age of 25",
        "With a High School Diploma or higher",
        "With a Bachelor's Degree or higher",
        "With an Advanced Degree",
        "Number in Poverty",
    }
)

INV_RENAME = {v: k for k, v in LEGACY_COLUMN_RENAMES.items()}


def to_float_series(s: pd.Series) -> pd.Series:
    out = []
    for v in s:
        v = str(v).strip().strip('"')
        if v in ("", "nan", "#DIV/0!", "#VALUE!", "N/A"):
            out.append(float("nan"))
            continue
        v = re.sub(r"[%$,]", "", v)
        try:
            out.append(float(v))
        except ValueError:
            out.append(float("nan"))
    return pd.Series(out, index=s.index)


def prepare_display(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for col in out.columns:
        if col in TABLE_FORMAT_DOLLAR | TABLE_FORMAT_PERCENT | TABLE_FORMAT_GINI | TABLE_FORMAT_INTEGER:
            out[col] = to_float_series(out[col])
    return out


def raw_header(display_col: str) -> str:
    return INV_RENAME.get(display_col, display_col)


def main() -> None:
    raw = pd.read_csv(CSV)
    df = raw.rename(columns=LEGACY_COLUMN_RENAMES)
    display = prepare_display(df)

    visible = [
        c
        for c in df.columns
        if c not in DUPLICATE_COLUMNS_TO_HIDE
        and c not in TABLE_METADATA_COLUMNS_TO_HIDE
        and not c.startswith("_")
    ]

    mismatches: list[str] = []
    for col in visible:
        rc = raw_header(col)
        if rc not in raw.columns:
            mismatches.append(f"{col}: missing raw column {rc!r}")
            continue
        if col in TABLE_FORMAT_DOLLAR | TABLE_FORMAT_PERCENT | TABLE_FORMAT_GINI | TABLE_FORMAT_INTEGER:
            d = (to_float_series(raw[rc]) - display[col]).abs()
            if (d > 1e-6).any():
                i = int(d.idxmax())
                mismatches.append(
                    f"{col}: numeric mismatch row {raw.loc[i, 'State']} "
                    f"raw={raw.loc[i, rc]!r} display={display.loc[i, col]}"
                )
        else:
            r = raw[rc].astype(str).str.strip()
            d = display[col].astype(str).str.strip()
            if (r != d).any():
                i = int((r != d).idxmax())
                mismatches.append(f"{col}: text mismatch at {raw.loc[i, 'State']!r}")

    print("Rows:", len(raw), "| Visible columns:", len(visible))
    print("Raw vs Full-table display mismatches:", len(mismatches))
    for line in mismatches[:15]:
        print(" ", line)

    if "Gini Coefficient 2015-2019" in raw.columns and GINI_COLUMN in raw.columns:
        d = (to_float_series(raw[GINI_COLUMN]) - to_float_series(raw["Gini Coefficient 2015-2019"])).abs().max()
        print(f"Gini duplicate col max diff (hidden in UI): {d}")

    rate = to_float_series(df[VIOLENT_RATE_COLUMN])
    pop = to_float_series(df[POP_COLUMN])
    count = to_float_series(df[VIOLENT_COUNT_COLUMN])
    print(f"Violent count vs rate*pop/100k max % diff: {(rate * pop / 1000 / count - 100).abs().max():.1f}")

    inc = to_float_series(df["Incarcerated Total"])
    pop = to_float_series(df[POP_COLUMN])
    rate_pct = pd.to_numeric(df["Incarceration Rate"].astype(str).str.replace("%", ""), errors="coerce")
    print(f"Incarceration % vs 100*inc/pop max % diff: {(1e4 * inc / pop / rate_pct - 100).abs().max():.1f}")

    empty = []
    for col in visible:
        if display[col].isna().all() or (display[col].astype(str).str.strip() == "").all():
            empty.append(col)
    print("All-empty visible columns:", empty or "none")

    nan_pct = {}
    for col in visible:
        if col in TABLE_FORMAT_DOLLAR | TABLE_FORMAT_PERCENT | TABLE_FORMAT_GINI | TABLE_FORMAT_INTEGER:
            nan_pct[col] = f"{100 * display[col].isna().mean():.0f}% NaN"
    print("Sample NaN rates (formatted numerics):", {k: nan_pct[k] for k in list(nan_pct)[:5]})


if __name__ == "__main__":
    main()
