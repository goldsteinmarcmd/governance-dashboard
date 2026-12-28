#!/usr/bin/env python3
"""Build a static GitHub Pages dashboard from the enriched state panel CSV."""
from __future__ import annotations

import json
import math
import shutil
from pathlib import Path

import numpy as np
import pandas as pd

from app import (
    SHEET_TO_INTERNAL,
    STUSPS,
    medicaid_numeric,
    metric_defs,
    parental_mandate_numeric,
    sick_leave_ordinal,
    to_float_series,
)
from governance_sources import EIA_ELECTRICITY_PRICE_COLUMN, LE_COLUMNS, LEGACY_COLUMN_RENAMES, PARTY_COLORS, REPORT_URL

HERE = Path(__file__).resolve().parent
CSV_PATH = HERE / "governence_data_enriched_acs2022.csv"
OUT_DIR = HERE / "docs"

GOOD_HIGHER = {
    "_sick_ordinal",
    "_medicaid_n",
    "_broadband",
    "_le",
    "_le_f",
    "_le_m",
    "_median_income",
    "_gdp_millions",
    "_gdp_per_capita",
    "_education_funding_k",
    "_education_funding_per_capita",
    "_pop_under_25",
    "_min_wage_hr",
    "_md_per_100k",
    "_parental_mandate_n",
    "_parental_paid_days",
}

TABLE_COLUMNS = [
    "State",
    "Party Control",
    "Median Income (ACS 2024 5-year)",
    "Poverty Rate (%) (ACS 2024 5-year)",
    "Uninsured rate ACS (2024 5-year, % of pop in B27001 universe)",
    LE_COLUMNS[0],
    "Medicaid expansion adopted (Y/N)",
    "Minimum Wage (2026 $/hr)",
    EIA_ELECTRICITY_PRICE_COLUMN,
    "LMI energy burden (LEAD 2022, % income, AMI <80%)",
    "Child poverty rate ACS (2024 5-year, % under 18)",
]


def norm_state(s: str) -> str:
    return str(s).replace("_", " ").strip()


def load_panel() -> pd.DataFrame:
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
    if "Medicaid expansion adopted (Y/N)" in df.columns:
        df["_medicaid_n"] = df["Medicaid expansion adopted (Y/N)"].map(medicaid_numeric)
    if "Parental Leave Mandate (paid)" in df.columns:
        df["_parental_mandate_n"] = df["Parental Leave Mandate (paid)"].map(
            parental_mandate_numeric
        )
        if "_parental_paid_days" in df.columns:
            mandate_y = (
                df["Parental Leave Mandate (paid)"].astype(str).str.strip().str.upper() == "Y"
            )
            df["_parental_paid_days"] = df["_parental_paid_days"].where(mandate_y, 0.0).fillna(0.0)
    return df


def _json_num(v: object) -> float | None:
    if v is None or (isinstance(v, float) and (math.isnan(v) or math.isinf(v))):
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    if math.isnan(f) or math.isinf(f):
        return None
    return f


