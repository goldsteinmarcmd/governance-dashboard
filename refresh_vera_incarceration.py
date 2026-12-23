#!/usr/bin/env python3
"""
Vera Institute — *Incarceration Trends* state file (jail + prison + related totals).

Source: [incarceration_trends_state.csv](https://raw.githubusercontent.com/vera-institute/incarceration_trends/main/incarceration_trends_state.csv)
in [vera-institute/incarceration_trends](https://github.com/vera-institute/incarceration_trends).

Updates `Incarcerated Total` and `Incarceration Rate` (% of total resident population, matching prior
sheet semantics: incarcerated ÷ ACS population × 100).

Two traps in the source file, both of which produced wrong published numbers before 2026-12:

1. **Do not take the latest row per state.** Vera's 2024+ rows only contain the county jails collected
   so far (New Jersey's jail count falls from 7,757 in 2023 to 864 in 2024; Louisiana's from 18,991 to
   819), yet `total_incarceration` is still filled in. Every state is read from `VERA_YEAR`, the last
   year with near-complete jail reporting.
2. **Do not add jail + prison in unified states.** AK, CT, DE, HI, RI and VT run one state system, and
   `total_prison_pop` there already includes pretrial and short-sentence people. Vera's *approximated*
   jail count is a subset of it, so `total_incarceration` counts those people twice.
"""
from __future__ import annotations

import csv
import re
import sys
import urllib.request
from io import StringIO
from pathlib import Path

VERA_CSV = (
    "https://raw.githubusercontent.com/vera-institute/incarceration_trends/main/"
    "incarceration_trends_state.csv"
)

# Last year with near-complete county jail reporting. Before raising this, compare each state's
# `total_jail_pop` with the prior year: a large drop across many states means partial collection.
VERA_YEAR = 2023

UNIFIED_STATES = frozenset(
    {"Alaska", "Connecticut", "Delaware", "Hawaii", "Rhode Island", "Vermont"}
)


def _norm_state(s: str) -> str:
    return re.sub(r"\s+", " ", str(s).replace("_", " ").strip())


def _num(value: object) -> float:
    try:
        return float(str(value).strip() or 0)
    except ValueError:
        return 0.0


def incarcerated_by_state(rows: list[dict[str, str]], year: int = VERA_YEAR) -> dict[str, float]:
    """People incarcerated per state in `year`, without double-counting unified systems."""
    out: dict[str, float] = {}
    for row in rows:
        st = row.get("state_name", "").strip()
        if not st or int(_num(row.get("year"))) != year:
            continue
        col = "total_prison_pop" if st in UNIFIED_STATES else "total_incarceration"
        total = _num(row.get(col))
        if total > 0:
            out[st] = total
    return out


def refresh_path(
    csv_path: Path,
    pop_col: str | None = None,
    total_col: str = "Incarcerated Total",
    rate_col: str = "Incarceration Rate",
) -> int:
    with urllib.request.urlopen(VERA_CSV, timeout=120) as resp:
        text = resp.read().decode()

    vera_rows = list(csv.DictReader(StringIO(text)))
    vera_by_state = incarcerated_by_state(vera_rows)

    with csv_path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames or [])
        rows = list(reader)

    if total_col not in fieldnames or rate_col not in fieldnames:
        raise ValueError(f"CSV missing {total_col} or {rate_col}")

    try:
        from governance_sources import POP_COLUMN, resolve_csv_column
    except ImportError:
        POP_COLUMN = "Population (ACS 2024 5-year)"

        def resolve_csv_column(fieldnames: list[str], new_name: str, *legacy_names: str) -> str:
            if new_name in fieldnames:
                return new_name
            for leg in legacy_names:
                if leg in fieldnames:
                    return leg
            return new_name

    pop_col = pop_col or resolve_csv_column(fieldnames, POP_COLUMN, "Population (2022)")

    n = 0
    for row in rows:
        st = _norm_state(row.get("State", ""))
        ti = vera_by_state.get(st)
        if not ti:
            continue
        pop_raw = re.sub(r"[,$]", "", str(row.get(pop_col, "")).strip())
        try:
            pop = float(pop_raw)
        except ValueError:
            pop = 0.0
        total_int = int(round(ti))
        row[total_col] = f"{total_int:,}"
        if pop > 0:
            pct = 100.0 * ti / pop
            row[rate_col] = f"{pct:.2f}%"
        n += 1

    with csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    return n


def main() -> None:
    root = Path(__file__).resolve().parent
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else root / "governence_data_enriched_acs2022.csv"
    if not path.exists():
        print(f"Missing {path}", file=sys.stderr)
        sys.exit(1)
    n = refresh_path(path)
    print(f"Vera incarceration refresh: {n} states updated in {path.name}")


if __name__ == "__main__":
    main()
