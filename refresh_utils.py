"""Shared helpers for CSV refresh scripts."""
from __future__ import annotations

import csv
import os
import re
from pathlib import Path

try:
    from governance_sources import LEGACY_COLUMN_RENAMES, resolve_csv_column
except ImportError:
    LEGACY_COLUMN_RENAMES = {}

    def resolve_csv_column(fieldnames: list[str], new_name: str, *legacy_names: str) -> str:
        if new_name in fieldnames:
            return new_name
        for leg in legacy_names:
            if leg in fieldnames:
                return leg
        return new_name


USER_AGENT = "GovernanceDashboardRefresh/1.0 (educational; local)"

_REPO_ROOT = Path(__file__).resolve().parent


def bea_api_user_id() -> str:
    """BEA API User ID from env (BEA_API_KEY or BEA_API_key), .env, or BEA_API_key file."""
    for name in ("BEA_API_KEY", "BEA_API_key"):
        v = (os.environ.get(name) or "").strip().strip("'\"")
        if v:
            return v
    for path in (_REPO_ROOT / ".env", _REPO_ROOT / "BEA_API_key"):
        if not path.is_file():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            m = re.match(r"^(?:export\s+)?BEA_API_(?:KEY|key)\s*=\s*['\"]?([^'\"#\s]+)", line, re.I)
            if m:
                return m.group(1).strip()
    return ""


def norm_state(name: str) -> str:
    return re.sub(r"\s+", " ", str(name).replace("_", " ").strip())


def strip_state_label(name: str) -> str:
    """Wikipedia 'Alabama (list)' -> 'Alabama'."""
    return re.sub(r"\s*\(list\)\s*$", "", norm_state(name), flags=re.I).strip()


def read_csv_rows(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames or [])
        rows = list(reader)
    return fieldnames, rows


