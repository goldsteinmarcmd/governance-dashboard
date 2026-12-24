"""
Shared data-year labels, column renames, and human-facing source URLs for the dashboard.

API docs (for developers) stay on api.census.gov; user-facing links use data.census.gov tables.
"""
from __future__ import annotations

import os

ACS_YEAR = "2024"
ACS_PERIOD = "2020–2024"
GDP_YEAR = "2025"
UCR_YEAR = "2025"
LE_YEAR = "2024"
NCES_FISCAL_YEAR = os.environ.get("NCES_FISCAL_YEAR", "2023")

# Public address of the 2026 report: used for share links, preview images and the cards.
REPORT_URL = os.environ.get("REPORT_URL", "https://goldsteinmarcmd.github.io/governance-dashboard/2026/").rstrip("/") + "/"
EPA_AQI_YEAR = os.environ.get("EPA_AQI_YEAR", "2024")
EIA_ELECTRICITY_YEAR = os.environ.get("EIA_ELECTRICITY_YEAR", "2025")
PHYSICIANS_YEAR = "2018"
MIN_WAGE_YEAR = os.environ.get("MIN_WAGE_YEAR", "2026")

# Red, blue and purple mean party everywhere on this site; nothing else may use them for states.
# Purple is kept light so it stays distinct from blue for colour-blind readers.
PARTY_COLORS = {
    "Democrat": "#1f5fae",
    "Democrats": "#1f5fae",
    "Republican": "#c62f2f",
    "Republicans": "#c62f2f",
    "Mixed": "#a77fd6",
    "Independent": "#7a7f87",
    "Tied": "#9a9068",
}

AQI_BASE_NAMES: tuple[str, ...] = (
    "Max AQI",
    "90th Percentile AQI",
    "Median AQI",
    "% Good Days",
    "% Moderate Days",
    "% Unhealthy for Sensitive Groups Days",
    "% Unhealthy Days",
    "% Very Unhealthy Days",
    "% Hazardous Days",
)


def epa_aqi_column(base: str, year: str | None = None) -> str:
    return f"{base} ({year or EPA_AQI_YEAR})"


AQI_COLUMNS: tuple[str, ...] = tuple(epa_aqi_column(b) for b in AQI_BASE_NAMES)

