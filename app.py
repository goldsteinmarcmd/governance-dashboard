"""
Reasonable Future / governance — evidence dashboard (Streamlit + Plotly).

Run (from repo root):
  python3 -m venv .venv && source .venv/bin/activate
  pip install -r requirements-dashboard.txt
  streamlit run app.py
"""
from __future__ import annotations

import base64
import json
import re
from pathlib import Path
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components
from scipy.stats import pearsonr

from governance_metric_defs import metric_definition_for_column
from us_map_party_borders import add_split_party_borders
from governance_sources import (
    ACS_PERIOD,
    ACS_YEAR,
    BROADBAND_COLUMN,
    CHILD_POV_COLUMN,
    DUPLICATE_COLUMNS_TO_HIDE,
    EDUCATION_FUNDING_COLUMN,
    EDUCATION_FUNDING_PER_CAPITA_COLUMN,
    EDUCATION_PER_CAPITA_DENOMINATOR_NOTE,
    EPA_AQI_YEAR,
    EIA_ELECTRICITY_PRICE_COLUMN,
    EIA_ELECTRICITY_VS_US_COLUMN,
    EIA_ELECTRICITY_YEAR,
    LEAD_ENERGY_BURDEN_COLUMN,
    LEAD_ENERGY_BURDEN_VS_US_COLUMN,
    LEAD_ENERGY_BURDEN_YEAR,
    GDP_COLUMN,
    GDP_PER_CAPITA_COLUMN,
    GDP_YEAR,
    GINI_COLUMN,
    LE_YEAR,
    LEGACY_COLUMN_RENAMES,
    MEDIAN_INCOME_COLUMN,
    MINIMUM_WAGE_COLUMN,
    MINIMUM_WAGE_NOTE_COLUMN,
    MINIMUM_WAGE_TABLE_COLUMNS,
    MIN_WAGE_YEAR,
    NCES_FISCAL_YEAR,
    NO_INTERNET_COLUMN,
    PHYSICIANS_COLUMN,
    POVERTY_RATE_COLUMN,
    POP_COLUMN,
    POP_UNDER_25_COLUMN,
    POP_25_PLUS_COLUMN,
    RENT30_COLUMN,
    RENT50_COLUMN,
    SNAP_COLUMN,
    TABLE_METADATA_COLUMNS_TO_HIDE,
    UCR_YEAR,
    UNINSURED_RATE_COLUMN,
    URL_PEP_STATE_2024,
    VIOLENT_RATE_COLUMN,
    URL_LEAD_TOOL,
    epa_aqi_column,
    source_link_label,
    source_url_for_column,
)

PINNED_TABLE_COLUMNS: frozenset[str] = frozenset({"State"})

SHEET_TO_INTERNAL: list[tuple[str, str]] = [
    (MEDIAN_INCOME_COLUMN, "_median_income"),
    ("Median Income", "_median_income"),
    (POVERTY_RATE_COLUMN, "_poverty_pct"),
    ("Poverty Rate (%)", "_poverty_pct"),
    (UNINSURED_RATE_COLUMN, "_uninsured_pct"),
    ("Uninsured rate ACS (% of pop in B27001 universe)", "_uninsured_pct"),
    (CHILD_POV_COLUMN, "_child_pov_pct"),
    ("Child poverty rate ACS (% under 18)", "_child_pov_pct"),
    (RENT30_COLUMN, "_rent30"),
    ("Rent burden 30%+ ACS (% renter HH)", "_rent30"),
    (RENT50_COLUMN, "_rent50"),
    ("Rent burden 50%+ ACS (% renter HH)", "_rent50"),
    (SNAP_COLUMN, "_snap"),
    ("SNAP household rate ACS (% HH)", "_snap"),
    (BROADBAND_COLUMN, "_broadband"),
    ("Broadband household rate ACS (% HH)", "_broadband"),
    (NO_INTERNET_COLUMN, "_no_internet"),
    ("No internet access ACS (% HH)", "_no_internet"),
    (GINI_COLUMN, "_gini"),
    ("Gini Coefficient 2019", "_gini"),
    (f"Life Expectancy ({LE_YEAR})", "_le"),
    (f"Life Expectancy Male ({LE_YEAR})", "_le_m"),
    (f"Life Expectancy Female ({LE_YEAR})", "_le_f"),
    (PHYSICIANS_COLUMN, "_md_per_100k"),
    ("Number of Doctors per 100,000 resident population", "_md_per_100k"),
    (VIOLENT_RATE_COLUMN, "_violent_per_100k"),
    ("Total Violent Crimes Occurred per 100,000", "_violent_per_100k"),
    ("Incarceration Rate", "_incarceration_pct"),
    ("Incarcerated Total", "_incarcerated_total"),
    ("Number in Poverty", "_poverty_count"),
    (epa_aqi_column("Median AQI"), "_median_aqi"),
    ("Median AQI", "_median_aqi"),
    (EIA_ELECTRICITY_PRICE_COLUMN, "_elec_price_cents"),
    (EIA_ELECTRICITY_VS_US_COLUMN, "_elec_vs_us_pct"),
    (LEAD_ENERGY_BURDEN_COLUMN, "_lead_lmi_burden_pct"),
    (LEAD_ENERGY_BURDEN_VS_US_COLUMN, "_lead_lmi_burden_vs_us_pct"),
    ("State GDP (2022) (in millions)", "_gdp_millions"),
    (GDP_COLUMN, "_gdp_millions"),
    (GDP_PER_CAPITA_COLUMN, "_gdp_per_capita"),
    (EDUCATION_FUNDING_COLUMN, "_education_funding_k"),
    ("Total Education Funding (in thousands)", "_education_funding_k"),
    (EDUCATION_FUNDING_PER_CAPITA_COLUMN, "_education_funding_per_capita"),
    (POP_UNDER_25_COLUMN, "_pop_under_25"),
    ("Sick Leave Required Paid Hours", "_sick_required_hours"),
    ("Parental Leave Paid Days", "_parental_paid_days"),
    (MINIMUM_WAGE_COLUMN, "_min_wage_hr"),
]
def sheet_column_for_internal(metric_col: str, columns) -> str | None:
    """Canonical sheet header used in the CSV / Full table (first SHEET_TO_INTERNAL match in columns)."""
    for src, dst in SHEET_TO_INTERNAL:
        if dst == metric_col and src in columns:
            return src
    return None


def _build_internal_to_sheet() -> dict[str, str]:
    out: dict[str, str] = {}
    for src, dst in SHEET_TO_INTERNAL:
        out.setdefault(dst, src)
    return out


INTERNAL_TO_SHEET: dict[str, str] = _build_internal_to_sheet()

# Parsed numeric columns for charts/maps — not shown in Full table (see screenshot: after Medicaid).
INTERNAL_DERIVED_COLUMNS: frozenset[str] = frozenset(
    {dst for _, dst in SHEET_TO_INTERNAL} | {"_medicaid_n", "_sick_ordinal"}
)
TABLE_DISPLAY_DROP_COLUMNS: frozenset[str] = (
    frozenset({"state_name", "STUSPS"}) | INTERNAL_DERIVED_COLUMNS
)

MEDICAID_COLUMN = "Medicaid expansion adopted (Y/N)"

PARENTAL_LEAVE_TABLE_COLUMNS: tuple[str, ...] = (
    "Parental Leave Policy",
    "Parental Leave Mandate (paid)",
    "Parental Leave Paid Days",
    "Parental Leave Wage Replacement (%)",
    "Parental Leave Program Detail",
)

PAID_VACATION_TABLE_COLUMNS: tuple[str, ...] = (
    "Paid Vacation Policy",
    "Paid Vacation Mandate (paid)",
    "Paid Vacation Minimum Days",
    "Paid Vacation Wage Replacement (%)",
    "Paid Vacation Program Detail",
)

# Shown in Full table after Medicaid (and GDP per capita also placed after State GDP when present).
FULL_TABLE_POLICY_AFTER_MEDICAID: tuple[str, ...] = (
    GDP_PER_CAPITA_COLUMN,
    *PARENTAL_LEAVE_TABLE_COLUMNS,
    *PAID_VACATION_TABLE_COLUMNS,
    *MINIMUM_WAGE_TABLE_COLUMNS,
)

HERE = Path(__file__).resolve().parent
CSV_PATH = HERE / "governence_data_enriched_acs2022.csv"
NATIONAL_TS_PATH = HERE / "us_national_timeseries.csv"

# Source data filenames (hover tooltips on Full table column headers)
ENRICHED_DATA_FILE = CSV_PATH.name
SHEET_DATA_FILE = "governence_data - Sheet1.csv"
VERA_DATA_FILE = "incarceration_trends_state.csv"

# Columns refreshed from external sources (see refresh_*.py); sheet is fallback only.
SHEET_ONLY_COLUMNS: frozenset[str] = frozenset()

# Upstream data file (before merge into enriched CSV)
UPSTREAM_DATA_FILE: dict[str, str] = {
    "Incarcerated Total": VERA_DATA_FILE,
    "Incarceration Rate": VERA_DATA_FILE,
}