def panel_payload(df: pd.DataFrame) -> dict:
    metrics = [m for m in metric_defs(df) if m[0] not in ("_rent30", "_rent50")]  # rent is not part of this site
    metric_keys = [m[0] for m in metrics]
    rows = []
    for _, r in df.iterrows():
        row = {
            "state": r.get("state_name"),
            "stusps": r.get("STUSPS"),
            "party": str(r.get("Party Control") or r.get("Party") or "").strip(),
            "medicaid": str(r.get("Medicaid expansion adopted (Y/N)") or "").strip(),
            "metrics": {k: _json_num(r.get(k)) for k in metric_keys},
        }
        rows.append(row)

    table_cols = [c for c in TABLE_COLUMNS if c in df.columns]
    table = df[table_cols].copy()
    table["State"] = df["state_name"]  # app.js matches rows on this name, so "New_York" would be dropped
    for c in table.columns:
        if c == "State":
            continue
        if table[c].dtype == object:
            continue
        table[c] = table[c].map(lambda v: None if pd.isna(v) else v)

    # Compact correlation matrix for a fixed outcome set
    corr_keys = [
        k
        for k in (
            "_poverty_pct",
            "_uninsured_pct",
            "_child_pov_pct",
            "_le",
            "_violent_per_100k",
            "_median_income",
            "_elec_price_cents",
            "_lead_lmi_burden_pct",
            "_min_wage_hr",
            "_medicaid_n",
            "_sick_ordinal",
        )
        if k in df.columns
    ]
    labels = {k: lab for k, lab in metrics}
    corr = None
    if len(corr_keys) >= 3:
        sub = df[corr_keys].apply(pd.to_numeric, errors="coerce")
        mat = sub.corr(method="pearson")
        corr = {
            "keys": corr_keys,
            "labels": [labels[k] for k in corr_keys],
            "matrix": [
                [None if (isinstance(v, float) and np.isnan(v)) else float(v) for v in row]
                for row in mat.to_numpy().tolist()
            ],
        }

    return {
        "generated_from": CSV_PATH.name,
        "n_states": int(len(df)),
        "metrics": [{"key": k, "label": lab, "higher_is_better": k in GOOD_HIGHER} for k, lab in metrics],
        "party_colors": PARTY_COLORS,
        "states": rows,
        "table": {
            "columns": table_cols,
            "rows": json.loads(table.where(pd.notnull(table), None).to_json(orient="records")),
        },
        "correlation": corr,
        "repo_url": "https://github.com/goldsteinmarcmd/governance-dashboard",
        "streamlit_hint": "streamlit run app.py",
    }