GDP_COLUMN = f"State GDP ({GDP_YEAR}) (in millions)"
GDP_PER_CAPITA_COLUMN = (
    f"State GDP per capita ({GDP_YEAR} BEA / ACS {ACS_YEAR} pop, current $)"
)
EDUCATION_FUNDING_COLUMN = f"Total Education Funding ({NCES_FISCAL_YEAR}) (in thousands)"
POP_25_PLUS_COLUMN = "Population over the age of 25"
POP_UNDER_25_COLUMN = f"Population younger than 25 (ACS {ACS_YEAR} 5-year)"
# Legacy header before “younger than 25” wording (same formula: total − pop 25+).
POP_25_AND_UNDER_COLUMN = POP_UNDER_25_COLUMN
EDUCATION_FUNDING_PER_CAPITA_COLUMN = (
    f"Education funding per capita ({NCES_FISCAL_YEAR} NCES $ / ACS {ACS_YEAR} pop under 25)"
)
# Shown in Full table tooltips / About — denominator for education funding per capita.
EDUCATION_PER_CAPITA_DENOMINATOR_NOTE = (
    "Denominator is **population younger than 25** (strictly under age 25: ACS **B01003** total "
    "minus **S1501** population **25 years and over**). People age 25+ are excluded. "
    "Numerator is NCES NPEFS total K–12 revenue (**TR**, dollars). "
    "Not total state population."
)
POP_COLUMN = f"Population (ACS {ACS_YEAR} 5-year)"
GINI_COLUMN = f"Gini Coefficient (ACS {ACS_YEAR} 5-year)"
VIOLENT_RATE_COLUMN = f"Violent crime rate per 100,000 ({UCR_YEAR})"
VIOLENT_COUNT_COLUMN = f"Total Violent Crimes ({UCR_YEAR})"
LE_COLUMNS = (
    f"Life Expectancy ({LE_YEAR})",
    f"Life Expectancy Male ({LE_YEAR})",
    f"Life Expectancy Female ({LE_YEAR})",
)
PHYSICIANS_COLUMN = (
    f"Number of Doctors per 100,000 resident population (CDC {PHYSICIANS_YEAR})"
)
MINIMUM_WAGE_COLUMN = f"Minimum Wage ({MIN_WAGE_YEAR} $/hr)"
MINIMUM_WAGE_NOTE_COLUMN = f"Minimum Wage Note ({MIN_WAGE_YEAR})"
MINIMUM_WAGE_TABLE_COLUMNS: tuple[str, ...] = (
    MINIMUM_WAGE_COLUMN,
    MINIMUM_WAGE_NOTE_COLUMN,
)
MEDIAN_INCOME_COLUMN = f"Median Income (ACS {ACS_YEAR} 5-year)"
POVERTY_RATE_COLUMN = f"Poverty Rate (%) (ACS {ACS_YEAR} 5-year)"
UNINSURED_RATE_COLUMN = f"Uninsured rate ACS ({ACS_YEAR} 5-year, % of pop in B27001 universe)"
RENT30_COLUMN = f"Rent burden 30%+ ACS ({ACS_YEAR} 5-year, % renter HH)"
RENT50_COLUMN = f"Rent burden 50%+ ACS ({ACS_YEAR} 5-year, % renter HH)"
CHILD_POV_COLUMN = f"Child poverty rate ACS ({ACS_YEAR} 5-year, % under 18)"
SNAP_COLUMN = f"SNAP household rate ACS ({ACS_YEAR} 5-year, % HH)"
BROADBAND_COLUMN = f"Broadband household rate ACS ({ACS_YEAR} 5-year, % HH)"
NO_INTERNET_COLUMN = f"No internet access ACS ({ACS_YEAR} 5-year, % HH)"
EIA_ELECTRICITY_PRICE_COLUMN = (
    f"Residential electricity price (EIA {EIA_ELECTRICITY_YEAR}, ¢/kWh)"
)
EIA_ELECTRICITY_VS_US_COLUMN = (
    f"Residential electricity vs US avg (EIA {EIA_ELECTRICITY_YEAR}, % diff)"
)
EIA_ELECTRICITY_COLUMNS: tuple[str, ...] = (
    EIA_ELECTRICITY_PRICE_COLUMN,
    EIA_ELECTRICITY_VS_US_COLUMN,
)
LEAD_ENERGY_BURDEN_YEAR = os.environ.get("LEAD_ENERGY_BURDEN_YEAR", "2022")
LEAD_ENERGY_BURDEN_COLUMN = (
    f"LMI energy burden (LEAD {LEAD_ENERGY_BURDEN_YEAR}, % income, AMI <80%)"
)
LEAD_ENERGY_BURDEN_VS_US_COLUMN = (
    f"LMI energy burden vs US avg (LEAD {LEAD_ENERGY_BURDEN_YEAR}, % diff)"
)
LEAD_ENERGY_BURDEN_COLUMNS: tuple[str, ...] = (
    LEAD_ENERGY_BURDEN_COLUMN,
    LEAD_ENERGY_BURDEN_VS_US_COLUMN,
)


