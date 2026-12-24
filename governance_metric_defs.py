"""
Plain-language metric definitions for Full table column tooltips.
"""
from __future__ import annotations

from governance_sources import (
    ACS_PERIOD,
    ACS_YEAR,
    EDUCATION_FUNDING_COLUMN,
    EDUCATION_FUNDING_PER_CAPITA_COLUMN,
    EDUCATION_PER_CAPITA_DENOMINATOR_NOTE,
    EIA_ELECTRICITY_PRICE_COLUMN,
    EIA_ELECTRICITY_VS_US_COLUMN,
    EIA_ELECTRICITY_YEAR,
    LEAD_ENERGY_BURDEN_COLUMN,
    LEAD_ENERGY_BURDEN_VS_US_COLUMN,
    LEAD_ENERGY_BURDEN_YEAR,
    POP_UNDER_25_COLUMN,
    GDP_COLUMN,
    GDP_PER_CAPITA_COLUMN,
    GDP_YEAR,
    GINI_COLUMN,
    MINIMUM_WAGE_COLUMN,
    MINIMUM_WAGE_NOTE_COLUMN,
    MIN_WAGE_YEAR,
    NCES_FISCAL_YEAR,
    LE_YEAR,
    LEGACY_COLUMN_RENAMES,
    POP_COLUMN,
    UCR_YEAR,
    VIOLENT_COUNT_COLUMN,
    VIOLENT_RATE_COLUMN,
)

ACS_VINTAGE = f"ACS {ACS_YEAR} 5-year estimates ({ACS_PERIOD})."
PHYSICIAN_SOURCE_YEAR = "2024"  # AAMC dashboard release; AMA physician counts through 2023.


def _rename(col: str) -> str:
    return LEGACY_COLUMN_RENAMES.get(col, col)


