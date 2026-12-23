#!/usr/bin/env python3
"""
Statewide paid parental / family bonding leave for private-sector workers.

Curated from NCSL, Bipartisan Policy Center PFML summaries (April 2026), and state
program sites. Distinguishes mandatory social-insurance programs from voluntary-only
insurance markets.

Columns:
  - Parental Leave Policy
  - Parental Leave Mandate (paid): Y | Partial | N
  - Parental Leave Paid Days (5-day workweek equivalent: program weeks × 5)
  - Parental Leave Wage Replacement (%)
  - Parental Leave Program Detail
"""
from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

from refresh_utils import norm_state, read_csv_rows, write_csv_rows

POLICY_COL = "Parental Leave Policy"
EXTRA_COLS = [
    "Parental Leave Mandate (paid)",
    "Parental Leave Paid Days",
    "Parental Leave Wage Replacement (%)",
    "Parental Leave Program Detail",
]

DEFAULT_NO = (
    "{state} has no statewide mandatory paid parental leave for private employers. "
    "Federal FMLA may provide up to 12 weeks unpaid, job-protected leave."
)


@dataclass(frozen=True)
class ParentalLeaveInfo:
    mandate: str  # Y, Partial, N
    paid_days: str  # 5-day-workweek days (weeks × 5) or empty
    wage_pct: str  # percent or range like 60-90
    detail: str
    policy: str


def _days(weeks: float) -> str:
    if weeks <= 0:
        return "0"
    return str(int(weeks * 5))


def _info(
    *,
    mandate: str,
    weeks: float = 0,
    wage_pct: str = "",
    detail: str = "",
    policy: str = "",
) -> ParentalLeaveInfo:
    return ParentalLeaveInfo(
        mandate=mandate,
        paid_days=_days(weeks),
        wage_pct=wage_pct,
        detail=detail,
        policy=policy or DEFAULT_NO.format(state="This state"),
    )


def _mandatory(
    weeks: float,
    wage_pct: str,
    *,
    detail: str,
    policy: str,
) -> ParentalLeaveInfo:
    return _info(mandate="Y", weeks=weeks, wage_pct=wage_pct, detail=detail, policy=policy)


