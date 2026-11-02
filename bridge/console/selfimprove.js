// Auto-amélioration tab: the Guildery improving itself (departments/ops/charter.md).
// Its board (an idea dropped → framed by AIOps → applied → landed, bin/console
// improvements()), the activity and the journals it learns from, and the
// Director's use of this console, the input of its UI/UX proposals (bin/lib/ux.py).
// Loaded before the page script; uses its globals (S, tab, thread, gal, esc, md, linkify, dayhm,
// ago, choice, drafts, busy, opened, send, store, render, go, cardClick, talk,
// convsOf, curConv, answered, answeredMark, openThread, itemSessions, whoChip, renderActivity,
// renderJournal, subNav, navLabel, nameOf, ideaScreen, improveOff, toggleImprove, toggleDemoNote, demoDocs, demoBlock, demoIndex, demoPair, relDeck, hm, pageRev, consoleStale, reloadConsole,
// pinMark) at call time only.
"use strict";

const IMP_STAGES = [
  ["dropped", "Déposées", "Une idée, pas encore cadrée : AIOps la cadre"],
  ["framed", "Cadrées", "Problème, changement, effet attendu, risque : à toi de dire Go"],
  ["building", "En cours", "Go donné : une session l'applique dans un worktree, puis la merge dans main"],
  // A kind ux card applied (proposal 2026-11-02-d1, bin/console ux_gate): the tick lands it only once he validated it.
  ["validate", "À valider", "Une carte UI/UX appliquée : regarde son avant/après, puis Valider (le tick la lande) ou Refuser avec une note (renvoyée à sa session)"],
  ["landed", "Livrées", "Dans main (30 derniers jours)"],
];
const IMP_SRC = {retro: "rétro du jeudi", director: "idée du Directeur", ux: "usage de la console", production: "analyse de production", instance: "PR d'une instance"};
const IMP_ANSWERS = {go: "Go", later: "Pas maintenant", reframe: "Recadrer…", close: "Fermer", validate: "Valider", refuse: "Refuser…"};

// Its sub-tabs are the tree's (index.html NAV): #self/board, activity, journal, usage. Above them
// all, the console's own version (proposal 2026-10-04-d40): the one loaded, the server's, a reload.
function renderSelf(sub) {
  return subNav("self") + improveBanner() + consoleVersion() + ({board: renderBoard, activity: renderActivity, journal: renderJournal, usage: renderUsage}[sub] || renderBoard)();
}
// Auto-amélioration en pause (operating/NO_IMPROVE, État › Auto-amélioration): the whole tab says the board is frozen, and why.
function improveBanner() {
  if (!improveOff()) return "";
  const motif = (S.improve_off.text || "").split("\n")[0].trim();
  return `<div class="banner warn"><b>Auto-amélioration en pause.</b>${motif ? ` Motif : « ${esc(motif)} ».` : ""} Le tableau est gelé : pas de Go, pas de Recadrer, pas de nouvelle idée, pas de landing.
    « Pas maintenant » et « Fermer » restent possibles. <button class="small" onclick="toggleImprove()">Relancer</button></div>`;
}
function consoleVersion() {
  const stale = consoleStale();
  return `<div class="dbar panel"><span class="small ${stale ? "" : "muted"}">Console : version <code>${esc(pageRev.rev || "?")}</code> chargée à ${hm(pageRev.at)} · serveur <code>${esc(S.console_rev || "?")}</code>${stale ? " (plus récente)" : ""}</span>
    <span class="spacer"></span><button class="small ${stale ? "primary" : ""}" onclick="reloadConsole()">Recharger la console</button></div>`;
}

// ------------------------------------------------------------- the board

// The search at its head (like Démos'): a card matches on its id, title, idea, problem, change,
// files, theme's label, scope's chip or origin, case aside. It filters the columns, the landed folded, the
// closed and the shelf; a query opens their <details>. The origin filter (below) narrows the same.
const impQ = () => (drafts["imp-q"] || "").trim().toLowerCase();
const impTheme = id => (S.improvement_themes || []).find(x => x.id === id);
// A card's scope (proposal 2026-10-06-d8, bin/console improvements() `scope`, operating/modules.json):
// « Cœur », « Module <label> », "" for the instance (implicit, no chip) or a card framed without one.
const impScope = i => i.scope === "core" ? "Cœur" : String(i.scope || "").startsWith("module:")
  ? "Module " + (((S.modules || []).find(m => "module:" + m.id === i.scope) || {}).label || i.scope.slice(7)) : "";
const impScopeChip = i => { const s = impScope(i); return s ? `<span class="chip">${esc(s)}</span>` : ""; };
// The instance's PR a card reviews (proposal 2026-10-07-d6, bin/console improvements() `pr`, `pr_url`): « PR #N »,
// a link to it on GitHub; the click opens the PR, not the card. Its instance is the origin chip's (below).
const impInstName = s => s ? s[0].toUpperCase() + s.slice(1) : "";
const impPrChip = i => { if (!i.pr) return ""; const l = esc("PR #" + i.pr);
  return i.pr_url ? `<a class="chip acc" href="${esc(i.pr_url)}" target="_blank" rel="noopener" title="La PR de l'instance sur GitHub" onclick="event.stopPropagation()">${l}</a>`
    : `<span class="chip acc">${l}</span>`; };
// A card's origin (proposal 2026-10-07-d20, bin/console improvements() `origin`): "" for the Director's (the default,
// no chip), the instance's name (its PR's branch, proposal 2026-10-07-d7; « Instance » when its mark is empty),
// « Auto » (the retro, the production or usage analysis), else the department's roster name (the maestro's too).
const impOrigin = i => i.origin === "instance" ? impInstName(i.instance) || "Instance" : i.origin === "auto" ? "Auto"
  : i.origin && i.origin !== "director" ? nameOf(i.origin) : "";
const impOriginChip = i => { const o = impOrigin(i); return o ? `<span class="chip" title="Origine de la carte">${esc(o)}</span>` : ""; };
// The card's header: « idée d'AIR » for a department's, else its source (« idée du Directeur » for his).
const impIsDept = i => !!i.origin && !["director", "instance", "auto"].includes(i.origin);
const impSrc = i => { const o = impOrigin(i);
  return impIsDept(i) ? "idée " + (/^[aeiouyàâéèêëîïôöûü]/i.test(o) ? "d'" : "de ") + o : IMP_SRC[i.source] || i.source; };