# --- Data citations (provenance) ---
ACS_YEAR_LABEL = ACS_YEAR
ACS_INTRO = (
    "U.S. Census Bureau, **American Community Survey (ACS) "
    + ACS_YEAR_LABEL
    + " 5-year** estimates (period **"
    + ACS_PERIOD
    + "**). Browse tables on [data.census.gov](https://data.census.gov) "
    "(e.g. B19013, B17001 — links in the Full table column **⋮** menu)."
)
UCR_VIOLENT_YEAR = str(UCR_YEAR)
UCR_VIOLENT_CITATION = (
    "**FBI Uniform Crime Reporting (UCR)** state violent-crime **rate per 100,000** ("
    + UCR_VIOLENT_YEAR
    + " column) taken from the Wikipedia article "
    "[*List of U.S. states and territories by violent crime rate*]"
    "(https://en.wikipedia.org/wiki/List_of_U.S._states_and_territories_by_violent_crime_rate) "
    "(compiled from published CIUS / FBI figures — see that page’s citations). "
    "**Estimated violent-crime counts** = rate × **Population** ÷ 100,000, using the ACS population "
    "column in the same row. For publication, re-verify on the "
    "[FBI Crime Data Explorer](https://cde.ucr.cjis.gov/). "
    "Legacy CSV headers still say **(2020)**; values follow the UCR year above."
)
ACS_CITATION = (
    ACS_INTRO
    + " Tables: **B27001** (insurance), **B25070** (rent burden), **B22001** (SNAP), "
    "**B28002** (internet/broadband), **B17001** (poverty by age + overall poverty rate), "
    "**B19013** (median household income), **B01003** (population), **B19083** (Gini), "
    "**S1501** (educational attainment — population 25+, HS+, bachelor’s or higher, graduate). "
    "[ACS subject group S1501](https://api.census.gov/data/2024/acs/acs5/subject/groups/S1501.html). "
    "Merged by `enrich_governance_csv.py`; definitions in `DATA_DICTIONARY_governance_enrichment.md`."
)
KFF_MEDICAID_CITATION = (
    "**Medicaid expansion (Y/N):** derived in `enrich_governance_csv.py` using a KFF-style "
    "non-expansion state list — re-verify against "
    "[KFF — Status of State Medicaid Expansion Decisions](https://www.kff.org/medicaid/status-of-state-medicaid-expansion-decisions/)."
)
PEARSON_METHOD_CITATION = (
    "Correlations: **scipy.stats.pearsonr** (Pearson **r**); **R²** = **r²**; **p** = two-sided test of "
    "H₀: ρ = 0. Many pairwise tests → exploratory unless you adjust for multiplicity."
)
CORRELATION_STATS_GUIDE = r"""
#### Pearson **r** (correlation coefficient)

**r** measures the **strength and direction** of a **linear** relationship between two metrics (one point per state in your filtered sample).

| **r** | Typical reading |
| --- | --- |
| **+1** | Perfect positive linear association (as one rises, the other rises) |
| **0** | No linear association |
| **−1** | Perfect negative linear association |
| **~0.3–0.5** | Weak to moderate |
| **~0.5–0.7** | Moderate to strong |
| **\|r\| > 0.7** | Strong (with ~50 states, still interpret cautiously) |

**r** is symmetric (A vs B = B vs A). The diagonal is always **1** (each variable with itself). **r** only captures **linear** patterns; a strong curved relationship can still show a low **r**.

#### **R²** (here: **r²**)

**R² = r²** for each pair: the share of variance in one variable explained by a **simple straight-line** fit of the other (same number either way).

| **R²** | Meaning |
| --- | --- |
| **0** | The linear fit explains none of the spread |
| **0.25** | ~**25%** of variance explained linearly (**r** ≈ ±0.5) |
| **1** | Perfect linear fit |

Example: **r = 0.6** → **R² = 0.36** (~**36%** shared linear variance; the rest is other factors, noise, or nonlinearity). Use **r** (or the **r** heatmap colors) for direction; **R²** for “how much shared linear signal.”

#### **p-value** (two-sided, **H₀: ρ = 0**)

If there were truly **no** linear correlation in the population, **p** is how often you would see an **r** this extreme (or more) just by chance, given sample size **n**.

- **Small p** (often **< 0.05**): unlikely under “no correlation” → evidence against **ρ = 0** (often called statistically significant).
- **Large p** (e.g. **> 0.05**): data are consistent with no linear correlation; you cannot rule out chance.

**p** depends on **both** |**r**| and **n**. With ~50 states, moderate **r** can yield small **p**; with few states after filters, a decent **r** can still have large **p**. This matrix runs **many** pairwise tests → treat **p** as **exploratory** unless you adjust for multiplicity.

#### Using **r**, **R²**, and **p** together

1. **r** — direction and linear strength.
2. **R²** — how much spread is tied to that linear link.
3. **p** — is the link plausible as noise given **n**, or worth noting?

**Example:** **r = 0.55**, **R² ≈ 0.30**, **p = 0.001** → moderate positive linear link, ~30% shared linear variance, unlikely pure chance at this **n** (not proof of causation).

**Example:** **r = 0.55**, **p = 0.12** → similar strength on paper, but not enough evidence to reject “no correlation” (often too few states or high noise).

#### Limits on this page

- **Cross-section, not time** — correlation across states at one snapshot, not “when X rises over time, Y rises.”
- **Not causation** — metrics co-move; the matrix does not say which causes which.
- **Filters change n** — sidebar filters change which states and how many pairs are tested.
- **Missing data** — each pair uses only states with **both** metrics present; **n** can differ slightly by pair.

Hover **Pearson r** or **R²** cells to see **p** in the tooltip. Turn on **Highlight significant pairs** for **p**-based borders (yellow/thin → green/thick); hover the checkbox **?** for the legend.
"""
# --- Canonical portals (use in citations; keep refresh scripts aligned where noted) ---
LINK_CDC_NCHS_LE = "[CDC NCHS — life expectancy (FastStats)](https://www.cdc.gov/nchs/fastats/life-expectancy.htm)"
LINK_IHME = "[IHME — US health / GBD](https://www.healthdata.org/research-analysis/gbd)"
LINK_LE_WIKI = "[Wikipedia — life expectancy by state](https://en.wikipedia.org/wiki/List_of_U.S._states_and_territories_by_life_expectancy)"
LE_DATA_YEAR = str(LE_YEAR)
LINK_HRSA_AHRF = "[HRSA — Area Health Resources Files](https://data.hrsa.gov/topics/health-workforce/ahrf)"
LINK_AAMC_STATE = "[AAMC — Physician Workforce Data Dashboard](https://www.aamc.org/data-reports/report/us-physician-workforce-data-dashboard)"
LINK_BJS = "[BJS — Bureau of Justice Statistics](https://bjs.ojp.gov/)"
LINK_VERA_IT = "[Vera — Incarceration Trends](https://github.com/vera-institute/incarceration_trends)"
LINK_VERA_STATE_CSV = "[Vera — state-year CSV (raw)](https://raw.githubusercontent.com/vera-institute/incarceration_trends/main/incarceration_trends_state.csv)"
VERA_INCARCERATION_CITATION = (
    "**Incarceration totals and rates** from Vera Institute [*Incarceration Trends*](https://trends.vera.org/) "
    "state file (" + LINK_VERA_STATE_CSV + "), **2023** for every state (2024 jail counts are incomplete). "
    "AK, CT, DE, HI, RI and VT run one combined system, so their prison count is the total. **Rate** = incarcerated ÷ ACS "
    "**B01003** population × 100 (same as prior sheet semantics). Cross-check with " + LINK_BJS + "."
)
LINK_EPA_AQS = "[EPA — Air Quality System (AQS)](https://www.epa.gov/aqs)"
LINK_EPA_AIRNOW = "[EPA — AirNow](https://www.airnow.gov/)"
LINK_EPA_AQI_SUMMARY = "[EPA — Air Quality National Summary](https://www.epa.gov/air-trends/air-quality-national-summary)"
EPA_AQI_CITATION = (
    f"**AQI summary fields** (EPA AirData county rollup, **{EPA_AQI_YEAR}**; `refresh_epa_aqi.py`). Compare against "
    + LINK_EPA_AQI_SUMMARY
    + ", "
    + LINK_EPA_AQS
    + ", and "
    + LINK_EPA_AIRNOW
    + "."
)
EIA_ELECTRICITY_CITATION = (
    f"**Residential retail electricity** (EIA Form-861 average price, **{EIA_ELECTRICITY_YEAR}**; "
    f"`refresh_eia_electricity.py`). "
    "[EIA State Electricity Profiles](https://www.eia.gov/electricity/state/). "
    "¢/kWh is not the full bill — usage, fixed charges, and gas heat matter for Rule 2."
)
LEAD_ENERGY_BURDEN_CITATION = (
    f"**LMI energy burden (% income)** from DOE [LEAD Tool]({URL_LEAD_TOOL}) **{LEAD_ENERGY_BURDEN_YEAR}** "
    f"county AMI files (OpenEI submission 6219; built by `build_lead_state_burden_cache.py`, "
    f"merged by `refresh_lead_energy_burden.py`). Households **below 80% AMI**; "
    "burden = (electric + gas + other fuel) ÷ income. Stronger Rule 2 outcome metric than ¢/kWh alone."
)
GDP_DATA_YEAR = str(GDP_YEAR)
LINK_BEA_GDP = "[BEA — state GDP interactive table](https://www.bea.gov/itable/?reqid=70&step=1&isuri=1&categories=GDP--SAGDP2N)"
LINK_BEA_API_SIGNUP = "[BEA — API User ID (free)](https://apps.bea.gov/API/signup/index.cfm)"
BEA_GDP_CITATION = (
    "**Current-dollar state GDP** (millions) from **BEA** Regional dataset **SAGDP2** line 1 via `refresh_bea_gdp.py` "
    "(requires **`BEA_API_KEY`** User ID from " + LINK_BEA_API_SIGNUP + "). "
    "Concept: " + LINK_BEA_GDP + ". Default data year **" + GDP_DATA_YEAR + "** (override with `BEA_GDP_YEAR`). "
    "Legacy column title may still say 2022."
)
BEA_GDP_PER_CAPITA_CITATION = (
    "**GDP per resident** (current dollars per person) = BEA state GDP (millions) × 1,000,000 ÷ ACS population. "
    f"GDP year **{GDP_YEAR}**; population **ACS {ACS_YEAR} 5-year**. Computed in `refresh_bea_gdp.py`. "
    + BEA_GDP_CITATION
)
LINK_NCES = "[NCES — National Center for Education Statistics](https://nces.ed.gov/)"
LINK_NCES_EDFIN = "[NCES — Education Finance (EDFIN)](https://nces.ed.gov/edfin/)"
LINK_NGA = "[NGA — governors](https://www.nga.org/governors/)"
LINK_BALLOTPEDIA = "[Ballotpedia](https://ballotpedia.org/Main_Page)"
LINK_OPENSTATES = "[Open States](https://openstates.org/)"
LINK_NCSL_LABOR = (
    "[NCSL — state paid sick leave laws](https://www.ncsl.org/labor-and-employment/state-paid-sick-leave-laws)"
)

SPREADSHEET_BASE = (
    "Values from the project CSV (`governence_data - Sheet1.csv` → `governence_data_enriched_acs2022.csv`). "
    "Mixed vintages across columns — see **`DATA_QUALITY.md`** before citing externally."
)
LIFE_EXPECT_CITATION = (
    "**Life expectancy at birth** (" + LE_DATA_YEAR + " column) from " + LINK_LE_WIKI + " "
    "(page cites **CDC NCHS** and related official series). Verify with " + LINK_CDC_NCHS_LE + " or "
    + LINK_IHME + ". **CSV headers still say 2019** for template compatibility."
)
PHYSICIANS_CITATION = (
    "**Physicians per 100k** — refreshed by `refresh_physicians_cdc.py` from CDC/NCHS "
    "(2018 Health, United States table). Cross-check "
    + LINK_AAMC_STATE
    + " or [HRSA health workforce](https://data.hrsa.gov/topics/health-workforce)."
)

INTERNAL_METRIC_CITATIONS: dict[str, str] = {
    "_median_income": (
        "**Median household income.** ACS **B19013_001E** (median in past 12 months). "
        + ACS_INTRO
        + " Overwritten on each `enrich_governance_csv.py` run."
    ),
    "_poverty_pct": (
        "**Poverty rate (%).** ACS **B17001** — `B17001_002E` ÷ `B17001_001E` (below poverty ÷ poverty universe). "
        + ACS_INTRO
        + " Overwritten on each enrich run."
    ),
    "_uninsured_pct": "**Uninsured rate (%).** " + ACS_CITATION + " Uses **B27001** uninsured leaf estimates ÷ `B27001_001E`.",
    "_child_pov_pct": "**Child poverty (% under 18).** " + ACS_CITATION + " From **B17001** below-poverty vs. child poverty universe.",
    "_rent30": "**Rent burden ≥30% (renter HH).** " + ACS_CITATION,
    "_rent50": "**Rent burden ≥50% (renter HH).** " + ACS_CITATION,
    "_snap": "**SNAP household rate.** " + ACS_CITATION,
    "_broadband": "**Households with broadband.** " + ACS_CITATION,
    "_no_internet": "**Households with no internet access.** " + ACS_CITATION,
    "_gdp_millions": BEA_GDP_CITATION,
    "_gdp_per_capita": BEA_GDP_PER_CAPITA_CITATION,
    "_education_funding_k": (
        f"**K–12 total public education revenue (thousands of dollars).** NCES NPEFS column **TR**, "
        f"fiscal year **{NCES_FISCAL_YEAR}** via `refresh_education_nces.py`. See "
        + LINK_NCES_EDFIN
        + " and "
        + LINK_NCES
        + "."
    ),
    "_education_funding_per_capita": (
        f"**Education funding per resident younger than 25 (current $).** "
        + EDUCATION_PER_CAPITA_DENOMINATOR_NOTE
        + f" Computed in `refresh_education_per_capita.py` (NCES FY **{NCES_FISCAL_YEAR}**)."
    ),
    "_pop_under_25": (
        f"**Population younger than 25** (not including age 25). ACS **B01003** total minus "
        f"**S1501** population **25 years and over**. Denominator for education funding per capita. "
        + ACS_INTRO
    ),
    "_gini": (
        f"**Gini index of income inequality.** ACS **B19083_001E** ({ACS_YEAR} 5-year, period {ACS_PERIOD}). "
        + ACS_INTRO
    ),
    "_le": "**Life expectancy (all).** " + LIFE_EXPECT_CITATION + " Refreshed by `refresh_life_expectancy.py`.",
    "_le_m": "**Life expectancy (male).** " + LIFE_EXPECT_CITATION,
    "_le_f": "**Life expectancy (female).** " + LIFE_EXPECT_CITATION,
    "_md_per_100k": "**Physicians per 100k.** " + PHYSICIANS_CITATION,
    "_violent_per_100k": "**Violent crimes per 100k.** " + UCR_VIOLENT_CITATION,
    "_incarceration_pct": "**Incarceration rate (% of residents).** " + VERA_INCARCERATION_CITATION + " Refreshed by `refresh_vera_incarceration.py`.",
    "_median_aqi": "**Median AQI.** " + EPA_AQI_CITATION,
    "_elec_price_cents": "**Residential electricity (¢/kWh).** " + EIA_ELECTRICITY_CITATION,
    "_elec_vs_us_pct": (
        "**Electricity vs U.S. average (% diff).** Same EIA vintage as residential price column. "
        + EIA_ELECTRICITY_CITATION
    ),
    "_lead_lmi_burden_pct": "**LMI energy burden (%).** " + LEAD_ENERGY_BURDEN_CITATION,
    "_lead_lmi_burden_vs_us_pct": (
        "**LMI burden vs peer-state average (% diff).** Same LEAD vintage and AMI <80% definition. "
        + LEAD_ENERGY_BURDEN_CITATION
    ),
    "_sick_ordinal": (
        "**Sick-leave ordinal (derived).** 0 = no paid mandate, 1 = partial (size-tiered), 2 = statewide paid; "
        "from **Sick Leave Mandate (paid)** and **Sick Leave Required Paid Hours**. Verify via "
        + LINK_NCSL_LABOR + "."
    ),
    "_medicaid_n": KFF_MEDICAID_CITATION + " Encoded as 1 = Y, 0 = N for plotting.",
    "_parental_mandate_n": (
        "**Paid parental leave mandate (0–2).** 0 = none, 1 = partial/voluntary-only, 2 = mandatory paid program. "
        "From `Parental Leave Mandate (paid)` via `refresh_parental_leave.py`."
    ),
    "_parental_paid_days": (
        "**Paid parental leave (days).** Mandatory statewide paid bonding days (5-day workweek "
        "equivalent). **0** = no mandatory paid program (N/Partial/voluntary-only); counts only "
        "states with **Parental Leave Mandate (paid) = Y**."
    ),
    "_min_wage_hr": (
        f"**Minimum wage ($/hr).** State minimum for covered nonexempt workers ({MIN_WAGE_YEAR}) from "
        "`refresh_minimum_wage.py` (DOL/NCSL schedules). Local rates may be higher."
    ),
}

