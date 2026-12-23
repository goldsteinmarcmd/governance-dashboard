#!/usr/bin/env python3
"""
Paid sick leave policy fields for the governance state panel.

Curated from state statutes and summaries (CRS R48921 Table A-1, March 2026;
Wikipedia; NCSL). Refreshes narrative and structured columns for all states.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

from refresh_utils import norm_state, read_csv_rows, write_csv_rows

SICK_COL = "Sick Leave Policy"
LEGACY_SICK_COLUMN_RENAMES = {
    "Sick Leave Max Paid Hours": "Sick Leave Required Paid Hours",
    "Sick Leave Max Paid Days (8hr)": "Sick Leave Required Paid Days (8hr)",
}

SICK_EXTRA_COLS = [
    "Sick Leave Mandate (paid)",
    "Sick Leave Pay Rule",
    "Sick Leave Accrual Rate",
    "Sick Leave Required Paid Hours",
    "Sick Leave Required Paid Days (8hr)",
    "Sick Leave Paid Hours Detail",
]

PREEMPTION_STATES = frozenset(
    {
        "Alabama",
        "Arkansas",
        "Florida",
        "Georgia",
        "Indiana",
        "Iowa",
        "Kansas",
        "Kentucky",
        "Louisiana",
        "Michigan",
        "Mississippi",
        "Missouri",
        "North Carolina",
        "Ohio",
        "Oklahoma",
        "South Carolina",
        "Tennessee",
        "Texas",
        "Wisconsin",
    }
)

DEFAULT_NO_LAW = "{state} does not require paid sick leave."
DEFAULT_PREEMPT = (
    "{state} does not require paid sick leave and preempts local paid sick leave ordinances."
)


@dataclass(frozen=True)
class SickLeaveInfo:
    mandate: str  # Y, N, or Partial
    pay_rule: str
    accrual: str
    max_paid_hours: str  # numeric string or empty
    max_paid_days: str  # numeric string or empty
    hours_detail: str
    policy: str
    effective: str = ""


def _days(hours: str) -> str:
    if not hours:
        return ""
    try:
        return str(round(float(hours) / 8, 2))
    except ValueError:
        return ""


def _info(
    *,
    mandate: str,
    pay_rule: str = "",
    accrual: str = "",
    max_paid_hours: str = "",
    hours_detail: str = "",
    policy: str = "",
    effective: str = "",
) -> SickLeaveInfo:
    return SickLeaveInfo(
        mandate=mandate,
        pay_rule=pay_rule,
        accrual=accrual,
        max_paid_hours=max_paid_hours,
        max_paid_days=_days(max_paid_hours),
        hours_detail=hours_detail,
        policy=policy,
        effective=effective,
    )


# mandate: Y = statewide paid requirement (may be tiered); Partial = paid only for some
# employer sizes or unpaid tier exists; N = no statewide paid mandate.
STATE_SICK_LEAVE: dict[str, SickLeaveInfo] = {
    "Alabama": _info(
        mandate="N",
        policy=DEFAULT_PREEMPT.format(state="Alabama"),
    ),
    "Alaska": _info(
        mandate="Y",
        pay_rule="Regular rate of pay",
        accrual="1 hour per 30 hours worked",
        max_paid_hours="56",
        hours_detail="40 hours/year if employer has fewer than 15 employees; 56 hours if 15+",
        effective="July 1, 2025",
        policy=(
            "Statewide paid sick leave (Measure 1, voters Nov. 2024; effective July 1, 2025). "
            "Accrual: 1 hour per 30 hours worked. Paid at regular rate. "
            "Maximum paid use: 40 hours (5 days) if fewer than 15 employees; 56 hours (7 days) if 15+."
        ),
    ),
    "Arizona": _info(
        mandate="Y",
        pay_rule="Regular rate of pay",
        accrual="1 hour per 30 hours worked",
        max_paid_hours="40",
        hours_detail="24 hours/year if 1–14 employees; 40 hours if 15+",
        effective="July 1, 2017",
        policy=(
            "Statewide paid sick leave (Fair Wages and Healthy Families Act, 2017). "
            "1 hour per 30 hours worked; paid at regular rate. "
            "Cap: 24 hours (3 days) for employers with 1–14 employees; 40 hours (5 days) for 15+. "
            "90-day waiting period before use."
        ),
    ),
    "Arkansas": _info(
        mandate="N",
        policy=DEFAULT_PREEMPT.format(state="Arkansas"),
    ),
    "California": _info(
        mandate="Y",
        pay_rule="Regular rate of pay",
        accrual="1 hour per 30 hours worked",
        max_paid_hours="40",
        hours_detail="May accrue up to 80 hours; annual use at least 40 hours or 5 days (whichever is greater)",
        effective="January 1, 2015",
        policy=(
            "Statewide paid sick leave (2015). 1 hour per 30 hours worked; paid at regular rate. "
            "Employees may use at least 40 hours or 5 days per year (greater applies). "
            "Accrual/carryover up to 80 hours allowed; many cities require more (SF, LA, San Diego, etc.)."
        ),
    ),
    "Colorado": _info(
        mandate="Y",
        pay_rule="Regular rate of pay",
        accrual="1 hour per 30 hours worked",
        max_paid_hours="48",
        hours_detail="48 hours/year (6 days at 8 hours/day)",
        effective="January 1, 2021",
        policy=(
            "Statewide paid sick and safe leave (2021). 1 hour per 30 hours worked; paid at regular rate. "
            "Up to 48 hours (6 days) per year; extra leave possible during declared public health emergencies."
        ),
    ),
    "Connecticut": _info(
        mandate="Partial",
        pay_rule="Greater of regular hourly wage or CT minimum wage",
        accrual="1 hour per 40 hours worked",
        max_paid_hours="40",
        hours_detail="Paid only if employer has 11+ employees (40 hours/year); no paid mandate under 11",
        effective="January 1, 2012",
        policy=(
            "Paid sick leave for employers with 11+ employees (expanding to all employers in 2027). "
            "1 hour per 40 hours worked; up to 40 hours (5 days) per year at greater of regular wage or state minimum."
        ),
    ),
    "Delaware": _info(
        mandate="N",
        policy=DEFAULT_NO_LAW.format(state="Delaware"),
    ),
    "Florida": _info(
        mandate="N",
        policy=DEFAULT_PREEMPT.format(state="Florida"),
    ),
    "Georgia": _info(
        mandate="N",
        policy=DEFAULT_PREEMPT.format(state="Georgia"),
    ),
    "Hawaii": _info(
        mandate="N",
        policy=DEFAULT_NO_LAW.format(state="Hawaii"),
    ),
    "Idaho": _info(
        mandate="N",
        policy=DEFAULT_NO_LAW.format(state="Idaho"),
    ),
    "Illinois": _info(
        mandate="Y",
        pay_rule="Regular rate of pay",
        accrual="1 hour per 40 hours worked",
        max_paid_hours="40",
        hours_detail="40 hours/year paid leave for any reason (Paid Leave for All Workers Act)",
        effective="January 1, 2024",
        policy=(
            "Statewide paid leave for any reason, including illness (2024). "
            "1 hour per 40 hours worked; up to 40 hours (5 days) per year at regular rate. "
            "Chicago/Cook County have separate sick-leave rules."
        ),
    ),
    "Indiana": _info(
        mandate="N",
        policy=DEFAULT_PREEMPT.format(state="Indiana"),
    ),
    "Iowa": _info(
        mandate="N",
        policy=DEFAULT_PREEMPT.format(state="Iowa"),
    ),
    "Kansas": _info(
        mandate="N",
        policy=DEFAULT_PREEMPT.format(state="Kansas"),
    ),
    "Kentucky": _info(
        mandate="N",
        policy=DEFAULT_PREEMPT.format(state="Kentucky"),
    ),
    "Louisiana": _info(
        mandate="N",
        policy=DEFAULT_PREEMPT.format(state="Louisiana"),
    ),
    "Maine": _info(
        mandate="Partial",
        pay_rule="Regular rate of pay",
        accrual="1 hour per 40 hours worked",
        max_paid_hours="40",
        hours_detail="Paid earned leave only if employer has 10+ employees; usable for any purpose",
        effective="January 1, 2021",
        policy=(
            "Earned paid leave for employers with 10+ employees (2021). "
            "1 hour per 40 hours worked; up to 40 hours (5 days) per year at regular rate; any purpose. "
            "120-day waiting period before use."
        ),
    ),
    "Maryland": _info(
        mandate="Partial",
        pay_rule="Regular rate of pay (paid tier)",
        accrual="1 hour per 30 hours worked",
        max_paid_hours="40",
        hours_detail="40 hours paid/year if 15+ employees; 40 hours unpaid if fewer than 15; balance may accrue to 64",
        effective="February 11, 2018",
        policy=(
            "Sick and safe leave (2018). 1 hour per 30 hours worked. "
            "Employers with 15+: up to 40 hours (5 days) paid per year. "
            "Smaller employers: up to 40 hours unpaid. Montgomery County local law may provide more."
        ),
    ),
    "Massachusetts": _info(
        mandate="Partial",
        pay_rule="Same hourly rate as time worked",
        accrual="1 hour per 30 hours worked",
        max_paid_hours="40",
        hours_detail="40 hours paid/year if 11+ employees; 40 hours unpaid if fewer than 11",
        effective="July 1, 2015",
        policy=(
            "Earned sick time (2015). 1 hour per 30 hours worked. "
            "Employers with 11+: up to 40 hours (5 days) paid at same hourly rate. "
            "Employers with fewer than 11: up to 40 hours unpaid. 90-day waiting period before use."
        ),
    ),
    "Michigan": _info(
        mandate="Y",
        pay_rule="Greater of regular rate or Michigan minimum wage",
        accrual="1 hour per 30 hours worked",
        max_paid_hours="72",
        hours_detail="40 hours paid/year if fewer than 11 employees; 72 hours (9 days) if 11+",
        effective="February 21, 2025 (Earned Sick Time Act)",
        policy=(
            "Statewide earned sick time (MI ESTA, 2025). 1 hour per 30 hours worked. "
            "Paid at greater of regular rate or state minimum wage. "
            "Annual paid use cap: 40 hours (5 days) if fewer than 11 employees; 72 hours (9 days) if 11+."
        ),
    ),
    "Minnesota": _info(
        mandate="Y",
        pay_rule="Regular rate of pay",
        accrual="1 hour per 30 hours worked",
        max_paid_hours="48",
        hours_detail="48 hours/year (6 days); Minneapolis/St. Paul/Duluth may require more",
        effective="January 1, 2024",
        policy=(
            "Statewide earned sick and safe time (2024). 1 hour per 30 hours worked; paid at regular rate. "
            "Up to 48 hours (6 days) per year."
        ),
    ),
    "Mississippi": _info(
        mandate="N",
        policy=DEFAULT_PREEMPT.format(state="Mississippi"),
    ),
    "Missouri": _info(
        mandate="N",
        policy=DEFAULT_PREEMPT.format(state="Missouri"),
    ),
    "Montana": _info(
        mandate="N",
        policy=DEFAULT_NO_LAW.format(state="Montana"),
    ),
    "Nebraska": _info(
        mandate="Partial",
        pay_rule="Regular rate of pay",
        accrual="1 hour per 30 hours worked",
        max_paid_hours="56",
        hours_detail="No paid mandate under 11 employees; 40 hours if 11–19; 56 hours if 20+",
        effective="October 1, 2025",
        policy=(
            "Statewide paid sick leave (Initiative 436, effective Oct. 1, 2025). "
            "1 hour per 30 hours worked; paid at regular rate. "
            "11–19 employees: up to 40 hours (5 days); 20+: up to 56 hours (7 days)."
        ),
    ),
    "Nevada": _info(
        mandate="Partial",
        pay_rule="Regular rate of pay",
        accrual="0.01923 hours per hour worked (~1 hour per 52 hours)",
        max_paid_hours="40",
        hours_detail="Paid leave only if employer has 50+ employees in Nevada (usable for any reason)",
        effective="January 1, 2020",
        policy=(
            "Paid leave for employers with 50+ Nevada employees (2020). "
            "~1 hour per 52 hours worked; up to 40 hours (5 days) per year at regular rate; any purpose."
        ),
    ),
    "New Hampshire": _info(
        mandate="N",
        policy=DEFAULT_NO_LAW.format(state="New Hampshire"),
    ),
    "New Jersey": _info(
        mandate="Y",
        pay_rule="Regular rate of pay",
        accrual="1 hour per 30 hours worked",
        max_paid_hours="40",
        hours_detail="40 hours/year (5 days); 120-day waiting period",
        effective="October 29, 2018",
        policy=(
            "Statewide paid sick leave (2018). 1 hour per 30 hours worked; paid at regular rate. "
            "Up to 40 hours (5 days) per year."
        ),
    ),
    "New Mexico": _info(
        mandate="Y",
        pay_rule="Regular rate of pay",
        accrual="1 hour per 30 hours worked",
        max_paid_hours="64",
        hours_detail="64 hours/year (8 days at 8 hours/day)",
        effective="July 1, 2022",
        policy=(
            "Statewide paid sick leave (2022). 1 hour per 30 hours worked; paid at regular rate. "
            "Up to 64 hours (8 days) per year."
        ),
    ),
    "New York": _info(
        mandate="Partial",
        pay_rule="Regular rate of pay (when paid tier applies)",
        accrual="1 hour per 30 hours worked",
        max_paid_hours="56",
        hours_detail="40 hours paid for most covered employers; 56 hours if 100+ employees; some small/low-revenue employers unpaid only",
        effective="January 1, 2021",
        policy=(
            "Statewide sick leave (2021). 1 hour per 30 hours worked. "
            "Up to 40 hours (5 days) paid for most employers; 56 hours (7 days) if 100+ employees. "
            "Very small/low-revenue employers may provide unpaid leave only. NYC/Westchester may exceed state minimum."
        ),
    ),
    "North Carolina": _info(
        mandate="N",
        policy=DEFAULT_PREEMPT.format(state="North Carolina"),
    ),
    "North Dakota": _info(
        mandate="N",
        policy=DEFAULT_NO_LAW.format(state="North Dakota"),
    ),
    "Ohio": _info(
        mandate="N",
        policy=DEFAULT_PREEMPT.format(state="Ohio"),
    ),
    "Oklahoma": _info(
        mandate="N",
        policy=DEFAULT_PREEMPT.format(state="Oklahoma"),
    ),
    "Oregon": _info(
        mandate="Partial",
        pay_rule="Regular rate of pay (paid tier)",
        accrual="1 hour per 30 hours worked",
        max_paid_hours="40",
        hours_detail="40 hours paid/year if 10+ employees (or Portland large-employer rules); 40 hours unpaid for smallest employers",
        effective="January 1, 2016",
        policy=(
            "Sick leave (2016). 1 hour per 30 hours worked. "
            "Employers with 10+: up to 40 hours (5 days) paid per year. "
            "Smallest employers: up to 40 hours unpaid. 90-day waiting period before use."
        ),
    ),
    "Pennsylvania": _info(
        mandate="N",
        pay_rule="",
        accrual="",
        max_paid_hours="",
        hours_detail="No statewide mandate; Philadelphia and Pittsburgh have local paid sick leave laws",
        policy=(
            "Pennsylvania does not require statewide paid sick leave. "
            "Philadelphia (10+ employees) and Pittsburgh (15+ employees) require up to 40 hours locally."
        ),
    ),
    "Rhode Island": _info(
        mandate="Partial",
        pay_rule="Regular rate of pay (paid tier)",
        accrual="1 hour per 35 hours worked or paid",
        max_paid_hours="40",
        hours_detail="40 hours paid/year if 18+ employees; 40 hours unpaid if fewer than 18",
        effective="July 1, 2018",
        policy=(
            "Healthy and safe families and workplaces act (2018). "
            "1 hour per 35 hours worked or paid. "
            "Employers with 18+: up to 40 hours (5 days) paid per year."
        ),
    ),
    "South Carolina": _info(
        mandate="N",
        policy=DEFAULT_PREEMPT.format(state="South Carolina"),
    ),
    "South Dakota": _info(
        mandate="N",
        policy=DEFAULT_NO_LAW.format(state="South Dakota"),
    ),
    "Tennessee": _info(
        mandate="N",
        policy=DEFAULT_PREEMPT.format(state="Tennessee"),
    ),
    "Texas": _info(
        mandate="N",
        policy=DEFAULT_PREEMPT.format(state="Texas"),
    ),
    "Utah": _info(
        mandate="N",
        policy=DEFAULT_NO_LAW.format(state="Utah"),
    ),
    "Vermont": _info(
        mandate="Y",
        pay_rule="Regular rate of pay",
        accrual="1 hour per 52 hours worked",
        max_paid_hours="40",
        hours_detail="40 hours/year for workers averaging 18+ hours/week",
        effective="January 1, 2017",
        policy=(
            "Statewide paid sick leave (2017). 1 hour per 52 hours worked; paid at regular rate. "
            "Up to 40 hours (5 days) per year for employees averaging 18+ hours/week."
        ),
    ),
    "Virginia": _info(
        mandate="N",
        hours_detail="Statewide paid sick leave for most private employers signed 2026, effective July 1, 2027; home health workers covered separately",
        policy=(
            "No broad statewide paid sick leave mandate in effect for most workers yet. "
            "Legislation passed in 2026 (~40 hours/year at regular pay, 1 hour per 30 hours worked) takes effect July 1, 2027. "
            "Paid sick leave required for home health workers."
        ),
    ),
    "Washington": _info(
        mandate="Y",
        pay_rule="Regular rate of pay",
        accrual="1 hour per 40 hours worked",
        max_paid_hours="",
        hours_detail="No state annual use cap; 40 hours may carry over; Seattle/Tacoma/SeaTac may require more",
        effective="January 1, 2018",
        policy=(
            "Statewide paid sick leave (2018). 1 hour per 40 hours worked; paid at regular rate. "
            "No fixed statewide annual use maximum; carryover up to 40 hours. Local laws may be more generous."
        ),
    ),
    "West Virginia": _info(
        mandate="N",
        policy=DEFAULT_NO_LAW.format(state="West Virginia"),
    ),
    "Wisconsin": _info(
        mandate="N",
        policy=DEFAULT_PREEMPT.format(state="Wisconsin"),
    ),
    "Wyoming": _info(
        mandate="N",
        policy=DEFAULT_NO_LAW.format(state="Wyoming"),
    ),
}


def lookup_sick_leave(state: str) -> SickLeaveInfo:
    st = norm_state(state)
    if st in STATE_SICK_LEAVE:
        return STATE_SICK_LEAVE[st]
    if st in PREEMPTION_STATES:
        return _info(mandate="N", policy=DEFAULT_PREEMPT.format(state=st))
    return _info(mandate="N", policy=DEFAULT_NO_LAW.format(state=st))


def migrate_sick_column_names(fieldnames: list[str]) -> list[str]:
    """Rename deprecated Max Paid headers to Required Paid (state employer minimum)."""
    return [LEGACY_SICK_COLUMN_RENAMES.get(c, c) for c in fieldnames]


def ensure_sick_columns(fieldnames: list[str]) -> list[str]:
    out = migrate_sick_column_names(fieldnames)
    if SICK_COL not in out:
        return out
    insert_at = out.index(SICK_COL) + 1
    for col in reversed(SICK_EXTRA_COLS):
        if col not in out:
            out.insert(insert_at, col)
    return out


def migrate_sick_row_keys(row: dict[str, str]) -> None:
    for old, new in LEGACY_SICK_COLUMN_RENAMES.items():
        if old in row and new not in row:
            row[new] = row.pop(old)
        elif old in row:
            row.pop(old, None)


def apply_sick_leave_row(row: dict[str, str], info: SickLeaveInfo) -> None:
    row[SICK_COL] = info.policy
    row["Sick Leave Mandate (paid)"] = info.mandate
    row["Sick Leave Pay Rule"] = info.pay_rule
    row["Sick Leave Accrual Rate"] = info.accrual
    row["Sick Leave Required Paid Hours"] = info.max_paid_hours
    row["Sick Leave Required Paid Days (8hr)"] = info.max_paid_days
    row["Sick Leave Paid Hours Detail"] = info.hours_detail


def refresh_path(csv_path: Path) -> int:
    fieldnames, rows = read_csv_rows(csv_path)
    if SICK_COL not in fieldnames:
        return 0
    fieldnames = ensure_sick_columns(fieldnames)
    n = 0
    for row in rows:
        migrate_sick_row_keys(row)
        st = norm_state(row.get("State", ""))
        if not st:
            continue
        apply_sick_leave_row(row, lookup_sick_leave(st))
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
    print(f"Sick leave policies: {n} states updated in {path.name}")


if __name__ == "__main__":
    main()
