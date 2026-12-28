#!/usr/bin/env python3
"""Build the 2026 end-of-year report into docs/2026/ (served by GitHub Pages).

    python3 build_year_report.py            # docs/2026/ with pages, data and share cards
    python3 build_year_report.py --no-cards # skip the PNG cards (faster while editing)
    python3 build_year_report.py --preview report-preview.html   # one self-contained file

Every number in the prose is computed here from the panel CSV and dropped into
report/2026/template.html, so the words cannot drift from the data.
"""
from __future__ import annotations

import argparse
import base64
import csv
import html
import json
import re
import shutil
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from statistics import median

from check_data import CSV_PATH, check, num
from governance_sources import ACS_PERIOD, EIA_ELECTRICITY_YEAR, LE_YEAR, LEAD_ENERGY_BURDEN_YEAR, PARTY_COLORS, UCR_YEAR
from governance_sources import NCES_FISCAL_YEAR, REPORT_URL, URL_BJS_JAILS, URL_FBI_CDE, URL_NCES_NPEFS
from refresh_violent_crime_ucr import US, load_crime

HERE = Path(__file__).resolve().parent
SRC = HERE / "report" / "2026"
OUT = HERE / "docs" / "2026"
SITE_URL = REPORT_URL
FEDERAL_MIN_WAGE = 7.25

STATES = dict(
    line.split(":")
    for line in """Alabama:AL Alaska:AK Arizona:AZ Arkansas:AR California:CA Colorado:CO Connecticut:CT
Delaware:DE Florida:FL Georgia:GA Hawaii:HI Idaho:ID Illinois:IL Indiana:IN Iowa:IA Kansas:KS Kentucky:KY
Louisiana:LA Maine:ME Maryland:MD Massachusetts:MA Michigan:MI Minnesota:MN Mississippi:MS Missouri:MO
Montana:MT Nebraska:NE Nevada:NV New_Hampshire:NH New_Jersey:NJ New_Mexico:NM New_York:NY North_Carolina:NC
North_Dakota:ND Ohio:OH Oklahoma:OK Oregon:OR Pennsylvania:PA Rhode_Island:RI South_Carolina:SC
South_Dakota:SD Tennessee:TN Texas:TX Utah:UT Vermont:VT Virginia:VA Washington:WA West_Virginia:WV
Wisconsin:WI Wyoming:WY""".split()
)

# Equal-size tile map: row, column. Every state gets the same area, so small states stay readable.
TILES = {
    code: (r, c)
    for r, line in enumerate(
        (
            "AK . . . . . . . . . ME",
            ". . . . . WI . . . VT NH",
            "WA ID MT ND MN IL MI . NY MA .",
            "OR NV WY SD IA IN OH PA NJ CT RI",
            "CA UT CO NE MO KY WV VA MD DE .",
            ". AZ NM KS AR TN NC SC . . .",
            ". . . OK LA MS AL GA . . .",
            "HI . . TX . . . . FL . .",
        )
    )
    for c, code in enumerate(line.split())
    if code != "."
}