# Citations for original CSV column names (full table / transparency)
SHEET_COLUMN_CITATIONS: dict[str, str] = {
    "State": "State name; join key (underscores normalized to spaces in the app).",
    "Governor": "Refreshed by `refresh_politics_wiki.py` (Wikipedia current governors). Verify with " + LINK_NGA + ".",
    "Party": "Governor party from `refresh_politics_wiki.py`. Cross-check " + LINK_BALLOTPEDIA + ".",
    "State Senate Democrats": "Seat counts from `refresh_politics_wiki.py` (Wikipedia legislatures). Verify with " + LINK_OPENSTATES + ".",
    "State Senate Republicans": "Seat counts from `refresh_politics_wiki.py`. Verify with " + LINK_OPENSTATES + ".",
    "State Senate Majority": "Majority party (upper chamber) from `refresh_politics_wiki.py`.",
    "State Senate Majority %": "Majority share (upper chamber) from `refresh_politics_wiki.py`.",
    "State House Democrats": "Seat counts from `refresh_politics_wiki.py`. Nebraska unicameral: see `DATA_QUALITY.md`.",
    "State House Republicans": "Seat counts from `refresh_politics_wiki.py`.",
    "State House Majority": "Majority party (lower chamber) from `refresh_politics_wiki.py`.",
    "State House Majority %": "Majority share (lower chamber) from `refresh_politics_wiki.py`.",
    "Party Control": "Derived in `refresh_politics_wiki.py` from governor + chamber majorities.",
    "Median Income": (
        "**Median household income** — ACS **B19013_001E**; overwritten by `enrich_governance_csv.py`. " + ACS_INTRO
    ),
    MEDIAN_INCOME_COLUMN: (
        f"**Median household income** — ACS **B19013_001E** ({ACS_YEAR} 5-year); `enrich_governance_csv.py`. "
        + ACS_INTRO
    ),
    POVERTY_RATE_COLUMN: (
        f"**Poverty rate** — ACS **B17001** ({ACS_YEAR} 5-year); `enrich_governance_csv.py`. " + ACS_INTRO
    ),
    "State GDP (2022) (in millions)": BEA_GDP_CITATION,
    f"State GDP ({GDP_YEAR}) (in millions)": BEA_GDP_CITATION,
    GDP_PER_CAPITA_COLUMN: BEA_GDP_PER_CAPITA_CITATION,
    "Gini Coefficient 2019": "**Gini index** — ACS **B19083_001E** (" + ACS_YEAR + " 5-year). " + ACS_INTRO,
    f"Gini Coefficient (ACS {ACS_YEAR} 5-year)": (
        "**Gini index of income inequality** — ACS **B19083_001E**; period **" + ACS_PERIOD + "**. " + ACS_INTRO
    ),
    "Gini Coefficient 2015-2019": (
        "Legacy duplicate of Gini (same **B19083** values after enrich); hidden in Full table."
    ),
    "Population (2022)": "**Resident population** — ACS **B01003_001E**. " + ACS_INTRO,
    f"Population (ACS {ACS_YEAR} 5-year)": "**Resident population** — ACS **B01003_001E**. " + ACS_INTRO,
    "Life Expectancy 2019": LIFE_EXPECT_CITATION + " Refreshed by `refresh_life_expectancy.py`.",
    f"Life Expectancy ({LE_YEAR})": LIFE_EXPECT_CITATION + " Refreshed by `refresh_life_expectancy.py`.",
    "Life Expectancy 2019 Male": LIFE_EXPECT_CITATION,
    f"Life Expectancy Male ({LE_YEAR})": LIFE_EXPECT_CITATION,
    "Life Expectancy 2019 Female": LIFE_EXPECT_CITATION,
    f"Life Expectancy Female ({LE_YEAR})": LIFE_EXPECT_CITATION,
    "Sick Leave Policy": "Refreshed by `refresh_sick_leave.py` (CRS/NCSL-style summaries); drives `_sick_ordinal`.",
    "Sick Leave Mandate (paid)": "Y = statewide paid requirement; Partial = paid only for some employer sizes; N = no statewide paid mandate.",
    "Sick Leave Pay Rule": "How leave is compensated when used (typically regular rate of pay).",
    "Sick Leave Accrual Rate": "Hours of leave earned per hours worked under state law.",
    "Sick Leave Required Paid Hours": (
        "Annual paid sick hours state law requires employers to provide (highest tier when size-tiered); "
        "not a cap on personal balances or voluntary employer benefits."
    ),
    "Sick Leave Required Paid Days (8hr)": (
        "Required paid hours ÷ 8 (conventional workday). Empty when state law sets no fixed annual paid minimum."
    ),
    "Sick Leave Paid Hours Detail": "Employer-size tiers and local-law notes.",
    "Parental Leave Policy": "Statewide paid parental/bonding leave summary from `refresh_parental_leave.py` (NCSL/BPC-style).",
    "Parental Leave Mandate (paid)": "Y = mandatory statewide paid program (in force or paying benefits); Partial = voluntary-only or not yet effective; N = none.",
    "Parental Leave Paid Days": (
        "Mandatory paid bonding days (5-day workweek). 0 when no mandatory statewide program (mandate ≠ Y)."
    ),
    "Parental Leave Wage Replacement (%)": "Typical or maximum wage replacement percent (may be tiered by income; ranges shown as 60-90).",
    "Parental Leave Program Detail": "Effective dates, employer size rules, and benefit bank notes.",
    "Paid Vacation Policy": "Mandatory paid vacation / paid leave for any reason from `refresh_paid_vacation.py`.",
    "Paid Vacation Mandate (paid)": "Y = statewide minimum paid time off for any reason; Partial = only some employers; N = no minimum.",
    "Paid Vacation Minimum Days": "Minimum paid days required per year (40 hours = 5 days at 8 hours/day).",
    "Paid Vacation Wage Replacement (%)": "Usually 100 (regular rate of pay) where a mandate exists.",
    "Paid Vacation Program Detail": "Accrual rules and employer-size thresholds.",
    MINIMUM_WAGE_COLUMN: (
        f"State minimum cash wage for covered nonexempt workers ({MIN_WAGE_YEAR}, $/hr). "
        "From `refresh_minimum_wage.py` (DOL/NCSL schedules). Local rates may be higher."
    ),
    MINIMUM_WAGE_NOTE_COLUMN: (
        "Regional tiers, mid-year increases, and federal-floor notes. "
        "Employers pay the highest applicable federal, state, or local minimum."
    ),
    "Number of Doctors per 100,000 resident population": PHYSICIANS_CITATION,
    PHYSICIANS_COLUMN: PHYSICIANS_CITATION,
    "Total Education Funding (in thousands)": (
        "**K–12 total public education revenue (thousands of dollars)** — NCES NPEFS column **TR**, "
        "refreshed by `refresh_education_nces.py`. See "
        + LINK_NCES_EDFIN
        + " and "
        + LINK_NCES
        + "."
    ),
    EDUCATION_FUNDING_COLUMN: (
        "**K–12 total public education revenue (thousands of dollars)** — NCES NPEFS **TR**, "
        f"fiscal year **{NCES_FISCAL_YEAR}** via `refresh_education_nces.py`. See "
        + LINK_NCES_EDFIN
        + " and "
        + LINK_NCES
        + "."
    ),
    EDUCATION_FUNDING_PER_CAPITA_COLUMN: (
        "**K–12 education revenue per person younger than 25 (dollars).** "
        + EDUCATION_PER_CAPITA_DENOMINATOR_NOTE
        + " `refresh_education_per_capita.py`."
    ),
    POP_UNDER_25_COLUMN: (
        "**Residents younger than 25** — ACS total population minus population **25 years and over**. "
        "Excludes people age 25+. Denominator for **Education funding per capita** only."
    ),
    "Population over the age of 25": "**Count — population 25+.** ACS **S1501_C01_006E**; overwritten by `enrich_governance_csv.py`. " + ACS_INTRO,
    "With a High School Diploma or higher": "**Count — HS graduate or higher (25+).** ACS **S1501_C01_014E**; overwritten by enrich. " + ACS_INTRO,
    "With a Bachelor's Degree or higher": "**Count — bachelor’s degree or higher (25+).** ACS **S1501_C01_015E**; overwritten by enrich. " + ACS_INTRO,
    "With an Advanced Degree": "**Count — graduate or professional degree (25+).** ACS **S1501_C01_013E**; overwritten by enrich. " + ACS_INTRO,
    "Number in Poverty": (
        "**Count below poverty** — ACS **B17001_002E**; overwritten by `enrich_governance_csv.py`. " + ACS_INTRO
    ),
    "Poverty Rate (%)": (
        "**Poverty rate** — 100 × **B17001_002E** ÷ **B17001_001E**; overwritten by enrich. " + ACS_INTRO
    ),
    "Incarcerated Total": "**Estimated incarcerated population** (Vera `total_incarceration`). " + VERA_INCARCERATION_CITATION,
    "Incarceration Rate": "**% of residents incarcerated** (Vera total ÷ ACS population). " + VERA_INCARCERATION_CITATION,
    "Total Violent Crimes (2020)": "**Estimated violent crimes** (rate × population ÷ 100k). " + UCR_VIOLENT_CITATION,
    f"Total Violent Crimes ({UCR_YEAR})": "**Estimated violent crimes** (rate × population ÷ 100k). " + UCR_VIOLENT_CITATION,
    "Total Violent Crimes Occurred per 100,000": "**Violent crime rate per 100k.** " + UCR_VIOLENT_CITATION,
    f"Violent crime rate per 100,000 ({UCR_YEAR})": "**Violent crime rate per 100k.** " + UCR_VIOLENT_CITATION,
    "Max AQI": "**Maximum AQI** across counties — `refresh_epa_aqi.py`. " + EPA_AQI_CITATION,
    "90th Percentile AQI": "**90th percentile AQI** (max across counties) — `refresh_epa_aqi.py`. " + EPA_AQI_CITATION,
    "Median AQI": "**Median AQI** (median of county medians) — `refresh_epa_aqi.py`. " + EPA_AQI_CITATION,
    epa_aqi_column("Median AQI"): "**Median AQI** (median of county medians) — `refresh_epa_aqi.py`. " + EPA_AQI_CITATION,
    "% Good Days": "**% good AQI days** (state-aggregated) — `refresh_epa_aqi.py`. " + EPA_AQI_CITATION,
    "% Moderate Days": "**% moderate AQI days** — `refresh_epa_aqi.py`. " + EPA_AQI_CITATION,
    "% Unhealthy for Sensitive Groups Days": "**% USG AQI days** — `refresh_epa_aqi.py`. " + EPA_AQI_CITATION,
    "% Unhealthy Days": "**% unhealthy AQI days** — `refresh_epa_aqi.py`. " + EPA_AQI_CITATION,
    "% Very Unhealthy Days": "**% very unhealthy AQI days** — `refresh_epa_aqi.py`. " + EPA_AQI_CITATION,
    "% Hazardous Days": "**% hazardous AQI days** — `refresh_epa_aqi.py`. " + EPA_AQI_CITATION,
    "Uninsured population ACS (count)": "Uninsured count from **B27001** leaves. " + ACS_CITATION,
    "Uninsured rate ACS (% of pop in B27001 universe)": "Uninsured ÷ B27001 universe. " + ACS_CITATION,
    "Rent burden 30%+ ACS (% renter HH)": "From **B25070**. " + ACS_CITATION,
    "Rent burden 50%+ ACS (% renter HH)": "From **B25070**. " + ACS_CITATION,
    "Child poverty rate ACS (% under 18)": "From **B17001**. " + ACS_CITATION,
    "SNAP household rate ACS (% HH)": "From **B22001**. " + ACS_CITATION,
    "Broadband household rate ACS (% HH)": "From **B28002**. " + ACS_CITATION,
    "No internet access ACS (% HH)": "From **B28002**. " + ACS_CITATION,
    "Medicaid expansion adopted (Y/N)": KFF_MEDICAID_CITATION,
}

DERIVED_COLUMN_CITATIONS: dict[str, str] = {
    "state_name": "Normalized **State** field (underscores → spaces) for display.",
    "STUSPS": "Two-letter USPS code mapped from state name for Plotly **USA-states** choropleth.",
}

STUSPS = {
    "Alabama": "AL", "Alaska": "AK", "Arizona": "AZ", "Arkansas": "AR", "California": "CA",
    "Colorado": "CO", "Connecticut": "CT", "Delaware": "DE", "Florida": "FL", "Georgia": "GA",
    "Hawaii": "HI", "Idaho": "ID", "Illinois": "IL", "Indiana": "IN", "Iowa": "IA", "Kansas": "KS",
    "Kentucky": "KY", "Louisiana": "LA", "Maine": "ME", "Maryland": "MD", "Massachusetts": "MA",
    "Michigan": "MI", "Minnesota": "MN", "Mississippi": "MS", "Missouri": "MO", "Montana": "MT",
    "Nebraska": "NE", "Nevada": "NV", "New Hampshire": "NH", "New Jersey": "NJ", "New Mexico": "NM",
    "New York": "NY", "North Carolina": "NC", "North Dakota": "ND", "Ohio": "OH", "Oklahoma": "OK",
    "Oregon": "OR", "Pennsylvania": "PA", "Rhode Island": "RI", "South Carolina": "SC",
    "South Dakota": "SD", "Tennessee": "TN", "Texas": "TX", "Utah": "UT", "Vermont": "VT",
    "Virginia": "VA", "Washington": "WA", "West Virginia": "WV", "Wisconsin": "WI", "Wyoming": "WY",
}

NAME_TO_STUSPS: dict[str, str] = {name: code for name, code in STUSPS.items()}


def norm_state(s: str) -> str:
    return str(s).replace("_", " ").strip()


def order_full_table_columns(columns: list[str]) -> list[str]:
    """Place GDP per capita after State GDP; group policy columns after Medicaid."""
    cols = list(columns)
    tail = [c for c in FULL_TABLE_POLICY_AFTER_MEDICAID if c in cols]
    rest = [c for c in cols if c not in tail]

    gdp_col = next((c for c in (GDP_COLUMN, "State GDP (2022) (in millions)") if c in rest), None)
    if GDP_PER_CAPITA_COLUMN in tail and gdp_col:
        rest = [c for c in rest if c != GDP_PER_CAPITA_COLUMN]
        idx = rest.index(gdp_col) + 1
        rest = rest[:idx] + [GDP_PER_CAPITA_COLUMN] + rest[idx:]
        tail = [c for c in tail if c != GDP_PER_CAPITA_COLUMN]

    edu_col = next(
        (c for c in (EDUCATION_FUNDING_COLUMN, "Total Education Funding (in thousands)") if c in rest),
        None,
    )
    if edu_col and EDUCATION_FUNDING_PER_CAPITA_COLUMN in cols:
        rest = [c for c in rest if c != EDUCATION_FUNDING_PER_CAPITA_COLUMN]
        idx = rest.index(edu_col) + 1
        rest = rest[:idx] + [EDUCATION_FUNDING_PER_CAPITA_COLUMN] + rest[idx:]
    if POP_25_PLUS_COLUMN in rest and POP_UNDER_25_COLUMN in cols:
        rest = [c for c in rest if c != POP_UNDER_25_COLUMN]
        idx = rest.index(POP_25_PLUS_COLUMN) + 1
        rest = rest[:idx] + [POP_UNDER_25_COLUMN] + rest[idx:]

    if MEDICAID_COLUMN in rest and tail:
        idx = rest.index(MEDICAID_COLUMN) + 1
        return rest[:idx] + tail + rest[idx:]
    if tail:
        return rest + tail
    return rest


# Full table display formats (printf-style for st.column_config.NumberColumn).
TABLE_FORMAT_DOLLAR: frozenset[str] = frozenset(
    {
        MEDIAN_INCOME_COLUMN,
        "Median Income",
        "State GDP (2022) (in millions)",
        GDP_COLUMN,
        GDP_PER_CAPITA_COLUMN,
        "Total Education Funding (in thousands)",
        EDUCATION_FUNDING_COLUMN,
        EDUCATION_FUNDING_PER_CAPITA_COLUMN,
    }
)
TABLE_FORMAT_GINI: frozenset[str] = frozenset({GINI_COLUMN, "Gini Coefficient 2019"})
TABLE_FORMAT_PERCENT: frozenset[str] = frozenset(
    {
        POVERTY_RATE_COLUMN,
        "Poverty Rate (%)",
        UNINSURED_RATE_COLUMN,
        "Uninsured rate ACS (% of pop in B27001 universe)",
        RENT30_COLUMN,
        "Rent burden 30%+ ACS (% renter HH)",
        RENT50_COLUMN,
        "Rent burden 50%+ ACS (% renter HH)",
        CHILD_POV_COLUMN,
        "Child poverty rate ACS (% under 18)",
        SNAP_COLUMN,
        "SNAP household rate ACS (% HH)",
        BROADBAND_COLUMN,
        "Broadband household rate ACS (% HH)",
        NO_INTERNET_COLUMN,
        "No internet access ACS (% HH)",
    }
)
TABLE_FORMAT_INTEGER: frozenset[str] = frozenset(
    {
        POP_COLUMN,
        "Population (2022)",
        "Uninsured population ACS (count)",
        "Population over the age of 25",
        "With a High School Diploma or higher",
        "With a Bachelor's Degree or higher",
        "With an Advanced Degree",
        "Number in Poverty",
        "Sick Leave Required Paid Hours",
        "Parental Leave Paid Days",
        "Paid Vacation Minimum Days",
        "Incarcerated Total",
        POP_UNDER_25_COLUMN,
    }
)
TABLE_FORMAT_DECIMAL1: frozenset[str] = frozenset({"Sick Leave Required Paid Days (8hr)"})
TABLE_FORMAT_RATE_PCT: frozenset[str] = frozenset({"Incarceration Rate"})
TABLE_FORMAT_MIN_WAGE: frozenset[str] = frozenset({MINIMUM_WAGE_COLUMN})


