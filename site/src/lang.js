/* The page's language, in one place. Lang.now() -> "en" | "fr"; Lang.t(key) -> the key's text in the current language;
   Lang.say({en, fr}) -> a passing string in the current language; Lang.on(fn) -> fn() now, then after every change.
   English is the page as written, read back from the DOM; French is `FR` (site/src/fr.json), `~` standing for the narrow no-break space.
   The start: ?lang=, then #fr or #en, then the last choice (debussy-lang), then the browser.
   After each change, every relative link to another page carries ?lang=, so that the choice follows the reader from disk too. */
const Lang = (() => {
  const NB = "\u202f"; // French spacing: a narrow no-break space before ; : ! ? and inside « »
  const fr = (s) => s.replace(/~/g, NB);
  const textNodes = [...document.querySelectorAll("[data-t]")];
  const attrNodes = [...document.querySelectorAll("[data-ta]")].map((n) => [n, ...n.dataset.ta.split(":")]);
  const EN = {};
  textNodes.forEach((n) => { EN[n.dataset.t] ??= n.innerHTML; });
  attrNodes.forEach(([n, attr, key]) => { EN[key] ??= n.getAttribute(attr); });
  let lang = "en";
  const listeners = [];
  const t = (key) => (lang === "fr" && key in FR ? fr(FR[key]) : EN[key]); // no French text: the English one, as written
  const say = (s) => (lang === "fr" ? fr(s.fr) : s.en);

  /* A link to another page of the site, in this one's sources: not an anchor of this page, not an address with a scheme. */
  const toAnotherPage = (href) => href && !href.startsWith("#") && !/^([a-z][a-z0-9+.-]*:|\/\/)/i.test(href);
  const withLang = (href) => {
    const i = href.indexOf("#"), rest = i < 0 ? href : href.slice(0, i), hash = i < 0 ? "" : href.slice(i);
    const j = rest.indexOf("?"), path = j < 0 ? rest : rest.slice(0, j);
    const q = new URLSearchParams(j < 0 ? "" : rest.slice(j + 1)); q.set("lang", lang);
    return path + "?" + q + hash;
  };
  const carry = () => document.querySelectorAll("a[href]").forEach((a) => {
    const href = a.getAttribute("href");
    if (toAnotherPage(href)) a.setAttribute("href", withLang(href));
  });

  const set = (l) => {
    lang = l === "fr" ? "fr" : "en";
    textNodes.forEach((n) => { n.innerHTML = t(n.dataset.t); });
    attrNodes.forEach(([n, attr, key]) => { n.setAttribute(attr, t(key)); });
    document.documentElement.lang = lang;
    document.querySelectorAll("[data-lang]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.lang === lang)));
    carry(); // after the texts: a French text can hold a link
    try { localStorage.setItem("debussy-lang", lang); } catch {}
    const q = new URLSearchParams(location.search);
    if (q.has("lang")) {
      q.set("lang", lang);
      try { history.replaceState(null, "", "?" + q + location.hash); } catch {}
    }
    listeners.forEach((fn) => fn());
  };
  document.querySelectorAll("[data-lang]").forEach((b) => b.addEventListener("click", () => set(b.dataset.lang)));
  const on = (fn) => { listeners.push(fn); fn(); };

  const hash = location.hash === "#fr" ? "fr" : location.hash === "#en" ? "en" : null;
  const asked = new URLSearchParams(location.search).get("lang") || hash;
  let stored = null; try { stored = localStorage.getItem("debussy-lang"); } catch {}
  const browser = (navigator.languages || [navigator.language]).some((l) => /^fr\b/i.test(l || "")) ? "fr" : "en";
  set(asked || stored || browser);
  return { now: () => lang, t, say, on };
})();
