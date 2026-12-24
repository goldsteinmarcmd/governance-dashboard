/* First-party analytics for the shared TerryTime collector, off until the visitor accepts.
   Sends page_view, session_start, user_engagement and click: the same standard events, field
   names and storage keys as the collector's other sites. The collector only accepts a SITE_ID
   listed in its ALLOWED_SITE_IDS, and ignores the rest without the page noticing. */
(() => {
  const COLLECT_URL = "https://terrytime-xytglqjhja-ew.a.run.app/collect";
  const SITE_ID = "reasonablefuture";
  const PRIVACY_URL = document.currentScript?.dataset.privacy || "privacy.html";
  const BANNER = document.currentScript?.dataset.banner !== "off";
  const SESSION_MS = 30 * 60 * 1000;
  const key = (name) => `analytics_${SITE_ID}_${name}`;
  const store = {
    get: (name) => { try { return localStorage.getItem(key(name)); } catch { return null; } },
    set: (name, value) => { try { localStorage.setItem(key(name), value); } catch { /* private mode */ } },
    drop: (name) => { try { localStorage.removeItem(key(name)); } catch { /* private mode */ } },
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
  let visibleSince = entered, engaged = false, banner = null;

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
    if (store.get("consent") !== "granted") return;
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
    const ms = Date.now() - visibleSince;
    if (ms < 1000) return;
    if (ms >= 10000) engaged = true;
    track("user_engagement", { engagement_ms: Math.round(ms) });
    visibleSince = Date.now();
  };

  const setConsent = (value) => {
    store.set("consent", value);
    banner?.remove();
    banner = null;
    if (value === "granted") { visibleSince = Date.now(); track("page_view"); }
    else ["cid", "sid", "sid_ts"].forEach(store.drop);
  };
  window.siteAnalytics = { setConsent, getConsent: () => store.get("consent") };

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
    banner.innerHTML = `<p>Can we count your visit? No ads, and we don’t sell data. <a href="${PRIVACY_URL}">Privacy</a></p>
      <div><button type="button" data-consent="denied">Decline</button><button type="button" data-consent="granted">Accept</button></div>`;
    banner.addEventListener("click", (e) => {
      const button = e.target.closest("[data-consent]");
      if (button) setConsent(button.dataset.consent);
    });
    document.body.append(banner);
  };

  document.addEventListener("click", (e) => {
    const el = e.target instanceof Element && e.target.closest("a, button, input, select, summary, [role='button']");
    if (!el || el.closest("#consent-banner")) return;
    let host = "";
    if (el.href) try { const u = new URL(el.href, location.href); if (u.origin !== location.origin) host = u.hostname; } catch { /* bad link */ }
    const target = el.dataset?.analyticsLabel || el.id || [el.tagName.toLowerCase(), ...el.classList].slice(0, 3).join(".");
    track("click", { target: target.slice(0, 120), outbound_host: host });
  });
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "hidden") flush();
    else visibleSince = Date.now();
  });
  addEventListener("pagehide", flush);

  if (store.get("consent") === "granted") track("page_view");
  else if (BANNER && store.get("consent") !== "denied") ask();
})();
