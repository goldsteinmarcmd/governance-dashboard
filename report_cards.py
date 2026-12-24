"""Share images for the year report, drawn with Pillow so they always match the data.

Portrait cards (1080x1350) are for feeds. Wide cards (1200x630) are link previews.
"""
from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path
from statistics import median

from PIL import Image, ImageDraw, ImageFont

from governance_sources import PARTY_COLORS, REPORT_URL

FONTS = Path(__file__).resolve().parent / "report" / "2026" / "fonts"
DEEP, INK, WHITE, GOLD = "#1b1d22", "#1a1c20", "#ffffff", "#ffd23f"
MUTED, LINE, GREY, SOFT = "#565b64", "#dddfe4", "#989da7", "#c3c7cf"
SITE = REPORT_URL.split("//")[-1].rstrip("/")
UP = 2  # draw at twice the size, then shrink, for smooth circles and corners


@lru_cache(maxsize=None)
def font(name: str, size: int, weight: int) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(str(FONTS / f"{name}.ttf"), size * UP)
    f.set_variation_by_axes([weight])
    return f


class Card:
    def __init__(self, w: int, h: int, ground: str) -> None:
        self.w, self.h = w, h
        self.im = Image.new("RGB", (w * UP, h * UP), ground)
        self.d = ImageDraw.Draw(self.im)

    def box(self, x, y, w, h, fill=None, r=0, line=None, lw=2):
        self.d.rounded_rectangle(
            [x * UP, y * UP, (x + w) * UP - 1, (y + h) * UP - 1], r * UP, fill, line, round(lw * UP) if line else 0
        )

    def dot(self, x, y, r, fill, line=None, lw=2):
        self.d.ellipse([(x - r) * UP, (y - r) * UP, (x + r) * UP, (y + r) * UP], fill, line, round(lw * UP) if line else 0)

    def rule(self, x1, y1, x2, y2, fill, lw=2):
        self.d.line([x1 * UP, y1 * UP, x2 * UP, y2 * UP], fill, round(lw * UP))

    def text(self, x, y, s, size, fill=INK, weight=400, head=False, anchor="ls"):
        self.d.text((x * UP, y * UP), s, fill, font("Archivo" if head else "SourceSans3", size, weight), anchor)

    @staticmethod
    def width(s, size, weight=400, head=False) -> float:
        return font("Archivo" if head else "SourceSans3", size, weight).getlength(s) / UP

    def para(self, x, y, s, size, width, fill=INK, weight=400, head=False, lead=1.3) -> float:
        """Wrapped text; y is the first baseline. Returns the baseline after the last line."""
        line = ""
        for word in s.split():
            trial = f"{line} {word}".strip()
            if line and self.width(trial, size, weight, head) > width:
                self.text(x, y, line, size, fill, weight, head)
                y += size * lead
                line = word
            else:
                line = trial
        self.text(x, y, line, size, fill, weight, head)
        return y + size * lead

    def mark(self, x, y, yes, size=22, on=GOLD, off=GREY):
        k = size / 20
        pts = [(3, 10.5), (7.5, 15), (17, 5.5)] if yes else None
        if yes:
            self.d.line([((x + a * k) * UP, (y + b * k) * UP) for a, b in pts], on, round(3.4 * k * UP), "curve")
        else:
            self.rule(x + 4 * k, y + 4 * k, x + 16 * k, y + 16 * k, off, 3.2 * k)
            self.rule(x + 16 * k, y + 4 * k, x + 4 * k, y + 16 * k, off, 3.2 * k)

    def save(self, path: Path) -> None:
        im = self.im.resize((self.w, self.h), Image.LANCZOS)
        # Median cut can drop a color used in only a few spots, so the party colors are always kept.
        keep = [int(h[i:i + 2], 16) for h in (*PARTY_COLORS.values(), GOLD, INK, WHITE) for i in (1, 3, 5)]
        cut = im.quantize(200, Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).getpalette()[:600]
        pal = Image.new("P", (1, 1))
        pal.putpalette(keep + cut)
        im.quantize(palette=pal, dither=Image.Dither.NONE).save(path, optimize=True)


