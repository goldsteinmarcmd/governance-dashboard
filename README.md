# Governence dashboard

State-level **governance + outcomes** data for Reasonable Future–style arguments, plus a **Streamlit** explorer and a **Marp** vision deck.

## Live site (GitHub Pages)

Interactive static dashboard (map, rankings, compare, correlation, table):

**https://reasonablefuture.org/dashboard/**

Rebuild locally anytime with:

```bash
python3 build_github_pages.py
```

That writes `docs/` (deployed automatically on push to `main` via `.github/workflows/deploy-pages.yml`). For the full explorer (sidebar filters, policy vs outcomes, full column set), use the Streamlit app below.

## 2026 end-of-year report

**https://reasonablefuture.org/2026/** (the bare address, https://reasonablefuture.org/, opens it too)

```bash
python3 check_data.py          # range and consistency checks; also gates the deploy
python3 build_year_report.py   # writes docs/2026/: page, 50 state links, share cards
```

- Each state has its own link with its own preview image, e.g. `…/2026/oh/`.
- Share cards are written to `docs/2026/cards/`: six feed posts (1080×1350), one portrait and one wide card per state.
- Ready-to-paste captions and alt text: `report/2026/POSTS.md`.
- Every number in the prose is computed from the CSV at build time. The build stops if a headline claim stops being true.

## Evidence app (Streamlit)

```bash
git clone https://github.com/goldsteinmarcmd/governance-dashboard.git
cd governance-dashboard
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dashboard.txt
streamlit run app.py
```

Tabs: **US map** · **Rank states** · **Compare metrics** · **Correlation** (heatmaps of **Pearson r**, **R²**, **p-values** across metrics) · **Policy vs outcomes** · **Full table** · **About**.

### Rule 2 (energy + housing stress) — Maslow cross-metrics

Columns from `refresh_eia_electricity.py`:

- `_elec_price_cents` — residential ¢/kWh (EIA)
- `_elec_vs_us_pct` — vs US average

Columns from `refresh_lead_energy_burden.py` (reads `data/lead_state_lmi_energy_burden.csv`):

- `_lead_lmi_burden_pct` — LMI energy burden % (DOE LEAD 2022, households below 80% AMI)
- `_lead_lmi_burden_vs_us_pct` — vs average of states in table

Rebuild LEAD cache when DOE publishes a new vintage (slow; downloads OpenEI state zips):

```bash
python3 build_lead_state_burden_cache.py   # resume-friendly; ~5–15 GB download once
python3 refresh_lead_energy_burden.py
```

Pair in **Compare metrics** or **Correlation** with ACS columns: `_rent30`, `_rent50`, `_snap`, `_child_pov_pct`, `_median_aqi`, `_poverty_pct`, `_elec_price_cents`.

For **shutoff policy**, link [Energy Justice Lab](https://utilitydisconnections.org/) in posts. Full RFRF doc set: `rfrf_reddit/docs/ENERGY_AND_RULE2.md`.

Suggested pairs: high `_elec_price_cents` + high `_rent30` (“double squeeze”); high `_lead_lmi_burden_pct` + moderate `_elec_price_cents` (burden ≠ sticker price); high `_lead_lmi_burden_pct` + high `_child_pov_pct`.

After editing `governence_data - Sheet1.csv`:

```bash
python3 enrich_governance_csv.py
```

That run refreshes **ACS**, **violent crime**, **incarceration**, **life expectancy**, **BEA GDP**, **governors/legislature**, **physicians**, **education funding**, **sick leave**, **AQI**, **EIA residential electricity**, and **DOE LEAD LMI energy burden** columns. Optional env vars: `NCES_FISCAL_YEAR`, `EPA_AQI_YEAR`, `EIA_ELECTRICITY_YEAR`, `EIA_API_KEY`, `LEAD_ENERGY_BURDEN_YEAR` (see `.env.example`).

## Vision deck (Marp)

```bash
npx --yes @marp-team/marp-cli RFRF_VISION_DECK.md -o RFRF_VISION_DECK.pdf
# or HTML
npx --yes @marp-team/marp-cli RFRF_VISION_DECK.md -o RFRF_VISION_DECK.html
```

Or use the **Marp for VS Code** extension for preview.

## Files

| File | Role |
|------|------|
| `build_github_pages.py` | Builds static GitHub Pages site into `docs/` |
| `.github/workflows/deploy-pages.yml` | Checks the data, builds both pages, deploys on push to `main` |
| `check_data.py` | Data checks; a failure blocks the deploy |
| `build_year_report.py`, `report_cards.py`, `report/2026/` | The 2026 report and its share cards |
| `site/` | Files copied to the site root as they are: browser tab icons, analytics script, privacy page. When you change an icon, raise the `?v=` number in the icon links so browsers fetch the new one |
| `governence_data - Sheet1.csv` | Editable source |
| `governence_data_enriched_acs2022.csv` | Source + ACS columns |
| `build_lead_state_burden_cache.py` | One-time/rebuild LEAD state burden cache (OpenEI downloads) |
| `refresh_lead_energy_burden.py` | Merge LEAD LMI burden into enriched CSV |
| `data/lead_state_lmi_energy_burden.csv` | Bundled LEAD cache (50 states, AMI <80%) |
| `DATA_DICTIONARY_governance_enrichment.md` | ACS column definitions |
| `DATA_QUALITY.md` | Validation notes |
| `RFRF_VISION_DECK.md` | Marp slides |
| `us_national_timeseries.csv` | Optional national median time series data file |

## Secrets (local only)

- **Never commit** `.env`, `.streamlit/secrets.toml`, or API keys.
- **BEA GDP refresh** reads BEA's public download and needs no key. To use the BEA API instead, copy `.env.example` → `.env` and set `BEA_API_KEY` (free [BEA API signup](https://apps.bea.gov/API/signup/index.cfm)). BEA revises recent years every September, so re-run `refresh_bea_gdp.py` after each release.
- See [SECURITY.md](SECURITY.md) for the full checklist.

## Site address and analytics

- **Address:** share links, preview images and cards use `REPORT_URL` in `governance_sources.py`. The domain itself is set in the repository under Settings, Pages, and its DNS is at GoDaddy.
- **Analytics:** `site/analytics.js` sends standard events (page views, sessions, time on page, which sections were on screen for a second or more, and every click with its position, for TerryTime's heatmap) to the shared TerryTime collector, only after a visitor accepts. The collector must list `reasonablefuture` in `ALLOWED_SITE_IDS` and the site's address in `ALLOWED_ORIGINS`, or it rejects the events silently. `site/privacy.html` says what is recorded. When you add something to that list, raise `NOTICE` in `site/analytics.js`: everyone who accepted the earlier notice is asked again, and nothing is sent until they accept.

## Longer written vision

See `RFRF_VISION_DECK.md` (and exported PDF/HTML if you generate them locally).
