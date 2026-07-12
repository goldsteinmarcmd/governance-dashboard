#!/usr/bin/env python3
"""Ensure GDP per capita, parental leave, and paid vacation columns exist on the enriched CSV."""
from __future__ import annotations

from pathlib import Path

from governance_sources import (
    GDP_COLUMN,
    GDP_PER_CAPITA_COLUMN,
    MINIMUM_WAGE_TABLE_COLUMNS,
    POP_COLUMN,
    resolve_csv_column,
)
from refresh_utils import read_csv_rows, update_state_gdp_per_capita, write_csv_rows

ROOT = Path(__file__).resolve().parent
DEFAULT_CSV = ROOT / "governence_data_enriched_acs2022.csv"

PARENTAL_COLS = (
    "Parental Leave Policy",
    "Parental Leave Mandate (paid)",
    "Parental Leave Paid Days",
    "Parental Leave Wage Replacement (%)",
    "Parental Leave Program Detail",
)

VACATION_COLS = (
    "Paid Vacation Policy",
    "Paid Vacation Mandate (paid)",
    "Paid Vacation Minimum Days",
    "Paid Vacation Wage Replacement (%)",
    "Paid Vacation Program Detail",
)

REQUIRED = (GDP_PER_CAPITA_COLUMN, *PARENTAL_COLS, *VACATION_COLS, *MINIMUM_WAGE_TABLE_COLUMNS)


def missing_policy_columns(fieldnames: list[str]) -> list[str]:
    return [c for c in REQUIRED if c not in fieldnames]


def refresh_gdp_per_capita_only(csv_path: Path) -> int:
    fieldnames, rows = read_csv_rows(csv_path)
    gdp_col = resolve_csv_column(fieldnames, GDP_COLUMN, "State GDP (2022) (in millions)")
    pop_col = resolve_csv_column(fieldnames, POP_COLUMN, "Population (2022)")
    if gdp_col not in fieldnames or pop_col not in fieldnames:
        return 0
    if GDP_PER_CAPITA_COLUMN not in fieldnames:
        fieldnames.append(GDP_PER_CAPITA_COLUMN)
    return update_state_gdp_per_capita(fieldnames, rows, gdp_col, pop_col, GDP_PER_CAPITA_COLUMN)


def ensure_policy_columns_on_csv(csv_path: Path | None = None) -> bool:
    """Write missing policy columns to disk. Returns True if the file was updated."""
    path = csv_path or DEFAULT_CSV
    if not path.is_file():
        return False

    fieldnames, _ = read_csv_rows(path)
    if not missing_policy_columns(fieldnames):
        return False

    try:
        import refresh_parental_leave

        refresh_parental_leave.refresh_path(path)
    except Exception:
        pass

    try:
        import refresh_paid_vacation

        refresh_paid_vacation.refresh_path(path)
    except Exception:
        pass

    try:
        import refresh_minimum_wage

        refresh_minimum_wage.refresh_path(path)
    except Exception:
        pass

    try:
        import refresh_bea_gdp

        refresh_bea_gdp.refresh_path(path)
    except Exception:
        fieldnames, rows = read_csv_rows(path)
        if GDP_PER_CAPITA_COLUMN in missing_policy_columns(fieldnames):
            refresh_gdp_per_capita_only(path)

    fieldnames, _ = read_csv_rows(path)
    return not missing_policy_columns(fieldnames)


def augment_policy_columns_dataframe(df):  # pd.DataFrame — avoid hard import cycle
    """Fill policy columns in-memory when CSV/cache is stale (no disk write)."""
    import pandas as pd

    from refresh_minimum_wage import apply_row as apply_min_wage, lookup_minimum_wage
    from refresh_parental_leave import apply_row as apply_parental, lookup_parental_leave
    from refresh_paid_vacation import apply_row as apply_vacation, lookup_paid_vacation
    from refresh_utils import norm_state, parse_sheet_number

    out = df.copy()
    if "State" not in out.columns:
        return out

    if not all(c in out.columns for c in PARENTAL_COLS):
        for col in PARENTAL_COLS:
            out[col] = ""
        for idx in out.index:
            d = {c: out.at[idx, c] for c in out.columns}
            apply_parental(d, lookup_parental_leave(d.get("State", "")))
            for col in PARENTAL_COLS:
                out.at[idx, col] = d.get(col, "")

    if not all(c in out.columns for c in VACATION_COLS):
        for col in VACATION_COLS:
            out[col] = ""
        for idx in out.index:
            d = {c: out.at[idx, c] for c in out.columns}
            apply_vacation(d, lookup_paid_vacation(d.get("State", "")))
            for col in VACATION_COLS:
                out.at[idx, col] = d.get(col, "")

    if not all(c in out.columns for c in MINIMUM_WAGE_TABLE_COLUMNS):
        for col in MINIMUM_WAGE_TABLE_COLUMNS:
            out[col] = ""
        for idx in out.index:
            d = {c: out.at[idx, c] for c in out.columns}
            apply_min_wage(d, lookup_minimum_wage(d.get("State", "")))
            for col in MINIMUM_WAGE_TABLE_COLUMNS:
                out.at[idx, col] = d.get(col, "")

    if GDP_PER_CAPITA_COLUMN not in out.columns:
        gdp_src = next(
            (c for c in (GDP_COLUMN, "State GDP (2022) (in millions)") if c in out.columns),
            None,
        )
        pop_src = next((c for c in (POP_COLUMN, "Population (2022)") if c in out.columns), None)
        if "_gdp_millions" in out.columns and pop_src:
            pop = pd.to_numeric(
                out[pop_src].astype(str).str.replace(r"[,$]", "", regex=True),
                errors="coerce",
            )
            out[GDP_PER_CAPITA_COLUMN] = (out["_gdp_millions"] * 1_000_000.0 / pop).where(pop > 0)
        elif gdp_src and pop_src:
            out[GDP_PER_CAPITA_COLUMN] = out.apply(
                lambda r: (
                    parse_sheet_number(r[gdp_src]) * 1_000_000.0 / parse_sheet_number(r[pop_src])
                    if parse_sheet_number(r[pop_src]) > 0
                    else float("nan")
                ),
                axis=1,
            )

    return out


if __name__ == "__main__":
    updated = ensure_policy_columns_on_csv()
    print("Updated CSV" if updated else "Policy columns already present")