def style_full_table_by_party(df: pd.DataFrame) -> pd.io.formats.style.Styler:
    """Pastel row backgrounds from Party Control (same palette as charts)."""
    party_col = bar_party_color_column(df)
    if not party_col:

        def _noop(_row: pd.Series) -> list[str]:
            return [""] * len(df.columns)

        return df.style.apply(_noop, axis=1)

    def _row_style(row: pd.Series) -> list[str]:
        color = party_color_for_label(row.get(party_col))
        if not color:
            return [""] * len(row)
        css = f"background-color: {color}99"
        return [css] * len(row)

    return df.style.apply(_row_style, axis=1)


def render_party_control_color_legend(df: pd.DataFrame) -> None:
    """Colored badges matching Full table row shading (same palette as charts)."""
    party_col = bar_party_color_column(df)
    if not party_col:
        return
    order = ("Democrat", "Mixed", "Republican", "Independent", "Tied")
    present = {
        str(v).strip()
        for v in df[party_col].dropna().unique()
        if party_color_for_label(v)
    }
    labels = [p for p in order if p in present] + sorted(present - set(order))
    if not labels:
        return
    badges: list[str] = []
    for label in labels:
        hex_c = party_color_for_label(label) or "#d1d5db"
        badges.append(
            f'<span style="display:inline-flex;align-items:center;margin-right:0.75rem;">'
            f'<span style="background:{hex_c}55;border:1px solid {hex_c};'
            f'border-radius:4px;padding:2px 10px;font-size:0.85rem;">{label}</span></span>'
        )
    st.markdown("**Party Control row colors:** " + "".join(badges), unsafe_allow_html=True)


# Long narrative cells slow the grid; hide by default (toggle in Full table tab).
FULL_TABLE_NARRATIVE_COLUMNS: frozenset[str] = frozenset(
    {
        "Sick Leave Policy",
        "Sick Leave Paid Hours Detail",
        "Parental Leave Policy",
        "Parental Leave Program Detail",
        "Paid Vacation Policy",
        "Paid Vacation Program Detail",
    }
)


@st.cache_data(show_spinner=False)
def prepare_full_table_display_cached(
    csv_mtime: float,
    n_rows: int,
    column_key: tuple[str, ...],
) -> pd.DataFrame:
    """Cached numeric parsing for the Full table (keyed by file mtime + shape; filter applied in UI)."""
    df = load(csv_mtime)
    show = df
    hide_cols = [
        c
        for c in show.columns
        if c.startswith("_")
        or c
        in (
            *DUPLICATE_COLUMNS_TO_HIDE,
            *TABLE_METADATA_COLUMNS_TO_HIDE,
            *TABLE_DISPLAY_DROP_COLUMNS,
        )
    ]
    if hide_cols:
        show = show.drop(columns=hide_cols)
    if not all(c in show.columns for c in FULL_TABLE_POLICY_AFTER_MEDICAID):
        from ensure_policy_columns import augment_policy_columns_dataframe

        show = augment_policy_columns_dataframe(show)
    show = show[order_full_table_columns(list(show.columns))]
    return prepare_full_table_display(show)


def prepare_full_table_display(df: pd.DataFrame) -> pd.DataFrame:
    """Parse numeric sheet columns so Streamlit can apply $, %, and comma formats."""
    out = df.copy()
    for col in out.columns:
        if col in (
            TABLE_FORMAT_DOLLAR
            | TABLE_FORMAT_PERCENT
            | TABLE_FORMAT_GINI
            | TABLE_FORMAT_INTEGER
            | TABLE_FORMAT_DECIMAL1
            | TABLE_FORMAT_MIN_WAGE
            | TABLE_FORMAT_RATE_PCT
        ):
            out[col] = to_float_series(out[col])
    return out


def number_column_format(col: str) -> str | None:
    if col in TABLE_FORMAT_DOLLAR:
        return "dollar"
    if col in TABLE_FORMAT_PERCENT:
        return "%.2f%%"
    if col in TABLE_FORMAT_GINI:
        return "%.4f"
    if col in TABLE_FORMAT_INTEGER:
        return "localized"
    if col in TABLE_FORMAT_DECIMAL1:
        return "%.1f"
    if col in TABLE_FORMAT_MIN_WAGE:
        return "$%.2f"
    if col in TABLE_FORMAT_RATE_PCT:
        return "%.2f%%"
    return None


def _display_text(value: object) -> str:
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return "—"
    s = str(value).strip()
    return s if s and s.lower() != "nan" else "—"


def metric_display_format_kind(metric_col: str, sheet_col: str | None = None) -> str | None:
    """Format kind for chart hover / colorbar (metric_col is usually an internal `_` name)."""
    sheet = sheet_col or INTERNAL_TO_SHEET.get(metric_col, metric_col)
    if metric_col == "_incarceration_pct" or sheet in TABLE_FORMAT_RATE_PCT:
        return "rate_pct"
    fmt = number_column_format(sheet)
    if fmt == "dollar":
        return "dollar"
    if fmt == "%.2f%%":
        return "percent"
    if fmt == "%.4f":
        return "gini"
    if fmt == "localized":
        return "integer"
    if metric_col == "_min_wage_hr" or sheet in TABLE_FORMAT_MIN_WAGE:
        return "min_wage"
    if metric_col in ("_le", "_le_m", "_le_f"):
        return "decimal1"
    if metric_col in ("_violent_per_100k", "_md_per_100k", "_median_aqi"):
        return "decimal"
    if metric_col == "_sick_required_hours":
        return "integer"
    return None


def format_metric_display(
    metric_col: str,
    value: object,
    *,
    sheet_col: str | None = None,
    sheet_value: object | None = None,
) -> str:
    """Human-readable value matching Full table formats ($, %, Gini decimal, commas)."""
    sheet_col = sheet_col or INTERNAL_TO_SHEET.get(metric_col, metric_col)

    if metric_col == "_medicaid_n":
        return _display_text(sheet_value if sheet_value is not None else value)
    if metric_col == "_sick_ordinal":
        return _display_text(sheet_value if sheet_value is not None else value)

    if number_column_format(sheet_col) is None and sheet_value is not None:
        return _display_text(sheet_value)

    try:
        v = float(value)
    except (TypeError, ValueError):
        return "—"
    if np.isnan(v):
        return "—"
    kind = metric_display_format_kind(metric_col, sheet_col)
    if kind == "dollar":
        return f"${v:,.0f}"
    if kind in ("percent", "rate_pct"):
        return f"{v:.2f}%"
    if kind == "gini":
        return f"{v:.4f}"
    if kind == "integer":
        return f"{v:,.0f}"
    if kind == "decimal1":
        return f"{v:.1f}"
    if kind == "decimal":
        return f"{v:,.4g}"
    return f"{v:,.4g}"


def plotly_tickformat(metric_col: str, sheet_col: str | None = None) -> str | None:
    """Plotly d3 number format (values are already in display units, not ratios)."""
    return {
        "dollar": ",.0f",
        "percent": ".2f",
        "gini": ".4f",
        "integer": ",.0f",
        "decimal1": ".1f",
        "decimal": ",.4g",
        "rate_pct": ".2f",
        "min_wage": ".2f",
    }.get(metric_display_format_kind(metric_col, sheet_col) or "")


def plotly_axis_format_kwargs(metric_col: str, sheet_col: str | None = None) -> dict:
    """Axis/colorbar kwargs aligned with Full table NumberColumn formats."""
    kind = metric_display_format_kind(metric_col, sheet_col)
    tick = plotly_tickformat(metric_col, sheet_col)
    if not kind and not tick:
        return {}
    kwargs: dict = {}
    if tick:
        kwargs["tickformat"] = tick
    if kind in ("percent", "rate_pct"):
        kwargs["ticksuffix"] = "%"
    if kind in ("dollar", "min_wage"):
        kwargs["tickprefix"] = "$"
    return kwargs


# Map metric → (internal count column, sheet column, hover label)
MAP_METRIC_COUNT_HOVER: dict[str, tuple[str, str, str]] = {
    "_incarceration_pct": ("_incarcerated_total", "Incarcerated Total", "Incarcerated total"),
    "_poverty_pct": ("_poverty_count", "Number in Poverty", "Number in poverty"),
}


def _map_hover_body_row(
    row: pd.Series,
    metric_col: str,
    metric_label: str,
    sheet_col: str | None,
) -> str:
    """Single HTML hover block (Plotly choropleth renders one customdata field reliably)."""
    sheet_val = row[sheet_col] if sheet_col and sheet_col in row.index else None
    lines = [
        f"{metric_label}: {format_metric_display(metric_col, row[metric_col], sheet_col=sheet_col, sheet_value=sheet_val)}",
    ]
    count_spec = MAP_METRIC_COUNT_HOVER.get(metric_col)
    if count_spec:
        internal, sheet_name, count_label = count_spec
        count_val = row[internal] if internal in row.index else row.get(sheet_name)
        if count_val is not None and not (isinstance(count_val, float) and np.isnan(count_val)):
            lines.append(
                f"{count_label}: {format_metric_display(internal, count_val, sheet_col=sheet_name)}"
            )
    if "Party Control" in row.index:
        party = row["Party Control"]
        if party is not None and not (isinstance(party, float) and np.isnan(party)):
            p = str(party).strip()
            if p and p.lower() != "nan":
                lines.append(f"Party control: {p}")
    return "<br>".join(lines)


def map_hover_sheet_column(metric_col: str, columns) -> str | None:
    """Sheet column whose Full table display should appear in the US map state tooltip."""
    if metric_col == "_medicaid_n":
        return MEDICAID_COLUMN if MEDICAID_COLUMN in columns else None
    if metric_col == "_sick_ordinal":
        for col in ("Sick Leave Mandate (paid)", "Sick Leave Policy"):
            if col in columns:
                return col
        return None
    return sheet_column_for_internal(metric_col, columns)


def apply_plotly_axis_formats(
    fig: go.Figure,
    *,
    x_metric: str | None = None,
    y_metric: str | None = None,
) -> None:
    """Set axis tick formats to match Full table NumberColumn rules."""
    if x_metric:
        kw = plotly_axis_format_kwargs(x_metric)
        if kw:
            fig.update_xaxes(**kw)
    if y_metric:
        kw = plotly_axis_format_kwargs(y_metric)
        if kw:
            fig.update_yaxes(**kw)


def trend_output_to_internal(col: str) -> str | None:
    """Map Trends median_* column name back to an internal `_` metric."""
    for internal, out_col, _year in PANEL_TREND_SPECS:
        if col == out_col:
            return internal
    return None


def us_map_choropleth(
    data: pd.DataFrame,
    metric_col: str,
    metric_label: str,
    *,
    color_continuous_scale: str,
) -> go.Figure:
    """US state choropleth with table-aligned hover labels and colorbar ticks."""
    plot_df = data.dropna(subset=["STUSPS", metric_col]).copy()
    sheet_col = map_hover_sheet_column(metric_col, plot_df.columns)

    plot_df["_map_hover_html"] = plot_df.apply(
        lambda row: _map_hover_body_row(row, metric_col, metric_label, sheet_col),
        axis=1,
    )
    custom_data = ["_map_hover_html"]
    hover_lines = [f"<b>%{{hovertext}}</b>", "%{customdata[0]}"]
    fig = px.choropleth(
        plot_df,
        locations="STUSPS",
        locationmode="USA-states",
        color=metric_col,
        scope="usa",
        color_continuous_scale=color_continuous_scale,
        hover_name="state_name",
        custom_data=custom_data,
        labels={metric_col: metric_label},
    )
    fig.update_layout(title=dict(text=""))
    fig.update_traces(
        hovertemplate="<br>".join(hover_lines) + "<extra></extra>",
    )
    party_col = bar_party_color_column(plot_df)
    fig.update_traces(marker_line_width=0, marker_line_color="rgba(0,0,0,0)")
    if party_col and party_col in plot_df.columns:
        party_by_stusps = {
            str(row["STUSPS"]): str(row[party_col]).strip()
            for _, row in plot_df.iterrows()
            if pd.notna(row.get("STUSPS")) and pd.notna(row.get(party_col))
        }
        add_split_party_borders(
            fig,
            party_by_stusps,
            party_color_for_label,
            name_to_stusps=NAME_TO_STUSPS,
        )
    else:
        fig.update_traces(marker_line_width=0.5, marker_line_color="#9ca3af")
    _finalize_us_map_figure(fig, metric_label, metric_col=metric_col, sheet_col=sheet_col)
    return fig


def to_float_series(s: pd.Series) -> pd.Series:
    out = []
    for v in s:
        v = str(v).strip().strip('"')
        if v in ("", "nan", "#DIV/0!", "#VALUE!", "N/A"):
            out.append(float("nan"))
            continue
        v = re.sub(r"[%$,]", "", v)
        try:
            out.append(float(v))
        except ValueError:
            out.append(float("nan"))
    return pd.Series(out, index=s.index)


def sick_leave_ordinal(
    mandate: str = "",
    policy_text: str = "",
    max_hours: object = "",
) -> float:
    """0 = no paid mandate, 1 = partial/tiered, 2 = statewide paid (see Sick Leave Mandate column)."""
    m = str(mandate).strip().upper()
    if m == "N":
        return 0.0
    if m == "PARTIAL":
        return 1.0
    if m == "Y":
        try:
            h = float(max_hours)
            if h >= 48:
                return 2.0
        except (TypeError, ValueError):
            pass
        return 2.0
    t = str(policy_text).lower()
    if "does not require paid sick leave" in t or (
        "does not require" in t and "sick" in t
    ):
        return 0.0
    if any(x in t for x in ("earn one hour", "entitled", "required to provide", "must provide")):
        return 2.0
    return 1.0


