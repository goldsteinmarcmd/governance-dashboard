# Data quality — `governence_data - Sheet1.csv`

**Path:** same folder as this file.  
**Pass date:** 2026-04-19 (automated checks + manual spot review).

---

## Year-end review (2026-12-23)

Done before publishing the 2026 report. `python3 check_data.py` now runs these range and consistency checks, and a failure blocks the deploy.

### Fixed

| Issue | Effect on the published dashboard | Action |
|--------|----------|--------|
| Incarceration was wrong twice. First, partial 2024 jail counts, and six combined jail-prison systems counted twice. Then the first fix used Vera's 2023 file for every state, and that file is missing whole county jails (570,000 people in local jails nationally, against 664,200 in the Bureau of Justice Statistics census) | 18 states were still off by more than 10% after the first fix (Montana 0.32%, now 0.61%; Maine 0.19%, now 0.25%; Kentucky was too high, 0.81%, now 0.70%) | BJS counts for every state, in `data/bjs_incarceration_2024.csv`: state prisons at the end of 2023 plus the June 2024 census of jails, with prisoners held in jails counted once |
| Energy burden divided total energy cost by total income. The DOE file has more homes with no energy cost on record than homes with no income, so some homes counted toward income only | Every state too low, by 0.1 to 0.9 points (Maine 9.8%, now 10.7%; New York 5.9%, now 6.7%) | Average cost ÷ average income, each over the homes that have that figure. This is DOE's definition ([LEAD methodology](https://www.energy.gov/sites/default/files/2024-12/lead-methodology_122024.pdf), pages 1 and 8) |
| State GDP was BEA's figure from before its September 30, 2026 revision | All 50 states, by up to 5% (Rhode Island up 5.1%, Kansas down 3.8%) | BEA's revised 2025 GDP |
| Air quality was an older copy of EPA's 2024 file | Small changes in 11 states. The largest: Arkansas's worst day was 205, now 167; Idaho's median was 36, now 34 | EPA's 2024 file dated June 26, 2026 |
| School funding was fiscal 2022 | One year behind | NCES fiscal **2023** (provisional) |
| Violent crime was 2024, copied from Wikipedia, and the count was worked out from the rate | None of the 50 rates matched the FBI's current 2024 figures, which have been revised (South Dakota 362, now 333 for 2024) | FBI estimated crimes file, **2025**, in `data/fbi_violent_crime_2025.csv` |
| Minimum wage missed mid-year raises | Alaska, Florida and Oregon too low | Rates in effect on December 31, 2026: AK $14.00, FL $15.00, OR $15.55 |
| New York showed the New York City rate | $17.00 | General statewide rate, $16.00; regional rate in the note column |
| Dashboard table matched `New_York` against `New York` | The ten two-word states were missing from the table view | Names cleaned before matching |
| Life expectancy was 2021, a pandemic year, by way of Wikipedia | Every state too low. The gap between highest and lowest was 9.0 years, now 7.3 | CDC figures for **2024** (published November 30, 2026), read from `data/cdc_life_expectancy_2024.csv` |
| Rent burden counted renters whose rent-to-income share Census could not compute | 2.5 to 8.5 points below Census's own rate (Florida 56.3%, now 60.1%) | Those renters left out of the total, as Census does |
| Electricity prices were 2024 | One year behind | EIA **2025** annual averages |
| Virginia leave and wage dates | Missing the 2026 laws' start dates | Notes updated. None is in force yet |

### Checked against an outside source