def write_csv_rows(path: Path, fieldnames: list[str], rows: list[dict[str, str]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def rename_csv_column(
    fieldnames: list[str], rows: list[dict[str, str]], old: str, new: str
) -> list[str]:
    """Rename one column in place; returns updated fieldnames."""
    if old == new or old not in fieldnames:
        return fieldnames
    out_fields = [new if fn == old else fn for fn in fieldnames]
    for row in rows:
        if old in row:
            row[new] = row.pop(old)
    return out_fields


def parse_sheet_number(value: object) -> float:
    """Parse CSV numeric cells that may include commas, $, or %."""
    s = re.sub(r"[,$%]", "", str(value or "").strip())
    if not s:
        return float("nan")
    try:
        return float(s)
    except ValueError:
        return float("nan")


def update_state_gdp_per_capita(
    fieldnames: list[str],
    rows: list[dict[str, str]],
    gdp_col: str,
    pop_col: str,
    out_col: str,
) -> int:
    """Recompute GDP per capita (current $ per resident) from GDP millions and ACS population."""
    if out_col not in fieldnames:
        fieldnames.append(out_col)
    n = 0
    for row in rows:
        gdp_m = parse_sheet_number(row.get(gdp_col, ""))
        pop = parse_sheet_number(row.get(pop_col, ""))
        if gdp_m != gdp_m or pop != pop or pop <= 0:
            continue
        per_cap = gdp_m * 1_000_000.0 / pop
        row[out_col] = f"{per_cap:,.0f}"
        n += 1
    return n


def update_population_under_25(
    fieldnames: list[str],
    rows: list[dict[str, str]],
    total_pop_col: str,
    pop_25_plus_col: str,
    out_col: str,
) -> int:
    """Population younger than 25 = B01003 total minus S1501 population 25 years and over."""
    if out_col not in fieldnames:
        fieldnames.append(out_col)
    n = 0
    for row in rows:
        total = parse_sheet_number(row.get(total_pop_col, ""))
        plus25 = parse_sheet_number(row.get(pop_25_plus_col, ""))
        if total != total or plus25 != plus25 or total <= 0:
            continue
        under25 = max(0.0, total - plus25)
        row[out_col] = f"{under25:,.0f}"
        n += 1
    return n


# Backward-compatible alias
update_population_25_and_under = update_population_under_25


def update_education_funding_per_capita(
    fieldnames: list[str],
    rows: list[dict[str, str]],
    funding_k_col: str,
    pop_under25_col: str,
    out_col: str,
) -> int:
    """NCES education revenue ($) per resident younger than 25 (funding column is in thousands)."""
    if out_col not in fieldnames:
        fieldnames.append(out_col)
    n = 0
    for row in rows:
        funding_k = parse_sheet_number(row.get(funding_k_col, ""))
        pop_u25 = parse_sheet_number(row.get(pop_under25_col, ""))
        if funding_k != funding_k or pop_u25 != pop_u25 or pop_u25 <= 0:
            continue
        per_cap = funding_k * 1_000.0 / pop_u25
        row[out_col] = f"{per_cap:,.0f}"
        n += 1
    return n


def canonicalize_csv_headers(
    csv_path: Path, renames: dict[str, str] | None = None
) -> int:
    """Persist legacy column names → canonical year-labeled headers on disk."""
    mapping = renames if renames is not None else LEGACY_COLUMN_RENAMES
    if not mapping:
        return 0
    fieldnames, rows = read_csv_rows(csv_path)
    new_fieldnames: list[str] = []
    n = 0
    for fn in fieldnames:
        new_fn = mapping.get(fn, fn)
        if new_fn != fn:
            n += 1
        new_fieldnames.append(new_fn)
    for row in rows:
        for old, new in mapping.items():
            if old == new or old not in row:
                continue
            if new not in row:
                row[new] = row.pop(old)
            else:
                del row[old]
    if n:
        write_csv_rows(csv_path, new_fieldnames, rows)
    return n


def parse_party_strength(text: object) -> tuple[int, int]:
    """Parse Wikipedia party strength like 'R 76–29', 'DFL 34–33', or 'Coal. 14–6' -> (democrats, republicans)."""
    s = str(text or "")
    if re.search(r"unicameral", s, re.I):
        return 0, 0
    dem = rep = 0
    m = re.search(r"R\s*(\d+)\s*[–\-]\s*(\d+)", s, re.I)
    if m:
        return int(m.group(2)), int(m.group(1))
    m = re.search(r"(?:D|DFL)\s*(\d+)\s*[–\-]\s*(\d+)", s, re.I)
    if m:
        return int(m.group(1)), int(m.group(2))
    # Vermont (and similar) use MC = Majority Caucus (Democrat / Progressive coalition).
    m = re.search(r"MC\s*(\d+)\s*[–\-]\s*(\d+)", s, re.I)
    if m:
        return int(m.group(1)), int(m.group(2))
    m = re.search(r"(\d+)\s*D", s, re.I)
    if m:
        dem = int(m.group(1))
    m = re.search(r"(\d+)\s*R", s, re.I)
    if m:
        rep = int(m.group(1))
    if dem or rep:
        return dem, rep
    m = re.search(r"(\d+)\s*[–\-]\s*(\d+)", s)
    if m:
        n1, n2 = int(m.group(1)), int(m.group(2))
        if re.search(r"DFL|democrat|\bD\b", s, re.I):
            return n1, n2
        if re.search(r"coal|coalition|republican|\bR\b", s, re.I):
            return n2, n1
        return n1, n2
    return dem, rep


def chamber_majority(dem: int, rep: int) -> str:
    if dem > rep:
        return "Democrat"
    if rep > dem:
        return "Republican"
    if dem == rep and dem > 0:
        return "Tied"
    return ""


def majority_pct(dem: int, rep: int) -> str:
    total = dem + rep
    if total <= 0:
        return ""
    pct = 100.0 * max(dem, rep) / total
    return f"{pct:.0f}%"


def party_control_label(gov_party: str, senate_maj: str, house_maj: str) -> str:
    gp = (gov_party or "").strip()
    sm = (senate_maj or "").strip()
    hm = (house_maj or "").strip()
    if not gp:
        return ""
    if sm and hm and sm == hm == gp:
        return gp
    if sm == hm and sm:
        if gp != sm:
            return "Mixed"
        return sm
    if gp in {sm, hm} and (sm or hm):
        return "Mixed"
    parties = {p for p in (gp, sm, hm) if p and p != "Tied"}
    if len(parties) == 1:
        return parties.pop()
    return "Mixed"


def normalize_gov_party(raw: object) -> str:
    s = str(raw or "").strip()
    if re.search(r"democrat", s, re.I):
        return "Democrat"
    if re.search(r"republican", s, re.I):
        return "Republican"
    if re.search(r"independent", s, re.I):
        return "Independent"
    return s
