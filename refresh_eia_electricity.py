#!/usr/bin/env python3
"""
State residential electricity prices from EIA Open Data API v2.

Source: electricity/retail-sales, sector RES (residential), annual average ¢/kWh.
Also writes % difference vs U.S. average for the same vintage.

Override year with env `EIA_ELECTRICITY_YEAR` (default 2025).
Optional API key: `EIA_API_KEY` in env or .env (falls back to DEMO_KEY).
"""
from __future__ import annotations

import json
import os
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

from governance_sources import (
    EIA_ELECTRICITY_COLUMNS,
    EIA_ELECTRICITY_PRICE_COLUMN,
    EIA_ELECTRICITY_VS_US_COLUMN,
    EIA_ELECTRICITY_YEAR,
)
from refresh_utils import USER_AGENT, canonicalize_csv_headers, norm_state, read_csv_rows, write_csv_rows

EIA_API_URL = "https://api.eia.gov/v2/electricity/retail-sales/data/"

USPS_TO_STATE: dict[str, str] = {
    "AL": "Alabama",
    "AK": "Alaska",
    "AZ": "Arizona",
    "AR": "Arkansas",
    "CA": "California",
    "CO": "Colorado",
    "CT": "Connecticut",
    "DE": "Delaware",
    "FL": "Florida",
    "GA": "Georgia",
    "HI": "Hawaii",
    "ID": "Idaho",
    "IL": "Illinois",
    "IN": "Indiana",
    "IA": "Iowa",
    "KS": "Kansas",
    "KY": "Kentucky",
    "LA": "Louisiana",
    "ME": "Maine",
    "MD": "Maryland",
    "MA": "Massachusetts",
    "MI": "Michigan",
    "MN": "Minnesota",
    "MS": "Mississippi",
    "MO": "Missouri",
    "MT": "Montana",
    "NE": "Nebraska",
    "NV": "Nevada",
    "NH": "New Hampshire",
    "NJ": "New Jersey",
    "NM": "New Mexico",
    "NY": "New York",
    "NC": "North Carolina",
    "ND": "North Dakota",
    "OH": "Ohio",
    "OK": "Oklahoma",
    "OR": "Oregon",
    "PA": "Pennsylvania",
    "RI": "Rhode Island",
    "SC": "South Carolina",
    "SD": "South Dakota",
    "TN": "Tennessee",
    "TX": "Texas",
    "UT": "Utah",
    "VT": "Vermont",
    "VA": "Virginia",
    "WA": "Washington",
    "WV": "West Virginia",
    "WI": "Wisconsin",
    "WY": "Wyoming",
}

STATE_TO_USPS: dict[str, str] = {v: k for k, v in USPS_TO_STATE.items()}


def eia_api_key() -> str:
    for name in ("EIA_API_KEY", "EIA_API_key"):
        v = (os.environ.get(name) or "").strip().strip("'\"")
        if v:
            return v
    root = Path(__file__).resolve().parent
    env_path = root / ".env"
    if env_path.is_file():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            m = re.match(r"^(?:export\s+)?EIA_API_(?:KEY|key)\s*=\s*['\"]?([^'\"#\s]+)", line, re.I)
            if m:
                return m.group(1).strip()
    return "DEMO_KEY"


def fetch_retail_prices(year: str) -> tuple[dict[str, float], float | None]:
    """Return {State name: ¢/kWh} and U.S. average for `year`."""
    params = [
        ("api_key", eia_api_key()),
        ("frequency", "annual"),
        ("data[0]", "price"),
        ("facets[sectorid][]", "RES"),
        ("length", "5000"),
    ]
    url = EIA_API_URL + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=120) as resp:
        payload = json.loads(resp.read().decode())

    by_state_year: dict[str, dict[str, float]] = {}
    us_by_year: dict[str, float] = {}
    for row in payload.get("response", {}).get("data", []):
        if row.get("period") != year:
            continue
        sid = str(row.get("stateid", ""))
        try:
            price = float(row["price"])
        except (KeyError, TypeError, ValueError):
            continue
        if sid == "US":
            us_by_year[year] = price
        elif len(sid) == 2 and sid.isalpha():
            state = USPS_TO_STATE.get(sid.upper())
            if state:
                by_state_year.setdefault(state, {})[year] = price

    states = {st: prices[year] for st, prices in by_state_year.items() if year in prices}
    us_avg = us_by_year.get(year)
    return states, us_avg


def ensure_columns(fieldnames: list[str]) -> list[str]:
    cols = list(EIA_ELECTRICITY_COLUMNS)
    if EIA_ELECTRICITY_PRICE_COLUMN in fieldnames:
        anchor = EIA_ELECTRICITY_PRICE_COLUMN
        to_add = [c for c in cols if c != anchor]
    elif "Median AQI" in fieldnames or any("AQI" in c for c in fieldnames):
        anchor = next(c for c in fieldnames if "Median AQI" in c or c == "Median AQI")
        to_add = cols
    elif MINIMUM_WAGE_NOTE := next(
        (c for c in fieldnames if c.startswith("Minimum Wage Note")), None
    ):
        anchor = MINIMUM_WAGE_NOTE
        to_add = cols
    else:
        return fieldnames + [c for c in cols if c not in fieldnames]

    out = list(fieldnames)
    insert_at = out.index(anchor) + 1
    for col in reversed(to_add):
        if col not in out:
            out.insert(insert_at, col)
    return out


def refresh_path(csv_path: Path, year: str | None = None) -> int:
    yr = year or EIA_ELECTRICITY_YEAR
    canonicalize_csv_headers(csv_path)  # rename last year's column before filling it
    fieldnames, rows = read_csv_rows(csv_path)
    fieldnames = ensure_columns(fieldnames)

    prices, us_avg = fetch_retail_prices(yr)
    if not prices:
        raise RuntimeError(f"No EIA residential prices returned for year {yr}")

    n = 0
    for row in rows:
        st = norm_state(row.get("State", ""))
        price = prices.get(st)
        if price is None:
            continue
        row[EIA_ELECTRICITY_PRICE_COLUMN] = f"{price:.2f}"
        if us_avg and us_avg > 0:
            pct_diff = 100.0 * (price - us_avg) / us_avg
            row[EIA_ELECTRICITY_VS_US_COLUMN] = f"{pct_diff:+.1f}%"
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
        f"EIA residential electricity ({EIA_ELECTRICITY_YEAR}): "
        f"{n} states updated in {path.name}"
    )


if __name__ == "__main__":
    main()