def _build_legacy_column_renames() -> dict[str, str]:
    """Spreadsheet / stale headers → canonical year-labeled column names."""
    out: dict[str, str] = {
        "State GDP (2022) (in millions)": GDP_COLUMN,
        "Gini Coefficient 2019": GINI_COLUMN,
        "Population (2022)": POP_COLUMN,
        "Median Income": MEDIAN_INCOME_COLUMN,
        "Poverty Rate (%)": POVERTY_RATE_COLUMN,
        "Life Expectancy 2019": LE_COLUMNS[0],
        "Life Expectancy 2019 Male": LE_COLUMNS[1],
        "Life Expectancy 2019 Female": LE_COLUMNS[2],
        "Total Violent Crimes (2020)": VIOLENT_COUNT_COLUMN,
        "Total Violent Crimes Occurred per 100,000": VIOLENT_RATE_COLUMN,
        "Total Education Funding (in thousands)": EDUCATION_FUNDING_COLUMN,
        "Number of Doctors per 100,000 resident population": PHYSICIANS_COLUMN,
        "Uninsured rate ACS (% of pop in B27001 universe)": UNINSURED_RATE_COLUMN,
        "Rent burden 30%+ ACS (% renter HH)": RENT30_COLUMN,
        "Rent burden 50%+ ACS (% renter HH)": RENT50_COLUMN,
        "Child poverty rate ACS (% under 18)": CHILD_POV_COLUMN,
        "SNAP household rate ACS (% HH)": SNAP_COLUMN,
        "Broadband household rate ACS (% HH)": BROADBAND_COLUMN,
        "No internet access ACS (% HH)": NO_INTERNET_COLUMN,
        "Sick Leave Max Paid Hours": "Sick Leave Required Paid Hours",
        "Sick Leave Max Paid Days (8hr)": "Sick Leave Required Paid Days (8hr)",
        f"Population aged 25 and under (ACS {ACS_YEAR} 5-year)": POP_UNDER_25_COLUMN,
        f"Education funding per capita ({NCES_FISCAL_YEAR} NCES $ / ACS {ACS_YEAR} pop age ≤25)": (
            EDUCATION_FUNDING_PER_CAPITA_COLUMN
        ),
    }
    for old in ("Life Expectancy (2021)", "Life Expectancy (2022)"):
        for new, sex in zip(LE_COLUMNS, ("", "Male ", "Female ")):
            out[old.replace("(", sex + "(")] = new
    out["Total Education Funding (2022) (in thousands)"] = EDUCATION_FUNDING_COLUMN
    out[f"Education funding per capita (2022 NCES $ / ACS {ACS_YEAR} pop under 25)"] = EDUCATION_FUNDING_PER_CAPITA_COLUMN
    out["Violent crime rate per 100,000 (2024)"] = VIOLENT_RATE_COLUMN
    out["Total Violent Crimes (2024)"] = VIOLENT_COUNT_COLUMN
    out["Residential electricity price (EIA 2024, ¢/kWh)"] = EIA_ELECTRICITY_PRICE_COLUMN
    out["Residential electricity vs US avg (EIA 2024, % diff)"] = EIA_ELECTRICITY_VS_US_COLUMN
    out = {old: new for old, new in out.items() if old != new}
    for base in AQI_BASE_NAMES:
        out[base] = epa_aqi_column(base)
        out[epa_aqi_column(base, "2023")] = epa_aqi_column(base)
    return out


# Legacy spreadsheet headers → canonical labels (persisted to CSV by refresh scripts).
LEGACY_COLUMN_RENAMES: dict[str, str] = _build_legacy_column_renames()

# Same metric duplicated in the original template; hide in Full table.
DUPLICATE_COLUMNS_TO_HIDE: frozenset[str] = frozenset(
    {
        "Gini Coefficient 2015-2019",
    }
)

# Enrichment metadata — not shown in Full table.
TABLE_METADATA_COLUMNS_TO_HIDE: frozenset[str] = frozenset(
    {
        "ACS vintage (suggested metrics)",
    }
)

# Nation + all states grid (Census Reporter pipe syntax: US,040|01000US).
CENSUS_REPORTER_GEO_IDS = "01000US,040|01000US"
CENSUS_REPORTER_PRIMARY_GEO_ID = "01000US"


def census_reporter_table_url(table_id: str) -> str:
    """ACS detail table, U.S. + all states grid (literal geo_ids — do not percent-encode $ or |)."""
    return (
        "https://censusreporter.org/data/table/?"
        f"table={table_id}&geo_ids={CENSUS_REPORTER_GEO_IDS}&primary_geo_id={CENSUS_REPORTER_PRIMARY_GEO_ID}"
    )


def census_reporter_subject_url(group_id: str) -> str:
    """ACS subject table landing page (S1501 education, etc.)."""
    return f"https://censusreporter.org/tables/{group_id}/"