METRIC_DEFINITIONS: dict[str, str] = {
    "State": "U.S. state or territory name; row label for comparing all other metrics.",
    POP_COLUMN: (
        "Total resident population in the state. Higher = more residents. "
        f"From Census ACS table B01003. {ACS_VINTAGE}"
    ),
    "Median Income": (
        "Median household income in the past 12 months (dollars). Half of households earn more, half earn less. "
        f"From ACS B19013. {ACS_VINTAGE}"
    ),
    GINI_COLUMN: (
        "Gini index of household income inequality (0 to 1). Higher = more unequal income. "
        "0 means everyone has the same income; 1 means maximum inequality. "
        f"From ACS B19083. {ACS_VINTAGE}"
    ),
    "Gini Coefficient 2019": (
        "Gini index of household income inequality (0 to 1). Higher = more unequal income. "
        f"From ACS B19083. {ACS_VINTAGE}"
    ),
    "Number in Poverty": (
        "Count of people whose income is below the federal poverty threshold. "
        f"From ACS B17001. {ACS_VINTAGE}"
    ),
    "Poverty Rate (%)": (
        "Share of the population below the poverty line (percent). Higher = more poverty. "
        f"From ACS B17001. {ACS_VINTAGE}"
    ),
    "Population over the age of 25": (
        "Count of residents age 25 and older — the universe for the educational attainment columns. "
        f"From ACS subject table S1501. {ACS_VINTAGE}"
    ),
    "With a High School Diploma or higher": (
        "Count of people 25+ with a high school diploma or higher education. "
        f"From ACS S1501. {ACS_VINTAGE}"
    ),
    "With a Bachelor's Degree or higher": (
        "Count of people 25+ with a bachelor's degree or higher. "
        f"From ACS S1501. {ACS_VINTAGE}"
    ),
    "With an Advanced Degree": (
        "Count of people 25+ with a graduate or professional degree. "
        f"From ACS S1501. {ACS_VINTAGE}"
    ),
    f"Life Expectancy ({LE_YEAR})": (
        f"Average expected lifespan at birth (years). Higher = longer life. "
        f"CDC NCHS state life expectancy, {LE_YEAR}."
    ),
    f"Life Expectancy Male ({LE_YEAR})": f"Male life expectancy at birth (years). Source year {LE_YEAR}.",
    f"Life Expectancy Female ({LE_YEAR})": f"Female life expectancy at birth (years). Source year {LE_YEAR}.",
    "Number of Doctors per 100,000 resident population": (
        "Physicians per 100,000 residents. Higher = more doctors relative to population. "
        "From CDC/NCHS (2018 table) via refresh_physicians_cdc.py — not ACS."
    ),
    "Total Education Funding (in thousands)": (
        "Total public K–12 education revenue (thousands of dollars) from NCES NPEFS (TR). "
        "Not the same as ACS educational attainment counts."
    ),
    EDUCATION_FUNDING_COLUMN: (
        f"Total public K–12 education revenue (NCES NPEFS FY{NCES_FISCAL_YEAR}, in thousands of dollars). "
        "Not the same as ACS educational attainment counts."
    ),
    EDUCATION_FUNDING_PER_CAPITA_COLUMN: (
        "K–12 education revenue per person younger than 25 (dollars). "
        + EDUCATION_PER_CAPITA_DENOMINATOR_NOTE
    ),
    POP_UNDER_25_COLUMN: (
        "Residents younger than 25 (ACS total minus population 25 years and over). "
        "Denominator for education funding per capita only."
    ),
    f"State GDP ({GDP_YEAR}) (in millions)": (
        f"State gross domestic product in current dollars (millions). Higher = larger state economy. "
        f"BEA state GDP ({GDP_YEAR} when refreshed with API)."
    ),
    GDP_PER_CAPITA_COLUMN: (
        f"State GDP divided by resident population (current dollars per person). "
        f"BEA GDP ({GDP_YEAR}) ÷ ACS {ACS_YEAR} population. Higher = higher economic output per resident."
    ),
    VIOLENT_RATE_COLUMN: (
        f"Violent crimes per 100,000 residents ({UCR_YEAR}). Higher = more violent crime. "
        "FBI estimate, which fills in for agencies that did not report."
    ),
    VIOLENT_COUNT_COLUMN: (
        f"Violent crimes in {UCR_YEAR}, FBI state estimate."
    ),
    "Incarcerated Total": "People in state prisons (December 2023) and local jails (June 2024), from BJS. Federal prisons are not included.",
    "Incarceration Rate": (
        "People in state prisons (December 2023) and local jails (June 2024) as a percent of residents. "
        "Higher = more incarceration relative to population."
    ),
    "Uninsured population ACS (count)": (
        f"Count of people without health insurance. From ACS B27001. {ACS_VINTAGE}"
    ),
    "Uninsured rate ACS (% of pop in B27001 universe)": (
        f"Percent without health insurance in the B27001 universe. Higher = less coverage. {ACS_VINTAGE}"
    ),
    "Rent burden 30%+ ACS (% renter HH)": (
        "Percent of renter households paying 30% or more of income on rent (cost-burdened). "
        f"From ACS B25070, leaving out renters whose share could not be computed. {ACS_VINTAGE}"
    ),
    "Rent burden 50%+ ACS (% renter HH)": (
        "Percent of renter households paying 50% or more of income on rent (severely burdened). "
        f"From ACS B25070, leaving out renters whose share could not be computed. {ACS_VINTAGE}"
    ),
    "Child poverty rate ACS (% under 18)": (
        "Percent of children under 18 below the poverty line. "
        f"From ACS B17001 (child universe). {ACS_VINTAGE}"
    ),
    "SNAP household rate ACS (% HH)": (
        f"Percent of households receiving SNAP. From ACS B22001. {ACS_VINTAGE}"
    ),
    "Broadband household rate ACS (% HH)": (
        f"Percent of households with a broadband internet subscription. From ACS B28002. {ACS_VINTAGE}"
    ),
    "No internet access ACS (% HH)": (
        f"Percent of households with no internet access. From ACS B28002. {ACS_VINTAGE}"
    ),
    EIA_ELECTRICITY_PRICE_COLUMN: (
        f"Average retail residential electricity price (cents per kilowatt-hour). "
        f"EIA Form-861 retail sales, annual average {EIA_ELECTRICITY_YEAR}. "
        "Rate ≠ monthly bill (usage and fees also matter)."
    ),
    EIA_ELECTRICITY_VS_US_COLUMN: (
        f"State residential price minus U.S. average, as percent difference "
        f"(same EIA {EIA_ELECTRICITY_YEAR} vintage). Positive = pricier than national average."
    ),
    LEAD_ENERGY_BURDEN_COLUMN: (
        f"Low-to-moderate income energy burden (percent of income spent on electricity, gas, "
        f"and other fuels). DOE LEAD Tool {LEAD_ENERGY_BURDEN_YEAR} county data, households below "
        "80% of area median income (AMI buckets 0–30%, 30–60%, 60–80%), aggregated to state. "
        "ACEEE often cites >6% as high burden, >10% as severe."
    ),
    LEAD_ENERGY_BURDEN_VS_US_COLUMN: (
        f"State LMI energy burden minus average of all states in this table, as percent difference "
        f"(LEAD {LEAD_ENERGY_BURDEN_YEAR}). Positive = higher burden than peer-state average."
    ),
    "Medicaid expansion adopted (Y/N)": (
        "Whether the state expanded Medicaid under the ACA (Y/N). Derived in enrich script; verify with KFF."
    ),
    "Sick Leave Policy": (
        "Statewide paid sick leave summary from refresh_sick_leave.py (CRS/NCSL-style). "
        "Local ordinances may exceed these minimums."
    ),
    "Sick Leave Mandate (paid)": (
        "Y = statewide paid sick/leave requirement; Partial = paid only for some employer sizes "
        "(or unpaid tier for small employers); N = no statewide paid mandate."
    ),
    "Sick Leave Pay Rule": (
        "How mandated leave is paid when used (usually the employee's regular rate of pay, "
        "sometimes the greater of regular rate and state minimum wage)."
    ),
    "Sick Leave Accrual Rate": (
        "Statutory accrual formula, e.g. one hour of leave per 30 hours worked."
    ),
    "Sick Leave Required Paid Hours": (
        "Annual paid sick hours state law requires covered employers to provide employees "
        "(highest tier when the law varies by employer size). Not the most leave anyone in the state "
        "can hold, and not what generous employers offer above the legal minimum. Blank if no fixed "
        "statewide paid minimum (e.g. Washington)."
    ),
    "Sick Leave Required Paid Days (8hr)": (
        "Sick Leave Required Paid Hours divided by 8 (conventional 8-hour workday). Empty when the "
        "required-hours column is blank."
    ),
    "Sick Leave Paid Hours Detail": (
        "Employer-size tiers, unpaid vs paid rules, and notes on stronger local laws."
    ),
    "Parental Leave Policy": (
        "Whether the state requires or offers paid leave to bond with a new child. "
        "Summarized from NCSL and Bipartisan Policy Center PFML references."
    ),
    "Parental Leave Mandate (paid)": (
        "Y = mandatory statewide paid family/bonding benefits for eligible private workers; "
        "Partial = voluntary insurance only or enacted but not yet paying; N = no statewide paid parental leave."
    ),
    "Parental Leave Paid Days": (
        "Mandatory statewide paid bonding days (5-day workweek equivalent). "
        "0 when mandate is not Y (no mandatory paid program). Not federal unpaid FMLA weeks."
    ),
    "Parental Leave Wage Replacement (%)": (
        "Share of wages replaced while on paid parental/family leave (percent or range if income-tiered)."
    ),
    "Parental Leave Program Detail": (
        "Notes on program start date, combined leave banks, and small-employer exemptions."
    ),
    "Paid Vacation Policy": (
        "Whether private employers must provide a minimum amount of paid time off usable as vacation."
    ),
    "Paid Vacation Mandate (paid)": (
        "Y = state law requires minimum paid leave for any reason; Partial = only larger employers; N = no minimum."
    ),
    "Paid Vacation Minimum Days": (
        "Minimum paid vacation days per year (from 40-hour annual caps where states use hours)."
    ),
    "Paid Vacation Wage Replacement (%)": (
        "Wages paid while using mandated vacation/PTO (typically 100% of regular rate)."
    ),
    "Paid Vacation Program Detail": (
        "Accrual rate, waiting periods, and employer-size coverage."
    ),
    MINIMUM_WAGE_COLUMN: (
        f"Lowest hourly cash wage state law requires for covered nonexempt workers ({MIN_WAGE_YEAR}). "
        "Higher city/county minimums are not shown in this column. "
        "Refreshed by `refresh_minimum_wage.py` (DOL/NCSL)."
    ),
    MINIMUM_WAGE_NOTE_COLUMN: (
        "Notes on regional rates, scheduled mid-year increases, and states at the federal $7.25 floor."
    ),
    "state_name": "Display name for the state (normalized from the State column).",
    "STUSPS": "Two-letter state code used for U.S. maps.",
}