# key, CSV column prefix, label, kind, which direction is better, vintage, source, url
METRICS = (
    ("unins", "Uninsured rate", "People with no health insurance", "pct", "low", ACS_PERIOD, "Census ACS B27001",
     "https://data.census.gov/table/ACSDT5Y2024.B27001"),
    ("child", "Child poverty rate", "Children in poverty", "pct", "low", ACS_PERIOD, "Census ACS B17001",
     "https://data.census.gov/table/ACSDT5Y2024.B17001"),
    ("life", "Life Expectancy (", "Life expectancy", "yrs", "high", LE_YEAR, "CDC NCHS",
     "https://www.cdc.gov/nchs/data-visualization/state-life-expectancy/2024.htm"),
    ("wage", "Minimum Wage (", "Minimum wage", "usd", "high", "Dec. 31, 2026", "U.S. Department of Labor",
     "https://www.dol.gov/agencies/whd/minimum-wage/state"),
    ("income", "Median Income", "Median household income", "usd0", "high", ACS_PERIOD, "Census ACS B19013",
     "https://data.census.gov/table/ACSDT5Y2024.B19013"),
    ("crime", "Violent crime rate", "Violent crimes per 100,000 people", "n0", "low", UCR_YEAR, "FBI estimates", URL_FBI_CDE),
    ("prison", "Incarceration Rate", "In prison or jail per 100,000 people", "n0", "low", "2023–24",
     "Bureau of Justice Statistics", URL_BJS_JAILS),
    ("noint", "No internet access", "Homes with no internet", "pct", "low", ACS_PERIOD, "Census ACS B28002",
     "https://data.census.gov/table/ACSDT5Y2024.B28002"),
    ("energy", "LMI energy burden (LEAD", "Income spent on energy, lower-income homes", "pct1", "low",
     LEAD_ENERGY_BURDEN_YEAR, "DOE LEAD Tool", "https://www.energy.gov/scep/slsc/lead-tool"),
    ("college", "With a Bachelor's", "Adults with a bachelor’s degree", "pct", "high", ACS_PERIOD, "Census ACS S1501",
     "https://data.census.gov/table/ACSST5Y2024.S1501"),
    ("pov", "Poverty Rate", "People in poverty", "pct", "low", ACS_PERIOD, "Census ACS B17001",
     "https://data.census.gov/table/ACSDT5Y2024.B17001"),
    ("power", "Residential electricity price", "Price of electricity", "cents", "low", EIA_ELECTRICITY_YEAR,
     "EIA Form 861", "https://www.eia.gov/electricity/state/"),
    ("school", "With a High School", "Adults who finished high school", "pct", "high", ACS_PERIOD, "Census ACS S1501",
     "https://data.census.gov/table/ACSST5Y2024.S1501"),
    ("fund", "Education funding per capita", "School funding per person under 25", "usd0", "high",
     f"FY {NCES_FISCAL_YEAR}", "NCES school finance survey", URL_NCES_NPEFS),
)
# Same colors as the dashboard. Nothing else in the report may be red, blue or purple.
PARTY = {
    "Republican": {"color": PARTY_COLORS["Republican"], "control": "Republican control"},
    "Mixed": {"color": PARTY_COLORS["Mixed"], "control": "Mixed control"},
    "Democrat": {"color": PARTY_COLORS["Democrat"], "control": "Democratic control"},
}
# Shown for each state, on the page and on its card, in the order of METRICS.
CARD_METRICS = ("unins", "child", "life", "wage", "income", "crime", "prison", "noint", "energy", "college")

PROTECTIONS = (
    ("med", "Medicaid expansion"),
    ("sick", "Paid sick leave law"),
    ("parent", "Paid parental leave, paying now"),
    ("wage", "Minimum wage above $7.25"),
)


def fixed(v: float, places: int) -> str:
    """Round exact halves up, like JavaScript's toFixed, so cards and page never disagree."""
    return f"{Decimal(v).quantize(Decimal(1).scaleb(-places), ROUND_HALF_UP):,}"


def fmt(kind: str, v: float) -> str:
    return {
        "pct": f"{fixed(v, 1)}%",
        "pct1": f"{fixed(v, 1)}%",
        "yrs": f"{fixed(v, 1)} years",
        "usd": f"${fixed(v, 2)}",
        "usd0": f"${fixed(v, 0)}",
        "cents": f"{fixed(v, 1)}¢/kWh",
        "n0": fixed(v, 0),
    }[kind]