const impHit = (i, q) => !q || [i.id, i.title, i.series, impTheme(i.theme)?.label, impScope(i), impOrigin(i), i.idea, i.problem, i.change, ...(i.files || [])].join(" ").toLowerCase().includes(q);
// The « Origine » filter beside the search, always shown (proposal 2026-10-07-d20, after 2026-10-07-d7's instance
// one): « Toutes », « Directeur », « Départements » (the maestro's included), « Auto », then one entry per instance on
// the board ("i:<name>"; a card of an instance without a name under « Instance », never this Guildery's); kept for
// the page (opened['imp-orig']), a pick whose instance left the board counts as « Toutes ».
const impOrigKey = i => i.origin === "instance" ? "i:" + (i.instance || "") : i.origin === "auto" ? "auto" : impIsDept(i) ? "depts" : "director";
const impInsts = b => [...new Set(b.filter(i => i.origin === "instance").map(i => i.instance || ""))].sort();
function renderBoard() {
  const b = S.improvements || [], q = impQ(), insts = impInsts(b), f0 = opened["imp-orig"] || "";
  const f = ["director", "depts", "auto"].includes(f0) || f0.startsWith("i:") && insts.includes(f0.slice(2)) ? f0 : "";
  const hit = i => impHit(i, q) && (!f || impOrigKey(i) === f), closed = b.filter(i => i.stage === "closed").filter(hit);
  const origSeg = `<span class="seg" role="group" aria-label="Origine" title="Origine" style="flex-wrap:wrap">${[["", "Toutes", "Toutes les origines"],
    ["director", "Directeur", "Les idées du Directeur"], ["depts", "Départements", "Les idées des départements, relayées par le maestro ou non"],
    ["auto", "Auto", "Les analyses automatiques : rétro, production, usage de la console"],
    ...insts.map(s => ["i:" + s, impInstName(s) || "Instance", s ? "Les cartes des PR de l'instance " + impInstName(s) : "Les cartes des PR d'une instance sans nom connu"])].map(([v, l, tip]) =>
    `<button class="small ${v === f ? "sel" : ""}" aria-pressed="${v === f}" title="${esc(tip)}" onclick="opened['imp-orig']='${esc(v)}';render()">${esc(l)}</button>`).join("")}</span>`;
  const shelf = impShelf(), empty = {dropped: "Aucune idée en attente de cadrage.", framed: "Rien à décider.", building: "Rien en cours.", validate: "Rien à valider.", landed: "Rien de livré ces 30 jours."};
  const how = "Une gêne, un geste de trop, une règle qui manque. AIOps la cadre (problème, changement, effet attendu, risque) en te posant ses questions dans la carte, puis elle attend ton Go ; le maestro la fait appliquer et merger dans main. La rétro du jeudi et ton usage de la console en déposent aussi.";
  const ph = "« Le tiroir d'une PR devrait montrer ses démos avant la discussion »…";
  // Phone: the form stays open and first but compact, the cards come sooner (proposal 2026-10-04-u2).
  // The field is 1 line until focused (DOM, no render) or holding a draft; a render while it is focused keeps 4.
  const big = drafts.idea || document.activeElement?.dataset?.draft === "idea", phone = matchMedia("(max-width:600px)").matches;
  // Phone: one column at a time, picked from a sticky strip of five pills with their counts (proposal
  // 2026-10-06-d43); Cadrées first when it has cards (waiting on his Go), else À valider (his look), else the first not empty; the pick
  // kept for the page (opened['imp-col']). A search shows every column with a hit, as before.
  const cols = IMP_STAGES.map(([k, l, sub]) => {
    const all = k === "landed" ? impLanded() : {recent: b.filter(i => i.stage === k), archived: []};
    const recent = all.recent.filter(hit), archived = all.archived.filter(hit);
    return {k, l, sub, recent, archived, n: recent.length + archived.length};
  });
  const pick = phone && !q ? opened["imp-col"] || (cols[1].n ? "framed" : cols[3].n ? "validate" : (cols.find(c => c.n) || cols[1]).k) : "";
  const strip = pick ? `<div class="impcols" role="tablist" aria-label="Colonnes du Tableau">${cols.map(c =>
    `<button role="tab" class="${c.k === pick ? "on" : ""}" aria-selected="${c.k === pick}" title="${esc(c.sub)}" onclick="opened['imp-col']='${c.k}';render()">${c.l}<b>${c.n}</b></button>`).join("")}</div>` : "";
  const form = improveOff() ? `<section class="panel" style="padding:1rem;margin-bottom:16px"><h2 class="sec">Déposer une idée</h2>
      <p class="small muted" style="margin-top:0">Suspendu : aucune idée n'est prise tant que la directive du Director tient.</p></section>`
    : phone
    ? `<section class="panel" style="padding:1rem;margin-bottom:16px"><h2 class="sec" style="justify-content:space-between;margin-bottom:8px">Déposer une idée
        <button class="talk" style="min-height:44px;margin:-12px -5px" aria-expanded="${opened["imp-how"] ? "true" : "false"}" onclick="opened['imp-how']=!opened['imp-how'];render()">comment ça marche</button></h2>
      ${opened["imp-how"] ? `<p class="small muted" style="margin-top:0">${how}</p>` : ""}
      <div style="display:grid;grid-template-columns:minmax(0,1fr) auto;gap:8px;align-items:end">
        <textarea data-draft="idea" rows="${big ? 4 : 1}" style="display:block;min-height:44px" onfocus="if(this.rows<4){this.rows=4;fit(this)}" placeholder="Ton idée…"></textarea>
        <button class="primary" style="min-height:44px" ${busy.idea ? "disabled" : ""} onclick="sendIdea()">Déposer</button></div></section>`
    : `<section class="panel" style="padding:1rem;margin-bottom:16px"><h2 class="sec">Déposer une idée</h2>
      <p class="small muted" style="margin-top:0">${how}</p>
      <div class="form"><textarea data-draft="idea" placeholder="${ph}"></textarea>
        <div><button class="primary" ${busy.idea ? "disabled" : ""} onclick="sendIdea()">Déposer</button></div></div></section>`;
  return `<div class="dbar panel"><input type="search" data-draft="imp-q" placeholder="chercher : 2026-10-04-d7, titre, mot, fichier…" oninput="drafts['imp-q']=this.value;render()"><span class="small muted">Origine</span>${origSeg}
      <span class="spacer"></span><span class="small muted">${b.filter(hit).length}/${b.length} cartes</span></div>
    ${form}${strip}
    <section class="panel kanban" ${!pick && matchMedia("(min-width:1001px)").matches ? `style="grid-template-columns:repeat(${cols.length},minmax(0,1fr))"` : ""}>${cols.filter(c => !pick || c.k === pick).map(({k, l, sub, recent, archived, n}) =>
      `<div class="col ${n || pick ? "" : "empty-col"}"><h3 title="${esc(sub)}"><span>${l}</span><span>${n || ""}</span></h3>
        ${impGroup(recent).map(e => e.items ? impParent(e, k) : impCard(e)).join("") || (archived.length ? "" : `<div class="empty">${q || f ? "Aucune carte ne correspond." : empty[k]}</div>`)}${impArchive(archived, q)}</div>`).join("")}</section>
    ${shelf.length ? impShelfHtml(shelf.filter(hit)) : ""}
    ${closed.length ? `<details data-open="imp-closed" ${q || opened["imp-closed"] ? "open" : ""} style="margin-top:1rem"><summary class="muted">Fermées et expirées (${closed.length}, 30 derniers jours)</summary>
      ${closed.map(i => `<div class="sig"><span><a href="#" onclick="event.preventDefault();openImp('${esc(i.id)}')">${esc(i.id)}</a> ${esc(i.title)}</span><b class="small muted">${esc(i.why)}</b></div>`).join("")}</details>` : ""}`;
}
const impAt = i => { const d = t(i.done_at); return d ? +d : Infinity; };
const impNewest = (x, y) => (impAt(y) > impAt(x)) - (impAt(y) < impAt(x));
// « Études et audits »: a landed card with a `report` (bin/console improvements()) leaves « Livrées »
// for this shelf under the kanban, newest first, kept for good: its report read in place, its
// discussion to draw the follow-ups with AIOps. Until landed, a study stays in the kanban (its Go).
const impShelf = () => (S.improvements || []).filter(i => i.stage === "landed" && i.report).sort(impNewest);
function impShelfHtml(items) {
  return `<section class="panel" style="padding:1rem;margin-top:1rem"><h2 class="sec">Études et audits</h2>
    <p class="small muted" style="margin-top:0">Les rapports des études livrées, gardés sans limite : lis-les ici, tires-en les suites dans leur discussion avec AIOps.</p>
    ${items.map(i => { const k = "dn-" + i.report;
      return `<div class="sig"><span><span class="small muted">${esc(i.id)} · livrée ${esc(dayhm(i.done_at))}</span> ${esc(i.title)}</span>
        <span style="white-space:nowrap"><button class="small ${opened[k] ? "sel" : ""}" onclick="toggleDemoNote('${esc(i.report)}')" title="${esc(i.report)}">Lire</button>
          <a href="#" onclick="event.preventDefault();openImp('${esc(i.id)}')">Discussion</a></span></div>
        ${opened[k] ? `<div class="md small panel" style="padding:12px 16px">${md(demoDocs[i.report])}</div>` : ""}`; }).join("") || `<div class="empty">Aucune étude ne correspond.</div>`}</section>`;
}
// « Livrées »: the latest landed (last 48 h, 5 at most) stay cards; the older fold under them, one
// drawer per theme (bin/console improvements() `theme`, operating/improvement-themes.json) in the
// list's order, « À classer » last for a card without one. A done_at missing counts as recent:
// better shown than hidden. The studies are on the shelf.
const IMP_RECENT_MS = 48 * 3600e3, IMP_RECENT_MAX = 5;
function impLanded() {
  const now = Date.now(), all = (S.improvements || []).filter(i => i.stage === "landed" && !i.report).sort(impNewest);
  const n = Math.min(IMP_RECENT_MAX, all.filter(i => now - impAt(i) < IMP_RECENT_MS).length);
  return {recent: all.slice(0, n), archived: all.slice(n)};
}
function impArchive(items, q) {
  if (!items.length) return "";
  const day = i => { const d = t(i.done_at); return d ? d.toLocaleDateString("fr-FR", {weekday: "short", day: "2-digit", month: "2-digit", timeZone: "Europe/Paris"}) : "date inconnue"; };
  const groups = [...(S.improvement_themes || []), {id: "", label: "À classer"}].map(th => ({...th, items: items.filter(i => (impTheme(i.theme) ? i.theme : "") === th.id)})).filter(g => g.items.length);
  return `<div class="small muted" style="margin-top:.5rem">${items.length} plus ancienne${items.length > 1 ? "s" : ""}, par thème</div>
    ${groups.map(g => { const k = "imp-th-" + g.id;
      return `<details data-open="${esc(k)}" ${q || opened[k] ? "open" : ""}><summary class="small muted" title="${esc(g.scope || "Sans thème connu")}">${esc(g.label)} · ${g.items.length}</summary>
        ${g.items.map(i => `<div class="sig"><span><a href="#" onclick="event.preventDefault();openImp('${esc(i.id)}')">${esc(i.id)}</a> ${esc(i.title)}</span><b class="small muted">${esc(day(i))}</b></div>`).join("")}</details>`; }).join("")}`;
}
const impSubj = id => "proposal-" + id;
const impThread = id => ({id: impSubj(id), to: "ops", title: "Amélioration " + id});
function openImp(id) { openThread(impThread(id)); }
// The board's cards in its order (columns by stage, then as shown, a series' sub-cards in a row): the drawer of
// one steps to its neighbours. The archived landed items aren't cards: their drawer has no ‹ › (but in a series, below).
const impCards = () => IMP_STAGES.flatMap(([k]) => impGroup(k === "landed" ? impLanded().recent : (S.improvements || []).filter(i => i.stage === k)).flatMap(e => e.items || [e]));
// A series' deck (proposal 2026-10-08-d5): its cards not closed, every column, the archived landed and the studies
// included, in the series' order (their ids, the parent card's); each thread keeps the series' mark.
function impSeriesDeck(s) {
  const its = (S.improvements || []).filter(i => i.series === s && i.stage !== "closed").sort((x, y) => x.id.localeCompare(y.id, "en", {numeric: true}));
  return {cols: IMP_STAGES, cards: its.map(i => ({t: {...impThread(i.id), series: s}, col: i.stage}))};
}
// The series the drawer walks, "" when none: its filters' pick once set, else the mark of the thread opened.
const impSerOn = t => impF && impF.t === t ? (impF.ser ? impF.s : "") : t.series || "";
// The deck of the drawer opened: the cards ‹ › steps through, in the order shown, each {t: its thread, col: its
// column key}, and its columns ([key, label]). In series mode, the series' (`series` set); else the board's, else
// the release holding the card (app.js relDeck), else, for a card marked with a series but on no board (an archived
// landed one, its series unticked), the series' under the filters; null for any other drawer.
function impDeck(t) {
  const s = impSerOn(t), has = d => d.cards.some(c => c.t.id === t.id);
  if (s) { const d = impSeriesDeck(s); if (has(d)) return {...d, series: s}; }
  const d = {cols: IMP_STAGES, cards: impCards().map(i => ({t: impThread(i.id), col: i.stage}))};
  if (has(d)) return d;
  const r = relDeck(t), sd = !r && t.series && impSeriesDeck(t.series);
  return r || (sd && has(sd) ? sd : null);
}
// ‹ › only goes through the columns ticked and, « ✓ seulement » on, the cards the model answered last
// (their ✓). The filters belong to the drawer opened (the `thread` object): opening a card from the
// board or a release sets the defaults, its column only and ✓ only; opening one from a series' line (its thread
// marked with the series, impParent) starts in series mode, the whole series whatever the columns and ✓, the
// « Série » chip pressed; unticking it goes back to the board's deck, the current card's column and ✓ only.
// A step keeps them, and the mark. Page memory only.
let impF = null;   // {t, cols: Set of column keys, ans, s: the series marked or "", ser: series mode on}
function impFilters(t, d) {
  if (impF && impF.t === t) return impF;
  const c = d.cards.find(c => c.t.id === t.id), s = t.series || "";
  return impF = {t, cols: new Set(c ? [c.col] : []), ans: true, s, ser: !!s};
}
// The threads ‹ › goes through: the whole series in series mode, else the cards passing the filters, the
// current one always (its anchor).
function impBoard(t, d) {
  const f = impFilters(t, d);
  if (d.series) return d.cards.map(c => c.t);
  return d.cards.filter(c => c.t.id === t.id || f.cols.has(c.col) && (!f.ans || answered(c.t.id))).map(c => c.t);
}
function impNav(t) {   // ‹ n / N › and its filters in the header of a card's drawer (board, release or series), "" for any other drawer
  const d = impDeck(t);
  if (!d) return "";
  const f = impFilters(t, d), ts = impBoard(t, d), n = ts.findIndex(x => x.id === t.id), one = ts.length < 2 ? "disabled" : "";
  const chip = (on, click, label, title) => `<button class="chip ${on ? "acc" : ""}" style="border:0;min-height:0;white-space:nowrap" aria-pressed="${on}" title="${title}" onclick="${click}">${label}</button>`;
  return `<div style="display:flex;flex-direction:column;align-items:flex-end;gap:4px;min-width:0;max-width:60%"><div class="dnav"><button class="small" ${one} onclick="impStep(-1)" aria-label="Carte précédente" title="carte précédente (←)">‹</button>
    <span class="small muted">${n + 1} / ${ts.length}</span>
    <button class="small" ${one} onclick="impStep(1)" aria-label="Carte suivante" title="carte suivante (→)">›</button></div>
    <div class="dnav" style="flex-wrap:wrap;justify-content:flex-end" role="group" aria-label="Cartes parcourues">${f.s ? chip(f.ser, "impSer()", "Série " + esc(f.s), "‹ › passe par toute la série, quelles que soient la colonne et le ✓") : ""}
      ${d.cols.map(([k, l]) => chip(f.cols.has(k), `impCol('${k}')`, l, `‹ › passe par les cartes ${esc(l.toLowerCase())}`)).join("")}
      ${chip(f.ans, "impAns()", "✓ seulement", "‹ › ne passe que par les cartes où le modèle a répondu en dernier")}</div></div>`;
}
function impCol(k) { const d = impDeck(thread); if (!d) return; const c = impFilters(thread, d).cols; c.has(k) ? c.delete(k) : c.add(k); render(); }
function impAns() { const d = impDeck(thread); if (!d) return; const f = impFilters(thread, d); f.ans = !f.ans; render(); }
function impSer() {   // ticked: the whole series; unticked: the board's deck, the current card's column and ✓ only
  const d = impDeck(thread); if (!d) return;
  const f = impFilters(thread, d); f.ser = !f.ser;
  if (!f.ser) { const c = (impDeck(thread) || {cards: []}).cards.find(c => c.t.id === thread.id); f.cols = new Set(c ? [c.col] : []); f.ans = true; }
  render();
}
function impStep(dir) {   // wraps, like the gallery; not counted as an opening; keeps the filters and the series' mark
  const d = thread && impDeck(thread), ts = d ? impBoard(thread, d) : [], n = ts.findIndex(x => x.id === thread.id);
  if (n < 0 || ts.length < 2) return;
  const nx = ts[(n + dir + ts.length) % ts.length];
  thread = impF.t = impF.s ? {...nx, series: impF.s} : nx; render();
}
document.addEventListener("keydown", e => {
  if (gal || !thread || e.altKey || e.ctrlKey || e.metaKey || e.shiftKey || (e.key !== "ArrowLeft" && e.key !== "ArrowRight")) return;
  if (e.target.closest && e.target.closest("input,textarea,select,video,[contenteditable]")) return;
  if (impDeck(thread)) { e.preventDefault(); impStep(e.key === "ArrowLeft" ? -1 : 1); }
});
function impCard(i) {
  const t = impThread(i.id), live = impLive(i);
  const idle = i.stage === "building" && !live;   // en cours, no session on it: « en attente », its why says what holds it (index.html WAIT_CHIP)
  return `<div class="card clickable ${i.who === "director" ? "mine" : ""} ${idle ? "waiting" : ""}" ${cardClick(t)}>
    <div class="small muted">${esc(i.id)} · ${esc(impSrc(i))}${i.size ? ` · taille ${esc(i.size)}` : ""} ${talk(t.id, "ops", t.title)}${answeredMark(t.id)}</div>
    <div class="t">${pinMark(t.id)}${esc(i.title)}</div>
    <div class="meta">${i.kind === "ux" ? `<span class="chip vio">UI/UX</span>` : ""}${impOriginChip(i)}${impPrChip(i)}${impScopeChip(i)}${i.who ? whoChip(i.who) : ""}${live ? `<span class="chip run"><span class="dot live"></span>au travail</span>` : ""}${idle ? WAIT_CHIP : ""}</div>
    <div class="why">${esc(i.why)} · ${esc(ago(i.done_at || i.framed_at || i.since))}</div></div>`;
}
const impLive = i => convsOf(impSubj(i.id)).some(c => c.running) || !!(i.run && i.run.status === "running");
// Series (proposal 2026-10-06-d3): the cards sharing a framing `series` (bin/console improvements()), 2 or more
// on the board (closed aside), group in each column under one parent card, at the rank of its most recent
// card, its sub-cards in the series' order (their ids). Presentation only: ids, stages and drawers unchanged;
// the landed archived, the closed and the studies stay flat.
function impSeriesCount() {
  const n = new Map();
  (S.improvements || []).forEach(i => { if (i.series && i.stage !== "closed") n.set(i.series, (n.get(i.series) || 0) + 1); });
  return n;
}
// A column's list in the order shown: a card, or a parent {series, items}.
function impGroup(list, n = impSeriesCount()) {
  const out = [], at = new Map();
  list.forEach(i => {
    if (!(n.get(i.series) >= 2)) return out.push(i);
    if (!at.has(i.series)) { const e = {series: i.series, items: []}; at.set(i.series, e); out.push(e); }
    at.get(i.series).items.push(i);
  });
  at.forEach(e => e.items.sort((x, y) => x.id.localeCompare(y.id, "en", {numeric: true})));
  return out;
}
// Where the whole series stands, every column: « 1/6 livrée · 1 en cours · 4 cadrées ».
function impSeriesLine(s) {
  const all = (S.improvements || []).filter(i => i.series === s && i.stage !== "closed"), c = k => all.filter(i => i.stage === k).length;
  const pl = (n, w) => n ? `${n} ${w}${n > 1 ? "s" : ""}` : "";
  return [`${c("landed")}/${all.length} livrée${c("landed") > 1 ? "s" : ""}`, c("building") && `${c("building")} en cours`, c("validate") && `${c("validate")} à valider`,
    pl(c("framed"), "cadrée"), pl(c("dropped"), "déposée")].filter(Boolean).join(" · ");
}
// The parent: unfolded by default, folded in page memory (opened, per column); the Director's chip as soon as
// one of its sub-cards waits on him. A sub-card is one line: short id, title less the series, who, ✓, live dot.
function impParent(e, k) {
  const key = `imp-series-${k}-${e.series}`, shut = !!opened[key];
  const mine = e.items.some(i => i.who === "director"), live = e.items.some(impLive);
  const short = s => s.toLowerCase().startsWith(e.series.toLowerCase()) ? s.slice(e.series.length).replace(/^[\s,:;·—–-]+/, "") || s : s;
  return `<div class="card series ${mine ? "mine" : ""}">
    <button class="sh" aria-expanded="${!shut}" data-k="${esc(key)}" onclick="opened[this.dataset.k]=!opened[this.dataset.k];render()">
      <span class="t">${esc(e.series)}</span><span class="small muted">${e.items.length} ${shut ? "▸" : "▾"}</span></button>
    <div class="why">${esc(impSeriesLine(e.series))}</div>
    ${mine || live && shut ? `<div class="meta">${mine ? whoChip("director") : ""}${live && shut ? `<span class="chip run"><span class="dot live"></span>au travail</span>` : ""}</div>` : ""}
    ${shut ? "" : `<div class="srows">${e.items.map(i => { const t = {...impThread(i.id), series: e.series};   // marked: its drawer walks the series (impFilters)
      return `<div class="srow clickable" role="button" tabindex="0" title="${esc(i.title + " · " + i.why)}" ${cardClick(t)} onkeydown="if(event.key==='Enter')this.click()">
        ${pinMark(t.id)}<span class="sid">${esc(i.id.replace(/^\d{4}-\d{2}-\d{2}-/, ""))}</span><span class="stt">${esc(short(i.title))}</span>${impLive(i) ? `<span class="dot live" title="au travail"></span>` : ""}${i.who ? whoChip(i.who) : ""}${answeredMark(t.id)}</div>`; }).join("")}</div>`}</div>`;
}
// The card's drawer: the idea, its framing, his answer, its sessions.
function impDetail(i) {
  const key = "prop" + i.id, sel = choice[key];
  const allowed = ({dropped: ["close"], framed: ["go", "later", "reframe", "close"], building: ["close"], validate: ["validate", "refuse", "close"]}[i.stage] || [])
    .filter(k => !improveOff() || k === "later" || k === "close");   // frozen board: later and close only (bin/console /api/proposal)
  const stage = (IMP_STAGES.find(([k]) => k === i.stage) || [, "Fermée"])[1];
  const r = i.reply, ev = i.evidence || [];
  // Each section folded to 3 lines with its own « lire plus » (opened['fr' + key + '-' + section]).
  const clamp = (sec, label, html) => { const k = `fr${key}-${sec}`, o = opened[k];
    return `<dt>${label}</dt><dd><div class="clamp ${o ? "open" : ""}">${html}</div>
      <button class="small" aria-expanded="${o ? "true" : "false"}" aria-label="${o ? "réduire" : "lire plus"} : ${label}" onclick="opened['${k}']=!opened['${k}'];render()">${o ? "réduire" : "lire plus"}</button></dd>`; };
  return `<div class="detail impd"><div class="t">${esc(i.title)}</div>
    <div class="meta"><span class="chip">${esc(stage)}</span><span class="chip">${esc(impSrc(i))}</span>${i.kind === "ux" ? `<span class="chip vio">UI/UX</span>` : ""}${impOriginChip(i)}${impPrChip(i)}${impScopeChip(i)}${i.who ? whoChip(i.who) : ""}</div>
    <div class="small muted">${esc(i.id)} · ${esc(i.why)}</div>
    ${i.idea ? `<div class="small" style="margin-top:.6rem"><b>L'idée</b> <span class="muted">déposée ${esc(dayhm(i.dropped_at))}${i.screen_context
      ? ` depuis <a href="#${esc(i.screen_context)}" title="L'écran ouvert quand il l'a déposée : un contexte, pas son périmètre">${esc(navLabel(i.screen_context))}</a> (contexte, pas périmètre)` : ""}</span></div><div class="md small">${md(i.idea)}</div>` : ""}
    ${i.problem ? `<dl>${clamp("probleme", "Problème", linkify(i.problem, S.repo))}
      ${clamp("changement", "Changement", `${linkify(i.change, S.repo)} ${(i.files || []).map(f => `<code>${esc(f)}</code>`).join(" ")}`)}
      ${clamp("effet", "Effet attendu", esc(i.expected_effect))}${clamp("risque", "Risque", esc(i.risk))}</dl>`
      : i.stage === "dropped" ? `<p class="small muted">AIOps la cadre : ses questions et son cadrage arrivent dans la discussion à côté.</p>` : ""}
    ${ev.length ? `<details data-open="ev${key}" ${opened["ev" + key] ? "open" : ""}><summary class="small muted">fondements (${ev.length})</summary>
      <ul class="small">${ev.map(e => `<li>${linkify(e, S.repo)}</li>`).join("")}</ul></details>` : ""}
    ${impValidate(i)}${impProof(i)}
    ${r ? `<div class="sent">→ ${esc((IMP_ANSWERS[r.answer] || r.answer).replace("…", ""))} · ${dayhm(r.at)} ${r.handled ? "(transmis)" : "(en attente)"}</div>` : ""}
    ${allowed.length ? `<div class="opts">${allowed.map(k => `<button class="${sel === k ? "sel" : ""}" onclick="impPick('${key}','${k}')">${IMP_ANSWERS[k]}</button>`).join("")}</div>` : ""}
    ${sel ? `<div class="form"><textarea data-draft="${key}" placeholder="${sel === "reframe" ? "Comment la recadrer (requis) : AIOps réécrit son cadrage" : sel === "refuse" ? "Ce qui ne va pas (requis) : renvoyé à sa session" : "Note (facultative)"}"></textarea>
      <div><button class="primary small" ${busy[key] ? "disabled" : ""} onclick="sendProp('${esc(i.id)}')">Envoyer</button>
      <button class="small" onclick="choice['${key}']=null;render()">annuler</button></div></div>` : ""}
    ${itemSessions([impSubj(i.id)])}</div>`;
}
// « À valider » (proposal 2026-11-02-d1): the before/after pairs its session delivered (bridge/review/
// improve-<id>-<écran>-avant/-apres, their attendu .txt, paired by demoIndex()) side by side, above the proof;
// Valider has the tick land it, Refuser sends his note back to its session. No pair: refuse it.
function impValidate(i) {
  if (i.stage !== "validate") return "";
  const ds = demoIndex().filter(d => d.name.startsWith(`improve-${i.id}-`)), by = new Map(ds.map(d => [d.path, d]));
  const pairs = ds.filter(d => d.side === "avant" && by.has(d.mate)).map(d => demoPair(d, by.get(d.mate)));
  return `<div class="panel" style="padding:.75rem;margin-top:.6rem"><b>À valider</b>
    <p class="small muted" style="margin:.25rem 0 .5rem">Sa session est finie ; le tick ne la lande pas sans toi. Regarde l'avant/après et son attendu :
      <b>Valider</b> la lande, <b>Refuser</b> renvoie ta note à sa session.</p>
    ${pairs.length ? `<div class="demos">${pairs.join("")}</div>` : `<span class="chip warn">pas de paire avant/après déposée : refuse-la pour la renvoyer à sa session</span>`}</div>`;
}
// « Preuve » (proposal 2026-10-06-d2): the proof the card was framed with (catalogue types for amélioration, the
// screens of capture-console), then, once applied, what its session delivered in the home (bridge/review/
// improve-<id>.md and its media) and the checks of its last landing; « preuve manquante » when nothing came.
function impProof(i) {
  const p = i.proof, files = i.proof_files || [], land = i.land;
  if (!p && !land && !files.length) return "";
  const label = id => { const x = (S.proofs && S.proofs.types || []).find(t => t.id === id); return x ? `<span title="${esc(x.when)}">${esc(x.label)}</span>` : esc(id); };
  // Missing once its session ended done (bin/tick holds its landing until the note is there) or once landed.
  const after = i.stage === "building" || i.stage === "validate" || i.stage === "landed";
  const missing = i.stage === "landed" || !!(i.run && i.run.status === "done") && !impLive(i);
  return `<div class="small" style="margin-top:.6rem"><b>Preuve</b>
    ${p ? `<div>demandée : ${p.types.map(label).join(", ")}${(p.screens || []).length ? ` · écrans ${p.screens.map(s => `<code>${esc(s)}</code>`).join(" ")}` : ""}</div>` : ""}
    ${after && files.length ? demoBlock(files) : after && p ? (missing ? `<span class="chip warn">preuve manquante</span>` : `<div class="muted">à venir : la session la dépose en fin de travail</div>`) : ""}
    ${land ? `<div class="muted">landing du ${esc(dayhm(land.at))}${(land.commits || []).length ? " · " + land.commits.map(c => `<code>${esc(c)}</code>`).join(" ") : ""}</div>
      <ul>${(land.checks || []).map(c => `<li>${esc(c)}</li>`).join("")}</ul>` : ""}</div>`;
}
// A section that holds in its 3 lines gets .fits: no fade, no button. Measured after each render, on a
// resize and once the fonts are in; an open section, or one not laid out (a hidden drawer), keeps its button.
function impClampFit() {
  document.querySelectorAll(".impd .clamp").forEach(el => {
    if (!el.getClientRects().length) return;
    el.classList.toggle("fits", !el.classList.contains("open") && el.scrollHeight <= el.clientHeight + 1);
  });
}
window.addEventListener("resize", impClampFit);
document.fonts && document.fonts.ready.then(impClampFit);
// A choice is half the answer: bring its Envoyer into view and make it pop,
// on the click only (a re-render's morph resets the class, it never pops again).
function impPick(key, k) {
  choice[key] = choice[key] === k ? null : k;
  render();
  if (!choice[key]) return;
  requestAnimationFrame(() => {
    const b = document.querySelector(".impd .form button.primary");
    if (!b) return;
    const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
    b.scrollIntoView({block: "nearest", behavior: still ? "auto" : "smooth"});
    if (still) return;
    b.classList.remove("pop"); void b.offsetWidth; b.classList.add("pop");   // restart it on another choice
    b.addEventListener("animationend", () => b.classList.remove("pop"), {once: true});
  });
}
function sendProp(id) {
  const key = "prop" + id;
  send(key, "/api/proposal", {id, answer: choice[key], note: drafts[key] || "", thread: curConv(impSubj(id))},
    () => { delete drafts[key]; choice[key] = null; });
}
function sendIdea() {
  if (improveOff()) return alert("Auto-amélioration suspendue : aucune idée n'est prise tant que le Director n'a pas levé la directive.");
  const text = (drafts.idea || "").trim();
  if (!text) return alert("Écris ton idée.");
  // Its conversation is `proposal-<id>` (bin/console /api/idea): picked before the state brings it.
  const screen = ideaScreen();   // the floating button's pane only: the board's form sends none
  send("idea", "/api/idea", screen ? {text, screen} : {text}, j => { delete drafts.idea; ideaOpen = false; convCur[impSubj(j.id)] = impSubj(j.id);
    toast(`Idée déposée (${j.id}) · AIOps la cadre`, {label: "Ouvrir", run: () => openImp(j.id)}); });
}