def census_table_url(table_id: str) -> str:
    """Official Census table page (path form); user may need to pick Geography → State."""
    return f"https://data.census.gov/table/ACSDT5Y{ACS_YEAR}.{table_id}"


def census_subject_url(group_id: str) -> str:
    return census_reporter_subject_url(group_id)


def acs_vintage_explainer_url() -> str:
    return (
        "https://www.census.gov/programs-surveys/acs/news/updates/"
        "2024/2024-acs-5-year.html"
    )


# July 1, 2024 **Population Estimates Program** (different series than ACS B01003 in this dashboard).
URL_PEP_STATE_2024 = (
    "https://www.census.gov/data/tables/time-series/demo/popest/2020s-state-total.html"
)


# User-facing pages (not API index pages).
URL_BEA_GDP_TABLE = (
    "https://www.bea.gov/itable/?reqid=70&step=1&isuri=1&categories=GDP--SAGDP2N"
)
URL_KFF_MEDICAID = "https://www.kff.org/medicaid/status-of-state-medicaid-expansion-decisions/"
URL_FBI_CDE = "https://cde.ucr.cjis.gov/LATEST/webapp/#/pages/home"
URL_LE_CDC = "https://www.cdc.gov/nchs/data-visualization/state-life-expectancy/2024.htm"
URL_CDC_FASTSTATS_LE = "https://www.cdc.gov/nchs/fastats/life-expectancy.htm"
URL_BJS_JAILS = "https://bjs.ojp.gov/library/publications/jail-inmates-2024-statistical-tables"
URL_BJS_PRISONERS = "https://bjs.ojp.gov/library/publications/prisoners-2023-statistical-tables"
URL_NCSL_SICK_LEAVE = "https://www.ncsl.org/labor-and-employment/state-paid-sick-leave-laws"
URL_DOL_STATE_MIN_WAGE = "https://www.dol.gov/agencies/whd/minimum-wage/state"
URL_NCSL_MIN_WAGE = "https://www.ncsl.org/labor-and-employment/state-minimum-wages"
URL_NCSL_PFML = "https://www.ncsl.org/labor-and-employment/state-family-and-medical-leave-laws"
URL_BPC_PFML = "https://bipartisanpolicy.org/explainer/state-paid-family-leave-laws-across-the-u-s/"
URL_AAMC_PHYSICIANS = "https://www.aamc.org/data-reports/report/us-physician-workforce-data-dashboard"
URL_CDC_PHYSICIANS_PER_100K = (
    "https://www.ncbi.nlm.nih.gov/books/NBK569310/table/ch2.tab16/"
)
URL_HRSA_WORKFORCE = "https://data.hrsa.gov/topics/health-workforce"
URL_NCES_NPEFS = "https://nces.ed.gov/ccd/stfis_rev.asp"
URL_NCSL_SICK_LEAVE_PAGE = "https://www.ncsl.org/labor-and-employment/state-paid-sick-leave-laws"
URL_EPA_AIRDATA_DOWNLOAD = "https://aqs.epa.gov/aqsweb/airdata/download_files.html"
URL_WIKI_GOVERNORS = "https://en.wikipedia.org/wiki/List_of_current_United_States_governors"
URL_WIKI_LEGISLATURES = "https://en.wikipedia.org/wiki/List_of_United_States_state_legislatures"
URL_NCES_EDFIN = "https://nces.ed.gov/edfin/"
URL_NCES_DATA_TOOLS = "https://nces.ed.gov/edfin/data_resources.asp"
URL_EPA_AQI_SUMMARY = "https://www.epa.gov/air-trends/air-quality-national-summary"
URL_EPA_AQS_REPORTS = "https://aqs.epa.gov/aqsweb/documents/data_api.html"
URL_EPA_AIRNOW = "https://www.airnow.gov/state/"
URL_EIA_STATE_ELECTRICITY = "https://www.eia.gov/electricity/state/"
URL_EIA_ELECTRICITY_API = "https://www.eia.gov/opendata/documentation.php"
URL_LEAD_TOOL = "https://www.energy.gov/scep/slsc/lead-tool"
URL_LEAD_OEDI = "https://data.openei.org/submissions/6219"
URL_NGA = "https://www.nga.org/governors/"
URL_BALLOTPEDIA = "https://ballotpedia.org/Main_Page"
URL_OPENSTATES = "https://openstates.org/"


