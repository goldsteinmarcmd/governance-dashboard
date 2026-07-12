#!/usr/bin/env python3
"""
Governors and state legislature party composition from Wikipedia.

- Governors: List of current United States governors
- Legislature: List of United States state legislatures (party strength)

Overwrites political columns in the enriched CSV (still verify against Open States / NGA).
"""
from __future__ import annotations

import re
import sys
import urllib.request
from io import BytesIO
from pathlib import Path

import pandas as pd

from refresh_utils import (
    USER_AGENT,
    chamber_majority,
    majority_pct,
    norm_state,
    normalize_gov_party,
    parse_party_strength,
    party_control_label,
    read_csv_rows,
    strip_state_label,
    write_csv_rows,
)

GOV_URL = "https://en.wikipedia.org/wiki/List_of_current_United_States_governors"
LEG_URL = "https://en.wikipedia.org/wiki/List_of_United_States_state_legislatures"


def _fetch_html(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=90) as resp:
        return resp.read()


def fetch_governors() -> dict[str, dict[str, str]]:
    tables = pd.read_html(BytesIO(_fetch_html(GOV_URL)))
    gov = tables[1]
    gov = gov.rename(columns={c: str(c) for c in gov.columns})
    out: dict[str, dict[str, str]] = {}
    for _, row in gov.iterrows():
        st = strip_state_label(row.get("State", ""))
        if not st or st.startswith("United States"):
            continue
        name_col = "Governor[14]" if "Governor[14]" in gov.columns else "Governor"
        gov_name = str(row.get(name_col, "")).strip()
        gov_name = re.sub(r"\[.*?\]", "", gov_name).strip()
        party_raw = row.get("Party[14]", "") if "Party[14]" in gov.columns else row.get("Party", "")
        if pd.isna(party_raw) or not str(party_raw).strip():
            alt = row.get("Party[14].1", "")
            if not pd.isna(alt) and str(alt).strip():
                party_raw = alt
        party = normalize_gov_party(party_raw)
        out[st] = {"Governor": gov_name, "Party": party}
    return out


def fetch_legislature() -> dict[str, dict[str, str]]:
    tables = pd.read_html(BytesIO(_fetch_html(LEG_URL)))
    leg = tables[3]
    state_col = ("State", "State")
    out: dict[str, dict[str, str]] = {}
    for _, row in leg.iterrows():
        st = strip_state_label(row.get(state_col, ""))
        if not st:
            continue
        sen_d, sen_r = parse_party_strength(row.get(("Upper house", "Party strength")))
        house_d, house_r = parse_party_strength(row.get(("Lower house", "Party strength")))
        if sen_d == 0 and sen_r == 0 and house_d == 0 and house_r == 0:
            continue
        sen_maj = chamber_majority(sen_d, sen_r)
        house_maj = chamber_majority(house_d, house_r)
        # Nebraska: unicameral legislature — mirror Senate counts into House columns.
        if house_d == 0 and house_r == 0 and (sen_d or sen_r):
            house_d, house_r = sen_d, sen_r
            house_maj = sen_maj
        out[st] = {
            "State Senate Democrats": str(sen_d),
            "State Senate Republicans": str(sen_r),
            "State Senate Majority": sen_maj,
            "State Senate Majority %": majority_pct(sen_d, sen_r),
            "State House Democrats": str(house_d),
            "State House Republicans": str(house_r),
            "State House Majority": house_maj,
            "State House Majority %": majority_pct(house_d, house_r),
        }
    return out


def refresh_path(csv_path: Path) -> int:
    fieldnames, rows = read_csv_rows(csv_path)
    governors = fetch_governors()
    legislatures = fetch_legislature()
    n = 0
    for row in rows:
        st = norm_state(row.get("State", ""))
        g = governors.get(st)
        leg = legislatures.get(st)
        if not g and not leg:
            continue
        if g:
            row["Governor"] = g["Governor"]
            row["Party"] = g["Party"]
        if leg:
            for k, v in leg.items():
                if v != "":
                    row[k] = v
        if g and leg:
            row["Party Control"] = party_control_label(
                g["Party"],
                leg.get("State Senate Majority", ""),
                leg.get("State House Majority", ""),
            )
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
    print(f"Politics (Wikipedia): {n} states updated in {path.name}")


if __name__ == "__main__":
    main()