def medicaid_numeric(s: str) -> float:
    v = str(s).strip().upper()
    if v == "Y":
        return 1.0
    if v == "N":
        return 0.0
    return float("nan")


def parental_mandate_numeric(s: str) -> float:
    """Paid parental leave mandate: 2 = Y, 1 = Partial, 0 = N."""
    v = str(s).strip().upper()
    if v == "Y":
        return 2.0
    if v in ("PARTIAL", "P"):
        return 1.0
    if v == "N":
        return 0.0
    return float("nan")


# Democrat / Republican / Mixed — pastel palette, consistent across party-colored charts
PARTY_COLOR_BY_LABEL: dict[str, str] = {
    "Democrat": "#87bef4",
    "Democrats": "#87bef4",
    "Republican": "#f5a8a8",
    "Republicans": "#f5a8a8",
    "Mixed": "#d4b5f7",
    "Independent": "#d1d5db",
    "Tied": "#e8e0c8",
}
PARTY_COLOR_COLUMNS = frozenset({"Party Control", "Party"})


def party_color_kwargs(color_column: str | None) -> dict:
    if color_column in PARTY_COLOR_COLUMNS:
        return {"color_discrete_map": PARTY_COLOR_BY_LABEL}
    return {}


def bar_party_color_column(df: pd.DataFrame) -> str | None:
    if "Party Control" in df.columns:
        return "Party Control"
    if "Party" in df.columns:
        return "Party"
    return None


def party_color_for_label(label: object) -> str | None:
    if label is None or (isinstance(label, float) and np.isnan(label)):
        return None
    return PARTY_COLOR_BY_LABEL.get(str(label).strip())


def party_marker_colors(series: pd.Series) -> list[str]:
    return [party_color_for_label(v) or "#d1d5db" for v in series]


def _add_party_legend(fig: go.Figure, present: pd.Series, *, for_geo: bool = False) -> None:
    labels = present.astype(str).str.strip()
    for party_label in ("Democrat", "Mixed", "Republican"):
        if party_label not in PARTY_COLOR_BY_LABEL or not (labels == party_label).any():
            continue
        marker = dict(size=10, color=PARTY_COLOR_BY_LABEL[party_label])
        if for_geo:
            fig.add_trace(
                go.Scattergeo(
                    lon=[None],
                    lat=[None],
                    mode="markers",
                    marker=marker,
                    name=party_label,
                    legendgroup="party",
                    showlegend=True,
                )
            )
        else:
            fig.add_trace(
                go.Scatter(
                    x=[None],
                    y=[None],
                    mode="markers",
                    marker=marker,
                    name=party_label,
                    legendgroup="party",
                    showlegend=True,
                )
            )
    if not for_geo:
        fig.update_layout(legend=dict(title_text="Party control"))


# US map figure size (wide aspect fits Albers USA; scales with container width).
US_MAP_FIG_WIDTH = 1000
US_MAP_FIG_HEIGHT = 560
# Geo uses most of the frame; thin strip on the right for the colorbar.
MAP_GEO_X_START = 0.0
MAP_GEO_X_END = 0.9
MAP_GEO_Y_START = 0.01
MAP_GEO_Y_END = 0.99
MAP_GEO_X = (MAP_GEO_X_START, MAP_GEO_X_END)
MAP_GEO_Y = (MAP_GEO_Y_START, MAP_GEO_Y_END)
MAP_PROJECTION_SCALE = 1.08
MAP_COLORBAR_X = 0.91
MAP_COLORBAR_FONT = dict(size=12, color="#ffffff")
# Fallback when Streamlit theme options are unavailable (default dark app background).
STREAMLIT_DEFAULT_BG = "#0e1117"


def _map_background_color() -> str:
    """Plot background aligned with Streamlit main content area."""
    for key in ("theme.backgroundColor", "theme.secondaryBackgroundColor"):
        try:
            bg = st.get_option(key)
            if isinstance(bg, str) and bg.startswith("#") and len(bg) >= 4:
                return bg
        except Exception:
            pass
    return STREAMLIT_DEFAULT_BG


def _map_party_key_row() -> None:
    """Party-control key below the map title (Streamlit — avoids Plotly geo legend quirks)."""
    chips = []
    for label in ("Democrat", "Mixed", "Republican"):
        color = PARTY_COLOR_BY_LABEL.get(label, "#d1d5db")
        chips.append(
            '<span style="display:inline-block;margin-right:1.25rem;font-size:0.9rem;">'
            f'<span style="display:inline-block;width:10px;height:10px;border-radius:50%;'
            f"background:{color};margin-right:6px;vertical-align:middle;\"></span>"
            f'<span style="vertical-align:middle;">{label}</span></span>'
        )
    st.markdown(
        '<p style="margin:0.15rem 0 0.65rem 0;">'
        '<span style="font-size:0.85rem;opacity:0.85;">Party control (borders):</span> '
        + "".join(chips)
        + "</p>",
        unsafe_allow_html=True,
    )


def _finalize_us_map_figure(
    fig: go.Figure,
    metric_label: str,
    *,
    metric_col: str | None = None,
    sheet_col: str | None = None,
) -> None:
    """Fixed aspect geo map; readable colorbar aligned to the geo panel."""
    map_bg = _map_background_color()
    fig.update_layout(
        width=US_MAP_FIG_WIDTH,
        height=US_MAP_FIG_HEIGHT,
        autosize=False,
        xaxis=dict(visible=False, showgrid=False, zeroline=False, fixedrange=True),
        yaxis=dict(visible=False, showgrid=False, zeroline=False, fixedrange=True),
        margin=dict(l=4, r=36, t=4, b=4),
        paper_bgcolor=map_bg,
        plot_bgcolor=map_bg,
    )
    geo_y_len = MAP_GEO_Y[1] - MAP_GEO_Y[0]
    geo_y_mid = (MAP_GEO_Y[0] + MAP_GEO_Y[1]) / 2
    fig.update_geos(
        domain=dict(x=[MAP_GEO_X_START, MAP_GEO_X_END], y=[MAP_GEO_Y_START, MAP_GEO_Y_END]),
        bgcolor=map_bg,
        lakecolor=map_bg,
        landcolor=map_bg,
        showland=True,
        projection=dict(type="albers usa", scale=MAP_PROJECTION_SCALE),
        coastlinewidth=0.5,
        coastlinecolor="#6b7280",
    )
    colorbar = dict(
        title=dict(
            text=metric_label,
            side="right",
            font=MAP_COLORBAR_FONT,
        ),
        tickfont=MAP_COLORBAR_FONT,
        x=MAP_COLORBAR_X,
        xanchor="left",
        len=geo_y_len,
        y=geo_y_mid,
        yanchor="middle",
        ypad=0,
        thickness=16,
        outlinewidth=0,
        bgcolor=map_bg,
    )
    fig.update_coloraxes(colorbar=colorbar)
    if metric_col:
        kw = plotly_axis_format_kwargs(metric_col, sheet_col)
        if kw:
            fig.update_coloraxes(
                colorbar_tickformat=kw.get("tickformat"),
                colorbar_tickprefix=kw.get("tickprefix"),
                colorbar_ticksuffix=kw.get("ticksuffix"),
            )


def party_scatter_figure(
    data: pd.DataFrame,
    x_col: str,
    x_label: str,
    y_col: str,
    y_label: str,
    *,
    title: str | None = None,
    party_col: str | None = None,
) -> go.Figure:
    """Scatter with per-point party pastels (same palette as rank bars)."""
    party_col = party_col or bar_party_color_column(data)
    plot_title = title if title is not None else f"{x_label} vs {y_label}"
    labels = {x_col: x_label, y_col: y_label}
    plot_df = data.dropna(subset=[x_col, y_col]).copy()
    plot_df["_x_fmt"] = plot_df[x_col].map(lambda v: format_metric_display(x_col, v))
    plot_df["_y_fmt"] = plot_df[y_col].map(lambda v: format_metric_display(y_col, v))
    fig = px.scatter(
        plot_df,
        x=x_col,
        y=y_col,
        hover_name="state_name",
        custom_data=["_x_fmt", "_y_fmt"],
        title=plot_title,
        labels=labels,
    )
    fig.update_traces(
        hovertemplate=(
            f"<b>%{{hovertext}}</b><br>{x_label}: %{{customdata[0]}}<br>"
            f"{y_label}: %{{customdata[1]}}<extra></extra>"
        ),
    )
    apply_plotly_axis_formats(fig, x_metric=x_col, y_metric=y_col)
    if party_col and party_col in plot_df.columns:
        fig.update_traces(
            marker=dict(
                color=party_marker_colors(plot_df[party_col]),
                size=10,
                line=dict(width=0.75, color="rgba(255,255,255,0.85)"),
            ),
            showlegend=False,
        )
        _add_party_legend(fig, plot_df[party_col])
    return fig


def _medicaid_box_categories(data: pd.DataFrame, medicaid_col: str) -> list[str]:
    preferred = ("N", "Y")
    present = set(data[medicaid_col].dropna().astype(str).str.strip())
    ordered = [m for m in preferred if m in present]
    ordered.extend(sorted(present - set(ordered)))
    return ordered


def policy_outcome_box_figure(
    data: pd.DataFrame,
    y_col: str,
    y_label: str,
    *,
    medicaid_col: str = "Medicaid expansion adopted (Y/N)",
) -> go.Figure:
    """Medicaid box plot (native categorical x) + jittered party-colored state dots."""
    party_col = bar_party_color_column(data)
    med_categories = _medicaid_box_categories(data, medicaid_col)
    plot_df = data.dropna(subset=[y_col]).copy()
    plot_df["_y_fmt"] = plot_df[y_col].map(lambda v: format_metric_display(y_col, v))
    fig = px.box(
        plot_df,
        x=medicaid_col,
        y=y_col,
        color=medicaid_col,
        points=False,
        hover_name="state_name",
        custom_data=["_y_fmt"],
        title=f"{y_label} by Medicaid expansion status",
        category_orders={medicaid_col: med_categories},
    )
    fig.update_traces(
        hovertemplate=(
            f"<b>%{{hovertext}}</b><br>{y_label}: %{{customdata[0]}}<extra></extra>"
        ),
    )
    apply_plotly_axis_formats(fig, y_metric=y_col)
    if party_col and party_col in plot_df.columns and "state_name" in plot_df.columns:
        for party_label in ("Democrat", "Mixed", "Republican"):
            party_rows = plot_df[plot_df[party_col].astype(str).str.strip() == party_label]
            if party_rows.empty:
                continue
            color = party_color_for_label(party_label) or "#d1d5db"
            hovertext = [
                f"<b>{sn}</b><br>{y_label}: {format_metric_display(y_col, yv)}"
                for sn, yv in zip(party_rows["state_name"], party_rows[y_col])
            ]
            fig.add_trace(
                go.Box(
                    y=party_rows[y_col],
                    x=party_rows[medicaid_col].astype(str),
                    name=party_label,
                    legendgroup="party",
                    legendgrouptitle_text="Party control",
                    boxpoints="all",
                    fillcolor="rgba(0,0,0,0)",
                    line=dict(width=0, color="rgba(0,0,0,0)"),
                    whiskerwidth=0,
                    boxmean=False,
                    marker=dict(
                        color=color,
                        size=8,
                        line=dict(width=0.75, color="rgba(255,255,255,0.85)"),
                    ),
                    hovertext=hovertext,
                    hoverinfo="text",
                    showlegend=True,
                )
            )
    return fig


def rank_state_bar_figure(
    data: pd.DataFrame,
    metric_col: str,
    title: str,
    party_col: str | None,
) -> go.Figure:
    """Horizontal rank bars (single trace, no legend) with per-bar party colors."""
    plot_df = data.dropna(subset=[metric_col]).copy()
    sheet_col = map_hover_sheet_column(metric_col, plot_df.columns)

    def _value_fmt_row(row: pd.Series) -> str:
        sheet_val = row[sheet_col] if sheet_col and sheet_col in row.index else None
        return format_metric_display(
            metric_col,
            row[metric_col],
            sheet_col=sheet_col,
            sheet_value=sheet_val,
        )

    plot_df["_value_fmt"] = plot_df.apply(_value_fmt_row, axis=1)
    fig = px.bar(
        plot_df,
        x=metric_col,
        y="state_name",
        orientation="h",
        custom_data=["_value_fmt"],
        title=title,
    )
    fig.update_traces(
        hovertemplate=f"<b>%{{y}}</b><br>{title}: %{{customdata[0]}}<extra></extra>",
    )
    apply_plotly_axis_formats(fig, x_metric=metric_col)
    if party_col and party_col in plot_df.columns:
        colors = party_marker_colors(plot_df[party_col])
        for trace in fig.data:
            if getattr(trace, "type", None) == "bar":
                trace.marker.color = colors
    return fig


# Median-across-states series for Trends tab; `data_year` matches year in Full table column labels.
PANEL_TREND_SPECS: list[tuple[str, str, str]] = [
    ("_median_income", "median_median_income", ACS_YEAR),
    ("_poverty_pct", "median_poverty_rate_pct", ACS_YEAR),
    ("_uninsured_pct", "median_uninsured_rate_pct", ACS_YEAR),
    ("_child_pov_pct", "median_child_poverty_rate_pct", ACS_YEAR),
    ("_rent30", "median_rent_burden_30_pct", ACS_YEAR),
    ("_rent50", "median_rent_burden_50_pct", ACS_YEAR),
    ("_snap", "median_snap_household_rate_pct", ACS_YEAR),
    ("_broadband", "median_broadband_household_rate_pct", ACS_YEAR),
    ("_no_internet", "median_no_internet_household_rate_pct", ACS_YEAR),
    ("_gini", "median_gini_index", ACS_YEAR),
    ("_gdp_millions", "median_state_gdp_millions", GDP_YEAR),
    ("_gdp_per_capita", "median_state_gdp_per_capita", GDP_YEAR),
    ("_le", "median_life_expectancy", LE_YEAR),
    ("_violent_per_100k", "median_violent_crime_per_100k", UCR_YEAR),
]