def load() -> dict:
    with CSV_PATH.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    errors = check(rows)
    if errors:
        raise SystemExit("Data checks failed; run check_data.py:\n" + "\n".join(errors))

    def col(prefix: str) -> str:
        return next(c for c in rows[0] if c.startswith(prefix))

    crime = load_crime()
    before = str(int(UCR_YEAR) - 1)
    states = []
    for r in rows:
        code = STATES[r["State"]]
        v = {k: num(r[col(p)]) for k, p, *_ in METRICS}
        adults = num(r[col("Population over the age")])
        v["college"], v["school"] = (round(100 * v[k] / adults, 2) for k in ("college", "school"))
        v["prison"] = round(v["prison"] * 1000)  # stored as a percent; shown per 100,000
        sick = r["Sick Leave Mandate (paid)"]
        p = {
            "med": r[col("Medicaid expansion")] == "Y",
            "sick": sick in ("Y", "Partial"),
            "parent": r["Parental Leave Mandate (paid)"] == "Y",
            "wage": v["wage"] > FEDERAL_MIN_WAGE,
        }
        states.append(
            {
                "id": code,
                "name": r["State"].replace("_", " "),
                "tile": TILES[code],
                "party": r["Party Control"],
                "pop": int(num(r[col("Population (ACS")])),
                "uninsN": int(num(r[col("Uninsured population")])),
                "povN": int(num(r[col("Number in Poverty")])),
                "crimeBefore": round(crime[r["State"].replace("_", " ")][before][1], 1),
                "sickPartial": sick == "Partial",
                "v": v,
                "p": p,
                "n": sum(p.values()),
            }
        )
    metrics = []
    for key, _, label, kind, better, vintage, source, url in METRICS:
        vals = [s["v"][key] for s in states]
        metrics.append(
            {
                "key": key, "label": label, "kind": kind, "better": better, "vintage": vintage,
                "source": source, "url": url, "median": round(median(vals), 2), "card": key in CARD_METRICS,
            }
        )
        # Competition ranking, 1 = best. Ties share the better rank and are flagged as ties.
        for s in states:
            x = s["v"][key]
            s.setdefault("rank", {})[key] = 1 + sum((y < x) if better == "low" else (y > x) for y in vals)
            s.setdefault("tie", {})[key] = vals.count(x) > 1
    return {
        "states": states,
        "metrics": metrics,
        "protections": [{"key": k, "label": lab} for k, lab in PROTECTIONS],
        "party": PARTY,
        "crimeYears": [before, UCR_YEAR],
        "crimeUS": [round(crime[US][y][1], 1) for y in (before, UCR_YEAR)],
        "url": SITE_URL,
    }


def words(n: int) -> str:
    small = "zero one two three four five six seven eight nine ten eleven twelve".split()
    return small[n] if n < len(small) else str(n)


def listing(names: list[str]) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def party_split(group: list[dict]) -> str:
    """'ten had Democratic control and one was mixed', leaving out parties with no states."""
    parts = []
    for party, one, many in (
        ("Democrat", "was under Democratic control", "were under Democratic control"),
        ("Republican", "was under Republican control", "were under Republican control"),
        ("Mixed", "was mixed", "were mixed"),
    ):
        n = sum(s["party"] == party for s in group)
        if n:
            parts.append(f"{words(n)} {one if n == 1 else many}")
    return listing(parts)