# fmt: off
STATE_PARENTAL_LEAVE: dict[str, ParentalLeaveInfo] = {
    "California": _mandatory(
        8,
        "60-90",
        detail="Paid Family Leave (PFL) bonding: up to 8 weeks; wage rate tiered by quarterly earnings (up to 90%).",
        policy=(
            "Mandatory statewide paid family leave (SDI/PFL). Up to 8 weeks paid bonding per claim; "
            "wage replacement typically 60–90% of earnings (capped). Separate from employer sick leave."
        ),
    ),
    "Colorado": _mandatory(
        12,
        "37-90",
        detail="FAMLI: up to 12 weeks family leave (includes bonding); sliding-scale wage replacement up to 90% of SAWW cap.",
        policy="Colorado FAMLI (2024+): mandatory insurance; 12 weeks family/bonding; paid at tiered rates up to ~90%.",
    ),
    "Connecticut": _mandatory(
        12,
        "95",
        detail="CTPL: 12 weeks family leave; benefits up to 95% of AWW (formula caps apply).",
        policy="Connecticut Paid Leave Act: 12 weeks paid family leave including parental bonding; up to 95% wage replacement.",
    ),
    "Delaware": _mandatory(
        12,
        "80",
        detail="DE Paid Leave (benefits from 2025–2026): up to 12 weeks total; parental portion within annual bank.",
        policy="Delaware paid family leave program (phased in 2025–2026): up to 12 weeks; ~80% wage replacement.",
    ),
    "District of Columbia": _mandatory(
        12,
        "90",
        detail="DC PFML: 8 weeks parental within 12-week family leave; tiered wage replacement up to 90%.",
        policy="DC Paid Family Leave: mandatory; parental bonding up to 8 weeks (within 12-week family leave); tiered pay up to 90%.",
    ),
    "Maine": _mandatory(
        12,
        "66-90",
        detail="Maine PFML (benefits from May 1, 2026): 12 weeks family; tiered replacement up to 90% for lower earners.",
        policy="Maine paid family and medical leave (2026): 12 weeks family/bonding; tiered wage replacement (up to 90%).",
    ),
    "Massachusetts": _mandatory(
        12,
        "80",
        detail="PFML: 12 weeks family leave; up to 80% wage replacement (capped).",
        policy="Massachusetts PFML: 12 weeks paid family leave; ~80% wage replacement (weekly cap applies).",
    ),
    "Minnesota": _mandatory(
        12,
        "55-90",
        detail="MN paid leave (2026): 12 weeks family; tiered wage replacement up to 90%.",
        policy="Minnesota paid family and medical leave (2026): 12 weeks family/bonding; tiered pay up to 90%.",
    ),
    "New Jersey": _mandatory(
        12,
        "85",
        detail="Family Leave Insurance: 12 weeks bonding/caregiving; 85% of AWW (capped).",
        policy="New Jersey Family Leave Insurance: 12 weeks paid family leave; 85% wage replacement (capped).",
    ),
    "New York": _mandatory(
        12,
        "67",
        detail="NY PFL: 12 weeks; 67% of AWW (indexed cap).",
        policy="New York Paid Family Leave: mandatory private insurance; 12 weeks; 67% wage replacement.",
    ),
    "Oregon": _mandatory(
        12,
        "50-100",
        detail="Paid Leave Oregon: 12 weeks family; up to 100% of AWW for lower incomes (capped).",
        policy="Oregon Paid Leave: 12 weeks family/bonding; progressive wage replacement up to 100% (cap).",
    ),
    "Rhode Island": _mandatory(
        8,
        "60",
        detail="Temporary Caregiver Insurance: 8 weeks family/bonding; ~60% wage replacement (formula).",
        policy="Rhode Island TCI: 8 weeks paid family/bonding; ~60% average wage replacement.",
    ),
    "Washington": _mandatory(
        12,
        "50-90",
        detail="WA PFML: 12 weeks family (up to 16–18 combined); tiered pay up to 90%.",
        policy="Washington Paid Family & Medical Leave: 12 weeks family; tiered wage replacement up to 90%.",
    ),
    "Maryland": _info(
        mandate="Partial",
        weeks=12,
        wage_pct="90",
        detail="Enacted 2022; benefits scheduled 2027–2028 (not yet paying as of 2026).",
        policy="Maryland Time to Care: enacted mandatory PFML; benefits expected 2027–2028 (12 weeks when active).",
    ),
    "Virginia": _info(
        mandate="Partial",
        weeks=12,
        wage_pct="80",
        detail="Enacted April 2026; contributions start April 1, 2028; benefits start Dec. 1, 2028.",
        policy="Virginia paid family and medical leave: enacted 2026; up to 12 weeks once benefits start on Dec. 1, 2028.",
    ),
    "New Hampshire": _info(
        mandate="Partial",
        weeks=6,
        wage_pct="60",
        detail="Voluntary Granite State Paid Family Leave Plan (employers opt in); ~60% wage replacement, up to 6 weeks.",
        policy="New Hampshire: voluntary paid family leave insurance (not mandatory); state plan up to 6 weeks at ~60% pay if employer participates.",
    ),
    "Vermont": _info(
        mandate="Partial",
        weeks=6,
        wage_pct="60-70",
        detail="Voluntary VT Paid Family & Medical Leave (state-contracted carrier); typically 6 weeks, 60–70% pay.",
        policy="Vermont: voluntary paid family leave (not mandatory statewide); base plan ~6 weeks at 60–70% if employer enrolls.",
    ),
    "Alabama": _info(
        mandate="Partial",
        weeks=0,
        wage_pct="",
        detail="Voluntary PFML insurance permitted (NCOIL model); no guaranteed statewide paid parental leave.",
        policy="Alabama: no mandatory paid parental leave; insurers may sell voluntary paid family leave coverage.",
    ),
    "Arkansas": _info(
        mandate="Partial",
        weeks=0,
        wage_pct="",
        detail="Voluntary PFML insurance market (NCOIL model); benefits set by policy if purchased.",
        policy="Arkansas: no mandatory paid parental leave; voluntary insurance products only.",
    ),
    "Florida": _info(
        mandate="Partial",
        weeks=0,
        wage_pct="",
        detail="Voluntary PFML insurance permitted; no mandatory statewide paid bonding leave.",
        policy="Florida: no mandatory paid parental leave; voluntary insurance may be offered.",
    ),
    "Kentucky": _info(
        mandate="Partial",
        weeks=0,
        wage_pct="",
        detail="Voluntary PFML insurance permitted (2024 law); no mandatory paid bonding leave.",
        policy="Kentucky: no mandatory paid parental leave; voluntary insurance market only.",
    ),
    "South Carolina": _info(
        mandate="Partial",
        weeks=0,
        wage_pct="",
        detail="Voluntary PFML insurance permitted; no mandatory statewide program.",
        policy="South Carolina: no mandatory paid parental leave; voluntary insurance only.",
    ),
    "Tennessee": _info(
        mandate="Partial",
        weeks=0,
        wage_pct="",
        detail="Voluntary PFML insurance permitted; no mandatory statewide program.",
        policy="Tennessee: no mandatory paid parental leave; voluntary insurance only.",
    ),
    "Texas": _info(
        mandate="Partial",
        weeks=0,
        wage_pct="",
        detail="Voluntary PFML insurance permitted; no mandatory statewide program.",
        policy="Texas: no mandatory paid parental leave; voluntary insurance only.",
    ),
}
# fmt: on


