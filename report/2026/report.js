"use strict";
{
  const D = JSON.parse(document.getElementById("data").textContent);
  const S = D.states;
  const M = Object.fromEntries(D.metrics.map((m) => [m.key, m]));
  const byId = Object.fromEntries(S.map((s) => [s.id, s]));
  const $ = (id) => document.getElementById(id);
  const css = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  const C = { deep: css("--deep"), ink: css("--ink"), muted: css("--muted"), line: css("--line"), mark: css("--mark"), soft: css("--soft"), gold: css("--gold"), grey: css("--grey") };
  // Color is always party. On the big map, a deeper shade means a higher value; the lightest still reads as red, blue or purple.
  const NEUTRAL = "#4a4e58", RAMP = [0.3, 0.47, 0.64, 0.82, 1];
  const rgb = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
  const tint = (hex, t) => "#" + rgb(hex).map((c) => Math.round(255 - (255 - c) * t).toString(16).padStart(2, "0")).join("");
  const light = (hex) => { const [r, g, b] = rgb(hex).map((c) => { c /= 255; return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; }); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
  const inkOn = (hex) => (1.05 / (light(hex) + 0.05) >= (light(hex) + 0.05) / (light("#1a1c20") + 0.05) ? "#ffffff" : "#1a1c20");
  const hue = (s) => D.party[s.party].color;
  const reduce = matchMedia("(prefers-reduced-motion: reduce)");

  const FMT = {
    pct: (v) => v.toFixed(1) + "%",
    pct1: (v) => v.toFixed(1) + "%",
    yrs: (v) => v.toFixed(1) + " years",
    usd: (v) => "$" + v.toFixed(2),
    usd0: (v) => "$" + Math.round(v).toLocaleString("en-US"),
    cents: (v) => v.toFixed(1) + "¢/kWh",
    n0: (v) => Math.round(v).toLocaleString("en-US"),
  };
  const show = (key, v) => FMT[M[key].kind](v);
  const middle = (a) => { const b = [...a].sort((x, y) => x - y), h = b.length >> 1; return b.length % 2 ? b[h] : (b[h - 1] + b[h]) / 2; };
  const ordinal = (n) => n + (n % 100 > 10 && n % 100 < 14 ? "th" : ["th", "st", "nd", "rd"][n % 10] || "th");
  const place = (s, key) => {
    const r = s.rank[key], tie = s.tie[key];
    const last = r === Math.max(...S.map((x) => x.rank[key]));
    if (r === 1 || last) return (tie ? "Tied for " + (last ? "last" : "1st") : last ? "Last" : "1st") + " of 50";
    return `${tie ? "Tied for " : ""}${ordinal(r)} of 50`;
  };

  let current = null;

  // ---- small SVG helpers (all text goes in through textContent) ----
  const el = (tag, attrs = {}, parent, text) => {
    const n = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const k in attrs) n.setAttribute(k, attrs[k]);
    if (text !== undefined) n.textContent = text;
    if (parent) parent.append(n);
    return n;
  };
  const h = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text !== undefined) n.textContent = text; return n; };
  const stage = (id, height, label) => {
    const box = $(id), w = box.clientWidth;
    const svg = el("svg", { viewBox: `0 0 ${w} ${height}`, height, role: "img", "aria-label": label });
    box.replaceChildren(svg);
    return [svg, w];
  };
  const scale = (d0, d1, r0, r1) => (v) => r0 + ((v - d0) / (d1 - d0)) * (r1 - r0);

  // ---- tooltip ----
  const tip = $("tip");
  const hideTip = () => { tip.hidden = true; };
  const showTip = (x, y, title, lines) => {
    tip.replaceChildren(h("b", "", title), ...lines.map((t) => h("div", "", t)));
    tip.hidden = false;
    const r = tip.getBoundingClientRect();
    tip.style.left = Math.max(8, Math.min(innerWidth - r.width - 8, x - r.width / 2)) + "px";
    tip.style.top = (y - r.height - 16 < 8 ? y + 20 : y - r.height - 16) + "px";
  };
  addEventListener("scroll", hideTip, { passive: true });

  // Nearest-point hover, so nobody has to land on a small dot. Click picks that state.
  const nearest = (svg, points, lines) => {
    const find = (e) => {
      const b = svg.getBoundingClientRect(), x = e.clientX - b.left, y = e.clientY - b.top;
      let best = null, d = 34 * 34;
      for (const p of points) { const q = (p.x - x) ** 2 + (p.y - y) ** 2; if (q < d) { d = q; best = p; } }
      return best;
    };
    const ring = el("circle", { r: 10, fill: "none", stroke: C.ink, "stroke-width": 2, visibility: "hidden", "pointer-events": "none" }, svg);
    svg.addEventListener("pointermove", (e) => {
      const p = find(e);
      svg.style.cursor = p ? "pointer" : "";
      if (!p) { ring.setAttribute("visibility", "hidden"); return hideTip(); }
      ring.setAttribute("cx", p.x); ring.setAttribute("cy", p.y); ring.setAttribute("visibility", "visible");
      const b = svg.getBoundingClientRect();
      showTip(b.left + p.x, b.top + p.y, p.s.name, lines(p));
    });
    svg.addEventListener("pointerleave", () => { ring.setAttribute("visibility", "hidden"); hideTip(); });
    svg.addEventListener("click", (e) => { const p = find(e); if (p) pick(p.s.id); });
  };

  const dot = (svg, x, y, r, fill, on) => {
    if (on) { el("circle", { cx: x, cy: y, r: r + 7, fill: C.gold }, svg); el("circle", { cx: x, cy: y, r: r + 2.5, fill, stroke: C.ink, "stroke-width": 2.5 }, svg); }
    else el("circle", { cx: x, cy: y, r, fill, stroke: "#fff", "stroke-width": 1.5 }, svg);
  };
  const label = (svg, x, y, text, o = {}) =>
    el("text", { x, y, "font-size": o.size || 14, "text-anchor": o.anchor || "middle", "font-weight": o.weight || 400,
      style: `fill:${o.fill || C.ink}` + (o.halo ? `;paint-order:stroke;stroke:${o.halo};stroke-width:4px;stroke-linejoin:round` : "") }, svg, text);

  // Push dots apart vertically so none overlap; x stays exact.
  const swarm = (items, r) => {
    const done = [];
    for (const p of [...items].sort((a, b) => a.x - b.x)) {
      let k = 0, y = 0;
      const hit = (yy) => done.some((q) => (q.x - p.x) ** 2 + (q.dy - yy) ** 2 < (2 * r + 1) ** 2);
      while (hit(y)) { k++; y = (k % 2 ? 1 : -1) * Math.ceil(k / 2) * r * 0.9; }
      p.dy = y; done.push(p);
    }
    return items;
  };

  // ---- tile map ----
  const tileMap = (id, face, lines, extra) => {
    const box = $(id), w = box.clientWidth, gap = w < 480 ? 3 : 5, size = (w - gap * 10) / 11;
    const svg = el("svg", { viewBox: `0 0 ${w} ${size * 8 + gap * 7}`, height: size * 8 + gap * 7 });
    box.replaceChildren(svg);
    for (const s of S) {
      const [r, c] = s.tile, x = c * (size + gap), y = r * (size + gap), on = s.id === current;
      const g = el("g", { class: "tile", tabindex: -1, role: "button", "aria-label": `${s.name}: ${lines(s).join(", ")}` }, svg);
      const fill = face(s);
      el("rect", { class: "face", x: x + 1, y: y + 1, width: size - 2, height: size - 2, rx: Math.min(6, size * 0.12),
        fill, stroke: on ? C.ink : hue(s), "stroke-width": on ? 4 : 1.5 }, g);
      label(g, x + size / 2, y + size * (extra ? 0.5 : 0.62), s.id, { size: Math.max(11, size * 0.33), weight: 700, fill: inkOn(fill) });
      if (extra) extra(g, s, x, y, size);
      const enter = () => { const b = g.getBoundingClientRect(); showTip(b.left + b.width / 2, b.top, s.name, lines(s)); };
      g.addEventListener("pointerenter", enter); g.addEventListener("focus", enter);
      g.addEventListener("pointerleave", hideTip); g.addEventListener("blur", hideTip);
      g.addEventListener("click", () => pick(s.id, id === "hero-map"));
    }
    // One tab stop for the whole map; arrow keys move between states.
    const tiles = [...svg.querySelectorAll(".tile")];
    const start = Math.max(0, S.findIndex((s) => s.id === current));
    tiles[start].setAttribute("tabindex", 0);
    svg.addEventListener("keydown", (e) => {
      const i = tiles.indexOf(document.activeElement);
      if (i < 0) return;
      if (e.key === "Enter" || e.key === " ") { e.preventDefault(); return pick(S[i].id, id === "hero-map"); }
      const step = { ArrowRight: [0, 1], ArrowLeft: [0, -1], ArrowDown: [1, 0], ArrowUp: [-1, 0] }[e.key];
      if (!step) return;
      e.preventDefault();
      const [r, c] = S[i].tile;
      let best = -1, cost = 1e9;
      S.forEach((s, j) => {
        const dr = s.tile[0] - r, dc = s.tile[1] - c, along = dr * step[0] + dc * step[1], off = Math.abs(dr * step[1]) + Math.abs(dc * step[0]);
        if (along > 0 && along + off * 3 < cost) { cost = along + off * 3; best = j; }
      });
      if (best < 0) return;
      tiles[i].setAttribute("tabindex", -1); tiles[best].setAttribute("tabindex", 0); tiles[best].focus();
    });
  };

  const partyKey = (box) => {
    box.replaceChildren(h("b", "", "Party control in 2026"), ...Object.keys(D.party).map((p) => {
      const e = h("span"), i = h("i"); i.style.background = D.party[p].color;
      e.append(i, `${p} (${S.filter((s) => s.party === p).length})`); return e;
    }));
  };
  document.querySelectorAll(".party-key").forEach(partyKey);

  const inForce = (s) => D.protections.filter((p) => s.p[p.key]).map((p) => p.label);
  const heroMap = () => {
    tileMap("hero-map", hue,
      (s) => [`${s.n} of 4 protections`, D.party[s.party].control, ...inForce(s)],
      (g, s, x, y, z) => {
        const r = z * 0.066, step = z * 0.19, ink = inkOn(hue(s));
        for (let i = 0; i < 4; i++)
          el("circle", { cx: x + z / 2 + (i - 1.5) * step, cy: y + z * 0.73, r, fill: i < s.n ? ink : "none", stroke: ink, "stroke-width": 1.2 }, g);
      });
    const key = h("div", "key"), dots = h("span"), v = el("svg", { viewBox: "0 0 58 14", "aria-hidden": "true" });
    v.style.width = "58px";
    for (let i = 0; i < 4; i++) el("circle", { cx: 7 + i * 14.5, cy: 7, r: 5, fill: i < 3 ? C.ink : "none", stroke: C.ink, "stroke-width": 1.5 }, v);
    dots.append(v, "Filled dots are protections in force. This one has 3 of 4."); key.append(dots);
    const who = h("div", "key"); partyKey(who);
    $("hero-key").replaceChildren(who, key);
  };

  // ---- your state ----
  const tickPath = { yes: "M3 10.5l4.5 4.5L17 5.5", no: "M4.5 4.5l11 11M15.5 4.5l-11 11" };
  const yourState = () => {
    const s = byId[current];
    $("yours-title").textContent = s.name;
    const chip = h("i"); chip.style.background = hue(s);
    $("yours-party").replaceChildren(chip, `${D.party[s.party].control} in 2026`);
    const score = $("score");
    score.replaceChildren(h("strong", "", `${s.n} of 4`), "basic protections are in force");
    $("checks").replaceChildren(...D.protections.map((p) => {
      const yes = s.p[p.key], li = h("li", yes ? "" : "no");
      const v = el("svg", { viewBox: "0 0 20 20", role: "img", "aria-label": yes ? "Yes" : "No" });
      el("path", { d: tickPath[yes ? "yes" : "no"], fill: "none", stroke: yes ? C.mark : C.grey, "stroke-width": 3, "stroke-linecap": "round" }, v);
      const extra = p.key === "wage" ? ` (${show("wage", s.v.wage)})` : p.key === "sick" && yes && s.sickPartial ? " (some employers exempt)" : "";
      li.append(v, h("span", "", p.label + extra));
      return li;
    }));
    $("strips").replaceChildren(...D.metrics.filter((m) => m.card).map((m) => {
      const row = h("div", "strip"), bar = h("div", "bar"), val = h("div", "val");
      val.append(h("b", "", show(m.key, s.v[m.key])));
      row.append(h("div", "name", m.label), val, bar, h("div", "place", place(s, m.key)));
      return row;
    }));
    document.querySelectorAll(".strip .bar").forEach((bar, i) => {
      const m = D.metrics.filter((x) => x.card)[i], w = bar.clientWidth, H = 30;
      const vals = S.map((x) => x.v[m.key]), lo = Math.min(...vals), hi = Math.max(...vals);
      const X = m.better === "high" ? scale(lo, hi, 10, w - 10) : scale(hi, lo, 10, w - 10);
      const svg = el("svg", { viewBox: `0 0 ${w} ${H}`, height: H, role: "img", "aria-label": `${m.label}: ${s.name} ${show(m.key, s.v[m.key])}, middle state ${show(m.key, m.median)}` });
      bar.append(svg);
      for (const x of S) if (x !== s) el("line", { x1: X(x.v[m.key]), x2: X(x.v[m.key]), y1: 8, y2: 22, stroke: hue(x), "stroke-width": 2, "stroke-opacity": 0.7 }, svg);
      dot(svg, X(s.v[m.key]), 15, 6, hue(s), true);
      const pts = S.map((x) => ({ x: X(x.v[m.key]), y: 15, s: x }));
      nearest(svg, pts, (p) => [show(m.key, p.s.v[m.key]), place(p.s, m.key)]);
    });
    const code = s.id.toLowerCase();
    $("download").href = `cards/${code}.png`;
    $("download").setAttribute("download", `reasonable-future-2026-${code}.png`);
    $("download").textContent = `Download the ${s.name} card`;
    $("share").textContent = navigator.share ? `Share ${s.name}` : `Copy link to ${s.name}`;
    $("share-note").textContent = "";
  };
  $("share").addEventListener("click", async () => {
    const s = byId[current], url = D.url + s.id.toLowerCase() + "/";
    const text = `${s.name} has ${s.n} of 4 basic protections in force at the end of 2026.`;
    try {
      if (navigator.share) return await navigator.share({ title: "Reasonable Future report 2026", text, url });
      await navigator.clipboard.writeText(url);
      $("share-note").textContent = "Link copied.";
    } catch (err) {
      if (err.name !== "AbortError") $("share-note").textContent = `Copy this link: ${url}`;
    }
  });

  // ---- Medicaid ----
  const health = () => {
    const small = $("chart-health").clientWidth < 640, r = small ? 5 : 7.5, H = 330, L = 12;
    const [svg, w] = stage("chart-health", H, "Uninsured rate by state, for states that did and did not expand Medicaid. See the table below for values.");
    const X = scale(0, 18, L, w - 24), pts = [];
    for (let v = 0; v <= 18; v += 3) {
      el("line", { x1: X(v), x2: X(v), y1: 6, y2: H - 28, stroke: C.line }, svg);
      label(svg, X(v), H - 8, v + "%", { fill: C.muted });
    }
    [["Did not expand Medicaid", false, 92], ["Expanded Medicaid", true, 232]].forEach(([name, yes, y]) => {
      const group = S.filter((s) => s.p.med === yes);
      label(svg, L, y - 66, `${name}: ${group.length} states`, { anchor: "start", weight: 700, size: 16, halo: "#f3f4f6" });
      const mid = middle(group.map((s) => s.v.unins));
      el("line", { x1: X(mid), x2: X(mid), y1: y - 50, y2: y + 48, stroke: C.ink, "stroke-width": 2 }, svg);
      const items = swarm(group.map((s) => ({ s, x: X(s.v.unins) })), r);
      items.forEach((p) => { p.y = y + p.dy; pts.push(p); });
      items.filter((p) => p.s.id !== current).forEach((p) => dot(svg, p.x, p.y, r, hue(p.s)));
      items.filter((p) => p.s.id === current).forEach((p) => dot(svg, p.x, p.y, r, hue(p.s), true));
      label(svg, X(mid) + 7, y + 46, `middle state ${mid.toFixed(1)}%`, { anchor: "start", halo: "#f3f4f6" });
      const names = small ? (yes ? ["MA", "OK"] : ["TX"]) : yes ? ["MA", "OK"] : ["TX", "WI", "KS"];
      items.filter((p) => names.includes(p.s.id)).forEach((p) => label(svg, p.x, p.y - r - 8, p.s.name, { halo: "#f3f4f6" }));
    });
    nearest(svg, pts, (p) => [show("unins", p.s.v.unins) + " uninsured", p.s.p.med ? "Expanded Medicaid" : "Did not expand"]);
  };

  // ---- minimum wage: one square per state, stacked by dollar ----
  const wage = () => {
    const box = $("chart-wage"), w0 = box.clientWidth, bands = [];
    for (let d = 7; d <= 17; d++) bands.push({ d, list: S.filter((s) => Math.floor(s.v.wage) === d).sort((a, b) => a.v.wage - b.v.wage || (a.name < b.name ? -1 : 1)) });
    const most = Math.max(...bands.map((b) => b.list.length)), across = w0 < 640;
    const pts = [], text = "Number of states at each minimum wage. See the table below for values.";
    const cell = (svg, s, x, y, z) => {
      const on = s.id === current;
      el("rect", { x: x + 1, y: y + 1, width: z - 2, height: z - 2, rx: 4, fill: hue(s), stroke: on ? C.ink : "none", "stroke-width": 3 }, svg);
      label(svg, x + z / 2, y + z / 2 + 4.5, s.id, { size: Math.min(14, z * 0.46), weight: 700, fill: inkOn(hue(s)) });
      pts.push({ s, x: x + z / 2, y: y + z / 2 });
    };
    if (across) {
      const L = 50, z = Math.min(26, (w0 - L) / 11), rows = bands.map((b) => Math.max(1, Math.ceil(b.list.length / 10)));
      const [svg] = stage("chart-wage", rows.reduce((a, n) => a + n * z + 10, 0), text);
      let y = 0;
      bands.forEach((b, i) => {
        label(svg, L - 10, y + z / 2 + 5, b.d === 7 ? "$7.25" : "$" + b.d, { anchor: "end", weight: 600 });
        if (!b.list.length) label(svg, L, y + z / 2 + 5, "none", { anchor: "start", fill: C.muted });
        b.list.forEach((s, j) => cell(svg, s, L + (j % 10) * z, y + Math.floor(j / 10) * z, z));
        y += rows[i] * z + 10;
      });
      return nearest(svg, pts, (p) => [show("wage", p.s.v.wage) + " an hour"]);
    }
    const colW = w0 / 11, z = Math.min(38, (colW - 10) / 2), H = Math.ceil(most / 2) * z + 60;
    const [svg] = stage("chart-wage", H, text);
    el("line", { x1: 0, x2: w0, y1: H - 32, y2: H - 32, stroke: C.grey }, svg);
    bands.forEach((b, i) => {
      const cx = i * colW + colW / 2;
      label(svg, cx, H - 10, b.d === 7 ? "$7.25" : `$${b.d}`, { weight: 600, size: 15 });
      const two = b.list.length > 1 ? 2 : 1;
      b.list.forEach((s, j) => cell(svg, s, cx - (two * z) / 2 + (j % two) * z, H - 34 - (Math.floor(j / two) + 1) * z, z));
      const top = H - 34 - Math.ceil(b.list.length / two) * z;
      label(svg, cx, top - 8, b.list.length ? `${b.list.length}` : "0", { fill: b.list.length ? C.ink : C.muted, weight: 700 });
    });
    nearest(svg, pts, (p) => [show("wage", p.s.v.wage) + " an hour"]);
  };

  // ---- two values per state, joined by a line and sorted ----
  const pairs = (id, text, o) => {
    const box = $(id), w0 = box.clientWidth, tall = w0 < 760, order = [...S].sort((a, b) => o.main(b) - o.main(a)), pts = [];
    const who = h("span"), all = h("span"), grey = h("i", "dot"), legend = h("div", "key"); grey.style.background = C.grey;
    Object.values(D.party).forEach((p) => { const i = h("i", "dot"); i.style.background = p.color; who.append(i); });
    who.append(o.mainName + ", in the party color"); all.append(grey, o.otherName); legend.append(who, all);
    const step = tall ? 17 : 0, H = tall ? 50 * step + 34 : 400, unit = o.unit || "";
    const [svg, w] = stage(id, H, text + " See the table below for values.");
    box.prepend(legend);
    const V = tall ? scale(0, o.hi, 40, w - 10) : scale(0, o.hi, H - 40, 14);
    for (let v = 0; v <= o.hi; v += o.tick) {
      if (tall) { el("line", { x1: V(v), x2: V(v), y1: 22, y2: H, stroke: C.line }, svg); label(svg, V(v), 14, v + unit, { fill: C.muted }); }
      else { el("line", { x1: 40, x2: w, y1: V(v), y2: V(v), stroke: C.line }, svg); label(svg, 32, V(v) + 5, v + unit, { anchor: "end", fill: C.muted }); }
    }
    const colW = (w - 44) / 50;
    order.forEach((s, i) => {
      const on = s.id === current, a = tall ? 34 + i * step : 44 + colW * (i + 0.5), c = V(o.main(s)), p = V(o.other(s));
      el("line", tall ? { x1: p, x2: c, y1: a, y2: a, stroke: C.soft, "stroke-width": 3 } : { x1: a, x2: a, y1: p, y2: c, stroke: C.soft, "stroke-width": 3 }, svg);
      dot(svg, tall ? p : a, tall ? a : p, 4.5, C.grey);
      dot(svg, tall ? c : a, tall ? a : c, 5.5, hue(s), on);
      if (tall) label(svg, 28, a + 4.5, s.id, { anchor: "end", size: 13, weight: on ? 800 : 400 });
      else label(svg, a, H - 18 + (i % 2) * 14, s.id, { size: 13, weight: on ? 800 : 400 });
      pts.push(tall ? { s, x: c, y: a } : { s, x: a, y: c }, tall ? { s, x: p, y: a } : { s, x: a, y: p });
    });
    nearest(svg, pts, (p) => o.lines(p.s));
  };
  const child = () => pairs("chart-child", "Child poverty and overall poverty in each state.", {
    main: (s) => s.v.child, other: (s) => s.v.pov, mainName: "Children", otherName: "Everyone", hi: 28, tick: 5, unit: "%",
    lines: (s) => [show("child", s.v.child) + " of children", show("pov", s.v.pov) + " of everyone"],
  });
  const education = () => pairs("chart-education", "Share of adults with a bachelor's degree and share who finished high school in each state.", {
    main: (s) => s.v.college, other: (s) => s.v.school, mainName: "Bachelor’s degree", otherName: "Finished high school", hi: 100, tick: 20, unit: "%",
    lines: (s) => [show("school", s.v.school) + " finished high school", show("college", s.v.college) + " have a bachelor’s degree"],
  });
  const crime = () => pairs("chart-crime", "Violent crimes per 100,000 people in each state, this year and the year before.", {
    main: (s) => s.v.crime, other: (s) => s.crimeBefore, mainName: D.crimeYears[1], otherName: D.crimeYears[0], hi: 800, tick: 200,
    lines: (s) => [`${show("crime", s.v.crime)} per 100,000 in ${D.crimeYears[1]}`, `${Math.round(s.crimeBefore)} in ${D.crimeYears[0]}`],
  });

  // ---- one measure against another ----
  const scatter = (id, text, o) => {
    const small = $(id).clientWidth < 640, H = small ? 420 : 460, L = 44, B = 52;
    const [svg, w] = stage(id, H, text + " See the table below for values.");
    const tick = (axis, v) => (axis.unit === "$" ? "$" + v.toLocaleString("en-US") : v + axis.unit);
    const X = scale(...o.x.range, L, w - 16), Y = scale(...o.y.range, H - B, 26);
    o.y.ticks.forEach((v) => { el("line", { x1: L, x2: w, y1: Y(v), y2: Y(v), stroke: C.line }, svg); label(svg, L - 8, Y(v) + 5, tick(o.y, v), { anchor: "end", fill: C.muted }); });
    o.x.ticks.forEach((v) => label(svg, X(v), H - B + 22, tick(o.x, v), { fill: C.muted }));
    label(svg, L, 12, o.y.name, { anchor: "start", fill: C.muted });
    label(svg, w - 4, H - 6, o.x.name, { anchor: "end", fill: C.muted });
    const pts = S.map((s) => ({ s, x: X(s.v[o.x.key]), y: Y(s.v[o.y.key]) }));
    pts.filter((p) => p.s.id !== current).forEach((p) => dot(svg, p.x, p.y, 6.5, hue(p.s)));
    pts.filter((p) => p.s.id === current).forEach((p) => dot(svg, p.x, p.y, 6.5, hue(p.s), true));
    const put = { ...o.put, ...(small ? {} : o.more) };
    pts.forEach((p) => { const a = put[p.s.id]; if (a) label(svg, p.x + a[0], p.y + a[1], p.s.name, { anchor: a[2], weight: 600, halo: o.ground }); });
    nearest(svg, pts, o.lines);
  };
  const energy = () => scatter("chart-energy", "Electricity price against energy burden for each state.", {
    x: { key: "power", range: [10, 45], ticks: [10, 20, 30, 40], unit: "¢", name: "Electricity price per kWh" },
    y: { key: "energy", range: [3, 11.3], ticks: [4, 6, 8, 10], unit: "%", name: "Share of income spent on energy" },
    put: { HI: [0, -14, "end"], LA: [22, -13, "end"], ME: [12, 5, "start"], CA: [0, 24, "middle"], WA: [0, 24, "middle"] },
    more: { VT: [-12, 5, "end"], MA: [12, -8, "start"] }, ground: "#fff",
    lines: (p) => [show("energy", p.s.v.energy) + " of income on energy", show("power", p.s.v.power)],
  });
  const poverty = () => scatter("chart-poverty", "Child poverty rate against violent crime rate for each state.", {
    x: { key: "child", range: [6, 28], ticks: [10, 15, 20, 25], unit: "%", name: "Children in poverty" },
    y: { key: "crime", range: [50, 780], ticks: [200, 400, 600], unit: "", name: "Violent crimes per 100,000" },
    put: { AK: [12, 5, "start"], NM: [-12, 5, "end"], LA: [0, 24, "middle"], MS: [0, 24, "middle"], NH: [0, 24, "middle"] },
    more: { ME: [0, 24, "middle"], AR: [0, -14, "middle"], TN: [0, -14, "middle"], CO: [0, -14, "middle"], UT: [0, -14, "middle"], KY: [0, 24, "middle"] }, ground: "#f3f4f6",
    lines: (p) => [show("child", p.s.v.child) + " of children in poverty", `${show("crime", p.s.v.crime)} violent crimes per 100,000`],
  });
  const funding = () => scatter("chart-funding", "School funding per person under 25 against poverty rate for each state.", {
    x: { key: "fund", range: [5000, 15200], ticks: [6000, 8000, 10000, 12000, 14000], unit: "$", name: "School funding per person under 25" },
    y: { key: "pov", range: [6, 20], ticks: [8, 12, 16, 20], unit: "%", name: "People in poverty" },
    put: { NY: [0, -14, "end"], NJ: [0, 24, "end"], ID: [0, 24, "middle"], MS: [0, 24, "middle"], LA: [12, 5, "start"], NH: [12, 5, "start"] },
    more: { NM: [12, 5, "start"], UT: [0, 24, "middle"], AK: [0, 24, "middle"], CT: [0, -14, "middle"], WV: [12, 5, "start"] }, ground: "#fff",
    lines: (p) => [show("fund", p.s.v.fund) + " per person under 25", show("pov", p.s.v.pov) + " of people in poverty"],
  });
  const prison = () => scatter("chart-prison", "Incarceration rate against violent crime rate for each state.", {
    x: { key: "prison", range: [150, 1000], ticks: [200, 400, 600, 800, 1000], unit: "", name: "People in prison or jail per 100,000" },
    y: { key: "crime", range: [50, 780], ticks: [200, 400, 600], unit: "", name: "Violent crimes per 100,000" },
    put: { AK: [12, 5, "start"], NM: [12, 5, "start"], LA: [0, 24, "middle"], MS: [0, 24, "middle"], ME: [0, 24, "middle"], MA: [0, -14, "middle"] },
    more: { AR: [0, -14, "middle"], TN: [0, -14, "middle"], CA: [0, -14, "middle"], WY: [0, 24, "middle"], KY: [0, 24, "middle"] }, ground: "#f3f4f6",
    lines: (p) => [`${show("prison", p.s.v.prison)} in prison or jail per 100,000`, `${show("crime", p.s.v.crime)} violent crimes per 100,000`],
  });

  // ---- four panels by number of protections ----
  const together = () => {
    const box = $("chart-together"), full = box.clientWidth, cols = full < 640 ? 1 : full < 1000 ? 2 : 4, gap = 30;
    const grid = h("div"); grid.style.cssText = `display:grid;grid-template-columns:repeat(${cols},minmax(0,1fr));gap:26px ${gap}px`;
    box.replaceChildren(grid);
    [["unins", 0, 18, 6, "%", "lower is better"], ["child", 5, 27, 5, "%", "lower is better"], ["life", 72, 82, 5, "", "higher is better"],
      ["prison", 0, 1000, 250, "", "per 100,000 people, lower is better", "In prison or jail"]].forEach(([key, lo, hi, tick, unit, way, title]) => {
      const cell = h("div"), H = 270, w = (full - gap * (cols - 1)) / cols;
      cell.style.cssText = "display:flex;flex-direction:column;justify-content:flex-end"; // a two-line title keeps the charts level
      cell.append(h("h3", "", title || M[key].label), h("p", "note", way)); grid.append(cell);
      const svg = el("svg", { viewBox: `0 0 ${w} ${H}`, height: H, role: "img", "aria-label": `${M[key].label} by number of protections. See the table below for values.` }, cell);
      const X = (n) => 46 + ((w - 50) / 5) * (n + 0.5), Y = scale(lo, hi, H - 40, 12), pts = [];
      for (let v = Math.ceil(lo / tick) * tick; v <= hi; v += tick) {
        el("line", { x1: 36, x2: w, y1: Y(v), y2: Y(v), stroke: C.line }, svg);
        label(svg, 30, Y(v) + 5, v.toLocaleString("en-US") + unit, { anchor: "end", fill: C.muted });
      }
      for (let n = 0; n <= 4; n++) {
        const g = S.filter((s) => s.n === n), mid = middle(g.map((s) => s.v[key]));
        g.sort((a, b) => a.v[key] - b.v[key]).forEach((s, i) => pts.push({ s, x: X(n) + ((i % 3) - 1) * 7, y: Y(s.v[key]) }));
        el("line", { x1: X(n) - 18, x2: X(n) + 18, y1: Y(mid), y2: Y(mid), stroke: C.ink, "stroke-width": 4, "stroke-linecap": "round" }, svg);
        label(svg, X(n), H - 18, n === 0 ? "None" : n === 4 ? "All 4" : n, { weight: 600 });
      }
      pts.filter((p) => p.s.id !== current).forEach((p) => el("circle", { cx: p.x, cy: p.y, r: 4.5, fill: hue(p.s), "fill-opacity": 0.75 }, svg));
      pts.filter((p) => p.s.id === current).forEach((p) => dot(svg, p.x, p.y, 5, hue(p.s), true));
      label(svg, X(2), H - 1, "protections in force", { fill: C.muted, size: 13 });
      nearest(svg, pts, (p) => [show(key, p.s.v[key]), `${p.s.n} of 4 protections`]);
    });
  };

  // ---- explore ----
  const groups = (key) => {
    // Five equal-count groups; equal values always share a shade.
    const v = S.map((s) => s.v[key]).sort((a, b) => a - b), cut = [10, 20, 30, 40].map((i) => v[i]);
    return { of: (x) => cut.filter((c) => x >= c).length, cut, lo: v[0], hi: v[49] };
  };
  const explore = () => {
    const key = $("metric").value, m = M[key], g = groups(key);
    tileMap("chart-map", (s) => tint(hue(s), RAMP[g.of(s.v[key])]), (s) => [show(key, s.v[key]), place(s, key), D.party[s.party].control]);
    const k = h("div", "key"), edges = [g.lo, ...g.cut];
    edges.forEach((e, i) => { if (i && g.of(e) === g.of(edges[i - 1])) return; const x = h("span"), c = h("i"); c.style.background = tint(NEUTRAL, RAMP[g.of(e)]); x.append(c, show(key, e) + (i === edges.length - 1 ? ` to ${show(key, g.hi)}` : " and up")); k.append(x); });
    const src = h("p", "", `${m.label}, ${m.vintage}. ${m.source}. ${m.better === "high" ? "Higher" : "Lower"} is better.`); src.style.marginTop = "8px";
    $("map-key").replaceChildren(k, src);
    const order = [...S].sort((a, b) => a.rank[key] - b.rank[key] || (a.name < b.name ? -1 : 1));
    $("rank").replaceChildren(...order.map((s) => { const li = h("li", s.id === current ? "on" : ""); const name = h("span"), i = h("i"); i.style.background = hue(s); name.append(i, s.name);
      li.append(name, h("span", "", show(key, s.v[key]).replace(" years", "").replace("/kWh", ""))); return li; }));
  };
  const table = () => {
    const t = $("table"), head = h("tr"), body = h("tbody"), thead = h("thead");
    const th = (x) => { const n = h("th", "", x); n.scope = "col"; return n; };
    head.append(th("State"), th("Party control, 2026"), th("Protections (of 4)"), ...D.metrics.map((m) => th(m.label)));
    S.forEach((s) => { const r = h("tr", s.id === current ? "on" : ""); r.append(h("td", "", s.name), h("td", "", s.party), h("td", "", s.n), ...D.metrics.map((m) => h("td", "", show(m.key, s.v[m.key])))); body.append(r); });
    thead.append(head); t.replaceChildren(thead, body);
  };

  // ---- wiring ----
  const drawAll = () => [heroMap, yourState, health, wage, child, education, funding, crime, poverty, prison, energy, together, explore, table].forEach((f) => f());
  const pick = (id, jump) => {
    current = id; hideTip();
    document.querySelectorAll(".state-select").forEach((x) => { x.value = id; });
    const u = new URL(location.href); u.searchParams.set("state", id);
    try { history.replaceState(null, "", u); } catch { /* opened as a local file */ }
    drawAll();
    if (jump) $("your-state").scrollIntoView({ behavior: reduce.matches ? "auto" : "smooth" });
  };
  document.querySelectorAll(".state-select").forEach((x) => {
    x.append(...S.map((s) => new Option(s.name, s.id)));
    x.addEventListener("change", () => pick(x.value, x.id === "state-hero"));
  });
  $("metric").append(...D.metrics.map((m) => new Option(m.label, m.key)));
  $("metric").addEventListener("change", explore);

  const asked = (new URLSearchParams(location.search).get("state") || "").toUpperCase();
  current = byId[asked] ? asked : "TX"; // Texas: the most people of any state with none of the four
  document.querySelectorAll(".state-select").forEach((x) => { x.value = current; });
  let drawn = "";
  const watch = new ResizeObserver(() => { // redraw when the layout width changes, never before there is one
    const box = $("hero-map").clientWidth, size = `${document.documentElement.clientWidth} ${box}`;
    if (box && size !== drawn) { drawn = size; drawAll(); }
  });
  watch.observe(document.documentElement);
  watch.observe($("hero-map"));
}