# The bare address forwards to the report. The tags are here so that sharing the bare address shows a preview.
HOME_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Reasonable Future report 2026</title>
<link rel="canonical" href="{SITE_ROOT}2026/">
<link rel="icon" href="favicon.ico?v=2" sizes="16x16 32x32 48x48 64x64">
<link rel="icon" href="icon-192.png?v=2" type="image/png" sizes="192x192">
<link rel="apple-touch-icon" href="apple-touch-icon.png?v=2">
<meta property="og:type" content="website">
<meta property="og:title" content="States run by Democrats protect people more, and get better results">
<meta property="og:description" content="How all 50 states compare on health, poverty, wages, crime and more. Read the 2026 report and check your state.">
<meta property="og:url" content="{SITE_ROOT}">
<meta property="og:image" content="{SITE_ROOT}2026/cards/report-preview.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="Four charts titled States run by Democrats protect people more, and get better results. Each dot is a state, colored by party control and grouped by how many of four protections it has: Medicaid expansion, paid sick leave, paid parental leave and a minimum wage above $7.25. States with all four have fewer uninsured people, less child poverty, longer lives and fewer people in prison or jail.">
<meta name="twitter:card" content="summary_large_image">
<script>try { sessionStorage.setItem("entry_referrer", document.referrer) } catch (e) {}
location.replace("2026/" + location.search + location.hash)</script>
<noscript><meta http-equiv="refresh" content="0; url=2026/"></noscript>
</head>
<body><p><a href="2026/">Read the 2026 report</a></p></body>
</html>
"""

INDEX_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Governance dashboard</title>
  <meta name="description" content="State-level governance and outcomes explorer — Reasonable Future evidence layer." />
  <link rel="canonical" href="{SITE_ROOT}dashboard/" />
  <link rel="icon" href="../favicon.ico?v=2" sizes="16x16 32x32 48x48 64x64" />
  <link rel="icon" href="../icon-192.png?v=2" type="image/png" sizes="192x192" />
  <link rel="apple-touch-icon" href="../apple-touch-icon.png?v=2" />
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,500;9..144,700&family=Source+Sans+3:wght@400;500;600;700&display=swap" rel="stylesheet" />
  <script src="https://cdn.plot.ly/plotly-2.35.2.min.js" charset="utf-8"></script>
  <link rel="stylesheet" href="assets/styles.css" />
</head>
<body>
  <div class="atmosphere" aria-hidden="true"></div>
  <header class="site-header">
    <div class="brand-block">
      <p class="eyebrow">Reasonable Future · evidence layer</p>
      <h1>Governance dashboard</h1>
      <p class="lede">Same yardstick across all 50 states — policy, poverty, health, energy, and more.</p>
    </div>
    <div class="header-actions">
      <a class="btn primary" href="../2026/">Read the 2026 report</a>
      <a class="btn ghost" id="repo-link" href="https://github.com/goldsteinmarcmd/governance-dashboard">GitHub repo</a>
      <a class="btn ghost" href="https://github.com/goldsteinmarcmd/governance-dashboard#evidence-app-streamlit">Full Streamlit app</a>
    </div>
  </header>

  <main>
    <section class="controls" aria-label="Filters">
      <label>
        Metric
        <select id="metric-select"></select>
      </label>
      <label>
        Party control
        <select id="party-filter">
          <option value="all">All</option>
          <option value="Democrat">Democrat</option>
          <option value="Republican">Republican</option>
          <option value="Mixed">Mixed</option>
        </select>
      </label>
      <p class="statline"><span id="state-count">50</span> states · source <code id="source-name">CSV</code></p>
    </section>

    <nav class="tabs" role="tablist" aria-label="Views">
      <button class="tab active" role="tab" aria-selected="true" data-tab="map">US map</button>
      <button class="tab" role="tab" aria-selected="false" data-tab="rank">Rank states</button>
      <button class="tab" role="tab" aria-selected="false" data-tab="compare">Compare</button>
      <button class="tab" role="tab" aria-selected="false" data-tab="corr">Correlation</button>
      <button class="tab" role="tab" aria-selected="false" data-tab="table">Table</button>
    </nav>

    <section id="panel-map" class="panel active" role="tabpanel">
      <h2 id="map-title">Metric by state</h2>
      <div id="chart-map" class="chart"></div>
    </section>
    <section id="panel-rank" class="panel" role="tabpanel" hidden>
      <h2>State ranking</h2>
      <p class="party-key"></p>
      <div id="chart-rank" class="chart tall"></div>
    </section>
    <section id="panel-compare" class="panel" role="tabpanel" hidden>
      <div class="compare-controls">
        <label>
          X axis
          <select id="x-metric"></select>
        </label>
        <label>
          Y axis
          <select id="y-metric"></select>
        </label>
      </div>
      <p class="party-key"></p>
      <div id="chart-compare" class="chart"></div>
    </section>
    <section id="panel-corr" class="panel" role="tabpanel" hidden>
      <h2>Pearson correlation (selected metrics)</h2>
      <div id="chart-corr" class="chart square"></div>
    </section>
    <section id="panel-table" class="panel" role="tabpanel" hidden>
      <h2>State panel (subset)</h2>
      <div class="table-wrap">
        <table id="data-table">
          <thead></thead>
          <tbody></tbody>
        </table>
      </div>
    </section>
  </main>

  <footer class="site-footer">
    <p>Static GitHub Pages build of the governance panel. For filters, policy-vs-outcomes, and the full column set, run the Streamlit app locally: <code>streamlit run app.py</code></p>
    <p><a href="../privacy.html">Privacy</a></p>
  </footer>

  <script src="assets/app.js"></script>
  <script src="../analytics.js" data-privacy="../privacy.html"></script>
</body>
</html>
"""