def build_national_trends_from_panel(df: pd.DataFrame) -> pd.DataFrame:
    """One row per data-year label; medians of the same metrics as the Full table / charts."""
    n = len(df)
    by_year: dict[str, dict[str, object]] = {}
    for internal, out_col, year in PANEL_TREND_SPECS:
        if internal not in df.columns:
            continue
        med = df[internal].median()
        if pd.isna(med):
            continue
        if year not in by_year:
            by_year[year] = {
                "year": int(year),
                "source": "state_panel_median",
                "note": (
                    f"Median across {n} states in the current filtered panel from "
                    f"{ENRICHED_DATA_FILE} (same rows as Full table)."
                ),
            }
        by_year[year][out_col] = float(med)
    if not by_year:
        return pd.DataFrame(columns=["year", "source", "note"])
    return pd.DataFrame([by_year[y] for y in sorted(by_year, key=lambda x: int(x))])


def merge_national_timeseries(panel_ts: pd.DataFrame) -> pd.DataFrame:
    """Live panel rows override file rows for the same year; file keeps older years only."""
    if panel_ts.empty:
        if NATIONAL_TS_PATH.exists():
            return pd.read_csv(NATIONAL_TS_PATH)
        return panel_ts
    if not NATIONAL_TS_PATH.exists():
        return panel_ts
    file_ts = pd.read_csv(NATIONAL_TS_PATH)
    if file_ts.empty or "year" not in file_ts.columns:
        return panel_ts
    panel_years = set(panel_ts["year"].astype(int))
    hist = file_ts[~file_ts["year"].astype(int).isin(panel_years)].copy()
    if hist.empty:
        return panel_ts.sort_values("year")
    return pd.concat([hist, panel_ts], ignore_index=True).sort_values("year")


def enriched_csv_mtime() -> float:
    """File mtime for cache busting (no refresh scripts on the hot path)."""
    return CSV_PATH.stat().st_mtime if CSV_PATH.is_file() else 0.0


@st.cache_resource
def ensure_policy_columns_once() -> bool:
    """Run refresh scripts once per server session if CSV policy columns are missing."""
    from ensure_policy_columns import ensure_policy_columns_on_csv

    return ensure_policy_columns_on_csv(CSV_PATH)


@st.cache_data
def load(csv_mtime: float = 0.0) -> pd.DataFrame:
    df = pd.read_csv(CSV_PATH)
    df = df.rename(columns=LEGACY_COLUMN_RENAMES)
    df["state_name"] = df["State"].map(norm_state)
    df["STUSPS"] = df["state_name"].map(STUSPS)

    for src, dst in SHEET_TO_INTERNAL:
        if src in df.columns:
            df[dst] = to_float_series(df[src])

    if "Sick Leave Mandate (paid)" in df.columns:
        df["_sick_ordinal"] = df.apply(
            lambda r: sick_leave_ordinal(
                r.get("Sick Leave Mandate (paid)", ""),
                r.get("Sick Leave Policy", ""),
                r.get("Sick Leave Required Paid Hours", ""),
            ),
            axis=1,
        )
    elif "Sick Leave Policy" in df.columns:
        df["_sick_ordinal"] = df["Sick Leave Policy"].map(
            lambda t: sick_leave_ordinal(policy_text=t)
        )
    if "Medicaid expansion adopted (Y/N)" in df.columns:
        df["_medicaid_n"] = df["Medicaid expansion adopted (Y/N)"].map(medicaid_numeric)
    if "Parental Leave Mandate (paid)" in df.columns:
        df["_parental_mandate_n"] = df["Parental Leave Mandate (paid)"].map(parental_mandate_numeric)
        if "_parental_paid_days" in df.columns:
            mandate_y = (
                df["Parental Leave Mandate (paid)"].astype(str).str.strip().str.upper() == "Y"
            )
            df["_parental_paid_days"] = df["_parental_paid_days"].where(mandate_y, 0.0).fillna(0.0)

    if (
        "_education_funding_per_capita" not in df.columns
        and "_education_funding_k" in df.columns
        and "_pop_under_25" in df.columns
    ):
        pop_u25 = pd.to_numeric(df["_pop_under_25"], errors="coerce")
        funding = pd.to_numeric(df["_education_funding_k"], errors="coerce")
        df["_education_funding_per_capita"] = (funding * 1_000.0 / pop_u25).where(pop_u25 > 0)

    if (
        "_pop_under_25" not in df.columns
        and POP_COLUMN in df.columns
        and POP_25_PLUS_COLUMN in df.columns
    ):
        total = to_float_series(df[POP_COLUMN])
        plus25 = to_float_series(df[POP_25_PLUS_COLUMN])
        df["_pop_under_25"] = (total - plus25).clip(lower=0)

    if not all(c in df.columns for c in FULL_TABLE_POLICY_AFTER_MEDICAID):
        from ensure_policy_columns import augment_policy_columns_dataframe

        df = augment_policy_columns_dataframe(df)
    return df