def facts(data: dict) -> dict[str, str]:
    st = data["states"]
    before = data["crimeYears"][0]
    pop = sum(s["pop"] for s in st)
    by = {s["id"]: s for s in st}

    def ends(key: str) -> tuple[dict, dict]:
        o = sorted(st, key=lambda s: s["v"][key])
        return o[0], o[-1]

    def med(key: str, group: list[dict]) -> float:
        return median(s["v"][key] for s in group)

    hold = [s for s in st if not s["p"]["med"]]
    floor = [s for s in st if s["v"]["wage"] == FEDERAL_MIN_WAGE]
    fifteen = [s for s in st if s["v"]["wage"] >= 15]
    all4, none = [s for s in st if s["n"] == 4], [s for s in st if s["n"] == 0]
    kids20 = [s for s in st if s["v"]["child"] >= 20]
    u_lo, u_hi = ends("unins")
    c_lo, c_hi = ends("child")
    l_lo, l_hi = ends("life")
    w_hi = ends("wage")[1]
    p_hi = ends("power")[1]
    e_order = sorted(st, key=lambda s: -s["v"]["energy"])
    p_order = sorted(st, key=lambda s: s["v"]["power"])
    la = by["LA"]
    if not all(s["v"]["child"] > s["v"]["pov"] for s in st):
        raise SystemExit("The 'in every state' child poverty headline is no longer true; rewrite it.")
    if med("prison", all4) * 2 >= med("prison", none):
        raise SystemExit("The protections text says incarceration is less than half the rate; it no longer is.")
    for key, best in (("unins", min), ("child", min), ("life", max), ("prison", min)):
        by_n = [med(key, [s for s in st if s["n"] == n]) for n in range(5)]
        if best(by_n) != by_n[4] or (max if best is min else min)(by_n) != by_n[0]:
            raise SystemExit(f"'The more protections, the better the outcomes' no longer fits {key}; rewrite that headline.")
    rep, dem = ([s for s in st if s["party"] == p] for p in ("Republican", "Democrat"))
    if sum(s["n"] for s in dem) / len(dem) <= sum(s["n"] for s in rep) / len(rep):
        raise SystemExit("'States run by Democrats protect people more' is no longer true; rewrite that headline.")
    for key, sign in (("unins", -1), ("child", -1), ("life", 1), ("prison", -1)):
        if sign * med(key, dem) <= sign * med(key, rep):
            raise SystemExit(f"'States run by Democrats get better results' no longer fits {key}; rewrite that headline.")
    if any(s["p"]["med"] for s in none):
        raise SystemExit("Inconsistent protections count.")

    v_lo, v_hi = ends("crime")
    change = {s["name"]: s["v"]["crime"] / s["crimeBefore"] - 1 for s in st}
    up, flat = ([n for n, x in change.items() if test(x)] for test in (lambda x: x >= 0.005, lambda x: abs(x) < 0.005))
    j_order = sorted(st, key=lambda s: -s["v"]["prison"])
    j_hi, j_lo = j_order[0], j_order[-1]
    most, least = med("crime", j_order[:10]), med("crime", j_order[-10:])
    if not most > least:
        raise SystemExit("The 'lock up the most people' finding is no longer true; rewrite that section.")
    k_order = sorted(st, key=lambda s: -s["v"]["child"])
    k_most, k_least = med("crime", k_order[:10]), med("crime", k_order[-10:])
    ms, ak = by["MS"], by["AK"]
    mid = med("child", st)
    if not (k_most > k_least and k_order[0] is ms and ms["v"]["crime"] < data["crimeUS"][1]
            and v_hi is ak and ak["v"]["child"] < mid):
        raise SystemExit("The child poverty and violent crime text is no longer true; rewrite that section.")
    f_order = sorted(st, key=lambda s: -s["v"]["fund"])
    f_hi, f_lo = f_order[0], f_order[-1]
    f_most, f_least = med("pov", f_order[:10]), med("pov", f_order[-10:])
    ny = by["NY"]
    if not (f_most < f_least and f_order[1] is ny and ny["v"]["pov"] > med("pov", st) > f_lo["v"]["pov"]):
        raise SystemExit("The school funding and poverty text is no longer true; rewrite that section.")
    b_lo, b_hi = ends("college")
    h_lo, h_hi = ends("school")

    return {
        "ALL4": words(len(all4)), "ALL4_CAP": words(len(all4)).capitalize(),
        "NONE": words(len(none)), "NONE_CAP": words(len(none)).capitalize(),
        "ALL4_PARTY": party_split(all4), "NONE_PARTY": party_split(none),
        "ALL4_LIST": listing([s["name"] for s in all4]), "NONE_LIST": listing([s["name"] for s in none]),
        "POV_M": f"{sum(s['povN'] for s in st) / 1e6:.1f} million",
        "POV_IN": f"1\u00a0in\u00a0{round(pop / sum(s['povN'] for s in st))}",
        "UNINS_M": f"{sum(s['uninsN'] for s in st) / 1e6:.1f} million",
        "UNINS_IN": f"1\u00a0in\u00a0{round(pop / sum(s['uninsN'] for s in st))}",
        "U_HI": u_hi["name"], "U_HI_V": fmt("pct", u_hi["v"]["unins"]),
        "U_LO": u_lo["name"], "U_LO_V": fmt("pct", u_lo["v"]["unins"]),
        "U_RATIO": f"{u_hi['v']['unins'] / u_lo['v']['unins']:.1f}×",
        "L_HI": l_hi["name"], "L_HI_V": f"{l_hi['v']['life']:.1f}", "L_LO": l_lo["name"],
        "L_LO_V": f"{l_lo['v']['life']:.1f}", "L_GAP": f"{l_hi['v']['life'] - l_lo['v']['life']:.1f} years",
        "L_YEAR": LE_YEAR,
        "HOLD_N": words(len(hold)), "HOLD_CAP": words(len(hold)).capitalize(),
        "HOLD_POP": f"{100 * sum(s['pop'] for s in hold) / pop:.0f}%",
        "HOLD_UNINS": f"{100 * sum(s['uninsN'] for s in hold) / sum(s['uninsN'] for s in st):.0f}%",
        "HOLD_MED": fmt("pct", med("unins", hold)),
        "EXP_MED": fmt("pct", med("unins", [s for s in st if s["p"]["med"]])),
        "OK_V": fmt("pct", by["OK"]["v"]["unins"]), "WI_V": fmt("pct", by["WI"]["v"]["unins"]),
        "FLOOR_N": str(len(floor)), "FLOOR_CAP": "Twenty" if len(floor) == 20 else str(len(floor)),
        "FLOOR_POP": f"{100 * sum(s['pop'] for s in floor) / pop:.0f}%",
        "FIFTEEN_N": str(len(fifteen)), "FIFTEEN_POP": f"{100 * sum(s['pop'] for s in fifteen) / pop:.0f}%",
        "W_HI": w_hi["name"], "W_HI_V": fmt("usd", w_hi["v"]["wage"]),
        "W_YEAR": f"${FEDERAL_MIN_WAGE * 2080:,.0f}",
        "C_HI": c_hi["name"], "C_HI_V": fmt("pct", c_hi["v"]["child"]), "C_HI_IN": f"1 in {round(100 / c_hi['v']['child'])}",
        "C_LO": c_lo["name"], "C_LO_V": fmt("pct", c_lo["v"]["child"]), "C_LO_IN": f"1 in {round(100 / c_lo['v']['child'])}",
        "KIDS20_N": words(len(kids20)), "KIDS20_LIST": listing([s["name"] for s in kids20]),
        "P_HI": p_hi["name"], "P_HI_V": f"{p_hi['v']['power']:.1f}¢", "P_HI_E": fmt("pct1", p_hi["v"]["energy"]),
        "LA_P": f"{la['v']['power']:.1f}¢", "LA_P_RANK": str(1 + p_order.index(la)),
        "LA_E": fmt("pct1", la["v"]["energy"]), "LA_E_RANK": str(1 + e_order.index(la)),
        "E_TOP": e_order[0]["name"], "E_TOP_V": fmt("pct1", e_order[0]["v"]["energy"]),
        "E_2": e_order[1]["name"], "E_2_V": fmt("pct1", e_order[1]["v"]["energy"]),
        "G_P0": fmt("n0", med("prison", none)), "G_P4": fmt("n0", med("prison", all4)),
        "G_U0": fmt("pct", med("unins", none)), "G_U4": fmt("pct", med("unins", all4)),
        "G_C0": fmt("pct", med("child", none)), "G_C4": fmt("pct", med("child", all4)),
        "G_L0": f"{med('life', none):.1f}", "G_L4": f"{med('life', all4):.1f}",
        "V_FELL": str(sum(x <= -0.005 for x in change.values())), "V_UP": listing(up), "V_FLAT": listing(flat),
        "V_US0": f"{data['crimeUS'][0]:.0f}", "V_US1": f"{data['crimeUS'][1]:.0f}", "V_Y0": before, "V_Y1": UCR_YEAR,
        "V_HI": v_hi["name"], "V_HI_V": fmt("n0", v_hi["v"]["crime"]), "V_LO": v_lo["name"], "V_LO_V": fmt("n0", v_lo["v"]["crime"]),
        "J_HI": j_hi["name"], "J_HI_V": fmt("n0", j_hi["v"]["prison"]), "J_HI_IN": f"1 in {round(1e5 / j_hi['v']['prison'])}",
        "J_LO": j_lo["name"], "J_LO_V": fmt("n0", j_lo["v"]["prison"]), "J_LO_IN": f"1 in {round(1e5 / j_lo['v']['prison'])}",
        "J_MOST": f"{most:.0f}", "J_LEAST": f"{least:.0f}",
        "B_HI": b_hi["name"], "B_HI_V": fmt("pct", b_hi["v"]["college"]), "B_LO": b_lo["name"], "B_LO_V": fmt("pct", b_lo["v"]["college"]),
        "H_HI": h_hi["name"], "H_HI_V": fmt("pct", h_hi["v"]["school"]), "H_LO": h_lo["name"], "H_LO_V": fmt("pct", h_lo["v"]["school"]),
        "K_MOST": f"{k_most:.0f}", "K_LEAST": f"{k_least:.0f}",
        "F_HI": f_hi["name"], "F_HI_V": fmt("usd0", f_hi["v"]["fund"]), "F_LO": f_lo["name"], "F_LO_V": fmt("usd0", f_lo["v"]["fund"]),
        "F_MOST": fmt("pct", f_most), "F_LEAST": fmt("pct", f_least), "F_YEAR": NCES_FISCAL_YEAR,
        "ACS": ACS_PERIOD,
    }