# Alias legacy population header to the same definition as POP_COLUMN.
METRIC_DEFINITIONS["Population (2022)"] = METRIC_DEFINITIONS[POP_COLUMN]

# Internal chart columns → same definitions as sheet columns where applicable.
INTERNAL_METRIC_ALIASES: dict[str, str] = {
    "_median_income": "Median Income",
    "_poverty_pct": "Poverty Rate (%)",
    "_uninsured_pct": "Uninsured rate ACS (% of pop in B27001 universe)",
    "_child_pov_pct": "Child poverty rate ACS (% under 18)",
    "_rent30": "Rent burden 30%+ ACS (% renter HH)",
    "_rent50": "Rent burden 50%+ ACS (% renter HH)",
    "_snap": "SNAP household rate ACS (% HH)",
    "_broadband": "Broadband household rate ACS (% HH)",
    "_no_internet": "No internet access ACS (% HH)",
    "_gini": GINI_COLUMN,
    "_gdp_millions": GDP_COLUMN,
    "_gdp_per_capita": GDP_PER_CAPITA_COLUMN,
    "_education_funding_k": EDUCATION_FUNDING_COLUMN,
    "_education_funding_per_capita": EDUCATION_FUNDING_PER_CAPITA_COLUMN,
    "_pop_under_25": POP_UNDER_25_COLUMN,
    "_le": f"Life Expectancy ({LE_YEAR})",
    "_le_m": f"Life Expectancy Male ({LE_YEAR})",
    "_le_f": f"Life Expectancy Female ({LE_YEAR})",
    "_md_per_100k": "Number of Doctors per 100,000 resident population",
    "_violent_per_100k": VIOLENT_RATE_COLUMN,
    "_incarceration_pct": "Incarceration Rate",
    "_sick_required_hours": "Sick Leave Required Paid Hours",
    "_sick_ordinal": "Sick Leave Mandate (paid)",
    "_parental_paid_days": "Parental Leave Paid Days",
    "_min_wage_hr": MINIMUM_WAGE_COLUMN,
}


def metric_definition_for_column(col: str) -> str | None:
    """Plain-language tooltip for a dataframe column, if defined."""
    if col in METRIC_DEFINITIONS:
        return METRIC_DEFINITIONS[col]
    if col in INTERNAL_METRIC_ALIASES:
        return METRIC_DEFINITIONS.get(INTERNAL_METRIC_ALIASES[col])
    renamed = _rename(col)
    if renamed in METRIC_DEFINITIONS:
        return METRIC_DEFINITIONS[renamed]
    return None
