#!/usr/bin/env python3
"""
Mandatory paid vacation / paid leave for any reason (not sick-only).

Only a few states require private employers to provide general paid time off.
Most U.S. states have no minimum paid vacation day requirement (FMLA is unpaid).

Sources: Illinois Paid Leave for All Workers Act; Maine earned paid leave;
Nevada SB 312 paid leave (employers with 50+ employees in state).
"""
from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

from refresh_utils import norm_state, read_csv_rows, write_csv_rows

POLICY_COL = "Paid Vacation Policy"
EXTRA_COLS = [
    "Paid Vacation Mandate (paid)",
    "Paid Vacation Minimum Days",
    "Paid Vacation Wage Replacement (%)",
    "Paid Vacation Program Detail",
]

DEFAULT_NO = (
    "{state} does not require a minimum number of paid vacation days for private employers. "
    "Employers may offer PTO voluntarily; some states regulate payout of unused vacation on termination."
)


@dataclass(frozen=True)
class PaidVacationInfo:
    mandate: str  # Y, Partial, N
    min_days: str
    wage_pct: str
    detail: str
    policy: str


def _info(
    *,
    mandate: str,
    min_days: str = "",
    wage_pct: str = "",
    detail: str = "",
    policy: str = "",
) -> PaidVacationInfo:
    return PaidVacationInfo(
        mandate=mandate,
        min_days=min_days,
        wage_pct=wage_pct,
        detail=detail,
        policy=policy or DEFAULT_NO.format(state="This state"),
    )


# 40 hours/year at 8-hour day = 5 minimum days (standard conversion used in dashboard).
STATE_PAID_VACATION: dict[str, PaidVacationInfo] = {
    "Illinois": _info(
        mandate="Y",
        min_days="5",
        wage_pct="100",
        detail="Paid Leave for All Workers Act (2024): 40 hours/year (1 hr per 40 worked); any reason; regular rate of pay.",
        policy=(
            "Illinois requires paid leave for any reason: 40 hours per year (5 days at 8 hours/day) "
            "for most employees; paid at regular rate (100%)."
        ),
    ),
    "Maine": _info(
        mandate="Y",
        min_days="5",
        wage_pct="100",
        detail="Earned paid leave (2023): 40 hours/year (1 hr per 40 worked); usable for any reason after 120 days.",
        policy=(
            "Maine earned paid leave: 40 hours per year minimum (5 days); paid at regular rate; "
            "may be used for any reason including vacation."
        ),
    ),
    "Nevada": _info(
        mandate="Partial",
        min_days="5",
        wage_pct="100",
        detail="SB 312: employers with 50+ employees in Nevada must provide 40 hours/year paid leave for any reason.",
        policy=(
            "Nevada mandates paid leave for any reason only for employers with 50+ employees in the state: "
            "40 hours/year (5 days); 100% regular pay. Smaller employers not covered."
        ),
    ),
}


def lookup_paid_vacation(state: str) -> PaidVacationInfo:
    st = norm_state(state)
    if st in STATE_PAID_VACATION:
        return STATE_PAID_VACATION[st]
    return _info(mandate="N", policy=DEFAULT_NO.format(state=st))


def ensure_columns(fieldnames: list[str]) -> list[str]:
    cols = [POLICY_COL, *EXTRA_COLS]
    if POLICY_COL in fieldnames:
        anchor = POLICY_COL
        to_add = EXTRA_COLS
    elif "Parental Leave Program Detail" in fieldnames:
        anchor = "Parental Leave Program Detail"
        to_add = cols
    elif "Sick Leave Paid Hours Detail" in fieldnames:
        anchor = "Sick Leave Paid Hours Detail"
        to_add = cols
    else:
        return fieldnames + [c for c in cols if c not in fieldnames]
    insert_at = fieldnames.index(anchor) + 1
    out = list(fieldnames)
    for col in reversed(to_add):
        if col not in out:
            out.insert(insert_at, col)
    return out


def apply_row(row: dict[str, str], info: PaidVacationInfo) -> None:
    row[POLICY_COL] = info.policy
    row["Paid Vacation Mandate (paid)"] = info.mandate
    row["Paid Vacation Minimum Days"] = info.min_days
    row["Paid Vacation Wage Replacement (%)"] = info.wage_pct
    row["Paid Vacation Program Detail"] = info.detail


def refresh_path(csv_path: Path) -> int:
    fieldnames, rows = read_csv_rows(csv_path)
    fieldnames = ensure_columns(fieldnames)
    n = 0
    for row in rows:
        st = norm_state(row.get("State", ""))
        if not st:
            continue
        apply_row(row, lookup_paid_vacation(st))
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
    print(f"Paid vacation policies: {n} states updated in {path.name}")


if __name__ == "__main__":
    main()