def fill(text: str, values: dict[str, str]) -> str:
    def sub(m: re.Match) -> str:
        return html.escape(values[m.group(1)], quote=False)

    return re.sub(r"\{\{([A-Z0-9_]+)\}\}", sub, text)


def timeline_html() -> str:
    events = json.loads((SRC / "timeline.json").read_text(encoding="utf-8"))
    return "\n".join(
        f'<li class="{html.escape(e["kind"])}"><time>{html.escape(e["when"])}</time><div>'
        f'<h3>{html.escape(e["title"])}</h3><p>{html.escape(e["text"])} '
        f'<a href="{html.escape(e["url"])}">{html.escape(e["source"])}</a></p></div></li>'
        for e in events
    )


def sources_html(data: dict) -> str:
    return "\n".join(
        f'<tr><td>{html.escape(m["label"])}</td><td>{html.escape(m["vintage"])}</td>'
        f'<td><a href="{html.escape(m["url"])}">{html.escape(m["source"])}</a></td></tr>'
        for m in data["metrics"]
    )


def render(data: dict, values: dict[str, str]) -> str:
    page = (SRC / "template.html").read_text(encoding="utf-8")
    page = page.replace("<!--TIMELINE-->", timeline_html()).replace("<!--SOURCES-->", sources_html(data))
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    return fill(page, values).replace("/*DATA*/", payload)