def lookup_parental_leave(state: str) -> ParentalLeaveInfo:
    st = norm_state(state)
    if st in STATE_PARENTAL_LEAVE:
        return STATE_PARENTAL_LEAVE[st]
    return _info(mandate="N", policy=DEFAULT_NO.format(state=st))


def ensure_columns(fieldnames: list[str]) -> list[str]:
    out = list(fieldnames)
    if POLICY_COL in out:
        anchor = out.index(POLICY_COL)
        to_add = EXTRA_COLS
    elif "Sick Leave Paid Hours Detail" in out:
        anchor = out.index("Sick Leave Paid Hours Detail")
        to_add = [POLICY_COL, *EXTRA_COLS]
    elif "Sick Leave Policy" in out:
        anchor = out.index("Sick Leave Policy")
        to_add = [POLICY_COL, *EXTRA_COLS]
    else:
        return out + [c for c in [POLICY_COL, *EXTRA_COLS] if c not in out]
    insert_at = anchor + 1
    for col in reversed(to_add):
        if col not in out:
            out.insert(insert_at, col)
    return out


def apply_row(row: dict[str, str], info: ParentalLeaveInfo) -> None:
    row[POLICY_COL] = info.policy
    row["Parental Leave Mandate (paid)"] = info.mandate
    row["Parental Leave Paid Days"] = info.paid_days
    row["Parental Leave Wage Replacement (%)"] = info.wage_pct
    row["Parental Leave Program Detail"] = info.detail


def refresh_path(csv_path: Path) -> int:
    fieldnames, rows = read_csv_rows(csv_path)
    fieldnames = ensure_columns(fieldnames)
    n = 0
    for row in rows:
        st = norm_state(row.get("State", ""))
        if not st:
            continue
        apply_row(row, lookup_parental_leave(st))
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
    print(f"Parental leave policies: {n} states updated in {path.name}")


if __name__ == "__main__":
    main()