def resolve_csv_column(fieldnames: list[str], new_name: str, *legacy_names: str) -> str:
    """Pick the column name present in a CSV header (new or legacy)."""
    if new_name in fieldnames:
        return new_name
    for leg in legacy_names:
        if leg in fieldnames:
            return leg
    return new_name


def apply_column_renames(columns: list[str]) -> list[str]:
    return [LEGACY_COLUMN_RENAMES.get(c, c) for c in columns]


def source_url_for_column(col: str) -> str:
    """Canonical user-facing URL for a dashboard column."""
    c = LEGACY_COLUMN_RENAMES.get(col, col)
    urls: dict[str, str] = {
        "State": census_reporter_table_url("B01003"),
        MEDIAN_INCOME_COLUMN: census_reporter_table_url("B19013"),
        "Median Income": census_reporter_table_url("B19013"),
        GDP_COLUMN: URL_BEA_GDP_TABLE,
        GDP_PER_CAPITA_COLUMN: URL_BEA_GDP_TABLE,
        "State GDP (2022) (in millions)": URL_BEA_GDP_TABLE,
        GINI_COLUMN: census_reporter_table_url("B19083"),
        "Gini Coefficient 2019": census_reporter_table_url("B19083"),
        POP_COLUMN: census_reporter_table_url("B01003"),
        "Population (2022)": census_reporter_table_url("B01003"),
        "Number in Poverty": census_reporter_table_url("B17001"),
        POVERTY_RATE_COLUMN: census_reporter_table_url("B17001"),
        "Poverty Rate (%)": census_reporter_table_url("B17001"),
        "Population over the age of 25": census_reporter_subject_url("S1501"),
        "With a High School Diploma or higher": census_reporter_subject_url("S1501"),
        "With a Bachelor's Degree or higher": census_reporter_subject_url("S1501"),
        "With an Advanced Degree": census_reporter_subject_url("S1501"),
        VIOLENT_RATE_COLUMN: URL_FBI_CDE,
        VIOLENT_COUNT_COLUMN: URL_FBI_CDE,
        "Total Violent Crimes Occurred per 100,000": URL_FBI_CDE,
        "Total Violent Crimes (2020)": URL_FBI_CDE,
        "Incarcerated Total": URL_BJS_JAILS,
        "Incarceration Rate": URL_BJS_JAILS,
        "Sick Leave Policy": URL_NCSL_SICK_LEAVE,
        "Sick Leave Mandate (paid)": URL_NCSL_SICK_LEAVE,
        "Sick Leave Pay Rule": URL_NCSL_SICK_LEAVE,
        "Sick Leave Accrual Rate": URL_NCSL_SICK_LEAVE,
        "Sick Leave Required Paid Hours": URL_NCSL_SICK_LEAVE,
        "Sick Leave Required Paid Days (8hr)": URL_NCSL_SICK_LEAVE,
        "Sick Leave Paid Hours Detail": URL_NCSL_SICK_LEAVE,
        "Parental Leave Policy": URL_NCSL_PFML,
        "Parental Leave Mandate (paid)": URL_NCSL_PFML,
        "Parental Leave Paid Days": URL_NCSL_PFML,
        "Parental Leave Wage Replacement (%)": URL_NCSL_PFML,
        "Parental Leave Program Detail": URL_BPC_PFML,
        "Paid Vacation Policy": URL_NCSL_SICK_LEAVE,
        "Paid Vacation Mandate (paid)": URL_NCSL_SICK_LEAVE,
        "Paid Vacation Minimum Days": URL_NCSL_SICK_LEAVE,
        "Paid Vacation Wage Replacement (%)": URL_NCSL_SICK_LEAVE,
        "Paid Vacation Program Detail": URL_NCSL_SICK_LEAVE,
        MINIMUM_WAGE_COLUMN: URL_DOL_STATE_MIN_WAGE,
        MINIMUM_WAGE_NOTE_COLUMN: URL_NCSL_MIN_WAGE,
        PHYSICIANS_COLUMN: URL_CDC_PHYSICIANS_PER_100K,
        "Number of Doctors per 100,000 resident population": URL_CDC_PHYSICIANS_PER_100K,
        "Total Education Funding (in thousands)": URL_NCES_NPEFS,
        EDUCATION_FUNDING_COLUMN: URL_NCES_NPEFS,
        EDUCATION_FUNDING_PER_CAPITA_COLUMN: URL_NCES_NPEFS,
        POP_UNDER_25_COLUMN: census_reporter_table_url("B01003"),
        POP_25_PLUS_COLUMN: census_reporter_subject_url("S1501"),
        "Uninsured population ACS (count)": census_reporter_table_url("B27001"),
        UNINSURED_RATE_COLUMN: census_reporter_table_url("B27001"),
        "Uninsured rate ACS (% of pop in B27001 universe)": census_reporter_table_url("B27001"),
        RENT30_COLUMN: census_reporter_table_url("B25070"),
        "Rent burden 30%+ ACS (% renter HH)": census_reporter_table_url("B25070"),
        RENT50_COLUMN: census_reporter_table_url("B25070"),
        "Rent burden 50%+ ACS (% renter HH)": census_reporter_table_url("B25070"),
        CHILD_POV_COLUMN: census_reporter_table_url("B17001"),
        "Child poverty rate ACS (% under 18)": census_reporter_table_url("B17001"),
        SNAP_COLUMN: census_reporter_table_url("B22001"),
        "SNAP household rate ACS (% HH)": census_reporter_table_url("B22001"),
        BROADBAND_COLUMN: census_reporter_table_url("B28002"),
        "Broadband household rate ACS (% HH)": census_reporter_table_url("B28002"),
        NO_INTERNET_COLUMN: census_reporter_table_url("B28002"),
        "No internet access ACS (% HH)": census_reporter_table_url("B28002"),
        EIA_ELECTRICITY_PRICE_COLUMN: URL_EIA_STATE_ELECTRICITY,
        EIA_ELECTRICITY_VS_US_COLUMN: URL_EIA_STATE_ELECTRICITY,
        LEAD_ENERGY_BURDEN_COLUMN: URL_LEAD_TOOL,
        LEAD_ENERGY_BURDEN_VS_US_COLUMN: URL_LEAD_TOOL,
        "Medicaid expansion adopted (Y/N)": URL_KFF_MEDICAID,
        "Governor": URL_WIKI_GOVERNORS,
        "Party": URL_WIKI_GOVERNORS,
        "Party Control": URL_WIKI_LEGISLATURES,
        "State Senate Democrats": URL_WIKI_LEGISLATURES,
        "State Senate Republicans": URL_WIKI_LEGISLATURES,
        "State Senate Majority": URL_WIKI_LEGISLATURES,
        "State Senate Majority %": URL_WIKI_LEGISLATURES,
        "State House Democrats": URL_WIKI_LEGISLATURES,
        "State House Republicans": URL_WIKI_LEGISLATURES,
        "State House Majority": URL_WIKI_LEGISLATURES,
        "State House Majority %": URL_WIKI_LEGISLATURES,
        "Sick Leave Policy": URL_NCSL_SICK_LEAVE_PAGE,
        "Sick Leave Mandate (paid)": URL_NCSL_SICK_LEAVE_PAGE,
        "Sick Leave Pay Rule": URL_NCSL_SICK_LEAVE_PAGE,
        "Sick Leave Accrual Rate": URL_NCSL_SICK_LEAVE_PAGE,
        "Sick Leave Required Paid Hours": URL_NCSL_SICK_LEAVE_PAGE,
        "Sick Leave Required Paid Days (8hr)": URL_NCSL_SICK_LEAVE_PAGE,
        "Sick Leave Paid Hours Detail": URL_NCSL_SICK_LEAVE_PAGE,
    }
    for col in AQI_COLUMNS + AQI_BASE_NAMES:
        urls[col] = URL_EPA_AQI_SUMMARY
    for col in (
        "% Good Days",
        "% Moderate Days",
        "% Unhealthy for Sensitive Groups Days",
        "% Unhealthy Days",
        "% Very Unhealthy Days",
        "% Hazardous Days",
    ):
        urls[col] = URL_EPA_AIRNOW
    for le_col in LE_COLUMNS:
        urls[le_col] = URL_LE_CDC
    for legacy_le, new_le in zip(
        ("Life Expectancy 2019", "Life Expectancy 2019 Male", "Life Expectancy 2019 Female"),
        LE_COLUMNS,
    ):
        urls[legacy_le] = URL_LE_CDC
        urls[new_le] = URL_LE_CDC
    if c in urls:
        return urls[c]
    if c.startswith("_"):
        return urls.get(c, census_reporter_table_url("B01003"))
    return census_reporter_table_url("B01003")