STYLES_CSS = """:root {
  --ink: #1c2420;
  --muted: #4d5a54;
  --paper: #f3f0e8;
  --paper-2: #e7efe8;
  --line: rgba(28, 36, 32, 0.12);
  --accent: #1f6b57;
  --accent-2: #c45c26;
  --card: rgba(255, 252, 246, 0.78);
  --shadow: 0 18px 50px rgba(28, 36, 32, 0.08);
  --font-display: "Fraunces", Georgia, serif;
  --font-body: "Source Sans 3", "Segoe UI", sans-serif;
}

* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; }
body {
  min-height: 100vh;
  color: var(--ink);
  font-family: var(--font-body);
  background: #e9ebe4;
  position: relative;
}

.atmosphere {
  position: fixed;
  inset: 0;
  z-index: -1;
  background:
    radial-gradient(900px 500px at 12% -10%, rgba(31, 107, 87, 0.22), transparent 60%),
    radial-gradient(700px 420px at 90% 0%, rgba(196, 92, 38, 0.16), transparent 55%),
    linear-gradient(165deg, #f7f4ec 0%, #e8efe9 42%, #dfe7e2 100%);
  animation: drift 18s ease-in-out infinite alternate;
}
@keyframes drift {
  from { filter: hue-rotate(0deg) saturate(1); transform: scale(1); }
  to { filter: hue-rotate(8deg) saturate(1.05); transform: scale(1.02); }
}

.site-header, main, .site-footer {
  width: min(1120px, calc(100% - 2rem));
  margin-inline: auto;
}

.site-header {
  display: grid;
  gap: 1.25rem;
  padding: 2.4rem 0 1.4rem;
  animation: rise 0.7s ease both;
}
@keyframes rise {
  from { opacity: 0; transform: translateY(12px); }
  to { opacity: 1; transform: translateY(0); }
}

.eyebrow {
  margin: 0 0 0.35rem;
  text-transform: uppercase;
  letter-spacing: 0.14em;
  font-size: 0.72rem;
  font-weight: 700;
  color: var(--accent);
}
h1 {
  margin: 0;
  font-family: var(--font-display);
  font-weight: 700;
  font-size: clamp(2.2rem, 5vw, 3.4rem);
  line-height: 1.05;
  letter-spacing: -0.02em;
}
.lede {
  margin: 0.7rem 0 0;
  max-width: 36rem;
  color: var(--muted);
  font-size: 1.05rem;
  line-height: 1.45;
}
.header-actions { display: flex; flex-wrap: wrap; gap: 0.65rem; align-items: start; }
.btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 0.7rem 1rem;
  border-radius: 0.55rem;
  text-decoration: none;
  font-weight: 600;
  border: 1px solid transparent;
  transition: transform 0.15s ease, background 0.15s ease, border-color 0.15s ease;
}
.btn:hover { transform: translateY(-1px); }
.btn.primary { background: var(--accent); color: #f7fffb; }
.btn.ghost { background: transparent; border-color: var(--line); color: var(--ink); }

.controls, .panel, .tabs {
  background: var(--card);
  border: 1px solid var(--line);
  box-shadow: var(--shadow);
  backdrop-filter: blur(8px);
}
.controls {
  display: grid;
  grid-template-columns: 1.4fr 1fr auto;
  gap: 1rem;
  align-items: end;
  padding: 1rem 1.1rem;
  border-radius: 1rem;
  margin-bottom: 1rem;
  animation: rise 0.8s ease 0.08s both;
}
.controls label, .compare-controls label {
  display: grid;
  gap: 0.35rem;
  font-size: 0.78rem;
  font-weight: 700;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  color: var(--muted);
}
select {
  font: inherit;
  font-weight: 500;
  color: var(--ink);
  text-transform: none;
  letter-spacing: 0;
  padding: 0.55rem 0.7rem;
  border-radius: 0.5rem;
  border: 1px solid var(--line);
  background: #fffcf6;
}
.statline {
  margin: 0;
  align-self: center;
  color: var(--muted);
  font-size: 0.92rem;
}
.statline code, .site-footer code {
  font-size: 0.85em;
  background: rgba(28, 36, 32, 0.06);
  padding: 0.1rem 0.35rem;
  border-radius: 0.3rem;
}

.tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 0.35rem;
  padding: 0.45rem;
  border-radius: 999px;
  margin-bottom: 1rem;
  animation: rise 0.85s ease 0.12s both;
}
.tab {
  appearance: none;
  border: 0;
  background: transparent;
  color: var(--muted);
  font: inherit;
  font-weight: 600;
  padding: 0.55rem 0.95rem;
  border-radius: 999px;
  cursor: pointer;
  transition: background 0.15s ease, color 0.15s ease;
}
.tab:hover { color: var(--ink); background: rgba(31, 107, 87, 0.08); }
.tab.active { background: var(--ink); color: #f7f4ec; }

.panel {
  padding: 1.1rem 1.15rem 1.25rem;
  border-radius: 1.1rem;
  margin-bottom: 1.5rem;
  animation: rise 0.9s ease 0.16s both;
}
.panel[hidden] { display: none !important; }
.panel h2 {
  margin: 0 0 0.75rem;
  font-family: var(--font-display);
  font-size: 1.35rem;
  font-weight: 600;
}
.party-key { display: flex; flex-wrap: wrap; gap: 0.3rem 1rem; margin: 0 0 0.6rem; color: var(--muted); font-size: 0.95rem; }
.party-key span { display: inline-flex; align-items: center; gap: 0.4rem; color: var(--ink); }
.party-key i { width: 0.85rem; height: 0.85rem; border-radius: 3px; }
.chart { width: 100%; min-height: 460px; }
.chart.tall { min-height: 720px; }
.chart.square { min-height: 560px; }
.compare-controls {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 1rem;
  margin-bottom: 0.75rem;
}

.table-wrap { overflow: auto; max-height: 70vh; border-radius: 0.7rem; border: 1px solid var(--line); }
table { width: 100%; border-collapse: collapse; font-size: 0.9rem; }
th, td { padding: 0.55rem 0.7rem; border-bottom: 1px solid var(--line); text-align: left; white-space: nowrap; }
th {
  position: sticky;
  top: 0;
  background: #f7f2e8;
  font-size: 0.75rem;
  text-transform: uppercase;
  letter-spacing: 0.03em;
  color: var(--muted);
}
tbody tr:hover { background: rgba(31, 107, 87, 0.06); }

.site-footer {
  padding: 0 0 2.5rem;
  color: var(--muted);
  font-size: 0.92rem;
  line-height: 1.45;
}

@media (max-width: 800px) {
  .controls, .compare-controls { grid-template-columns: 1fr; }
  .tabs { border-radius: 1rem; }
  .chart, .chart.tall, .chart.square { min-height: 380px; }
}
"""