- **All 50 states, every value:** minimum wage (U.S. Department of Labor table, updated November 5, 2026), life expectancy (CDC), electricity prices (EIA Table 2.10), all 14 Census columns, recalculated from the published ACS 2020–2024 tables, the three education counts (Census B15002), violent crime (FBI), state GDP (BEA), air quality (recalculated from EPA's county file), physicians (CDC, *Health, United States, 2019*, figure 16), energy burden (recalculated from the DOE LEAD county files), school funding (NCES) and jail rates (BJS, within 3 per 100,000 of its published rates).
- **Status of all 50 states:** Medicaid expansion (KFF).
- **Counts only:** number of sick leave and paid family leave laws (CRS, KFF).

### Not checked against the original source

Governors, parties and legislatures come from Wikipedia. Only the totals were compared with another source.

### Estimates to know about

- **Air quality** is our own roll-up of EPA's county file, because EPA publishes no state figure. Counties count equally whatever their population, and counties without monitors are missing.
- **GDP per person** divides 2025 GDP by the average population for 2020–2024. It is up to about 5% too high in fast-growing states such as Texas, Florida and South Carolina.
- **West Virginia incarceration:** its regional jails are in neither BJS table, so the jail count (4,500) is Vera's 2023 figure.
- **Violent crime:** the FBI fills in for agencies that didn't report, and had limited 2025 data from Florida and North Dakota.

### Out of date

- **Governor, party and legislature columns** show who governed during 2026: 23 Republican, 16 Democrat, 11 mixed. The totals match Ballotpedia's April 2026 count. The report and dashboard say so beside the colors. November's elections change eleven states in January 2027. Re-run `refresh_politics_wiki.py` once new terms start in January.
- **Prisoners** are from the end of 2023. The BJS report for 2024 was not out when this was checked.
- **Physicians** are 2018. CDC's 2019 table changes no state's rank by more than two places.
- **Air quality** is 2024. EPA's 2025 file is out.

## Fixes applied (2026-05-22)

| Issue | Location | Action |
|--------|----------|--------|
| Vermont legislature flipped R/D | `parse_party_strength` treated Wikipedia **`MC`** (Majority Caucus) as Republican | **`MC`** now maps first count → Democrats column (17–13 Senate, 94–56 House). **Party Control** → `Mixed` (R governor, D legislature). Re-run `refresh_politics_wiki.py`. |
| Nebraska unicameral house blank | Wikipedia lower house `(Unicameral)` | `refresh_politics_wiki.py` mirrors Senate counts into House columns. |
| Party Control ignored governor | `party_control_label` when both chambers agreed | If governor party ≠ unified chamber majority → **`Mixed`** (e.g. Vermont). |

## Fixes applied (2026-04-19 pass)

| Issue | Location | Action |
|--------|----------|--------|
| Spreadsheet formula in a cell | Nebraska, `State House Majority %` was `#DIV/0!` | Removed by fixing inputs (see Nebraska below). |
| Impossible / missing numeric | Nebraska, `Life Expectancy 2019 Female` was `0` | Later set to **81.0** placeholder; **replaced 2026-07-11** with CDC NCHS 2021 female **80.3** (overall 77.8, male 75.4). |
| Wrong state in narrative | South Dakota, `Sick Leave Policy` cited **North Dakota** | Corrected to **South Dakota**. |
| Name typo | New York, `Governor` **Holuch** | Corrected to **Hochul**. |
| Header typo | `State House Repbulicans` | Renamed to **`State House Republicans`** (regenerate enriched CSV so the new header propagates). |
| Nebraska legislature shape | `State House` counts were `0` / `0` (unicameral state; template assumed two houses) | Filled **house** columns by mirroring **unicameral** membership **16 D / 33 R**, **67%** Republican majority, **Party Control** `Republican` — **verify** against your primary source (e.g. NELIS / Ballotpedia) for the exact session you care about. |
| Copy typos in long text | NJ sick leave **evert**; NY **40 hour a year**; WA **than can** | Corrected to **every**, **40 hours a year**, **that can**. |

The three comparative disclaimer lines you asked removed from the “spreadsheet” were **not present as rows in the CSV**; they only appeared in prior chat / docs. **`DATA_DICTIONARY_governance_enrichment.md`** was trimmed so it no longer carries the extra “not food insecurity / not KFF / not free internet” wording.

---

## Automated checks (re-run anytime)

```bash
arch -arm64 python3 -c "
import csv
from pathlib import Path
p = Path('governence_data - Sheet1.csv')
rows = list(csv.DictReader(p.open(encoding='utf-8')))
bad = []
for i, r in enumerate(rows, start=2):
    for k, v in r.items():
        if v and any(x in v for x in ('#DIV', '#VALUE', '#REF')):
            bad.append((i, r.get('State'), k, v[:60]))
    try:
        if float(r.get('Life Expectancy 2019 Female') or -1) == 0:
            bad.append((i, r.get('State'), 'LE female', '0'))
    except ValueError:
        pass
print('flags', len(bad))
for b in bad:
    print(b)
"
```

After this pass: **0 flags** on formula tokens and zero female LE.

---

## ACS refresh (enrichment)

After `enrich_governance_csv.py`, **median income**, **poverty rate**, **number in poverty**, **population** (`Population (2022)` header), and **Gini** columns in **`governence_data_enriched_acs2022.csv`** match the **ACS 5-year vintage** in `ACS vintage (suggested metrics)` (see `DATA_DICTIONARY_governance_enrichment.md`). Other columns may still be older manual imports until you replace them from primary sources.

The same command chain also runs, in order: **`refresh_violent_crime_ucr.py`** (FBI estimates file), **`refresh_incarceration.py`** (Bureau of Justice Statistics), **`refresh_life_expectancy.py`** (Wikipedia → CDC-cited table), **`refresh_bea_gdp.py`** (BEA **SAGDP2N** if `BEA_API_KEY` is set), and **`refresh_epa_aqi.py`** (placeholder; AQI fields remain manual unless you extend it). Re-verify FBI, BJS, CDC, and BEA figures before external publication.

## Verified 2026-07-11

| Item | Result |
|------|--------|
| **Medicaid expansion Y/N** | Non-expansion set matches KFF (10 states): AL, FL, GA, KS, MS, SC, TN, TX, WI, WY. Enriched CSV has `N` for those 10 and `Y` for the other 40. Source: [KFF status page](https://www.kff.org/medicaid/status-of-state-medicaid-expansion-decisions/) (published 2026-05-21). |
| **Nebraska female LE** | Was a spreadsheet placeholder (`81.0` / formerly `0`). Official **CDC NCHS U.S. State Life Tables, 2021**: overall **77.8**, male **75.4**, female **80.3** ([NVSR 73-07](https://www.cdc.gov/nchs/data/nvsr/nvsr73/nvsr73-07.pdf)). Enriched CSV already matched; source `Sheet1` updated to the same values. |

## Manual review backlog (not auto-fixable without sources)

1. **Mixed years across columns** — e.g. GDP vs life expectancy vs crime vintages differ by design. Fine for exploration; **label charts** with the correct vintage per column when publishing.
2. **Governor / party freshness** — re-run `refresh_politics_wiki.py` after elections; spot-check against Open States / NGA.
3. **North Carolina** — sick-leave narrative may be **stale** relative to local law changes; **re-verify** against current statutes.
4. **New Hampshire House** — very large seat counts (197/198); may be correct for that chamber’s size — **sanity-check** against official roster.

---

## Enriched file

After changing the **header** (`Repbulicans` → `Republicans`), run:

```bash
arch -arm64 python3 enrich_governance_csv.py
```

so `governence_data_enriched_acs2022.csv` column names stay aligned with the source sheet.
