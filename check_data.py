#!/usr/bin/env python3
"""Fail loudly if the state panel is internally inconsistent or implausible.

Runs in the Pages workflow before anything is built, so a bad refresh cannot be published.
It proves the file agrees with itself; it does not replace checking values against sources
(see DATA_QUALITY.md for what was checked and when).
"""
from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CSV_PATH = HERE / "governence_data_enriched_acs2022.csv"

# (column prefix, lowest plausible, highest plausible)
RANGES = (
    ("Median Income", 45_000, 130_000),
    ("Poverty Rate", 5, 25),
    ("Child poverty rate", 5, 35),
    ("Uninsured rate", 1.5, 22),
    ("Rent burden 30", 30, 65),
    ("Rent burden 50", 12, 35),
    ("SNAP household rate", 3, 25),
    ("No internet access", 2, 20),
    ("Broadband household rate", 75, 97),
    ("Life Expectancy (", 68, 83),
    ("Minimum Wage (", 7.25, 20),
    ("Residential electricity price", 8, 50),
    ("LMI energy burden (LEAD", 2, 15),
    # Below 0.15% no state is plausible: it means county jails are missing from Vera's year.
    ("Incarceration Rate", 0.15, 1.0),
    ("Violent crime rate", 80, 900),
)


def num(value: str) -> float | None:
    text = re.sub(r"[,$%+]", "", value or "").strip()
    try:
        return float(text)
    except ValueError:
        return None


def check(rows: list[dict[str, str]]) -> list[str]:
    cols = list(rows[0])

    def col(prefix: str) -> str:
        return next(c for c in cols if c.startswith(prefix))

    errors: list[str] = []
    states = [r["State"] for r in rows]
    if len(states) != 50 or len(set(states)) != 50:
        errors.append(f"expected 50 unique states, found {len(set(states))}")

    for r in rows:
        st = r["State"]

        def g(prefix: str) -> float:
            v = num(r[col(prefix)])
            if v is None:
                errors.append(f"{st}: {col(prefix)} is blank or not a number")
                return float("nan")
            return v

        def same(label: str, a: float, b: float, tol: float) -> None:
            if not abs(a - b) <= tol:
                errors.append(f"{st}: {label}: stored {a:,.2f}, recomputed {b:,.2f}")

        for prefix, lo, hi in RANGES:
            v = g(prefix)
            if not lo <= v <= hi:
                errors.append(f"{st}: {col(prefix)} = {v} is outside {lo}–{hi}")
        for c, v in r.items():
            if (v or "").strip().lower() == "nan" or any(t in (v or "") for t in ("#DIV", "#VALUE", "#REF")):
                errors.append(f"{st}: {c} holds {v!r}")

        pop = g("Population (ACS")
        same("GDP per capita", g("State GDP per capita"), g("State GDP (") * 1e6 / pop, 2)
        same("population under 25", g("Population younger"), pop - g("Population over the age"), 1)
        same(
            "education funding per capita",
            g("Education funding per"),
            g("Total Education") * 1000 / g("Population younger"),
            2,
        )
        same("incarceration rate", g("Incarceration Rate"), g("Incarcerated Total") / pop * 100, 0.006)
        same("violent crime count", g("Total Violent"), g("Violent crime rate") * pop / 1e5, 2)
        universe = g("Number in Poverty") / (g("Poverty Rate") / 100) / pop
        if not 0.95 < universe < 1:
            errors.append(f"{st}: poverty count and rate imply a universe of {universe:.0%} of residents")
        if not g("Life Expectancy Male") < g("Life Expectancy (") < g("Life Expectancy Female"):
            errors.append(f"{st}: life expectancy is not between the male and female values")
        if not g("Rent burden 50") < g("Rent burden 30"):
            errors.append(f"{st}: 50% rent burden is not below 30% rent burden")
        trio = {r["Party"], r["State Senate Majority"], r["State House Majority"]}
        if r["Party Control"] != (r["Party"] if len(trio) == 1 else "Mixed"):
            errors.append(f"{st}: Party Control {r['Party Control']!r} does not follow from {sorted(trio)}")
    return errors


def main() -> None:
    with CSV_PATH.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    errors = check(rows)
    for e in errors:
        print("FAIL", e)
    if errors:
        sys.exit(f"{len(errors)} data problem(s); nothing was built.")
    print(f"Data checks passed: {len(rows)} states, {len(rows[0])} columns.")


if __name__ == "__main__":
    main()