def source_link_label(url: str) -> str:
    if url == URL_LE_CDC:
        return f"CDC NCHS — life expectancy by state, {LE_YEAR}"
    if "censusreporter.org/tables/" in url:
        tid = url.rstrip("/").rsplit("/", 1)[-1]
        return f"Census Reporter — subject table {tid}"
    if "censusreporter.org" in url and "table=" in url:
        tid = url.split("table=", 1)[1].split("&", 1)[0]
        return f"Census Reporter — table {tid} (all states)"
    if f"ACSDT5Y{ACS_YEAR}." in url:
        tid = url.rsplit(".", 1)[-1]
        return f"data.census.gov — ACS {ACS_YEAR} table {tid}"
    labels = {
        acs_vintage_explainer_url(): f"Census — {ACS_YEAR} ACS 5-year release notes",
        URL_PEP_STATE_2024: "Census — July 1, 2024 state population estimates (PEP)",
        URL_BEA_GDP_TABLE: f"BEA — state GDP table ({GDP_YEAR})",
        URL_KFF_MEDICAID: "KFF — Medicaid expansion",
        URL_FBI_CDE: "FBI Crime Data Explorer",
        URL_CDC_FASTSTATS_LE: "CDC — life expectancy (FastStats)",
        URL_BJS_JAILS: "BJS — Jail Inmates in 2024",
        URL_BJS_PRISONERS: "BJS — Prisoners in 2023",
        URL_NCSL_SICK_LEAVE: "NCSL — state paid sick leave laws",
        URL_NCSL_PFML: "NCSL — state family and medical leave laws",
        URL_BPC_PFML: "Bipartisan Policy Center — state paid family leave",
        URL_AAMC_PHYSICIANS: "AAMC — Physician Workforce Data Dashboard",
        URL_CDC_PHYSICIANS_PER_100K: "CDC/NCHS — physicians per 100k (2018)",
        URL_HRSA_WORKFORCE: "HRSA — health workforce data",
        URL_NCES_EDFIN: "NCES — education finance (EDFIN)",
        URL_NCES_NPEFS: "NCES — NPEFS state fiscal survey",
        URL_NCSL_SICK_LEAVE_PAGE: "NCSL — paid sick leave laws",
        URL_DOL_STATE_MIN_WAGE: "U.S. DOL — state minimum wage laws",
        URL_NCSL_MIN_WAGE: "NCSL — state minimum wages",
        URL_WIKI_GOVERNORS: "Wikipedia — current governors",
        URL_WIKI_LEGISLATURES: "Wikipedia — state legislatures",
        URL_EPA_AIRDATA_DOWNLOAD: "EPA AirData — annual AQI files",
        URL_EPA_AQI_SUMMARY: "EPA — Air Quality National Summary",
        URL_EPA_AIRNOW: "AirNow — state air quality",
        URL_NGA: "NGA — governors",
        URL_OPENSTATES: "Open States",
        URL_BALLOTPEDIA: "Ballotpedia",
    }
    return labels.get(url, url.replace("https://", "").split("/")[0])
