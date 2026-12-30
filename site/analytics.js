/* First-party analytics for the shared TerryTime collector, off until the visitor accepts.
   Sends page_view, session_start, user_engagement, click and section_view, with the same field
   names and storage keys as the collector's other sites. The collector only accepts a SITE_ID
   listed in its ALLOWED_SITE_IDS and an event in its ALLOWED_EVENTS, and ignores the rest
   without the page noticing. */
(() => {
  const COLLECT_URL = "https://terrytime-xytglqjhja-ew.a.run.app/collect";
  const SITE_ID = "reasonablefuture";
  const PRIVACY_URL = document.currentScript?.dataset.privacy || "privacy.html";
  const BANNER = document.currentScript?.dataset.banner !== "off";
  const SESSION_MS = 30 * 60 * 1000;

  // Where a click landed, as the nearest id plus child positions ("#health/0/2"), so the same
  // spot can be found again at any screen width. Charts are redrawn, so they count as one element.
  const pathTo = (el) => {
    const steps = [];
    let n = el;
    while (n !== document.body && !n.id && n.parentElement) {
      steps.unshift([...n.parentElement.children].indexOf(n));
      n = n.parentElement;
    }
    return [n.id ? `#${n.id}` : "body", ...steps].join("/");
  };
  const elementAt = (path) => {
    const [root, ...steps] = String(path).split("/");
    return steps.reduce((n, i) => n?.children[i], root === "body" ? document.body : document.getElementById(root.slice(1)));
  };

  // TerryTime's heatmap shows this page in a frame. There, only say where elements sit:
  // no banner, nothing counted.
  const DASHBOARD = new URL(COLLECT_URL).origin;
  if (window.top !== window && document.referrer.startsWith(`${DASHBOARD}/`)) {
    addEventListener("message", async (e) => {
      if (e.origin !== DASHBOARD || e.data?.type !== "terrytime-layout") return;
      await document.fonts?.ready;
      const boxes = e.data.paths.map((path) => {
        const r = elementAt(path)?.getBoundingClientRect();
        return r && r.width && r.height ? [r.left + scrollX, r.top + scrollY, r.width, r.height] : null;
      });
      e.source.postMessage({ type: "terrytime-layout", height: document.documentElement.scrollHeight, boxes }, e.origin);
    });
    return;
  }

  const key = (name) => `analytics_${SITE_ID}_${name}`;
  const store = {
    get: (name) => { try { return localStorage.getItem(key(name)); } catch { return null; } },
    set: (name, value) => { try { localStorage.setItem(key(name), value); } catch { /* private mode */ } },
    drop: (name) => { try { localStorage.removeItem(key(name)); } catch { /* private mode */ } },
  };
  // Raise the number when privacy.html lists something new. An accept is stored with the number it was
  // given for, so everyone who accepted an earlier notice is asked again, and nothing is sent until then.
  const NOTICE = 2;
  const GRANTED = `granted-${NOTICE}`;
  const consent = () => {
    const saved = store.get("consent");
    return saved === GRANTED ? "granted" : saved?.startsWith("granted") ? "outdated" : saved;
  };
  const uuid = () => crypto.randomUUID?.() ||
    "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, (c) => {
      const r = (Math.random() * 16) | 0;
      return (c === "x" ? r : (r & 3) | 8).toString(16);
    });
  const query = new URLSearchParams(location.search);
  // A state link (/2026/tx/) forwards to the report and leaves the real referrer here for one read.
  let referrer = document.referrer;
  try { referrer = sessionStorage.getItem("entry_referrer") ?? referrer; sessionStorage.removeItem("entry_referrer"); } catch { /* storage blocked */ }
  const entered = Date.now();
  // null while the tab is in the background, so hidden time is never counted as reading time.
  let visibleSince = document.visibilityState === "hidden" ? null : entered, engaged = false, banner = null;

  const send = (name, params, client, session) => {
    const body = JSON.stringify({
      site_id: SITE_ID, event_name: name, client_id: client, session_id: session,
      page_location: location.href, page_title: document.title, page_referrer: referrer,
      utm_source: query.get("utm_source"), utm_medium: query.get("utm_medium"), utm_campaign: query.get("utm_campaign"),
      utm_content: query.get("utm_content"), utm_term: query.get("utm_term"),
      engaged, engagement_ms: Math.max(0, Date.now() - entered), event_params: params,
    });
    const headers = { "Content-Type": "text/plain;charset=UTF-8" };
    fetch(COLLECT_URL, { method: "POST", headers, body, keepalive: true, mode: "cors", credentials: "omit" }).catch(() => {});
  };

  const track = (name, params = {}) => {
    if (consent() !== "granted") return;
    const now = Date.now();
    let client = store.get("cid"), session = store.get("sid");
    if (!client) store.set("cid", (client = uuid()));
    const fresh = !session || now - Number(store.get("sid_ts") || 0) > SESSION_MS;
    if (fresh) store.set("sid", (session = uuid()));
    store.set("sid_ts", String(now));
    if (fresh) send("session_start", {}, client, session);
    send(name, params, client, session);
  };

  const flush = () => {
    if (visibleSince === null) return;
    const ms = Date.now() - visibleSince;
    visibleSince = null;
    if (ms < 1000) return;
    if (ms >= 10000) engaged = true;
    track("user_engagement", { engagement_ms: Math.round(ms) });
  };

  // Which sections were read, not only clicked. Each is sent once per visit, after half of it (or
  // a screenful, if it is taller than that) has stayed on screen for a second.
  const SECTIONS = "section, header, footer, nav";
  const sectionName = (el) => (el.id || el.getAttribute("aria-label") || el.tagName.toLowerCase()).slice(0, 120);
  const reportSection = (name) => {
    if (consent() !== "granted") return;
    let seen = null;
    try { seen = JSON.parse(store.get("seen")); } catch { /* damaged */ }
    const sameVisit = seen?.sid === store.get("sid") && Date.now() - Number(store.get("sid_ts") || 0) <= SESSION_MS;
    const names = sameVisit ? seen.names : [];
    if (names.includes(name)) return;
    track("section_view", { section: name });
    store.set("seen", JSON.stringify({ sid: store.get("sid"), names: [...names, name] }));
  };
  const timers = new Map();
  // The browser only calls back when the visible share crosses a threshold, so use many: a very tall
  // section fills the screen at a small share of its height.
  const observer = window.IntersectionObserver && new IntersectionObserver((entries) => {
    for (const { target, intersectionRect: shown, boundingClientRect: whole, rootBounds } of entries) {
      const screen = rootBounds?.height || innerHeight;
      const inView = shown.height > 0 && shown.height >= Math.min(whole.height / 2, screen * 0.9);
      if (inView && !timers.has(target)) timers.set(target, setTimeout(reportSection, 1000, sectionName(target)));
      if (!inView) { clearTimeout(timers.get(target)); timers.delete(target); }
    }
  }, { threshold: Array.from({ length: 101 }, (_, i) => i / 100) });
  const stopWatching = () => {
    observer?.disconnect();
    timers.forEach((timer) => clearTimeout(timer));
    timers.clear();
  };
  const watchSections = () => {
    stopWatching();
    if (!observer || consent() !== "granted" || document.visibilityState === "hidden") return;
    document.querySelectorAll(SECTIONS).forEach((el) => observer.observe(el));
  };

  const setConsent = (value) => {
    store.set("consent", value === "granted" ? GRANTED : value);
    banner?.remove();
    banner = null;
    if (value === "granted") { visibleSince = Date.now(); track("page_view"); watchSections(); }
    else { stopWatching(); ["cid", "sid", "sid_ts", "seen"].forEach(store.drop); }
  };
  window.siteAnalytics = { setConsent, getConsent: consent };

  const ask = () => {
    const style = document.createElement("style");
    style.textContent = `
      #consent-banner { position: fixed; left: 16px; right: 16px; bottom: 16px; z-index: 40; max-width: 620px; margin-inline: auto; padding: 14px 18px;
        display: flex; flex-wrap: wrap; align-items: center; gap: 10px 18px; background: #1b1d22; color: #fff; border-radius: 10px; box-shadow: 0 6px 28px rgba(0,0,0,.35); font-size: 1rem; line-height: 1.4; }
      #consent-banner p { margin: 0; flex: 1 1 260px; color: #fff; } #consent-banner a { color: #ffd23f; }
      #consent-banner div { display: flex; gap: 10px; flex: 0 0 auto; }
      #consent-banner button { min-height: 44px; padding: 0 16px; font: inherit; font-weight: 700; border-radius: 6px; border: 2px solid #ffd23f; background: #1b1d22; color: #fff; cursor: pointer; }
      #consent-banner button:hover { background: #3a3e47; } #consent-banner button:focus-visible { outline: 3px solid #fff; outline-offset: 2px; }
      @media print { #consent-banner { display: none; } }`;
    document.head.append(style);
    banner = document.createElement("div");
    banner.id = "consent-banner";
    banner.setAttribute("role", "region");
    banner.setAttribute("aria-label", "Analytics choice");
    const question = consent() === "outdated"
      ? "We now also record which sections you see. Can we still count your visits?" : "Can we count your visit?";
    banner.innerHTML = `<p>${question} No ads, and we don’t sell data. <a href="${PRIVACY_URL}">Privacy</a></p>
      <div><button type="button" data-consent="denied">Decline</button><button type="button" data-consent="granted">Accept</button></div>`;
    banner.addEventListener("click", (e) => {
      const button = e.target.closest("[data-consent]");
      if (button) setConsent(button.dataset.consent);
    });
    document.body.append(banner);
  };

  // Names come from the page's own labels, never from what a visitor types.
  const nameOf = (el) =>
    el.dataset?.analyticsLabel || el.id || el.getAttribute("aria-label")?.split(":")[0] ||
    (el.matches("a, button, summary, [role='button']") && el.textContent.trim().replace(/\s+/g, " ")) ||
    [el.tagName.toLowerCase(), ...el.classList].slice(0, 3).join(".");
  let lastClick = -Infinity;
  const onClick = (e) => {
    // Consent buttons are never counted, so declining sends nothing. One press can raise two click
    // events (a label and its menu, or a Plotly chart); only the first counts.
    if (!(e.target instanceof Element) || e.target.closest("#consent-banner, [data-consent]") || e.timeStamp - lastClick < 50) return;
    lastClick = e.timeStamp;
    let box = e.target;
    while (box.ownerSVGElement) box = box.ownerSVGElement;
    const control = e.target.closest("a, button, input, select, summary, label, [role='button']");
    const section = e.target.closest(SECTIONS);
    let host = "";
    if (control?.href) try { const u = new URL(control.href, location.href); if (u.origin !== location.origin) host = u.hostname; } catch { /* bad link */ }
    const words = [...box.childNodes].some((n) => n.nodeType === Node.TEXT_NODE && n.data.trim());
    const params = {
      target: (control ? nameOf(control.control || control) : box.matches("svg, canvas, img") ? "(chart or image)" : words ? "(text)" : "(blank space)").slice(0, 120),
      outbound_host: host,
      section: section ? sectionName(section) : "",
    };
    const r = box.getBoundingClientRect();
    // Pressing Enter on a link or button raises a click with no position.
    if ((e.clientX || e.clientY) && r.width && r.height) {
      const part = (v) => Math.round(Math.min(1, Math.max(0, v)) * 1000) / 1000;
      Object.assign(params, { at: pathTo(box), x: part((e.clientX - r.left) / r.width), y: part((e.clientY - r.top) / r.height), vw: innerWidth });
    }
    track("click", params);
  };
  // Capture: a chart redraws itself when clicked, and by then the clicked element is gone.
  document.addEventListener("click", onClick, true);
  document.addEventListener("auxclick", (e) => { if (e.button === 1) onClick(e); }, true);
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "hidden") { flush(); stopWatching(); }
    else { visibleSince = Date.now(); watchSections(); }
  });
  addEventListener("pagehide", flush);
  addEventListener("pageshow", (e) => { if (e.persisted) { visibleSince = Date.now(); watchSections(); } });

  if (consent() === "granted") { track("page_view"); watchSections(); }
  else if (BANNER && consent() !== "denied") ask();
})();