def correlation_matrices(
    df: pd.DataFrame, cols: list[str]
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Pairwise Pearson r, R² (= r² for simple linear association), and two-sided p-values."""
    n = len(cols)
    r_arr = np.eye(n, dtype=float)
    p_arr = np.zeros((n, n), dtype=float)
    for i, ci in enumerate(cols):
        for j, cj in enumerate(cols):
            if i >= j:
                continue
            sub = df[[ci, cj]].dropna()
            if len(sub) < 3:
                r_arr[i, j] = r_arr[j, i] = np.nan
                p_arr[i, j] = p_arr[j, i] = np.nan
            else:
                r, p = pearsonr(sub[ci].astype(float), sub[cj].astype(float))
                r_arr[i, j] = r_arr[j, i] = r
                p_arr[i, j] = p_arr[j, i] = p
    np.fill_diagonal(p_arr, np.nan)
    r_df = pd.DataFrame(r_arr, index=cols, columns=cols)
    p_df = pd.DataFrame(p_arr, index=cols, columns=cols)
    r2_df = r_df.pow(2)
    return r_df, r2_df, p_df


CORR_P_SIGNIFICANT = 0.05
CORR_P_STRONG_CAP = 1e-4


def correlation_significance_strength(p: float) -> float | None:
    """Map two-sided p to 0–1 for pairs with p < 0.05 (0 = weak, 1 = very strong)."""
    if not np.isfinite(p) or p >= CORR_P_SIGNIFICANT:
        return None
    lo = np.log10(CORR_P_SIGNIFICANT)
    hi = np.log10(CORR_P_STRONG_CAP)
    lp = np.log10(max(float(p), CORR_P_STRONG_CAP))
    return float(np.clip((lo - lp) / (lo - hi), 0.0, 1.0))


def correlation_significance_border(p: float) -> dict | None:
    """Border line style: yellow + thin (weak) → green + thick (strong)."""
    strength = correlation_significance_strength(p)
    if strength is None:
        return None
    # yellow rgb(255, 214, 51) → green rgb(34, 170, 76)
    r = int(255 + (34 - 255) * strength)
    g = int(214 + (170 - 214) * strength)
    b = int(51 + (76 - 51) * strength)
    width = 1.0 + strength * 3.5
    return dict(color=f"rgb({r}, {g}, {b})", width=width)


CORR_BORDER_HELP = (
    "Borders mark pairs with two-sided p < 0.05 (exploratory across many tests). "
    "Weaker significance (p near 0.05): **yellow**, **thinner** border. "
    "Stronger significance (smaller p): **greener**, **thicker** border. "
    "No border when p ≥ 0.05."
)


def correlation_cell_text(value: float, fmt: str) -> str:
    if not np.isfinite(value):
        return ""
    return f"{value:{fmt}}"


def build_correlation_significance_shapes(p_matrix: np.ndarray) -> list[dict]:
    """One rectangular border per significant cell (batched layout update)."""
    n = p_matrix.shape[0]
    shapes: list[dict] = []
    for i in range(n):
        for j in range(n):
            if i == j:
                continue
            border = correlation_significance_border(p_matrix[i, j])
            if not border:
                continue
            shapes.append(
                dict(
                    type="rect",
                    x0=j - 0.5,
                    x1=j + 0.5,
                    y0=i - 0.5,
                    y1=i + 0.5,
                    xref="x",
                    yref="y",
                    layer="above",
                    line=border,
                    fillcolor="rgba(0, 0, 0, 0)",
                )
            )
    return shapes


def add_correlation_significance_outlines(
    fig: go.Figure, p_matrix: np.ndarray, *, enabled: bool
) -> None:
    """Draw p-scaled green/yellow borders on statistically significant cells."""
    if not enabled:
        return
    shapes = build_correlation_significance_shapes(p_matrix)
    if shapes:
        fig.update_layout(shapes=shapes)


def metric_defs(df: pd.DataFrame) -> list[tuple[str, str]]:
    opts = [
        ("_median_income", "Median household income ($)"),
        ("_poverty_pct", "Poverty rate (%)"),
        ("_uninsured_pct", "Uninsured rate (ACS %)"),
        ("_child_pov_pct", "Child poverty (ACS %)"),
        ("_rent30", "Rent burden 30%+ (ACS %)"),
        ("_rent50", "Rent burden 50%+ (ACS %)"),
        ("_snap", "SNAP household rate (ACS %)"),
        ("_broadband", "Broadband (ACS % HH)"),
        ("_no_internet", "No internet (ACS % HH)"),
        ("_gini", f"Gini (ACS {ACS_YEAR} 5-year)"),
        ("_le", f"Life expectancy ({LE_YEAR})"),
        ("_le_m", f"Life expectancy male ({LE_YEAR})"),
        ("_le_f", f"Life expectancy female ({LE_YEAR})"),
        ("_md_per_100k", "MD per 100k People"),
        ("_violent_per_100k", f"Violent crime per 100k (UCR {UCR_VIOLENT_YEAR})"),
        ("_incarceration_pct", "Incarceration rate (2023, %)"),
        ("_median_aqi", "Median AQI"),
        ("_elec_price_cents", f"Residential electricity (EIA {EIA_ELECTRICITY_YEAR}, ¢/kWh)"),
        ("_elec_vs_us_pct", f"Electricity vs US avg (EIA {EIA_ELECTRICITY_YEAR}, %)"),
        ("_lead_lmi_burden_pct", f"LMI energy burden (LEAD {LEAD_ENERGY_BURDEN_YEAR}, %)"),
        ("_lead_lmi_burden_vs_us_pct", f"LMI burden vs US avg (LEAD {LEAD_ENERGY_BURDEN_YEAR}, %)"),
        ("_sick_ordinal", "Sick leave strength (0 weak – 2 stronger)"),
        ("_medicaid_n", "Medicaid expansion (1=Y 0=N)"),
        ("_parental_mandate_n", "Paid parental leave (mandate 0–2)"),
        ("_parental_paid_days", "Paid parental leave (days)"),
        ("_min_wage_hr", f"Minimum wage ({MIN_WAGE_YEAR} $/hr)"),
        ("_gdp_millions", f"State GDP ({GDP_YEAR}, millions $)"),
        ("_gdp_per_capita", f"State GDP per capita ({GDP_YEAR}, $)"),
        (
            "_education_funding_k",
            f"Education funding ({NCES_FISCAL_YEAR}, $ thousands)",
        ),
        (
            "_education_funding_per_capita",
            f"Education funding per capita ({NCES_FISCAL_YEAR}, $ / pop under 25)",
        ),
    ]
    return [(c, t) for c, t in opts if c in df.columns]


def cite_internal(key: str) -> str:
    return INTERNAL_METRIC_CITATIONS.get(
        key,
        "No dedicated citation string; see `DATA_QUALITY.md` and `governence_data_enriched_acs2022.csv`.",
    )


def cite_column(name: str) -> str:
    name = LEGACY_COLUMN_RENAMES.get(name, name)
    if name in DERIVED_COLUMN_CITATIONS:
        return DERIVED_COLUMN_CITATIONS[name]
    if name in SHEET_COLUMN_CITATIONS:
        return SHEET_COLUMN_CITATIONS[name]
    if name.startswith("_"):
        return cite_internal(name)
    return SPREADSHEET_BASE


def strip_markdown_for_tooltip(text: str) -> str:
    """Plain text for Streamlit column header help (no markdown rendering)."""
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    text = re.sub(r"`([^`]+)`", r"\1", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def column_metric_tooltip(col: str) -> str:
    """Plain-language metric definition for column header tooltips."""
    text = metric_definition_for_column(col)
    if not text:
        text = strip_markdown_for_tooltip(cite_column(col))
    max_len = 480
    if len(text) <= max_len:
        return text
    cut = text[: max_len - 1].rsplit(" ", 1)[0]
    return cut + "… (see Column-by-column citations expander)"


def streamlit_column_config(df: pd.DataFrame) -> dict:
    """Per-column header help (hover the ⓘ on each column name) and number formats."""
    cfg: dict = {}
    for col in df.columns:
        help_text = column_metric_tooltip(col)
        pinned = col in PINNED_TABLE_COLUMNS
        series = df[col]
        num_fmt = number_column_format(col)
        if num_fmt is not None and pd.api.types.is_numeric_dtype(series):
            cfg[col] = st.column_config.NumberColumn(
                col,
                help=help_text,
                pinned=pinned,
                format=num_fmt,
            )
        elif pd.api.types.is_numeric_dtype(series):
            cfg[col] = st.column_config.NumberColumn(col, help=help_text, pinned=pinned)
        else:
            cfg[col] = st.column_config.TextColumn(col, help=help_text, pinned=pinned)
    return cfg


def citations_table_for_df(df: pd.DataFrame) -> pd.DataFrame:
    rows = [{"Column": c, "Citation / source": cite_column(c)} for c in sorted(df.columns)]
    return pd.DataFrame(rows)


def column_source_filename(col: str) -> str:
    """Primary source data filename shown on Full table column header hover."""
    if col in UPSTREAM_DATA_FILE:
        return UPSTREAM_DATA_FILE[col]
    if col.startswith("_"):
        sheet_col = INTERNAL_TO_SHEET.get(col)
        if sheet_col:
            return column_source_filename(sheet_col)
        return ENRICHED_DATA_FILE
    if col in ("state_name", "STUSPS", "State"):
        return ENRICHED_DATA_FILE
    if col in SHEET_ONLY_COLUMNS:
        return SHEET_DATA_FILE
    return ENRICHED_DATA_FILE


def column_source_url(col: str) -> str:
    """User-facing page where this column’s data can be viewed (not API index pages)."""
    if col.startswith("_"):
        sheet_col = INTERNAL_TO_SHEET.get(col, col)
        return source_url_for_column(sheet_col)
    return source_url_for_column(col)


def column_source_link_label(url: str) -> str:
    return source_link_label(url)


def column_source_info(col: str) -> dict[str, str]:
    url = column_source_url(col)
    return {
        "url": url,
        "file": column_source_filename(col),
        "label": column_source_link_label(url),
        "metric": column_metric_tooltip(col),
    }


def inject_column_menu_sources(columns: list[str]) -> None:
    """Add metric help + source URL in Streamlit's column ⋮ menu."""
    sources = {col: column_source_info(col) for col in columns}
    payload_b64 = base64.b64encode(json.dumps(sources).encode("utf-8")).decode("ascii")
    components.html(
        """
<script>
(function () {
  const DOC = window.parent.document;
  const SOURCES = JSON.parse(atob("""
        + '"'
        + payload_b64
        + '"'
        + """));
  DOC.__govColMenuSources = SOURCES;

  function esc(s) {
    return String(s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/"/g, "&quot;");
  }

  function inject(menuRoot) {
    if (!menuRoot || menuRoot.querySelector("[data-gov-source]")) return;
    const copyBtn = menuRoot.querySelector('[aria-label="Copy column name"]');
    if (!copyBtn) return;
    const titleEl = copyBtn.parentElement && copyBtn.parentElement.firstElementChild;
    const colName = titleEl && titleEl.textContent ? titleEl.textContent.trim() : "";
    const info = DOC.__govColMenuSources[colName];
    if (!info) return;

    const block = DOC.createElement("div");
    block.setAttribute("data-gov-source", "1");
    block.style.cssText =
      "padding:8px 12px;border-bottom:1px solid rgba(128,128,128,0.35);" +
      "font-size:12px;line-height:1.4;";
    block.innerHTML =
      '<div style="margin-bottom:4px;opacity:0.7;font-size:11px;">Metric</div>' +
      '<div style="margin-bottom:8px;max-height:120px;overflow-y:auto;">' +
      esc(info.metric || "") + "</div>" +
      '<div style="margin-bottom:4px;opacity:0.7;font-size:11px;">Source</div>' +
      '<div><a href="' + encodeURI(info.url) + '" target="_blank" rel="noopener noreferrer">' +
      esc(info.label) + "</a></div>" +
      '<div style="margin-top:6px;opacity:0.75;font-size:11px;word-break:break-all;">' +
      esc(info.file) + "</div>";

    const headerRow = copyBtn.parentElement && copyBtn.parentElement.parentElement;
    if (headerRow && headerRow.parentElement) {
      headerRow.parentElement.insertBefore(block, headerRow.nextSibling);
    }
  }

  function scan() {
    DOC.querySelectorAll('[data-testid="stDataFrameColumnMenu"]').forEach(function (el) {
      const root = el.closest('[data-baseweb="popover"]') || el;
      inject(root);
    });
  }

  if (!DOC.__govColMenuHook) {
    DOC.__govColMenuHook = true;
    new MutationObserver(scan).observe(DOC.body, { childList: true, subtree: true });
  }
  scan();
})();
</script>
        """,
        height=0,
    )


@st.fragment
def render_full_table_tab(df: pd.DataFrame, csv_mtime: float) -> None:
    """Full table only reruns this block when its widgets change (faster tab switching)."""
    q = st.text_input("Filter state name contains", key="full_table_state_filter")
    col_opt1, col_opt2, col_opt3 = st.columns(3)
    with col_opt1:
        show_narrative = st.checkbox(
            "Show long policy text columns",
            value=False,
            help="Hides multi-sentence Sick/Parental/Vacation policy fields by default for faster loading.",
        )
    with col_opt2:
        color_by_party = st.checkbox(
            "Color rows by Party Control",
            value=True,
            help="Pastel row shading by Party Control (same colors as charts). Uncheck if the table feels slow.",
        )
    with col_opt3:
        column_menu_sources = st.checkbox(
            "Column ⋮ source links (JS)",
            value=False,
            help="Injects help into Streamlit column menus; can slow the browser on wide tables.",
        )

    with st.spinner("Building full table…"):
        show_base = prepare_full_table_display_cached(
            csv_mtime,
            len(df),
            tuple(df.columns),
        )
    show_display = show_base
    if q.strip() and "state_name" in show_base.columns:
        show_display = show_base[
            show_base["state_name"].str.contains(q.strip(), case=False, na=False)
        ]

    missing_policy = [c for c in FULL_TABLE_POLICY_AFTER_MEDICAID if c not in show_display.columns]
    if missing_policy:
        st.warning(
            "Missing policy columns — click **Reload enriched CSV** in the sidebar, or run: "
            "`python3 refresh_parental_leave.py && python3 refresh_paid_vacation.py && python3 refresh_bea_gdp.py`"
        )

    if not show_narrative:
        hide_narr = [c for c in FULL_TABLE_NARRATIVE_COLUMNS if c in show_display.columns]
        if hide_narr:
            show_display = show_display.drop(columns=hide_narr)

    st.caption(f"**{len(show_display)}** states · **{len(show_display.columns)}** columns")

    with st.expander("Automated refresh scripts (re-run `enrich_governance_csv.py`)", expanded=False):
        st.markdown(
            """
| Column group | Script | Source |
|--------------|--------|--------|
| ACS metrics | `enrich_governance_csv.py` | Census API |
| Violent crime | `refresh_violent_crime_ucr.py` | Wikipedia / FBI UCR |
| Incarceration | `refresh_vera_incarceration.py` | Vera CSV |
| Life expectancy | `refresh_life_expectancy.py` | Wikipedia |
| State GDP & GDP per capita | `refresh_bea_gdp.py` | BEA API (`BEA_API_KEY`) + ACS population |
| Governor & legislature | `refresh_politics_wiki.py` | Wikipedia |
| Physicians / 100k | `refresh_physicians_cdc.py` | CDC NCHS (2018 table) |
| Education funding | `refresh_education_nces.py` | NCES NPEFS (`NCES_FISCAL_YEAR`) |
| Education funding per capita | `refresh_education_per_capita.py` | NCES $ ÷ ACS population **under 25** |
| Population younger than 25 | `refresh_education_per_capita.py` | ACS **B01003** − **S1501** pop 25+ |
| Sick leave | `refresh_sick_leave.py` | CRS/NCSL-style summaries + mandate/accrual/hours columns |
| Parental leave | `refresh_parental_leave.py` | NCSL / BPC paid family leave summaries |
| Paid vacation | `refresh_paid_vacation.py` | IL / ME / NV paid leave-for-any-reason mandates |
| Minimum wage | `refresh_minimum_wage.py` | DOL / NCSL state minimum wage schedules |
| AQI columns | `refresh_epa_aqi.py` | EPA AirData (`EPA_AQI_YEAR`) |

`Medicaid expansion adopted (Y/N)` uses a KFF-style rule inside enrich (not hand-entered).
            """
        )
    with st.expander("Column guide — ACS & policy columns", expanded=False):
        st.markdown(
            f"""
**ACS columns** (before **Medicaid expansion adopted (Y/N)**) — uninsured, rent burden, child poverty, SNAP,
broadband, etc. from `enrich_governance_csv.py` (**{ACS_YEAR_LABEL} ACS 5-year**, period **{ACS_PERIOD}**).

**After Medicaid** — **State GDP per capita**, **parental leave** (mandate / days / wage %), and **paid vacation**
minimums from `refresh_bea_gdp.py`, `refresh_parental_leave.py`, `refresh_paid_vacation.py`, and
`refresh_minimum_wage.py`.

**In-place ACS updates** — median income, poverty, population, Gini, and S1501 education counts in the main columns.

**Education funding** — NCES NPEFS total revenue (`refresh_education_nces.py`). **Education funding per capita** divides that revenue by **population younger than 25** (ACS **B01003** total minus **S1501** population **25 years and over** — people age 25+ excluded). See `refresh_education_per_capita.py`.

**Full table** — columns starting with `_` (e.g. `_median_income`) are for charts only and are hidden here.

**State GDP & per capita** — `refresh_bea_gdp.py` reads **`BEA_API_KEY`** or **`BEA_API_key`** from `.env` / `BEA_API_key` file (uses **total** ACS population).
            """
        )
    st.caption(
        "Hover **ⓘ** on a column for definitions. **State** stays pinned when scrolling. "
        + (
            "Rows shaded by **Party Control** (🟦 Democrat · 🟥 Republican · 🟪 Mixed)."
            if color_by_party
            else "Enable **Color rows by Party Control** for pastel row shading."
        )
    )
    if column_menu_sources:
        inject_column_menu_sources(list(show_display.columns))

    if color_by_party:
        render_party_control_color_legend(show_display)

    table_data = style_full_table_by_party(show_display) if color_by_party else show_display
    st.dataframe(
        table_data,
        width="stretch",
        height=520,
        hide_index=True,
        column_config=streamlit_column_config(show_display),
    )
    with st.expander("Column-by-column citations", expanded=False):
        st.dataframe(citations_table_for_df(show_display), width="stretch", height=360)


def main() -> None:
    st.set_page_config(page_title="Governance dashboard", layout="wide", initial_sidebar_state="expanded")
    st.title("Governance dashboard")
    st.caption(
        "Reasonable Future · state outcomes + ACS enrichment · filters in sidebar · **Every tab includes source notes** "
        "(expanders and the **About** bibliography)."
    )

    if not CSV_PATH.exists():
        st.error(f"Missing CSV: {CSV_PATH}")
        st.stop()

    if st.sidebar.button("Reload enriched CSV", help="Refresh policy columns and clear cached data"):
        load.clear()
        prepare_full_table_display_cached.clear()
        ensure_policy_columns_once.clear()
        from ensure_policy_columns import ensure_policy_columns_on_csv

        ensure_policy_columns_on_csv(CSV_PATH)
        st.rerun()

    ensure_policy_columns_once()
    csv_mtime = enriched_csv_mtime()
    df_full = load(csv_mtime)
    st.session_state.setdefault("f_party", sorted(df_full["Party Control"].dropna().unique().tolist()) if "Party Control" in df_full.columns else [])
    st.session_state.setdefault("f_mcd", ["Y", "N"])

    with st.sidebar:
        st.header("Filters")
        if "Party Control" in df_full.columns:
            parties = sorted(df_full["Party Control"].dropna().unique().tolist())
            st.session_state["f_party"] = st.multiselect("Party control", parties, default=parties)
        if "Medicaid expansion adopted (Y/N)" in df_full.columns:
            st.session_state["f_mcd"] = st.multiselect(
                "Medicaid expansion",
                ["Y", "N"],
                default=["Y", "N"],
            )
        st.divider()
        with st.expander("Data sources (quick reference)", expanded=False):
            st.markdown(
                "- **State panel:** `governence_data_enriched_acs2022.csv` (sheet + enrichment).\n"
                "- **ACS metrics:** " + ACS_CITATION + "\n"
                "- **Medicaid flag:** " + KFF_MEDICAID_CITATION + "\n"
                "- **Violent crime (UCR):** " + UCR_VIOLENT_CITATION + "\n"
                "- **Incarceration:** Vera — `refresh_vera_incarceration.py` (" + LINK_VERA_IT + ").\n"
                "- **Life expectancy:** " + LINK_LE_WIKI + " (**" + LE_DATA_YEAR + "** column) — `refresh_life_expectancy.py`.\n"
                "- **State GDP & per capita:** BEA **" + GDP_YEAR + "** — `refresh_bea_gdp.py` (`BEA_API_KEY`) — " + LINK_BEA_API_SIGNUP + ".\n"
                "- **Governor & legislature:** Wikipedia — `refresh_politics_wiki.py`.\n"
                "- **Physicians / 100k:** CDC NCHS **2018** — `refresh_physicians_cdc.py`.\n"
                "- **Education funding:** NCES NPEFS fiscal **" + NCES_FISCAL_YEAR + "** — `refresh_education_nces.py`.\n"
                "- **Education funding per capita:** `refresh_education_per_capita.py` — denominator **population younger than 25** (ACS).\n"
                "- **Sick / parental / paid vacation / min wage:** `refresh_sick_leave.py`, `refresh_parental_leave.py`, "
                "`refresh_paid_vacation.py`, `refresh_minimum_wage.py` (**" + MIN_WAGE_YEAR + "**).\n"
                "- **AQI (EPA):** `refresh_epa_aqi.py` (AirData; year **" + EPA_AQI_YEAR + "**) — " + LINK_EPA_AQI_SUMMARY + ".\n"
                "- **National timeseries:** `us_national_timeseries.csv` (optional; not in a tab).\n"
                "- **Scripts table:** Full table → *Automated refresh scripts* expander.\n"
                "- **Quality / vintages:** `DATA_QUALITY.md`"
            )
        st.markdown("**Data quality:** `DATA_QUALITY.md`")

    df = df_full.copy()
    if "Party Control" in df.columns and st.session_state.get("f_party"):
        party_mask = df["Party Control"].isin(st.session_state["f_party"])
        party_mask = party_mask | df["Party Control"].isna()
        df = df[party_mask]
    if "Medicaid expansion adopted (Y/N)" in df.columns and st.session_state.get("f_mcd"):
        df = df[df["Medicaid expansion adopted (Y/N)"].isin(st.session_state["f_mcd"])]

    st.subheader(f"Showing {len(df)} / {len(df_full)} states")
    st.caption(
        "State tabs (US map through Policy vs outcomes, and Full table) use the same filtered rows from "
        f"`{ENRICHED_DATA_FILE}` — charts read numeric `_` columns parsed from those rows; Full table shows the "
        "CSV columns with $ / % / comma formatting. **About** is documentation only."
    )

    metric_options = metric_defs(df)

    tab_map, tab_rank, tab_scatter, tab_corr, tab_pol, tab_tbl, tab_ab = st.tabs(
        [
            "US map",
            "Rank states",
            "Compare metrics",
            "Correlation",
            "Policy vs outcomes",
            "Full table",
            "About",
        ]
    )

    with tab_map:
        col = st.selectbox("Metric (map)", metric_options, format_func=lambda x: x[1], key="mapm")
        good_higher = ("_sick_ordinal", "_medicaid_n", "_broadband", "_le", "_le_f", "_le_m", "_median_income")
        green_higher = (
            "_gdp_millions",
            "_gdp_per_capita",
            "_education_funding_k",
            "_education_funding_per_capita",
            "_pop_under_25",
            "_min_wage_hr",
            "_md_per_100k",
            "_parental_mandate_n",
            "_parental_paid_days",
        )
        if col[0] in good_higher:
            color_seq = "Viridis"
        elif col[0] in green_higher:
            color_seq = "RdYlGn"  # red = lower, green = higher
        else:
            color_seq = "RdYlGn_r"
        sub = df.dropna(subset=["STUSPS", col[0]])
        if len(sub) == 0:
            st.info("No numeric data for this metric with current filters.")
        else:
            st.subheader(f"{col[1]} by state")
            if bar_party_color_column(sub):
                _map_party_key_row()  # directly under title, above map
            fig = us_map_choropleth(
                sub,
                col[0],
                col[1],
                color_continuous_scale=color_seq,
            )
            st.plotly_chart(
                fig,
                use_container_width=True,
                theme=None,
                config={"displayModeBar": True, "responsive": False},
            )
        with st.expander(f"Source — {col[1]}", expanded=False):
            st.markdown(cite_internal(col[0]))
        st.caption(
            "Fill and hover values use the same $, %, comma, and decimal rules as the Full table."
        )

    with tab_rank:
        col = st.selectbox("Metric (bars)", metric_options, format_func=lambda x: x[1], key="barm")
        n = st.slider("Top / bottom N", 5, 25, 10)
        rank_vals = pd.to_numeric(df[col[0]], errors="coerce")
        if col[0] == "_parental_paid_days":
            rank_vals = rank_vals.fillna(0.0)
            s = df.assign(**{col[0]: rank_vals}).sort_values(col[0])
        else:
            s = df.loc[rank_vals.notna()].assign(**{col[0]: rank_vals}).sort_values(col[0])
        low, high = s.head(n), s.tail(n)
        c1, c2 = st.columns(2)
        party_col = bar_party_color_column(df)
        with c1:
            st.subheader(f"Lowest {n}")
            st.plotly_chart(
                rank_state_bar_figure(low, col[0], col[1], party_col),
                width="stretch",
            )
        with c2:
            st.subheader(f"Highest {n}")
            st.plotly_chart(
                rank_state_bar_figure(high, col[0], col[1], party_col),
                width="stretch",
            )
        with st.expander(f"Source — {col[1]}", expanded=False):
            st.markdown(cite_internal(col[0]))

    with tab_scatter:
        c1 = st.selectbox("X axis", metric_options, format_func=lambda x: x[1], key="sx")
        c2 = st.selectbox(
            "Y axis",
            metric_options,
            index=min(1, len(metric_options) - 1),
            format_func=lambda x: x[1],
            key="sy",
        )
        hue = bar_party_color_column(df)
        sub = df.dropna(subset=[c1[0], c2[0]])
        st.plotly_chart(
            party_scatter_figure(
                sub,
                c1[0],
                c1[1],
                c2[0],
                c2[1],
                title=f"{c1[1]} vs {c2[1]}",
                party_col=hue,
            ),
            width="stretch",
        )
        with st.expander("Sources — scatter axes", expanded=False):
            st.markdown("**X:** " + cite_internal(c1[0]) + "\n\n---\n\n**Y:** " + cite_internal(c2[0]))
        if hue:
            with st.expander(f"Source — {hue}", expanded=False):
                st.markdown(cite_column(hue))

    with tab_corr:
        st.markdown(
            "### Which metrics move together? (Pearson **r**, **R²**, **p**)\n"
            "State-level cross-section (**n = number of states after filters**). "
            "**R²** here is **r²** (share of variance explained by linear fit of one variable on the other, symmetric). "
            "**p** is two-sided for **H₀: ρ = 0**. Many tests run at once → treat **p** as exploratory unless you adjust for multiplicity.\n\n"
            + PEARSON_METHOD_CITATION
        )
        with st.expander("How to read r, R², and p", expanded=False):
            st.markdown(CORRELATION_STATS_GUIDE)
        corr_candidates = [
            "_median_income",
            "_poverty_pct",
            "_uninsured_pct",
            "_child_pov_pct",
            "_rent30",
            "_rent50",
            "_snap",
            "_broadband",
            "_no_internet",
            "_gini",
            "_le",
            "_md_per_100k",
            "_violent_per_100k",
            "_incarceration_pct",
            "_median_aqi",
            "_elec_price_cents",
            "_elec_vs_us_pct",
            "_lead_lmi_burden_pct",
            "_lead_lmi_burden_vs_us_pct",
            "_sick_ordinal",
            "_medicaid_n",
            "_parental_mandate_n",
            "_parental_paid_days",
            "_min_wage_hr",
            "_gdp_millions",
            "_gdp_per_capita",
            "_education_funding_k",
            "_education_funding_per_capita",
        ]
        corr_cols = [c for c in corr_candidates if c in df.columns]
        labels = {c: t for c, t in metric_defs(df)}
        short = []
        for c in corr_cols:
            lab = labels.get(c, c)
            if len(lab) > 28:
                lab = lab[:26] + "…"
            short.append(lab)
        if len(corr_cols) < 2:
            st.warning("Need at least two numeric columns for correlation.")
        else:
            r_df, r2_df, p_df = correlation_matrices(df, corr_cols)
            r_disp = r_df.copy()
            r2_disp = r2_df.copy()
            p_disp = p_df.copy()
            r_disp.index = r_disp.columns = short
            r2_disp.index = r2_disp.columns = short
            p_disp.index = p_disp.columns = short

            which = st.radio("Heatmap", ["Pearson r", "R² (r²)", "p-value"], horizontal=True, key="corrwhich")
            highlight_sig = st.checkbox(
                "Highlight significant pairs (p-based borders)",
                value=True,
                key="corr_highlight",
                help=CORR_BORDER_HELP,
            )
            if which == "Pearson r":
                z = r_disp
                zmin, zmax = -1.0, 1.0
                colorscale = "RdBu_r"
                fmt = ".2f"
            elif which == "R² (r²)":
                z = r2_disp
                zmin, zmax = 0.0, 1.0
                colorscale = "YlOrRd"
                fmt = ".2f"
            else:
                z = p_disp
                zmin, zmax = 0.0, 1.0
                colorscale = "Reds"
                fmt = ".3f"
            p_vals = p_disp.values
            cell_text = np.vectorize(lambda v: correlation_cell_text(v, fmt))(z.values)
            heatmap_kwargs: dict = dict(
                z=z.values,
                x=z.columns.tolist(),
                y=z.index.tolist(),
                zmin=zmin,
                zmax=zmax,
                colorscale=colorscale,
                text=cell_text,
                texttemplate="%{text}",
                hoverongaps=False,
            )
            if which in ("Pearson r", "R² (r²)"):
                p_hover = np.vectorize(
                    lambda v: f"{v:.3f}" if np.isfinite(v) else "n/a"
                )(p_disp.values)
                heatmap_kwargs["customdata"] = p_hover
                stat_label = "r" if which == "Pearson r" else "R²"
                heatmap_kwargs["hovertemplate"] = (
                    f"%{{y}}<br>%{{x}}<br>{stat_label} = %{{z:.2f}}<br>p = %{{customdata}}<extra></extra>"
                )
            fig = go.Figure(data=go.Heatmap(**heatmap_kwargs))
            add_correlation_significance_outlines(fig, p_vals, enabled=highlight_sig)
            fig.update_layout(
                title=which + " (states shown)",
                height=max(520, 40 * len(corr_cols)),
                xaxis_tickangle=-45,
                margin=dict(l=120, r=40, t=60, b=160),
            )
            st.plotly_chart(fig, width="stretch")
            with st.expander("Sources — variables in correlation matrix", expanded=False):
                seen: set[str] = set()
                blocks = []
                for c in corr_cols:
                    if c in seen:
                        continue
                    seen.add(c)
                    blocks.append(f"**{labels.get(c, c)}** — {cite_internal(c)}")
                st.markdown("\n\n---\n\n".join(blocks))

    with tab_pol:
        st.markdown(
            "**Policy vs outcomes** — compare distributions by Medicaid expansion (**Y/N** column merged from enrichment)."
        )
        with st.expander("Citation — Medicaid expansion (Y/N)", expanded=False):
            st.markdown(KFF_MEDICAID_CITATION)
        ycol = st.selectbox("Outcome metric", metric_options, format_func=lambda x: x[1], key="pol_y")
        if "Medicaid expansion adopted (Y/N)" not in df.columns or ycol[0] not in df.columns:
            st.warning("Need Medicaid column and outcome column.")
        else:
            sub = df.dropna(subset=[ycol[0]])
            st.plotly_chart(
                policy_outcome_box_figure(sub, ycol[0], ycol[1]),
                width="stretch",
            )
        with st.expander(f"Source — outcome: {ycol[1]}", expanded=False):
            st.markdown(cite_internal(ycol[0]))

        if "_sick_ordinal" in df.columns and "_uninsured_pct" in df.columns:
            st.markdown(
                "**Sick-leave strength (ordinal)** vs uninsured — heuristic from policy text; refine in CSV if needed."
            )
            sub2 = df.dropna(subset=["_sick_ordinal", "_uninsured_pct"])
            st.plotly_chart(
                party_scatter_figure(
                    sub2,
                    "_sick_ordinal",
                    "Sick leave ordinal",
                    "_uninsured_pct",
                    "Uninsured %",
                ),
                width="stretch",
            )
            with st.expander("Sources — sick leave plot", expanded=False):
                st.markdown(
                    "**Ordinal:** "
                    + cite_internal("_sick_ordinal")
                    + "\n\n---\n\n**Uninsured %:** "
                    + cite_internal("_uninsured_pct")
                )

    with tab_tbl:
        render_full_table_tab(df, csv_mtime)

    with tab_ab:
        st.markdown(
            """
### Which tabs use which data

| Tab | Data source |
|-----|-------------|
| US map, Rank states, Compare metrics, Correlation, Policy vs outcomes, Full table | Same filtered **`governence_data_enriched_acs2022.csv`** panel (`load()`); sidebar filters apply to all. Charts use numeric **`_`** columns parsed from the same rows; Full table shows CSV columns with formatting. |
| About | Documentation only (no dataset). |

### Bundles in this folder

| Artifact | Purpose |
|----------|---------|
| `governence_data_enriched_acs2022.csv` | State panel + ACS columns |
| `governence_data - Sheet1.csv` | Editable source (re-run `enrich_governance_csv.py` after edits) |
| `DATA_QUALITY.md` | Known fixes and validation backlog |
| `DATA_DICTIONARY_governance_enrichment.md` | Column definitions for ACS merge |
| `refresh_violent_crime_ucr.py` | FBI **UCR** violent-crime rates (Wikipedia CIUS table) + estimated counts |
| `refresh_vera_incarceration.py` | Vera **Incarceration Trends** state totals + rate, **2023** (% of residents) |
| `refresh_life_expectancy.py` | Wikipedia life-expectancy table (**2021** column → legacy `Life Expectancy 2019*` headers) |
| `refresh_bea_gdp.py` | **BEA** state GDP (needs `BEA_API_KEY`) |
| `refresh_epa_aqi.py` | EPA AQI — placeholder / documentation (no keyless feed) |
| `us_national_timeseries.csv` | Optional national median time series (not shown in a tab) |

### Bibliography / how to cite this dashboard

**American Community Survey (ACS)** — U.S. Census Bureau. *ACS 2024 5-year estimates* (2020–2024) via [Census API](https://api.census.gov/data/2024/acs/acs5.html). Detail tables **B27001**, **B25070**, **B22001**, **B28002**, **B17001**, **B19013**, **B01003**, **B19083** and subject table **S1501** (educational attainment) as implemented in `enrich_governance_csv.py`. [S1501 group definition](https://api.census.gov/data/2024/acs/acs5/subject/groups/S1501.html).

**Medicaid expansion status** — verify against [KFF — Status of State Medicaid Expansion Decisions](https://www.kff.org/medicaid/status-of-state-medicaid-expansion-decisions/); app uses a rule-based merge documented in `enrich_governance_csv.py`.

**Violent crime (state rate and estimated count)** — FBI **UCR** figures as compiled in Wikipedia's [*List of U.S. states and territories by violent crime rate*](https://en.wikipedia.org/wiki/List_of_U.S._states_and_territories_by_violent_crime_rate) (**2024** column when available); counts use ACS population in the same row. Refreshed by `refresh_violent_crime_ucr.py` (also invoked at the end of `enrich_governance_csv.py`). Re-verify on the [FBI Crime Data Explorer](https://cde.ucr.cjis.gov/) before publication.

**Incarceration** — [Vera Institute of Justice — Incarceration Trends](https://trends.vera.org/) state file ([CSV](https://raw.githubusercontent.com/vera-institute/incarceration_trends/main/incarceration_trends_state.csv)); compare with [BJS](https://bjs.ojp.gov/).

**Life expectancy** — Wikipedia [*List of U.S. states and territories by life expectancy*](https://en.wikipedia.org/wiki/List_of_U.S._states_and_territories_by_life_expectancy) (**2021** column in this build); verify with [CDC NCHS](https://www.cdc.gov/nchs/life-expectancy.htm) and [IHME](https://www.healthdata.org/research-analysis/gbd).

**State GDP** — [BEA GDP by state](https://www.bea.gov/data/gdp/gdp-state); refresh script needs a free [BEA API User ID](https://apps.bea.gov/API/signup/index.cfm) (`BEA_API_KEY`).

**Correlations** — `scipy.stats.pearsonr`; interpret **R²** as **r²**; **p-values** are exploratory across many pairs unless multiplicity-adjusted.

**Refresh scripts** (see `DATA_DICTIONARY_governance_enrichment.md`): political fields ([Wikipedia](https://en.wikipedia.org/wiki/List_of_current_United_States_governors)), physicians ([CDC/NCHS](https://www.ncbi.nlm.nih.gov/books/NBK569310/table/ch2.tab16/)), education ([NCES NPEFS](https://nces.ed.gov/ccd/stfis_rev.asp)), AQI ([EPA AirData](https://aqs.epa.gov/aqsweb/airdata/download_files.html)). Re-run `enrich_governance_csv.py` after source sheet edits.

**National trends file** — `us_national_timeseries.csv`; use **`source`** / **`note`** columns per row for attribution.
            """
        )


if __name__ == "__main__":
    main()
