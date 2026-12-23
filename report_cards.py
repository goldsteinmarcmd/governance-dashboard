"""Share images for the year report, drawn with Pillow so they always match the data.

Portrait cards (1080x1350) are for feeds. Wide cards (1200x630) are link previews.
"""
from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path
from statistics import median

from PIL import Image, ImageDraw, ImageFont

FONTS = Path(__file__).resolve().parent / "report" / "2026" / "fonts"
DEEP, INK, WHITE, GOLD, MARK, SOFT = "#0d3a2f", "#14251f", "#ffffff", "#ffd23f", "#1f7a5f", "#86bfa8"
MUTED, LINE, GREY, DIM = "#52625b", "#d5dfda", "#9aa6a1", "#7fa898"
LIT = (None, "#94752a", "#b8902a", "#dbad31", "#ffd23f")
SITE = "goldsteinmarcmd.github.io/governance-dashboard/2026"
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

    def mark(self, x, y, yes, size=22, on="#ffd23f", off=DIM):
        k = size / 20
        pts = [(3, 10.5), (7.5, 15), (17, 5.5)] if yes else None
        if yes:
            self.d.line([((x + a * k) * UP, (y + b * k) * UP) for a, b in pts], on, round(3.4 * k * UP), "curve")
        else:
            self.rule(x + 4 * k, y + 4 * k, x + 16 * k, y + 16 * k, off, 3.2 * k)
            self.rule(x + 16 * k, y + 4 * k, x + 4 * k, y + 16 * k, off, 3.2 * k)

    def save(self, path: Path) -> None:
        im = self.im.resize((self.w, self.h), Image.LANCZOS)
        im.quantize(160, Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(path, optimize=True)


def tiles(c: Card, data, x, y, w, on=None):
    gap = w * 0.008
    z = (w - gap * 10) / 11
    for s in data["states"]:
        r, k = s["tile"]
        tx, ty, n = x + k * (z + gap), y + r * (z + gap), s["n"]
        ink = DEEP if n >= 2 else WHITE
        c.box(tx, ty, z, z, LIT[n], z * 0.12, None if n else DIM, 2)
        c.text(tx + z / 2, ty + z * 0.55, s["id"], round(z * 0.35), ink, 700, anchor="ms")
        for i in range(4):
            cx = tx + z / 2 + (i - 1.5) * z * 0.17
            c.dot(cx, ty + z * 0.74, z * 0.055, ink if i < n else None, ink if i < n else DIM, 1)
    return y + 8 * z + 7 * gap


def tile_key(c: Card, data, x, y, size=26):
    for n, name in enumerate(("None", "1", "2", "3", "All 4")):
        label = f"{name} ({sum(s['n'] == n for s in data['states'])})"
        c.box(x, y - size * 0.72, size * 0.8, size * 0.8, LIT[n], 4, None if n else DIM, 2)
        c.text(x + size * 1.1, y, label, size, WHITE)
        x += size * 1.1 + c.width(label, size) + size


def foot(c: Card, dark: bool, note: str = "") -> None:
    if note:
        c.para(64, c.h - 132, note, 24, c.w - 128, "#cfe3da" if dark else MUTED, lead=1.25)
    c.box(0, c.h - 74, c.w, 74, GOLD)
    c.text(64, c.h - 28, SITE, 28, INK, 700)


def top(c: Card, title: str, size: int, fill: str, y: int = 158) -> float:
    c.text(64, 84, "Reasonable Future report, 2026", 28, GOLD if fill == WHITE else MARK, 700, True)
    return c.para(64, y, title, size, c.w - 128, fill, 800, True, 1.08)


def cover(data, v) -> Card:
    c = Card(1080, 1350, DEEP)
    y = top(c, "Where you live still decides what you can count on", 76, WHITE, 172)
    y = c.para(64, y, f"{v['ALL4_CAP']} states have all four basic protections. {v['NONE_CAP']} have none.",
               34, 952, WHITE)
    y = tiles(c, data, 110, y - 4, 860)
    tile_key(c, data, 110, y + 50, 28)
    foot(c, True, "The four: Medicaid expansion, a paid sick leave law, paid parental leave paying now, "
                  "a minimum wage above $7.25. In force December 2026.")
    return c


def cover_wide(data, v) -> Card:
    c = Card(1200, 630, DEEP)
    c.text(48, 70, "Reasonable Future report, 2026", 24, GOLD, 700, True)
    y = c.para(48, 144, "Where you live still decides what you can count on", 60, 480, WHITE, 800, True, 1.05)
    c.para(48, y + 4, f"{v['ALL4_CAP']} states have all four basic protections. {v['NONE_CAP']} have none.", 29, 470, WHITE)
    tiles(c, data, 560, 84, 596)
    c.box(0, 570, 1200, 60, GOLD)
    c.text(48, 609, "Check your state", 27, INK, 800, True)
    c.text(1152, 609, SITE, 23, INK, 600, anchor="rs")
    return c


def medicaid(data, v) -> Card:
    c = Card(1080, 1350, WHITE)
    y = top(c, f"{v['HOLD_CAP']} states turned down Medicaid expansion", 74, INK, 170)
    y += 26
    for share, name in ((v["HOLD_POP"], "of the population"), (v["HOLD_UNINS"], "of the uninsured")):
        c.box(64, y, 952, 92, "#e1efe9", 8)
        c.box(64, y, 952 * int(share[:-1]) / 100, 92, MARK, 8)
        c.text(84, y + 64, share, 54, WHITE, 800, True)
        c.text(64 + 952 * int(share[:-1]) / 100 + 20, y + 58, name, 36, INK, 600)
        y += 112
    c.text(64, y + 40, "Uninsured rate, each dot a state", 30, INK, 700)
    X = lambda p: 74 + p / 18 * 920  # noqa: E731
    base = y + 60
    for p in range(0, 19, 3):
        c.rule(X(p), base, X(p), base + 390, LINE)
        c.text(X(p), base + 424, f"{p}%", 25, MUTED, anchor="ms")
    for name, yes, fill, cy in (("Did not expand", False, MARK, base + 110), ("Expanded", True, GREY, base + 292)):
        group = [s for s in data["states"] if s["p"]["med"] == yes]
        c.text(74, cy - 66, f"{name}: {len(group)} states", 28, INK, 700)
        done: list[tuple[float, float]] = []
        for s in sorted(group, key=lambda s: s["v"]["unins"]):
            px, k, dy = X(s["v"]["unins"]), 0, 0.0
            while any((px - a) ** 2 + (dy - b) ** 2 < 23 ** 2 for a, b in done):
                k += 1
                dy = (1 if k % 2 else -1) * ((k + 1) // 2) * 9
            done.append((px, dy))
            c.dot(px, cy + dy, 11, fill)
            if s["id"] in ("TX", "WI", "OK", "MA"):
                c.text(px, cy + dy - 20, s["name"], 24, INK, 400, anchor="ms")
        mid = X(median(s["v"]["unins"] for s in group))
        c.rule(mid, cy - 44, mid, cy + 58, INK, 3)
        c.text(mid + 10, cy + 60, f"middle {median(s['v']['unins'] for s in group):.1f}%", 24, INK, 600)
    foot(c, False, f"Census ACS, {v['ACS']} average. Expansion status from KFF, 2026. 50 states.")
    return c


def wages(data, v) -> Card:
    c = Card(1080, 1350, WHITE)
    y = top(c, f"{v['FLOOR_CAP']} states still allow $7.25 an hour", 76, INK, 172)
    y = c.para(64, y + 4, f"That is {v['FLOOR_POP']} of the population. Full time for a year, it comes to {v['W_YEAR']} before tax.",
               34, 952, INK)
    z, y = 59, y - 6
    for d in range(7, 18):
        group = sorted((s for s in data["states"] if int(s["v"]["wage"]) == d), key=lambda s: (s["v"]["wage"], s["name"]))
        c.text(150, y + 41, "$7.25" if d == 7 else f"${d}", 30, INK, 700, anchor="rs")
        if not group:
            c.text(170, y + 41, "none", 28, MUTED)
        for i, s in enumerate(group):
            bx, by = 170 + (i % 12) * z, y + (i // 12) * z
            c.box(bx + 2, by + 2, z - 4, z - 4, DEEP if d == 7 else SOFT, 6)
            c.text(bx + z / 2, by + z / 2 + 10, s["id"], 26, WHITE if d == 7 else INK, 700, anchor="ms")
        y += z * max(1, -(-len(group) // 12)) + 4
    foot(c, False, "General statewide rate on December 31, 2026, grouped by whole dollar.")
    return c


def children(data, v) -> Card:
    c = Card(1080, 1350, WHITE)
    y = top(c, "In every state, children are poorer than the population as a whole", 68, INK, 164)
    c.dot(76, y + 6, 11, MARK)
    c.text(98, y + 16, "Children", 30)
    c.dot(244, y + 6, 11, GREY)
    c.text(266, y + 16, "Everyone", 30)
    order = sorted(data["states"], key=lambda s: -s["v"]["child"])
    X = lambda p: 330 + p / 28 * 640  # noqa: E731
    y += 58
    for name, rows in (("Highest child poverty", order[:8]), ("Lowest", order[-4:])):
        c.text(64, y + 8, name, 28, MUTED, 600)
        y += 46
        for s in rows:
            a, b = X(s["v"]["pov"]), X(s["v"]["child"])
            c.text(310, y + 10, s["name"], 30, INK, 600, anchor="rs")
            c.rule(a, y, b, y, SOFT, 6)
            c.dot(a, y, 11, GREY)
            c.dot(b, y, 12, MARK)
            c.text(b + 22, y + 10, f"{s['v']['child']:.0f}%", 30, INK, 700)
            y += 47
        y += 10
    foot(c, False, f"Share below the federal poverty line. Census ACS, {v['ACS']} average.")
    return c


def energy(data, v) -> Card:
    c = Card(1080, 1350, WHITE)
    y = top(c, "Cheap power doesn’t mean affordable power", 78, INK, 172)
    y = c.para(64, y + 4, f"Louisiana pays {v['LA_P']} per kWh. Hawaii pays {v['P_HI_V']}. But lower-income homes spend "
               f"{v['LA_E']} of income on energy in Louisiana and {v['P_HI_E']} in Hawaii.", 34, 952, INK)
    x0, x1, y0, y1 = 130, 1016, y + 60, 1100
    X = lambda p: x0 + (p - 10) / 35 * (x1 - x0)  # noqa: E731
    Y = lambda p: y1 - (p - 3) / 7.5 * (y1 - y0)  # noqa: E731
    c.text(64, y0 - 26, "Share of income spent on energy", 27, MUTED)
    for p in (4, 6, 8, 10):
        c.rule(x0, Y(p), x1, Y(p), LINE)
        c.text(x0 - 14, Y(p) + 9, f"{p}%", 27, MUTED, anchor="rs")
    for p in (10, 20, 30, 40):
        c.text(X(p), y1 + 40, f"{p}¢", 27, MUTED, anchor="ms")
    c.text(x1, y1 + 78, "Electricity price per kWh", 27, MUTED, anchor="rs")
    put = {"HI": (0, -22, "rs"), "LA": (12, -24, "rs"), "ME": (22, 10, "ls"), "CA": (0, 42, "ms"), "WA": (0, 42, "ms")}
    for s in data["states"]:
        px, py = X(s["v"]["power"]), Y(s["v"]["energy"])
        big = s["id"] in ("HI", "LA")
        c.dot(px, py, 15 if big else 11, GOLD if big else MARK, INK if big else WHITE, 3 if big else 1.5)
        if s["id"] in put:
            dx, dy, an = put[s["id"]]
            c.text(px + dx, py + dy, s["name"], 29, INK, 700, anchor=an)
    foot(c, False, "Households under 80% of area median income, DOE LEAD 2022. Residential prices, EIA 2025.")
    return c


def rent(data, v) -> Card:
    c = Card(1080, 1350, DEEP)
    y = top(c, "States with all four protections do better, except on rent", 72, WHITE, 168)
    c.text(700, y + 34, "None", 32, WHITE, 700, anchor="ms")
    c.text(920, y + 34, "All four", 32, GOLD, 700, anchor="ms")
    y += 62
    for name, a, b in (
        ("No health insurance", v["G_U0"], v["G_U4"]),
        ("Children in poverty", v["G_C0"], v["G_C4"]),
        ("Life expectancy, years", v["G_L0"], v["G_L4"]),
        ("Renters paying 30% or more of income", v["RENT_0"], v["RENT_4"]),
    ):
        worse = name.startswith("Renters")
        c.box(64, y, 952, 138, GOLD if worse else "#175043", 10)
        ink = INK if worse else WHITE
        two = c.width(name, 34, 600) > 470
        c.para(90, y + (62 if two else 80), name, 34, 470, ink, 600, lead=1.2)
        c.text(700, y + 88, a, 50, ink, 700, True, "ms")
        c.text(920, y + 88, b, 50, INK if worse else GOLD, 800, True, "ms")
        y += 152
    y = c.para(64, y + 40, f"This doesn’t prove the laws did it. States with all four are also richer: "
               f"{v['INC_4']} typical household income, against {v['INC_0']}.", 32, 952, WHITE)
    foot(c, True, "Middle state in each group: nine states with none, eleven with all four."
         if (v["NONE"], v["ALL4"]) == ("nine", "eleven") else "Middle state in each group.")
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
        side = size * 7.4
        c.text(x, y, m["label"], size, INK, 600)
        c.text(x + w, y, fmt(m["kind"], s["v"][key]), round(size * 1.12), INK, 800, True, "rs")
        place_y = y + size * 1.12
        c.text(x + w, place_y, place(data, s, key), round(size * 0.78), MUTED, anchor="rs")
        cy, a, b = y + size * 0.86, x + 12, x + w - side

        def at(val: float) -> float:
            t = (val - lo) / (hi - lo)
            return a + (t if m["better"] == "high" else 1 - t) * (b - a)

        for val in vals:
            c.rule(at(val), cy - size * 0.32, at(val), cy + size * 0.32, SOFT, 2.4)
        c.dot(at(s["v"][key]), cy, size * 0.42, GOLD, INK, 3)
        y += step


def checks(c: Card, data, s, x, y, size, step) -> None:
    for p in data["protections"]:
        yes = s["p"][p["key"]]
        c.mark(x, y - size * 0.82, yes, size)
        c.text(x + size * 1.5, y, p["label"], size, WHITE if yes else "#a9c8bc", 600 if yes else 400)
        y += step


def state_card(data, s, fmt) -> Card:
    c = Card(1080, 1350, WHITE)
    c.box(0, 0, 1080, 452, DEEP)
    c.text(64, 78, "Reasonable Future report, 2026", 28, GOLD, 700, True)
    c.text(64, 178, s["name"], 86, WHITE, 800, True)
    c.text(64, 322, f"{s['n']} of 4", 104, GOLD, 800, True)
    c.text(64, 374, "basic protections", 32, WHITE)
    c.text(64, 412, "in force, end of 2026", 32, WHITE)
    checks(c, data, s, 500, 260, 32, 50)
    c.text(64, 502, "Each mark is a state. Further right is better.", 26, MUTED)
    strips(c, data, s, 64, 566, 952, [m["key"] for m in data["metrics"] if m["card"]], 86, 31, fmt)
    foot(c, False)
    c.text(1016, 1322, "Check yours", 28, INK, 800, True, "rs")
    return c


def state_wide(data, s, fmt) -> Card:
    c = Card(1200, 630, WHITE)
    c.box(0, 0, 500, 630, DEEP)
    c.text(44, 62, "Reasonable Future report, 2026", 23, GOLD, 700, True)
    size = 62
    while c.width(s["name"], size, 800, True) > 420:
        size -= 2
    c.text(44, 146, s["name"], size, WHITE, 800, True)
    c.text(44, 262, f"{s['n']} of 4", 92, GOLD, 800, True)
    c.text(44, 306, "basic protections in force", 28, WHITE)
    checks(c, data, s, 44, 372, 26, 44)
    strips(c, data, s, 544, 66, 612, ("unins", "child", "rent", "life", "wage", "income"), 87, 27, fmt)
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
    cover_wide(data, values).save(out / "cover-wide.png")
    for i, draw in enumerate((cover, medicaid, wages, children, energy, rent), start=1):
        draw(data, values).save(out / f"post-{i}-{draw.__name__}.png")
    with ProcessPoolExecutor() as pool:
        list(pool.map(_save_state, [(data, s, out) for s in data["states"]], chunksize=5))