def tint(hex_: str, t: float) -> str:
    return "#" + "".join(f"{round(255 - (255 - int(hex_[i:i + 2], 16)) * t):02x}" for i in (1, 3, 5))


def light(hex_: str) -> float:
    rgb = [int(hex_[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = (x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def ink_on(hex_: str) -> str:
    """White or near-black, whichever reads better on this colour."""
    return WHITE if 1.05 / (light(hex_) + 0.05) >= (light(hex_) + 0.05) / (light(INK) + 0.05) else INK


def hue(data, s) -> str:
    return data["party"][s["party"]]["color"]


def pin(c: Card, x, y, r, fill) -> None:
    """The state a card is about: its party colour, ringed in ink and gold."""
    c.dot(x, y, r + 6, GOLD)
    c.dot(x, y, r + 1, fill, INK, 3)


def tiles(c: Card, data, x, y, w):
    gap = w * 0.008
    z = (w - gap * 10) / 11
    for s in data["states"]:
        r, k = s["tile"]
        tx, ty, n = x + k * (z + gap), y + r * (z + gap), s["n"]
        fill = hue(data, s)
        ink = ink_on(fill)
        c.box(tx, ty, z, z, fill, z * 0.12)
        c.text(tx + z / 2, ty + z * 0.55, s["id"], round(z * 0.35), ink, 700, anchor="ms")
        for i in range(4):
            cx = tx + z / 2 + (i - 1.5) * z * 0.19
            c.dot(cx, ty + z * 0.75, z * 0.066, ink if i < n else None, ink, 1.2)
    return y + 8 * z + 7 * gap


def dot_key(c: Card, x, y, size=26) -> None:
    for i in range(4):
        c.dot(x + size * (0.32 + i * 0.8), y - size * 0.32, size * 0.28, INK if i < 3 else None, INK, 1.5)
    c.text(x + size * 3.5, y, "Filled dots are protections in force", size)


def party_key(c: Card, data, x, y, size=26, lead="Party control in 2026") -> None:
    if lead:
        c.text(x, y, lead, size, INK, 600)
        x += c.width(lead, size, 600) + size * 0.8
    for name, party in data["party"].items():
        c.box(x, y - size * 0.72, size * 0.8, size * 0.8, party["color"], 4)
        c.text(x + size * 1.1, y, name, size)
        x += size * 1.1 + c.width(name, size) + size


def foot(c: Card, dark: bool, note: str = "") -> None:
    if note:
        c.para(64, c.h - 132, note, 24, c.w - 128, "#d3d6dd" if dark else MUTED, lead=1.25)
    c.box(0, c.h - 74, c.w, 74, GOLD)
    c.text(64, c.h - 28, SITE, 28, INK, 700)


def top(c: Card, title: str, size: int, fill: str, y: int = 158) -> float:
    c.text(64, 84, "Reasonable Future report, 2026", 28, GOLD if fill == WHITE else MUTED, 700, True)
    return c.para(64, y, title, size, c.w - 128, fill, 800, True, 1.08)


def cover(data, v) -> Card:
    c = Card(1080, 1350, WHITE)
    y = top(c, "Where you live still decides what you can count on", 74, INK, 166)
    y = c.para(64, y, f"{v['ALL4_CAP']} states have all four basic protections. {v['NONE_CAP']} have none.",
               34, 952)
    y = tiles(c, data, 120, y - 14, 840)
    party_key(c, data, 120, y + 46, 28)
    dot_key(c, 120, y + 90, 28)
    foot(c, False, "The four: Medicaid expansion, a paid sick leave law, paid parental leave paying now, "
                  "a minimum wage above $7.25. In force December 2026.")
    return c


def medicaid(data, v) -> Card:
    c = Card(1080, 1350, WHITE)
    y = top(c, f"{v['HOLD_CAP']} states turned down Medicaid expansion", 74, INK, 170)
    y += 26
    for share, name in ((v["HOLD_POP"], "of the population"), (v["HOLD_UNINS"], "of the uninsured")):
        c.box(64, y, 952, 92, "#eceef1", 8)
        c.box(64, y, 952 * int(share[:-1]) / 100, 92, DEEP, 8)
        c.text(84, y + 64, share, 54, WHITE, 800, True)
        c.text(64 + 952 * int(share[:-1]) / 100 + 20, y + 58, name, 36, INK, 600)
        y += 112
    c.text(64, y + 40, "Uninsured rate, each dot a state", 30, INK, 700)
    X = lambda p: 74 + p / 18 * 920  # noqa: E731
    base = y + 60
    for p in range(0, 19, 3):
        c.rule(X(p), base, X(p), base + 390, LINE)
        c.text(X(p), base + 424, f"{p}%", 25, MUTED, anchor="ms")
    for name, yes, cy in (("Did not expand", False, base + 110), ("Expanded", True, base + 292)):
        group = [s for s in data["states"] if s["p"]["med"] == yes]
        c.text(74, cy - 66, f"{name}: {len(group)} states", 28, INK, 700)
        done: list[tuple[float, float]] = []
        for s in sorted(group, key=lambda s: s["v"]["unins"]):
            px, k, dy = X(s["v"]["unins"]), 0, 0.0
            while any((px - a) ** 2 + (dy - b) ** 2 < 23 ** 2 for a, b in done):
                k += 1
                dy = (1 if k % 2 else -1) * ((k + 1) // 2) * 9
            done.append((px, dy))
            c.dot(px, cy + dy, 11, hue(data, s))
            if s["id"] in ("TX", "WI", "OK", "MA"):
                c.text(px, cy + dy - 20, s["name"], 24, INK, 400, anchor="ms")
        mid = X(median(s["v"]["unins"] for s in group))
        c.rule(mid, cy - 44, mid, cy + 58, INK, 3)
        c.text(mid + 10, cy + 60, f"middle {median(s['v']['unins'] for s in group):.1f}%", 24, INK, 600)
    party_key(c, data, 64, base + 474, 27)
    foot(c, False, f"Census ACS, {v['ACS']} average. Expansion status from KFF, 2026. 50 states.")
    return c


def wages(data, v) -> Card:
    c = Card(1080, 1350, WHITE)
    y = top(c, f"{v['FLOOR_CAP']} states still allow $7.25 an hour", 76, INK, 172)
    y = c.para(64, y + 4, f"That is {v['FLOOR_POP']} of the population. Full time for a year, it comes to {v['W_YEAR']} before tax.",
               34, 952, INK)
    party_key(c, data, 64, y + 18, 27)
    z, y = 55, y + 44
    for d in range(7, 18):
        group = sorted((s for s in data["states"] if int(s["v"]["wage"]) == d), key=lambda s: (s["v"]["wage"], s["name"]))
        c.text(150, y + 41, "$7.25" if d == 7 else f"${d}", 30, INK, 700, anchor="rs")
        if not group:
            c.text(170, y + 41, "none", 28, MUTED)
        for i, s in enumerate(group):
            bx, by = 170 + (i % 12) * z, y + (i // 12) * z
            c.box(bx + 2, by + 2, z - 4, z - 4, hue(data, s), 6)
            c.text(bx + z / 2, by + z / 2 + 10, s["id"], 25, ink_on(hue(data, s)), 700, anchor="ms")
        y += z * max(1, -(-len(group) // 12)) + 4
    foot(c, False, "General statewide rate on December 31, 2026, grouped by whole dollar.")
    return c


def pairs(c: Card, data, y, groups, main, other, names, lo_hi, unit="", both=False) -> None:
    """Highest and lowest states on one scale: a party-color dot for `main`, a grey one for `other`.

    `both` is for when `main` is the lower of the two: its value goes left of its dot, and `other` is shown on the right.
    """
    for k, party in enumerate(data["party"].values()):
        c.dot(76 + k * 26, y, 11, party["color"])
    c.text(152, y + 10, names[0], 28)
    x = 152 + c.width(names[0], 28, 400) + 36
    c.dot(x, y, 11, GREY)
    c.text(x + 22, y + 10, names[1], 28)
    lo, hi = lo_hi
    X = lambda p: 330 + (p - lo) / (hi - lo) * 620  # noqa: E731
    y += 52
    for name, rows in groups:
        c.text(64, y + 8, name, 28, MUTED, 600)
        y += 46
        for s in rows:
            a, b = X(other(s)), X(main(s))
            c.text(310, y + 10, s["name"], 30, INK, 600, anchor="rs")
            c.rule(a, y, b, y, SOFT, 6)
            c.dot(a, y, 11, GREY)
            c.dot(b, y, 12, hue(data, s))
            if both:
                c.text(min(a, b) - 22, y + 10, f"{main(s):.0f}{unit}", 30, INK, 700, anchor="rs")
                c.text(max(a, b) + 22, y + 10, f"{other(s):.0f}{unit}", 28, MUTED)
            else:
                c.text(b + 22, y + 10, f"{main(s):.0f}{unit}", 30, INK, 700)
            y += 45
        y += 6


def children(data, v) -> Card:
    c = Card(1080, 1350, WHITE)
    y = top(c, "In every state, children are poorer than the population as a whole", 68, INK, 164)
    party_key(c, data, 64, y + 8, 27)
    order = sorted(data["states"], key=lambda s: -s["v"]["child"])
    pairs(c, data, y + 46, (("Highest child poverty", order[:8]), ("Lowest", order[-4:])),
          lambda s: s["v"]["child"], lambda s: s["v"]["pov"], ("Children", "Everyone"), (0, 28), "%")
    foot(c, False, f"Share below the federal poverty line. Census ACS, {v['ACS']} average.")
    return c


def scatter(c: Card, data, y0, xa, ya, put, pins) -> None:
    """Every state on two measures. An axis is (metric, low, high, ticks, tick format, name)."""
    x0, x1, y1 = 130, 1016, 1100
    X = lambda p: x0 + (p - xa[1]) / (xa[2] - xa[1]) * (x1 - x0)  # noqa: E731
    Y = lambda p: y1 - (p - ya[1]) / (ya[2] - ya[1]) * (y1 - y0)  # noqa: E731
    c.text(64, y0 - 25, ya[5], 27, MUTED)
    for p in ya[3]:
        c.rule(x0, Y(p), x1, Y(p), LINE)
        c.text(x0 - 14, Y(p) + 9, ya[4].format(p), 27, MUTED, anchor="rs")
    for p in xa[3]:
        c.text(X(p), y1 + 40, xa[4].format(p), 27, MUTED, anchor="ms")
    c.text(x1, y1 + 78, xa[5], 27, MUTED, anchor="rs")
    for s in sorted(data["states"], key=lambda s: s["id"] in pins):
        px, py = X(s["v"][xa[0]]), Y(s["v"][ya[0]])
        pin(c, px, py, 13, hue(data, s)) if s["id"] in pins else c.dot(px, py, 11, hue(data, s), WHITE, 1.5)
        if s["id"] in put:
            dx, dy, an = put[s["id"]]
            c.text(px + dx, py + dy, s["name"], 29, INK, 700, anchor=an)


CRIME_AXIS = ("crime", 50, 780, (200, 400, 600), "{}", "Violent crimes per 100,000")


def energy(data, v) -> Card:
    c = Card(1080, 1350, WHITE)
    y = top(c, "Cheap power doesn’t mean affordable power", 78, INK, 172)
    y = c.para(64, y + 4, f"Louisiana pays {v['LA_P']} per kWh. Hawaii pays {v['P_HI_V']}. But lower-income homes spend "
               f"{v['LA_E']} of income on energy in Louisiana and {v['P_HI_E']} in Hawaii.", 34, 952, INK)
    party_key(c, data, 64, y + 20, 27)
    scatter(c, data, y + 118, ("power", 10, 45, (10, 20, 30, 40), "{}¢", "Electricity price per kWh"),
            ("energy", 3, 11.3, (4, 6, 8, 10), "{}%", "Share of income spent on energy"),
            {"HI": (0, -22, "rs"), "LA": (12, -24, "rs"), "ME": (22, 10, "ls"), "CA": (0, 42, "ms"), "WA": (0, 42, "ms")},
            ("HI", "LA"))
    foot(c, False, "Households under 80% of area median income, DOE LEAD 2022. Residential prices, EIA 2025.")
    return c


def protections(data, v) -> Card:
    c = Card(1080, 1350, DEEP)
    y = top(c, MORE_IS_BETTER, 72, WHITE, 168)
    c.text(700, y + 34, "None", 32, WHITE, 700, anchor="ms")
    c.text(920, y + 34, "All four", 32, GOLD, 700, anchor="ms")
    y += 62
    for name, a, b in (
        ("People with no health insurance", v["G_U0"], v["G_U4"]),
        ("Children in poverty", v["G_C0"], v["G_C4"]),
        ("Life expectancy, years", v["G_L0"], v["G_L4"]),
        ("In prison or jail per 100,000 people", v["G_P0"], v["G_P4"]),
    ):
        c.box(64, y, 952, 138, "#2c2f37", 10)
        two = c.width(name, 34, 600) > 470
        c.para(90, y + (62 if two else 80), name, 34, 470, WHITE, 600, lead=1.2)
        c.text(700, y + 88, a, 50, WHITE, 700, True, "ms")
        c.text(920, y + 88, b, 50, GOLD, 800, True, "ms")
        y += 152
    c.para(64, y + 40, "The four: Medicaid expansion, paid sick leave, paid parental leave, "
           "and a minimum wage above $7.25.", 32, 952, WHITE)
    foot(c, True, "Middle state in each group: nine states with none, eleven with all four."
         if (v["NONE"], v["ALL4"]) == ("nine", "eleven") else "Middle state in each group.")
    return c


MORE_IS_BETTER = "The more protections a state gives, the better the outcomes are"
BY_PARTY = "States run by Democrats protect people more, and get better results"  # only where the charts show party
# Same measures, ranges and grid lines as the chart on the page (together() in report.js).
OUTCOMES = (
    ("unins", "People with no health insurance", "lower is better", 0, 18, 6, "%"),
    ("child", "Children in poverty", "lower is better", 5, 27, 5, "%"),
    ("life", "Life expectancy", "higher is better", 72, 82, 5, ""),
    ("prison", "In prison or jail", "per 100,000, lower is better", 0, 1000, 250, ""),
)


def outcome(c: Card, data, x, y, w, h, spec, size, ground, preview=False, counts=True) -> None:
    """One small chart: every state as a dot, grouped by how many protections it has. The bar marks the middle state.

    The link preview spreads the dots out, thins the grid lines, and labels the counts only where asked."""
    key, title, way, lo, hi, tick, unit = spec
    big = round(size * 1.25)
    while any(c.width(o[1], big, 800, True) > w + size / 2 for o in OUTCOMES):  # one size that fits every title
        big -= 1
    c.text(x, y, title, big, INK, 800, True)
    c.text(x, y + size * 1.25, way, size, MUTED)
    y0, y1, left = y + size * 2.2, y + h - size * 2.7, x + size * 2.4
    Y = lambda q: y1 - (q - lo) / (hi - lo) * (y1 - y0)  # noqa: E731
    X = lambda n: left + (x + w - left) / 5 * (n + 0.5)  # noqa: E731
    for q in range(-(-lo // tick) * tick, hi + 1, tick):
        c.rule(left, Y(q), x + w, Y(q), LINE, 1 if preview else 2)
        c.text(left - size * 0.35, Y(q) + size * 0.34, f"{q:,}{unit}", round(size * 0.92), MUTED, anchor="rs")
    r, spread = size * 0.31, size * (1.3 if preview else 1)
    for n in range(5):
        group = sorted((s for s in data["states"] if s["n"] == n), key=lambda s: s["v"][key])
        mid = Y(median(s["v"][key] for s in group))
        c.box(X(n) - spread * 1.05, mid - size * 0.12, spread * 2.1, size * 0.24, INK, size * 0.12)
        for i, s in enumerate(group):
            c.dot(X(n) + (i % 3 - 1) * spread * 0.5, Y(s["v"][key]), r, hue(data, s), ground, 1.2)
        if counts:
            c.text(X(n), y1 + size * 1.35, {0: "None", 4: "All 4"}.get(n, str(n)), size, INK, 700, anchor="ms")
    if not preview:
        c.text(X(2), y1 + size * 2.45, "protections in force", round(size * 0.92), MUTED, anchor="ms")


def outcomes(data, v) -> Card:
    c = Card(1080, 1350, WHITE)
    y = top(c, BY_PARTY, 48, INK, 152)
    party_key(c, data, 64, y + 4, 27)
    y += 74
    for i, spec in enumerate(OUTCOMES):
        outcome(c, data, 64 + (i % 2) * 496, y + (i // 2) * 432, 456, 392, spec, 25, WHITE)
    foot(c, False, "Each dot is a state. The bar marks the middle state in each group. The four: Medicaid expansion, "
                   "paid sick leave, paid parental leave, and a minimum wage above $7.25.")
    return c


def outcomes_wide(data, v) -> Card:
    """Link preview: words on the left, charts on the right. Reddit trims about 40 pixels from each side."""
    c, side, panel, right = Card(1200, 630, WHITE), 76, 400, 1120
    c.box(0, 0, panel, 630, GOLD)
    c.para(side, 62, BY_PARTY, 40, panel - side - 20, INK, 800, True, 1.08)
    c.text(side, 286, "Protections counted", 21, INK, 700)
    for i, line in enumerate(("Medicaid expansion", "Paid sick leave", "Paid parental leave", "Minimum wage above $7.25")):
        c.text(side, 313 + i * 27, line, 21)
    c.text(side, 436, "Each dot is a state", 21, INK, 700)
    c.text(side, 463, "Party control in 2026", 21)
    x = side
    for name, party in data["party"].items():
        c.dot(x + 8, 485, 8, party["color"], WHITE, 1.5)
        c.text(x + 22, 491, name, 18, INK, 600)
        x += 34 + c.width(name, 18, 600)
    c.box(0, 526, panel, 104, INK)
    c.text(side, 571, "Check your state", 25, GOLD, 800, True)
    c.text(side, 601, SITE, 22, WHITE, 600)
    left, gap = 434, 32
    w = (right - left - gap) / 2
    for i, spec in enumerate(OUTCOMES):
        outcome(c, data, left + i % 2 * (w + gap), 40 + i // 2 * 285, w, 296, spec, 17, WHITE, preview=True, counts=i > 1)
    c.text((left + right) / 2 + 20, 620, "Number of protections", 17, MUTED, anchor="ms")
    return c


def education(data, v) -> Card:
    c = Card(1080, 1350, WHITE)
    y = top(c, "Most adults finish high school everywhere. College is where states split.", 66, INK, 160)
    party_key(c, data, 64, y + 8, 27)
    order = sorted(data["states"], key=lambda s: -s["v"]["college"])
    pairs(c, data, y + 46, (("Most degrees", order[:6]), ("Fewest", order[-6:])),
          lambda s: s["v"]["college"], lambda s: s["v"]["school"], ("Bachelor’s degree", "Finished high school"), (0, 100), "%", both=True)
    foot(c, False, f"Share of adults 25 and older. Census ACS, {v['ACS']} average.")
    return c


def crime(data, v) -> Card:
    c = Card(1080, 1350, WHITE)
    y = top(c, f"Violent crime fell in {v['V_FELL']} of 50 states in {v['V_Y1']}", 74, INK, 166)
    y = c.para(64, y + 2, f"Nationally, from {v['V_US0']} to {v['V_US1']} per 100,000 people.", 34, 952)
    party_key(c, data, 64, y + 8, 27)
    order = sorted(data["states"], key=lambda s: -s["v"]["crime"])
    pairs(c, data, y + 46, (("Highest", order[:8]), ("Lowest", order[-4:])),
          lambda s: s["v"]["crime"], lambda s: s["crimeBefore"], (v["V_Y1"], v["V_Y0"]), (0, 800), both=True)
    foot(c, False, "Reported violent crimes per 100,000 people. FBI estimates.")
    return c


def prison(data, v) -> Card:
    c = Card(1080, 1350, WHITE)
    y = top(c, "The states with the highest incarceration rates don’t have less violent crime", 66, INK, 160)
    y = c.para(64, y + 2, f"{v['J_HI']} has {v['J_HI_IN']} residents in prison or jail. {v['J_LO']} has {v['J_LO_IN']}.", 34, 952)
    party_key(c, data, 64, y + 18, 27)
    scatter(c, data, y + 112, ("prison", 150, 1000, (200, 400, 600, 800), "{}", "People in prison or jail per 100,000"), CRIME_AXIS,
            {"LA": (46, 48, "rs"), "MA": (-4, 43, "ms"), "AK": (22, 10, "ls"), "NM": (22, 10, "ls"), "MS": (0, 42, "ms"), "ME": (0, 42, "ms")},
            ("LA", "MA"))
    foot(c, False, f"State prisons and local jails, BJS, 2023–24. FBI estimates, {v['V_Y1']}.")
    return c


def poverty(data, v) -> Card:
    c = Card(1080, 1350, WHITE)
    y = top(c, "States with more child poverty tend to have more violent crime", 68, INK, 162)
    y = c.para(64, y + 2, f"Typical violent crime rate: {v['K_MOST']} in the ten states with the most child poverty, "
               f"{v['K_LEAST']} in the ten with the least.", 34, 952)
    party_key(c, data, 64, y + 18, 27)
    scatter(c, data, y + 112, ("child", 6, 28, (10, 15, 20, 25), "{}%", "Children in poverty"), CRIME_AXIS,
            {"AK": (24, 10, "ls"), "NM": (-22, 10, "rs"), "LA": (0, 42, "ms"), "MS": (0, 48, "ms"), "NH": (0, 42, "ms"), "ME": (0, 42, "ms")},
            ("AK", "MS"))
    foot(c, False, f"Census ACS, {v['ACS']} average. FBI estimates, {v['V_Y1']}.")
    return c


def funding(data, v) -> Card:
    c = Card(1080, 1350, WHITE)
    y = top(c, "States with more school funding tend to have less poverty", 66, INK, 160)
    y = c.para(64, y + 2, f"School funding for each person under 25: {v['F_LO_V']} in {v['F_LO']}, {v['F_HI_V']} in {v['F_HI']}.", 34, 952)
    party_key(c, data, 64, y + 18, 27)
    scatter(c, data, y + 112, ("fund", 5000, 15200, (6000, 8000, 10000, 12000, 14000), "${:,}", "School funding per person under 25"),
            ("pov", 6, 20, (8, 12, 16, 20), "{}%", "People in poverty"),
            {"NY": (24, -30, "rs"), "NJ": (24, 42, "rs"), "ID": (0, 48, "ms"), "MS": (0, 42, "ms"), "LA": (22, 10, "ls"), "NH": (22, 10, "ls")},
            ("NY", "ID"))
    foot(c, False, f"Public school revenue, NCES, fiscal {v['F_YEAR']}. Census ACS, {v['ACS']} average.")
    return c


def place(data, s, key) -> str:
    r, last = s["rank"][key], max(x["rank"][key] for x in data["states"])
    end = "th" if r % 100 in (11, 12, 13) else {1: "st", 2: "nd", 3: "rd"}.get(r % 10, "th")
    text = ("Tied for " if s["tie"][key] else "") + ("last" if r == last else f"{r}{end}") + " of 50"
    return text[0].upper() + text[1:]


def strips(c: Card, data, s, x, y, w, keys, step, size, fmt) -> None:
    for key in keys:
        m = next(m for m in data["metrics"] if m["key"] == key)
        vals = [t["v"][key] for t in data["states"]]
        lo, hi = min(vals), max(vals)
        small = max(round(size * 0.78), 23)
        side = small * 9.4
        c.text(x, y, m["label"], size, INK, 600)
        c.text(x + w, y, fmt(m["kind"], s["v"][key]), round(size * 1.12), INK, 800, True, "rs")
        c.text(x + w, y + size * 1.12, place(data, s, key), small, MUTED, anchor="rs")
        cy, a, b = y + size * 0.86, x + 12, x + w - side

        def at(val: float) -> float:
            t = (val - lo) / (hi - lo)
            return a + (t if m["better"] == "high" else 1 - t) * (b - a)

        for val, color in zip(vals, (tint(hue(data, t), 0.72) for t in data["states"])):
            c.rule(at(val), cy - size * 0.32, at(val), cy + size * 0.32, color, 2.4)
        pin(c, at(s["v"][key]), cy, size * 0.34, hue(data, s))
        y += step


def checks(c: Card, data, s, x, y, size, step, ink) -> None:
    for p in data["protections"]:
        yes = s["p"][p["key"]]
        c.mark(x, y - size * 0.82, yes, size, ink, ink)
        c.text(x + size * 1.5, y, p["label"], size, ink, 700 if yes else 400)
        y += step


def state_card(data, s, fmt) -> Card:
    c = Card(1080, 1350, WHITE)
    ground = hue(data, s)
    ink = ink_on(ground)
    c.box(0, 0, 1080, 452, ground)
    c.text(64, 78, "Reasonable Future report, 2026", 28, ink, 700, True)
    c.text(1016, 78, f"{data['party'][s['party']]['control']} in 2026", 28, ink, 600, anchor="rs")
    c.text(64, 178, s["name"], 86, ink, 800, True)
    c.text(64, 322, f"{s['n']} of 4", 104, ink, 800, True)
    c.text(64, 374, "basic protections", 32, ink)
    c.text(64, 412, "in force, end of 2026", 32, ink)
    checks(c, data, s, 500, 260, 32, 50, ink)
    c.text(64, 502, "Each mark is a state. Further right is better.", 26, MUTED)
    party_key(c, data, 622, 502, 24, "")
    strips(c, data, s, 64, 566, 952, [m["key"] for m in data["metrics"] if m["card"]], 70, 27, fmt)
    foot(c, False)
    c.text(1016, 1322, "Check yours", 28, INK, 800, True, "rs")
    return c


def state_wide(data, s, fmt) -> Card:
    c = Card(1200, 630, WHITE)
    ground = hue(data, s)
    ink = ink_on(ground)
    c.box(0, 0, 500, 630, ground)
    c.text(44, 62, "Reasonable Future report, 2026", 23, ink, 700, True)
    size = 62
    while c.width(s["name"], size, 800, True) > 420:
        size -= 2
    c.text(44, 142, s["name"], size, ink, 800, True)
    c.text(44, 178, f"{data['party'][s['party']]['control']} in 2026", 25, ink, 600)
    c.text(44, 280, f"{s['n']} of 4", 88, ink, 800, True)
    c.text(44, 322, "basic protections in force", 28, ink)
    checks(c, data, s, 44, 386, 26, 43, ink)
    strips(c, data, s, 544, 58, 612, ("unins", "child", "life", "wage", "income", "crime"), 81, 27, fmt)
    party_key(c, data, 544, 551, 20, "Each mark is a state")
    c.box(0, 570, 1200, 60, GOLD)
    c.text(44, 609, "Check your state", 27, INK, 800, True)
    c.text(1156, 609, SITE, 23, INK, 600, anchor="rs")
    return c


def _save_state(job) -> None:
    from build_year_report import fmt

    data, s, out = job
    code = s["id"].lower()
    state_card(data, s, fmt).save(out / f"{code}.png")
    state_wide(data, s, fmt).save(out / f"{code}-wide.png")


def write_cards(data, values, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    outcomes_wide(data, values).save(out / "report-preview.png")
    for i, draw in enumerate((cover, medicaid, wages, children, energy, protections, education, crime, prison, poverty, funding, outcomes), start=1):
        draw(data, values).save(out / f"post-{i}-{draw.__name__}.png")
    with ProcessPoolExecutor() as pool:
        list(pool.map(_save_state, [(data, s, out) for s in data["states"]], chunksize=5))