STATE_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{name}, end of 2026</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{url}{code}/">
<link rel="icon" href="../../favicon.ico?v=2" sizes="16x16 32x32 48x48 64x64">
<link rel="icon" href="../../icon-192.png?v=2" type="image/png" sizes="192x192">
<link rel="apple-touch-icon" href="../../apple-touch-icon.png?v=2">
<meta property="og:type" content="article">
<meta property="og:title" content="{name}: {n} of 4 basic protections, end of 2026">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="{url}{code}/">
<meta property="og:image" content="{url}cards/{code}-wide.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{desc}">
<meta name="twitter:card" content="summary_large_image">
<script>try {{ sessionStorage.setItem("entry_referrer", document.referrer) }} catch (e) {{}}
location.replace("../" + (location.search ? location.search + "&" : "?") + "state={CODE}#your-state")</script>
</head>
<body><p><a href="../?state={CODE}#your-state">See {name} in the 2026 report</a></p></body>
</html>
"""


def write_state_pages(data: dict) -> None:
    for s in data["states"]:
        v = s["v"]
        desc = (
            f"{s['name']}: {fmt('pct', v['unins'])} have no health insurance, {fmt('pct', v['child'])} of children "
            f"are in poverty, minimum wage {fmt('usd', v['wage'])}."
        )
        d = OUT / s["id"].lower()
        d.mkdir(parents=True, exist_ok=True)
        (d / "index.html").write_text(
            STATE_PAGE.format(
                name=s["name"], n=s["n"], desc=desc, url=SITE_URL, code=s["id"].lower(), CODE=s["id"]
            ),
            encoding="utf-8",
        )


def inline(page: str) -> str:
    """One self-contained file, for previewing without a server."""
    css = (SRC / "report.css").read_text(encoding="utf-8")
    for font in ("Archivo", "SourceSans3"):
        b64 = base64.b64encode((SRC / "fonts" / f"{font}.woff2").read_bytes()).decode()
        css = css.replace(f"fonts/{font}.woff2", f"data:font/woff2;base64,{b64}")
    js = (SRC / "report.js").read_text(encoding="utf-8")
    page = page.replace('<link rel="stylesheet" href="report.css">', f"<style>{css}</style>")
    page = re.sub(r'<script src="../analytics.js"[^>]*></script>\n?', "", page)
    page = re.sub(r'<link rel="(?:icon|apple-touch-icon)"[^>]*>\n?', "", page)
    return page.replace('<script src="report.js"></script>', f"<script>{js}</script>")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-cards", action="store_true")
    ap.add_argument("--preview", type=Path, help="also write a single self-contained HTML file")
    args = ap.parse_args()

    data = load()
    values = facts(data)
    page = render(data, values)
    left = re.findall(r"\{\{[^}]*\}\}|/\*DATA\*/|<!--(?:TIMELINE|SOURCES)-->", page)
    if left:
        raise SystemExit(f"Unfilled placeholders: {left}")

    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "fonts").mkdir(parents=True)
    (OUT / "index.html").write_text(page.replace("{SITE_URL}", SITE_URL), encoding="utf-8")
    for name in ("report.css", "report.js"):
        shutil.copy(SRC / name, OUT / name)
    for f in (SRC / "fonts").iterdir():
        if f.suffix in (".woff2", ".txt"):
            shutil.copy(f, OUT / "fonts" / f.name)
    with CSV_PATH.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))
    keep = [i for i, name in enumerate(rows[0]) if not name.startswith("Rent burden")]  # rent is not part of this site
    with (OUT / "state-data.csv").open("w", newline="", encoding="utf-8") as f:
        csv.writer(f, lineterminator="\n").writerows([r[i] for i in keep] for r in rows)
    shutil.copytree(HERE / "site", OUT.parent, dirs_exist_ok=True)
    write_state_pages(data)
    if not args.no_cards:
        from report_cards import write_cards

        write_cards(data, values, OUT / "cards")
    if args.preview:
        args.preview.write_text(inline(page.replace("{SITE_URL}", SITE_URL)), encoding="utf-8")
    print(f"Wrote {OUT} ({len(data['states'])} states)")


if __name__ == "__main__":
    main()