// ------------------------------------------------------------- the Director's use of the console

// What he does here, never what he writes: tab views and their time, clicks on
// buttons and links (label and section), drawers opened, API errors. Batched to
// POST /api/ux (memory/log/ux/), off per device. The digits are masked server-side.
const UXQ = [];
let uxView = null, uxStats = null, uxAt = 0;
const uxOn = () => !store("uxOff");
const uxTab = k => (k === "self" ? "self/board" : String(k || "releases")).replace(/\d[\d.]*/g, "N");
// A control's name without its badges and hints: its aria-label, its own text,
// else its first child's own text (a sub-tab's <b>, its badge aside), else all of it.
const uxOwn = el => [...el.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join(" ").trim();
const uxLabel = el => (el.getAttribute("aria-label") || uxOwn(el)
  || (el.firstElementChild && (uxOwn(el.firstElementChild) || el.firstElementChild.textContent)) || el.textContent || el.title || "").trim().slice(0, 60);
function ux(e) {
  if (!uxOn()) return;
  UXQ.push({...e, at: new Date().toISOString()});
  if (UXQ.length >= 40) uxFlush();
}
function uxFlush() {
  if (!UXQ.length) return;
  fetch("/api/ux", {method: "POST", keepalive: true, headers: {"Content-Type": "application/json", "X-Guildery": "1"},
    body: JSON.stringify({events: UXQ.splice(0), device: matchMedia("(max-width:600px)").matches ? "mobile" : "desktop"})}).catch(() => {});
}
// A view lasts while its tab is shown and the page visible (render calls uxSeen).
function uxSeen(k) {
  if (document.hidden) return;
  k = uxTab(k);
  if (uxView && uxView.tab === k) return;
  uxEnd();
  uxView = {tab: k, since: Date.now(), px: 0};
}
function uxEnd() { if (uxView) { ux({k: "view", tab: uxView.tab, ms: Date.now() - uxView.since, scr: Math.round(uxView.px / innerHeight * 10) / 10}); uxView = null; } }
document.addEventListener("visibilitychange", () => { if (document.hidden) { uxEnd(); uxFlush(); } else uxSeen(tab); });
window.addEventListener("pagehide", () => { uxEnd(); uxFlush(); });
setInterval(uxFlush, 60000);
// Scrolling (scr, screens per view): the vertical distance travelled by the window and by any box
// that scrolls (drawer, conversation), each one's last position in a WeakMap. Only a scroll within
// a second of his gesture on what moves counts: the code's scrollTo/scrollIntoView, a re-render's
// jumps and a pane that follows another stay out. A press counts while held (a scrollbar dragged),
// not once released: the click it makes may scroll (go()). Keys: those that scroll, outside fields
// (space on a button presses it).
const uxTop = new WeakMap(), UX_KEYS = /^(Arrow(Up|Down)|Page(Up|Down)|Home|End| )$/, uxPass = {capture: true, passive: true};
const UX_FIELDS = "input,textarea,select,[contenteditable]";
let uxGest = null, uxGestAt = 0, uxDown = false;
const uxGesture = e => { uxGest = e.target; uxGestAt = Date.now(); };
document.addEventListener("wheel", uxGesture, uxPass);
document.addEventListener("touchmove", uxGesture, uxPass);
document.addEventListener("keydown", e => { if (UX_KEYS.test(e.key) && !(e.target.closest && e.target.closest(e.key === " " ? UX_FIELDS + ",button,summary,[role=tab]" : UX_FIELDS))) uxGesture(e); }, uxPass);
document.addEventListener("pointerdown", e => { uxGesture(e); uxDown = true; }, uxPass);
for (const t of ["pointerup", "pointercancel"]) document.addEventListener(t, () => { uxDown = false; uxGestAt = 0; }, uxPass);
document.addEventListener("scroll", e => {
  const el = e.target === document ? document.scrollingElement : e.target;
  if (!el || el.nodeType !== 1) return;
  const y = el.scrollTop, was = uxTop.get(el);
  uxTop.set(el, y);
  if (uxView && was !== undefined && (uxDown || Date.now() - uxGestAt < 1000) && uxGest && el.contains(uxGest)) uxView.px += Math.abs(y - was);
}, uxPass);
document.addEventListener("click", e => {
  const el = e.target.closest && e.target.closest("button,a,summary,[role=tab]");
  if (!el) return;
  const box = el.closest("header") ? null : el.closest(".drawer,section,.panel,.col,.card,.ask,.prop");
  const head = box && box.querySelector("h2,h3");
  ux({k: "click", tab: uxTab(tab), label: uxLabel(el),
      area: el.closest("header") ? "en-tête" : head ? head.textContent.trim().slice(0, 60) : ""});
}, true);
window.addEventListener("DOMContentLoaded", () => ux({k: "load", tab: uxTab(location.hash.slice(1))}));   // after the page script (store)

function uxToggle() {
  if (uxOn()) { uxEnd(); uxFlush(); store("uxOff", true); } else { store("uxOff", null); uxSeen(tab); }
  render();
}
function uxRequest() {
  // In the AIOps conversation he has open (or its first), pinned before the state brings it.
  send("uxreq", "/api/ux/request", {note: drafts.uxreq || "", thread: curConv("dept-ops")}, j => {
    delete drafts.uxreq; convCur["dept-ops"] = j.thread; openThread({id: "dept-ops", to: "ops", title: "AIOps"}); });
}
// « Analyser maintenant »: the production analyst (bin/compact production) through its unit; the
// server says whether it started it, one was already going, or the Guildery is stopped (pause, quota).
let prodRun = "";
function productionRun() {
  send("prodrun", "/api/production/run", {note: drafts.prodrun || ""}, j => {
    prodRun = j.paused ? "non lancée : la Guildery est à l'arrêt, reprends-la d'abord" : j.running ? "déjà en cours" : "lancée"; if (j.started) delete drafts.prodrun; });
}
// « Passage automatique »: the nightly timer's pass (00:30, after the nightly review and the Thursday
// retro) every N days, 0 = off (operating/production.json, read by bin/compact at its next pass).
const PROD_EVERY = [[1, "chaque jour"], [2, "tous les 2 jours"], [3, "tous les 3 jours"], [7, "une fois par semaine"], [0, "coupé"]];
function productionCadence(n) {
  send("prodcad", "/api/production/cadence", {every_days: Number(n)}, j => { S.production = j.production; });
}
function productionWhen() {
  const p = S.production || {every_days: 1}, n = p.every_days;
  const auto = !n ? "passage automatique coupé" : `passage automatique ${n === 1 ? "chaque nuit" : n === 7 ? "une nuit par semaine" : `une nuit sur ${n}`} à 0 h 30, après la revue du soir : la journée finie est entière et le rapport est là le matin`;
  return `${auto} · ${p.last_report ? `dernier rapport : ${esc(dayhm(p.last_report))}` : "aucun rapport encore"}`;
}
// Analytics (sub-tab key `usage`, kept for the log's continuity): a period, a
// curve of the minutes viewed, and one tab picked in the table filters the rest.
const UX_PERIODS = [[1, "Aujourd'hui"], [7, "7 j"], [30, "30 j"]];
let uxDays = 7, uxOnly = null, uxGot = "", uxWant = "";
function uxPick(days, only) { uxDays = days; uxOnly = only || null; render(); }
// Minutes viewed per day, or per Paris hour on « Aujourd'hui »: all the tabs, whatever the filter.
function uxChart(s) {
  const hours = uxDays === 1, dm = d => d.slice(8, 10) + "/" + d.slice(5, 7);
  const pts = hours ? s.by_hour.map((m, h) => [`${h} h`, m]) : s.by_day.map(d => [dm(d.day), d.view_min, d]);
  const max = Math.max(0, ...pts.map(p => p[1]));
  if (!max) return `<div class="empty">Aucune minute vue sur cette période.</div>`;
  const H = 80, n = pts.length, ends = hours ? ["0 h", "6 h", "12 h", "18 h", "23 h"] : [pts[0][0], pts[n >> 1][0], pts[n - 1][0]];
  const bars = pts.map(([l, m, d], i) => { const h = m ? Math.max(2, m / max * (H - 2)) : 1;
    return `<rect x="${i * 10 + 1}" y="${H - h}" width="8" height="${h}" style="fill:var(${m ? "--accent" : "--line"})"><title>${esc(l)} : ${m} min${d ? ` · ${d.loads} ouverture${d.loads > 1 ? "s" : ""} · ${d.events} événements` : ""}</title></rect>`; }).join("");
  return `<svg viewBox="0 0 ${n * 10} ${H}" preserveAspectRatio="none" width="100%" height="${H}" role="img" aria-label="Minutes vues par ${hours ? "heure" : "jour"}">${bars}</svg>
    <div class="small muted" style="display:flex;justify-content:space-between">${ends.map(l => `<span>${esc(l)}</span>`).join("")}</div>
    <div class="small muted">Minutes vues par ${hours ? "heure aujourd'hui" : "jour"}, tous onglets · max ${max} min</div>`;
}
// The improvements' funnel, at the head of Analytics: the board's cards (S.improvements) dropped in the
// period (dropped_at, else since; Paris days, like the usage) through its columns. A card counts in its
// column's step and every one before (Go = En cours or Livrées); a closed or expired card, in the steps it
// passed before (framed_at → Cadrées, a run → Go), and it leaves there: per step, count = waiting
// + exits + next step. Dates: framed_at (the framing file's: a reframing moves it), the Go his answer's
// (reply keeps only the last one: else the run's start, flagged), done_at. Page only, nothing logged.
const IMP_FUNNEL = [["Déposées", "", ""], ["Cadrées", "depuis le dépôt", "des déposées"], ["Go", "depuis le cadrage", "des cadrées"], ["Livrées", "depuis le Go", "des Go"]];
function impDur(ms) {
  const m = ms / 60000, f = (x, u) => `${x.toFixed(x < 10 ? 1 : 0).replace(".", ",")} ${u}`;
  return m < 90 ? f(m, "min") : m < 2880 ? f(m / 60, "h") : f(m / 1440, "j");
}
function impFunnel() {
  const paris = d => d.toLocaleDateString("sv-SE", {timeZone: "Europe/Paris"});
  const from = paris(new Date(Date.parse(paris(new Date()) + "T12:00:00Z") - (uxDays - 1) * 864e5));
  const rows = (S.improvements || []).filter(i => { const d = t(i.dropped_at || i.since); return d && paris(d) >= from; }).map(i => {
    const r = i.reply || {}, run = i.run || {}, closed = i.stage === "closed", go = r.answer === "go" && r.at;
    const reach = closed ? (run.started_at ? 2 : i.framed_at ? 1 : 0) : ["dropped", "framed", "building", "landed"].indexOf(i.stage === "validate" ? "building" : i.stage);
    return {i, reach, closed, fb: reach >= 2 && !go, at: [i.dropped_at, i.framed_at, go ? r.at : run.started_at, i.done_at].map(t)};
  });
  const seg = `<span class="seg" role="group" aria-label="Période">${UX_PERIODS.map(([d, l]) => `<button class="small ${uxDays === d ? "sel" : ""}" onclick="uxPick(${d}, uxOnly)">${l}</button>`).join("")}</span>`;
  const keep = `Le Tableau ne garde les livrées et fermées que 30 jours après leur fin : 30 j est la plus longue période lisible${uxDays === 30 ? ", ses cartes les plus anciennes peuvent y manquer" : ""}.`;
  const head = `<h2 class="sec">Entonnoir des améliorations</h2>
    <div style="display:flex;flex-wrap:wrap;gap:8px 12px;align-items:center;margin-bottom:.75rem">${seg}
      <span class="small muted">période de toute la page · cartes du Tableau déposées depuis le ${esc(from.slice(8, 10) + "/" + from.slice(5, 7))}</span></div>`;
  if (!rows.length) return `<section class="panel" style="padding:1rem;margin-bottom:16px">${head}<div class="empty">Aucune carte déposée sur cette période.</div>
    <p class="small muted" style="margin-bottom:0">${keep}</p></section>`;
  const link = i => `<a href="#" onclick="event.preventDefault();openImp('${esc(i.id)}')" title="${esc(i.title)}">${esc(i.id)}</a>`;
  const plural = (n, w) => `${n} ${w}${n > 1 ? "s" : ""}`;
  const steps = IMP_FUNNEL.map(([label, since, of], k) => {
    const got = rows.filter(x => x.reach >= k), prev = k ? rows.filter(x => x.reach >= k - 1).length : 0;
    const ds = [], neg = [];
    if (k) got.forEach(x => { if (x.at[k] && x.at[k - 1]) (x.at[k] - x.at[k - 1] < 0 ? neg : ds).push(x.at[k] - x.at[k - 1]); });
    ds.sort((a, b) => a - b);
    const med = ds.length ? (ds[ds.length - 1 >> 1] + ds[ds.length >> 1]) / 2 : null;
    const fb = k >= 2 ? got.filter(x => x.fb).length : 0;
    const wait = k < 3 ? got.filter(x => x.reach === k && !x.closed) : [];
    const out = got.filter(x => x.reach === k && x.closed), exp = out.filter(x => x.i.why === "expirée sans Go").length;
    return `<div class="col"><h3><span>${label}</span><span>${got.length}</span></h3>
      <div class="small" style="padding:0 4px">${k ? `<b>${prev ? Math.round(got.length / prev * 100) : 0} %</b> <span class="muted">${of}</span><br>` : `<span class="muted">sur la période</span><br>`}
        ${k ? med === null ? `<span class="muted">délai : aucune date</span>` : `médiane <b>${fb ? "≈ " : ""}${impDur(med)}</b> <span class="muted">${since} (${ds.length} carte${ds.length > 1 ? "s" : ""})</span>` : ""}
        ${neg.length ? `<div class="muted">${plural(neg.length, "exclue")} : cadrage réécrit après le Go</div>` : ""}
        ${fb ? `<div><span class="chip warn" title="reply ne garde que la dernière réponse : quand ce n'est plus le Go, le Go est daté du début de l'application (run.started_at)">≈ ${fb} Go daté${fb > 1 ? "s" : ""} du début de l'application</span></div>` : ""}
        ${out.length ? `<div class="muted" style="margin-top:4px">sortie${out.length > 1 ? "s" : ""} ici : ${[out.length - exp && plural(out.length - exp, "fermée"), exp && plural(exp, "expirée")].filter(Boolean).join(", ")} · ${out.map(x => link(x.i)).join(" ")}</div>` : ""}</div>
      ${k < 3 ? `<div class="small muted" style="margin:8px 4px 4px">${wait.length ? `y attend${wait.length > 1 ? "ent" : ""} encore : ${wait.length}` : "personne n'y attend"}</div>${wait.map(x => impCard(x.i)).join("")}` : ""}</div>`;
  });
  const done = rows.filter(x => x.reach === 3), costs = done.map(x => (x.i.run || {}).cost_usd).filter(c => typeof c === "number");
  const closed = rows.filter(x => x.closed), exp = closed.filter(x => x.i.why === "expirée sans Go").length;
  return `<section class="panel" style="padding:1rem;margin-bottom:16px">${head}
    <div class="small" style="margin-bottom:.75rem">Sorties : <b>${plural(closed.length - exp, "fermée")}</b>, <b>${plural(exp, "expirée")}</b>
      · coût moyen d'une livrée : <b>${costs.length ? "$" + (costs.reduce((a, c) => a + c, 0) / costs.length).toFixed(2).replace(".", ",") : "-"}</b>
      <span class="muted">(sa dernière application, ${plural(costs.length, "livrée")})</span></div>
    <div class="kanban">${steps.join("")}</div>
    <p class="small muted" style="margin-bottom:0">Une carte compte dans la marche de sa colonne du Tableau et celles d'avant ; une fermée, dans celles franchies avant sa fermeture. Cadrage : la date de son fichier (un recadrage la repousse). ${keep}</p></section>`;
}
function renderUsage() {
  const want = `days=${uxDays}${uxOnly ? "&tab=" + encodeURIComponent(uxOnly) : ""}`;
  if (want !== uxWant || Date.now() - uxAt > 60000) {
    uxWant = want; uxAt = Date.now();
    fetch("/api/ux/stats?" + want).then(r => r.ok ? r.json() : null).then(j => { if (j && want === uxWant) { uxStats = j; uxGot = want; render(); } }).catch(() => {});
  }
  const s = uxGot === want ? uxStats : null, on = uxOn();
  const rows = (list, cols) => list && list.length ? `<table class="list">${list.map(x => `<tr>${cols.map(c => `<td class="small">${esc(x[c])}</td>`).join("")}<td class="right num">${x.n}</td></tr>`).join("")}</table>` : `<div class="empty">Rien.</div>`;
  const views = s ? Object.entries(s.views) : [], only = uxOnly ? ` · onglet <code>${esc(uxOnly)}</code>` : "";
  return `${impFunnel()}<section class="panel" style="padding:1rem;margin-bottom:16px"><h2 class="sec">Ton usage de la console</h2>
    <div style="display:flex;flex-wrap:wrap;gap:8px 12px;align-items:center;margin-bottom:.75rem">
      ${uxOnly ? `<button class="chip acc" style="border:0;min-height:0" title="Revenir à tous les onglets" onclick="uxPick(uxDays, null)">onglet : ${esc(uxOnly)} ✕</button>` : `<span class="small muted">Clique un onglet du tableau pour n'en garder que lui.</span>`}
      ${s ? `<span class="small muted">${s.loads} ouverture${s.loads > 1 ? "s" : ""} de la console · ${Object.entries(s.devices).map(([d, n]) => `${esc(d)} ${n}`).join(" · ") || "aucun appareil"} · ${s.window.events} événements</span>` : ""}</div>
    ${!s ? "chargement…" : uxChart(s)}</section>
  <div class="grid2"><div>
    <section class="panel" style="padding:1rem;margin-bottom:16px"><h2 class="sec">Suivi de ton usage</h2>
      <div class="sig"><span>Sur cet appareil</span><b><span class="chip ${on ? "ok" : "warn"}">${on ? "actif" : "coupé"}</span>
        <button class="small" onclick="uxToggle()">${on ? "Couper ici" : "Rallumer"}</button></b></div>
      <p class="small">Enregistré : les onglets que tu ouvres, le temps passé et la distance défilée, les boutons et liens cliqués (leur libellé, chiffres masqués, et la section), les cartes ouvertes, les erreurs. <b>Jamais ce que tu écris.</b> Dans <code>memory/log/ux/</code>, sur la machine, jamais versionné.</p>
      <p class="small muted">La rétro du jeudi le lit avec le journal et peut proposer une amélioration de la console ; AIOps aussi, quand tu le lui demandes.</p></section>
    <section class="panel" style="padding:1rem;margin-bottom:16px"><h2 class="sec">Demander des propositions à AIOps</h2>
      <p class="small muted" style="margin-top:0">AIOps lit ton usage des 7 derniers jours et la console, et dépose 0 à 2 améliorations d'UI/UX cadrées sur le Tableau.</p>
      <div class="form"><textarea data-draft="uxreq" placeholder="Facultatif : « regarde surtout le tiroir des PR sur mobile »"></textarea>
        <div><button class="primary" ${busy.uxreq ? "disabled" : ""} onclick="uxRequest()">Demander</button></div></div></section>
    <section class="panel" style="padding:1rem;margin-bottom:16px"><h2 class="sec">Analyser la production</h2>
      <p class="small muted" style="margin-top:0">L'analyste de production lit les 7 derniers jours (débit, occupation des concerts, rythme du quota, charge de la machine) et dépose 0 à 2 leviers cadrés sur le Tableau. ~3 $ par analyse ; ${productionWhen()}.</p>
      <div class="form"><textarea data-draft="prodrun" placeholder="Facultatif : « pourquoi rien ne tourne le mardi ? »"></textarea>
        <div style="display:flex;flex-wrap:wrap;gap:8px 12px;align-items:center"><button class="primary" ${busy.prodrun ? "disabled" : ""} onclick="productionRun()">Analyser maintenant</button>
          <label class="small">Passage automatique : <select aria-label="Passage automatique" ${busy.prodcad ? "disabled" : ""} onchange="productionCadence(this.value)">${PROD_EVERY.map(([v, l]) =>
            `<option value="${v}" ${(S.production || {every_days: 1}).every_days === v ? "selected" : ""}>${esc(l)}</option>`).join("")}</select></label>
          ${prodRun ? `<span class="small muted">Analyse ${esc(prodRun)}.</span>` : ""}</div></div></section>
    <section class="panel" style="padding:1rem"><h2 class="sec">Clics les plus fréquents</h2>${s ? `<div style="max-height:480px;overflow:auto">${rows(s.clicks, ["tab", "area", "label"])}</div>` : "chargement…"}</section>
  </div><div>
    <section class="panel" style="padding:1rem;margin-bottom:16px"><h2 class="sec">Onglets</h2>
      ${!s ? "chargement…" : views.length ? `<table class="list"><tr><th>Onglet</th><th class="right">Vues</th><th class="right">Temps</th><th class="right">Médiane</th><th class="right" title="vues de moins de 4 s">Rebonds</th><th class="right" title="écrans défilés par vue (médiane)">Défilement</th></tr>
        ${views.map(([k, v]) => `<tr class="clickable" data-tab="${esc(k)}" onclick="uxPick(uxDays, this.dataset.tab === uxOnly ? null : this.dataset.tab)" title="${uxOnly ? "Revenir à tous les onglets" : "N'afficher que cet onglet"}">
          <td class="small"><button class="small" style="all:unset;cursor:pointer"><code>${esc(k)}</code></button></td><td class="right num">${v.n}</td><td class="right small">${v.total_min} min</td><td class="right small">${v.median_s} s</td><td class="right small">${s.bounces[k] || ""}</td><td class="right small">${v.scr_median == null ? "" : `${v.scr_median} écr.`}</td></tr>`).join("")}</table>` : `<div class="empty">Rien d'enregistré sur cette période${uxOnly ? " pour cet onglet" : ""}.</div>`}</section>
    <section class="panel" style="padding:1rem;margin-bottom:16px"><h2 class="sec">Signes de friction</h2>
      ${!s ? "chargement…" : `<h3 class="small">Clics répétés (3 en 2 s sur la même cible)${only}</h3>${rows(s.rage, ["tab", "area", "label"])}
      <h3 class="small">Allers-retours (A → B → A en moins de 20 s)${only}</h3>${rows(s.back_and_forth, ["a", "b"])}
      <h3 class="small">Défilements longs (plus de 5 écrans)${only}</h3>${rows(s.long_scrolls, ["tab", "dev"])}
      <h3 class="small">Erreurs${uxOnly ? " (tous onglets)" : ""}</h3>${rows(s.errors, ["path", "msg"])}
      <h3 class="small">Cartes ouvertes${only}</h3>${Object.keys(s.opens).length ? `<div class="small">${Object.entries(s.opens).map(([k, n]) => `${esc(k)} ${n}`).join(" · ")}</div>` : `<div class="empty">Rien.</div>`}`}</section>
  </div></div>`;
}