APP_JS = """async function boot() {
  const res = await fetch("data/panel.json", { cache: "no-store" });
  const data = await res.json();
  const metricSelect = document.getElementById("metric-select");
  const partyFilter = document.getElementById("party-filter");
  const xSelect = document.getElementById("x-metric");
  const ySelect = document.getElementById("y-metric");
  const sourceName = document.getElementById("source-name");
  const stateCount = document.getElementById("state-count");
  const repoLink = document.getElementById("repo-link");

  sourceName.textContent = data.generated_from;
  repoLink.href = data.repo_url;

  for (const m of data.metrics) {
    for (const sel of [metricSelect, xSelect, ySelect]) {
      const opt = document.createElement("option");
      opt.value = m.key;
      opt.textContent = m.label;
      sel.appendChild(opt);
    }
  }
  metricSelect.value = data.metrics.find((m) => m.key === "_poverty_pct")?.key || data.metrics[0].key;
  xSelect.value = data.metrics.find((m) => m.key === "_median_income")?.key || data.metrics[0].key;
  ySelect.value = data.metrics.find((m) => m.key === "_le")?.key || data.metrics[Math.min(1, data.metrics.length - 1)].key;

  document.querySelectorAll(".tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".tab").forEach((b) => {
        b.classList.toggle("active", b === btn);
        b.setAttribute("aria-selected", b === btn ? "true" : "false");
      });
      document.querySelectorAll(".panel").forEach((panel) => {
        const on = panel.id === `panel-${btn.dataset.tab}`;
        panel.classList.toggle("active", on);
        panel.hidden = !on;
      });
      render();
    });
  });

  metricSelect.addEventListener("change", render);
  partyFilter.addEventListener("change", render);
  xSelect.addEventListener("change", render);
  ySelect.addEventListener("change", render);

  document.querySelectorAll(".party-key").forEach((el) => {
    el.innerHTML = "Party control in 2026: " + ["Republican", "Mixed", "Democrat"]
      .map((p) => `<span><i style="background:${data.party_colors[p]}"></i>${p}</span>`).join("");
  });

  function filteredStates() {
    const party = partyFilter.value;
    return data.states.filter((s) => party === "all" || s.party === party);
  }

  function metricMeta(key) {
    return data.metrics.find((m) => m.key === key) || { key, label: key, higher_is_better: false };
  }

  function renderMap(states, metric) {
    const meta = metricMeta(metric);
    document.getElementById("map-title").textContent = `${meta.label} by state`;
    const vals = states.map((s) => s.metrics[metric]);
    const plotlyData = [{
      type: "choropleth",
      locationmode: "USA-states",
      locations: states.map((s) => s.stusps),
      z: vals,
      text: states.map((s) => s.state),
      customdata: states.map((s) => [s.party, s.medicaid]),
      colorscale: [[0, "#e3f0ea"], [0.25, "#a9d3c2"], [0.5, "#62ac90"], [0.75, "#2b8064"], [1, "#0a3c2d"]],
      colorbar: { title: { text: meta.label, side: "right" }, thickness: 14 },
      hovertemplate:
        "<b>%{text}</b><br>%{z}<br>Party control: %{customdata[0]}<br>Medicaid: %{customdata[1]}<extra></extra>",
      marker: { line: { color: "#6b7280", width: 0.4 } },
    }];
    const layout = {
      geo: {
        scope: "usa",
        projection: { type: "albers usa" },
        showlakes: false,
        bgcolor: "rgba(0,0,0,0)",
      },
      margin: { t: 10, r: 10, b: 10, l: 10 },
      paper_bgcolor: "rgba(0,0,0,0)",
      font: { family: "Source Sans 3, sans-serif", color: "#1c2420" },
    };
    Plotly.newPlot("chart-map", plotlyData, layout, { responsive: true, displayModeBar: false });
  }

  function renderRank(states, metric) {
    const meta = metricMeta(metric);
    const rows = states
      .map((s) => ({ state: s.state, value: s.metrics[metric], party: s.party }))
      .filter((r) => r.value != null)
      .sort((a, b) => b.value - a.value);
    const colors = rows.map((r) => data.party_colors[r.party] || "#7a7f87");
    Plotly.newPlot(
      "chart-rank",
      [{
        type: "bar",
        orientation: "h",
        x: rows.map((r) => r.value),
        y: rows.map((r) => r.state),
        marker: { color: colors },
        hovertemplate: "<b>%{y}</b><br>%{x}<extra></extra>",
      }],
      {
        margin: { t: 20, r: 20, b: 40, l: 110 },
        paper_bgcolor: "rgba(0,0,0,0)",
        plot_bgcolor: "rgba(0,0,0,0)",
        xaxis: { title: meta.label, gridcolor: "rgba(28,36,32,0.08)" },
        yaxis: { autorange: "reversed", dtick: 1, tickfont: { size: 10 } },
        font: { family: "Source Sans 3, sans-serif", color: "#1c2420" },
      },
      { responsive: true, displayModeBar: false }
    );
  }

  function renderCompare(states) {
    const xKey = xSelect.value;
    const yKey = ySelect.value;
    const xMeta = metricMeta(xKey);
    const yMeta = metricMeta(yKey);
    const rows = states.filter((s) => s.metrics[xKey] != null && s.metrics[yKey] != null);
    Plotly.newPlot(
      "chart-compare",
      [{
        type: "scatter",
        mode: "markers+text",
        x: rows.map((s) => s.metrics[xKey]),
        y: rows.map((s) => s.metrics[yKey]),
        text: rows.map((s) => s.stusps),
        textposition: "top center",
        textfont: { size: 10, color: "#4d5a54" },
        marker: {
          size: 11,
          color: rows.map((s) => data.party_colors[s.party] || "#7a7f87"),
          line: { width: 1, color: "rgba(28,36,32,0.25)" },
        },
        customdata: rows.map((s) => [s.state, s.party]),
        hovertemplate: "<b>%{customdata[0]}</b><br>x=%{x}<br>y=%{y}<br>%{customdata[1]}<extra></extra>",
      }],
      {
        margin: { t: 20, r: 20, b: 60, l: 60 },
        paper_bgcolor: "rgba(0,0,0,0)",
        plot_bgcolor: "rgba(0,0,0,0)",
        xaxis: { title: xMeta.label, gridcolor: "rgba(28,36,32,0.08)", zeroline: false },
        yaxis: { title: yMeta.label, gridcolor: "rgba(28,36,32,0.08)", zeroline: false },
        font: { family: "Source Sans 3, sans-serif", color: "#1c2420" },
      },
      { responsive: true, displayModeBar: false }
    );
  }

  function renderCorr() {
    const corr = data.correlation;
    if (!corr) {
      document.getElementById("chart-corr").innerHTML = "<p>Not enough metrics for correlation.</p>";
      return;
    }
    Plotly.newPlot(
      "chart-corr",
      [{
        type: "heatmap",
        z: corr.matrix,
        x: corr.labels,
        y: corr.labels,
        colorscale: "RdBu",
        zmin: -1,
        zmax: 1,
        hovertemplate: "%{y} vs %{x}<br>r=%{z:.3f}<extra></extra>",
      }],
      {
        margin: { t: 20, r: 20, b: 140, l: 160 },
        paper_bgcolor: "rgba(0,0,0,0)",
        font: { family: "Source Sans 3, sans-serif", color: "#1c2420", size: 11 },
        xaxis: { tickangle: -35 },
      },
      { responsive: true, displayModeBar: false }
    );
  }

  function renderTable(states) {
    const allowed = new Set(states.map((s) => s.state));
    const cols = data.table.columns;
    const thead = document.querySelector("#data-table thead");
    const tbody = document.querySelector("#data-table tbody");
    thead.innerHTML = `<tr>${cols.map((c) => `<th>${c}</th>`).join("")}</tr>`;
    const rows = data.table.rows.filter((r) => allowed.has(r.State));
    tbody.innerHTML = rows
      .map((r) => `<tr>${cols.map((c) => `<td>${formatCell(r[c])}</td>`).join("")}</tr>`)
      .join("");
  }

  function formatCell(v) {
    if (v == null || v === "") return "—";
    if (typeof v === "number") {
      if (Number.isInteger(v)) return v.toLocaleString("en-US");
      return v.toLocaleString("en-US", { maximumFractionDigits: 2 });
    }
    return String(v);
  }

  function render() {
    const states = filteredStates();
    stateCount.textContent = String(states.length);
    const active = document.querySelector(".tab.active")?.dataset.tab || "map";
    const metric = metricSelect.value;
    if (active === "map") renderMap(states, metric);
    if (active === "rank") renderRank(states, metric);
    if (active === "compare") renderCompare(states);
    if (active === "corr") renderCorr();
    if (active === "table") renderTable(states);
  }

  render();
}

boot().catch((err) => {
  document.body.insertAdjacentHTML(
    "afterbegin",
    `<p style="padding:1rem;color:#8b1e1e">Failed to load dashboard data: ${err}</p>`
  );
});
"""


def write_site(payload: dict) -> None:
    dashboard = OUT_DIR / "dashboard"
    assets = dashboard / "assets"
    data_dir = dashboard / "data"
    assets.mkdir(parents=True, exist_ok=True)
    data_dir.mkdir(parents=True, exist_ok=True)

    for folder, page in ((OUT_DIR, HOME_HTML), (dashboard, INDEX_HTML)):
        (folder / "index.html").write_text(page.replace("{SITE_ROOT}", REPORT_URL.removesuffix("2026/")), encoding="utf-8")
    (assets / "styles.css").write_text(STYLES_CSS, encoding="utf-8")
    (assets / "app.js").write_text(APP_JS, encoding="utf-8")
    shutil.copytree(HERE / "site", OUT_DIR, dirs_exist_ok=True)
    (data_dir / "panel.json").write_text(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    # GitHub Pages project sites need no jekyll interference for JSON.
    (OUT_DIR / ".nojekyll").write_text("", encoding="utf-8")


def main() -> None:
    if not CSV_PATH.exists():
        raise SystemExit(f"Missing CSV: {CSV_PATH}")
    df = load_panel()
    payload = panel_payload(df)
    write_site(payload)
    print(f"Wrote GitHub Pages site to {OUT_DIR} ({payload['n_states']} states, {len(payload['metrics'])} metrics)")


if __name__ == "__main__":
    main()
