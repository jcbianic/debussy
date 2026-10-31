"use strict";
// The navigation, one tree: the header's tabs (renderBar), each view's sub-band (subNav) and the
// brand's menu (navMenu) read it, nothing else lists the views. k: the anchor (#k, the same as the
// flat tabs had: Discord links, bookmarks and the UX log keep their names); kids: the sub-tabs (a
// function when they follow the state); hint: a sub-tab's second line, title its detail on hover; n: its badge, nt what it
// counts. A parent's badge sums its sub-tabs', its title details them. icon: a top tab's ICON (header and brand menu), l its name.
const NAV = [
  // The Boîte: what waits on him across the views (renderInbox), the view an anchorless URL opens (navRoute), and
  // the maestro's thread (renderChat, #chat). Its own n: counts().inbox. The maestro's unread wait on nobody (proposal
  // 2026-10-08-d23): no badge, only the Maestro sub-tab's hint.
  {k: "inbox", l: "Boîte", icon: "inbox", n: c => c.inbox, nt: n => `${n} élément${n > 1 ? "s" : ""} t'attend${n > 1 ? "ent" : ""}`, kids: [
    {k: "inbox", l: "À traiter", hint: () => { const n = counts().inbox; return n ? `${n} élément${n > 1 ? "s" : ""}` : "rien"; },
      n: c => c.inbox, nt: n => `${n} élément${n > 1 ? "s" : ""} t'attend${n > 1 ? "ent" : ""}`},
    {k: "chat", l: "Maestro", hint: () => { const n = chatUnread(); return n ? `${n} non lu${n > 1 ? "s" : ""}` : S.discord_off.on ? "Discord coupé" : "Discord allumé"; }}]},
  {k: "releases", l: "Releases", icon: "releases", kids: [
    {k: "releases", l: "En cours", hint: () => { if (!S.releases) return "lecture de GitHub…"; const n = S.releases.filter(isAuto).length, d = S.releases.filter(isDeps).length, p = toProd().length;
      return `${S.releases.length - n - d} en cours` + (n ? ` · ${n} lot${n > 1 ? "s" : ""} auto` : "") + (d ? ` · lot deps` : "") + (p ? ` · ${p} vers la prod` : ""); },
      n: c => c.releases, nt: n => `${n} PR prête${n > 1 ? "s" : ""} pour toi`},
    {k: "factory", l: "Orchestre", hint: () => `${poolUsed()}/${(S.pool || {}).pool ?? "?"} en cours`, title: () => poolTitle()},
    {k: "lab", l: "Répétitions", hint: () => { const v = ((S.factory || {}).queues || {}).verify || {}, q = (v.queued || []).length;
      return (S.verify_off.on ? "à l'arrêt" + (v.current ? " · un run finit" : "") : v.current ? "un run en cours" : "aucun run") + (q ? ` · ${q} en file` : ""); }},
    {k: "releases/archives", l: "Archives", hint: () => { const A = S.archives || [], run = A.filter(a => postmortemRun(a.version) || a.requested != null).length;
      return run ? `${A.length} · ${run} post-mortem en cours` : `${A.length} mergée${A.length > 1 ? "s" : ""} dans main`; }},
    {k: "decisions", l: "Décisions", hint: () => { const n = (S.asks.open || []).filter(a => !a.reply).length; return n ? `${n} en attente de toi` : "rien en attente"; },
      n: c => c.decisions, nt: n => `${n} décision${n > 1 ? "s" : ""} en attente`},
    {k: "demos", l: "Démos", hint: () => { const n = demoIndex().length; return `${n} fichier${n > 1 ? "s" : ""}`; }}]},
  {k: "self", l: "Auto-amélioration", icon: "self", kids: [
    {k: "self/board", l: "Tableau", hint: () => { const b = S.improvements || [], mine = b.filter(i => i.who === "director").length;
      const open = b.filter(i => i.stage !== "landed" && i.stage !== "closed").length, o = `${open} ouverte${open > 1 ? "s" : ""}`;
      return mine ? `${mine} pour toi · ${o}` : o; }, n: c => c.self, nt: n => `${n} pour toi (un Go, un commit)`},
    {k: "self/activity", l: "Activité", hint: () => { const n = (S.running || []).length; return `${n} session${n > 1 ? "s" : ""} en cours`; }},
    {k: "self/journal", l: "Journal", hint: () => { const d = (S.docs || []).find(d => d.kind === "daily"); return d ? `revue du ${d.name}` : "revues, rétros, comités"; }},
    {k: "self/usage", l: "Analytics", hint: () => uxOn() ? "suivi actif ici" : "suivi coupé ici"}]},
  // Compact: one line of names, scrolled; also: #dept/<id> of a department the roster no longer has. A department's
  // sub-tab carries its « N pour toi » (counts().dept, the same as its card in the Vue d'ensemble), the tab their sum.
  {k: "departments", l: "Pupitres", icon: "departments", compact: true, also: "dept/", kids: () => [{k: "departments", l: "Vue d'ensemble"}, {k: "departments/work", l: "Travaux"}, {k: "interactions", l: "Interactions"},
    ...(S.roster || []).map(d => ({k: "dept/" + d.id, l: d.name, n: c => c.dept[d.id].n, nt: (n, c) => c.dept[d.id].detail})), {k: "committees", l: "Comités"}]},
  // Every setting of the console (renderSettings); the views that had them keep a shortcut.
  {k: "settings", l: "Réglages", icon: "settings", kids: [
    {k: "settings", l: "Marche", hint: () => [halt() ? halt().label.toLowerCase() : "en marche", S.build_off.on && "orchestre arrêté", S.discord_off.on && "Discord coupé"].filter(Boolean).join(" · ")},
    {k: "settings/budget", l: "Budget", hint: () => BUDGET_KEYS.some(budgetLevel) ? "consigne en cours" : "normal"},
    {k: "settings/factory", l: "Concerts", hint: () => `pool de ${(S.workers_cfg || {}).pool ?? (S.pool || {}).pool ?? "?"}`},
    {k: "settings/routines", l: "Routines", hint: () => { const n = (S.routines || []).filter(o => o.enabled).length; return `${n} active${n > 1 ? "s" : ""}`; }},
    {k: "settings/models", l: "Modèles", hint: () => "par département"},
    {k: "settings/connections", l: "Connexions", hint: connHint},
    {k: "settings/remote", l: "Accès distant", hint: () => !S.remote ? "" : S.remote.on ? "ouvert" : "fermé"},
    {k: "settings/usage", l: "Usage", hint: () => `${usd(S.cost_today) || "$0"} aujourd'hui`},
    {k: "settings/machine", l: "Machine", hint: () => { const h = S.host || {}; return ((h.measures || []).find(m => m.key === h.worst) || {}).short || ""; }},
    {k: "settings/skin", l: "Apparence", hint: () => ((S.skins || []).find(s => s.id === S.skin) || {}).name || ""},
    {k: "settings/browser", l: "Ce navigateur", hint: () => `voix ${ttsName(ttsVoice())} · suivi ${uxOn() ? "actif" : "coupé"}`},
    {k: "settings/install", l: "Installation", hint: () => (S.install || {}).installed ? "installée" : "à faire"}]},
];
const navKids = p => typeof p.kids === "function" ? p.kids() : p.kids || [];
// The tab an anchor belongs to and its sub-tab (n, the longest match: #releases/archives/1.3.9 is
// Archives, #releases/1.3.10/grill En cours, #self the first). An unknown anchor shows Releases
// (render's fallback view); no anchor, the Boîte (navRoute).
function navParent(k) {
  let at = null;
  for (const p of NAV) {
    if (!at && (k === p.k || k.startsWith(p.k + "/"))) at = {p, n: null};
    else if (!at && p.also && k.startsWith(p.also)) at = {p, n: null, also: true};
    for (const n of navKids(p)) if ((k === n.k || k.startsWith(n.k + "/")) && !(at && at.n && at.n.k.length >= n.k.length)) at = {p, n};
  }
  if (!at) { const p = NAV.find(x => x.k === "releases"); return {p, n: navKids(p)[0]}; }
  if (!at.n && !at.also) at.n = navKids(at.p)[0] || null;
  return at;
}
// A node's badge: its own count, or the sum of its sub-tabs' with the detail as its title.
function navBadge(node, c) {
  const kids = node.n ? [node] : navKids(node).filter(x => x.n);
  const parts = kids.map(x => [x, x.n(c)]).filter(([, v]) => v), sum = parts.reduce((s, [, v]) => s + v, 0);
  return {html: sum ? `<span class="n">${sum}</span>` : "",
    title: parts.map(([x, v]) => (x === node ? "" : x.l + " : ") + x.nt(v, c)).join(" · ")};
}
// A tab's sub-band, at the head of each of its views: the same markup as the release steps.
function subNav(k) {
  const p = NAV.find(x => x.k === k), cur = navParent(tab).n, c = counts();
  return `<nav class="steps selftabs ${p.compact ? "compact" : ""}" role="tablist" aria-label="${esc(p.l)}">${navKids(p).map(n => {
    const on = !!cur && cur.k === n.k, b = navBadge(n, c);
    return `<button role="tab" aria-selected="${on}" class="step ${on ? "on" : ""}" ${b.title ? `title="${esc(b.title)}"` : ""} onclick="go('${esc(n.k)}')"><b>${esc(n.l)}${b.html}</b>${n.hint ? `<span${n.title ? ` title="${esc(n.title())}"` : ""}>${esc(n.hint())}</span>` : ""}</button>`;
  }).join("")}</nav>`;
}
// The release steps' former anchors (#scope/<v>, #grill/<v>, #review/<v>) open that step in its card; no anchor, the Boîte.
function navRoute(k) {
  const r = (k || "inbox").replace(/^(scope|grill|review)\/([^/]+)$/, "releases/$2/$1");
  if (k && r !== k) history.replaceState(null, "", "#" + r);
  return r;
}
// The Construction tab's eight stages, in the board's four columns (Director 2026-10-05, after his d48 flow): a
// scoped card waits on his framing or on the grill, then on a free chantier, the Guildery builds and reviews it, proves
// it (its demo), it waits on his verdict, then on the merge. prStage() names a PR's « Sur scène » sub-stage (PR_SUB), shown as a chip.
const STAGES = [
  ["framing","Scopé – à cadrer","Une demande de toi à Product, QA ou Design (Recadrer, Capture, Maquette) que son tour n'a pas encore prise"],
  ["grilling","Scopé – à griller","Le grill de la release n'est ni passé ni levé (bin/build la refuse), ou la carte est au grill"],
  ["blocked","Bloquée","Grill passé, mais le maestro ne la lance pas (status:blocked) : elle attend une autre PR ou issue, une preuve, une décision"],
  ["queued","En coulisses","Grill passé ou levé, ni PR ni concert build-<n> : attend un concert libre"],
  ["building","Sur scène","Musicien au travail ou brouillon, revue Guildery à faire, corrections"],
  ["proving","Preuve","Revue OK : sa démo se fait ou reste à faire, pas encore pour toi"],
  ["ready","Pour toi","Revue OK, sans verdict de toi"],
  ["mergeq","File de merge","Approuvée par toi : attend ci-fast vert puis le merge"],
  ["merged","Intégrées","Dans la branche release"],
];
const REL_COLS = [["todo", "À construire", ["framing", "grilling", "blocked"]], ["build", "Construction", ["queued", "building", "proving"]],
  ["you", "Pour toi", ["ready"]], ["merge", "Merge", ["mergeq", "merged"]]];
const PR_SUB = {review: "Revue Guildery", fixes: "Corrections"};
const stageOf = k => STAGES.find(x => x[0] === (PR_SUB[k] ? "building" : k));
const stageLabel = k => PR_SUB[k] || stageOf(k)[1];
let S = null, tab = navRoute(location.hash.slice(1)), doc = null, docText = "", live = false;
let thread = null, navOpen = false;   // thread: {id, to, title}; navOpen: the brand's menu
const store = (k, v) => { try { if (v === undefined) return JSON.parse(localStorage.getItem(k) || "null"); localStorage.setItem(k, JSON.stringify(v)); } catch { return null; } };
const collapsed = store("collapsed") || {};
const drafts = {}, opened = {}, choice = {}, busy = {};
const atts = {};   // composer key → [{id, name, size, kind, up, error}]: files staged by /api/upload

const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const md = s => {
  if (window.marked && window.DOMPurify) return DOMPurify.sanitize(marked.parse(String(s ?? ""), {breaks: true}));
  return "<p>" + esc(s).replace(/\n/g, "<br>") + "</p>";
};
const linkify = (s, repo) => esc(s).replace(/#(\d{3,5})\b/g, `<a href="https://github.com/${repo}/issues/$1" target="_blank">#$1</a>`);
const t = iso => { if (!iso) return ""; const d = new Date(iso); return isNaN(d) ? "" : d; };
const hm = iso => { const d = t(iso); return d ? d.toLocaleTimeString("fr-FR", {hour:"2-digit", minute:"2-digit", timeZone:"Europe/Paris"}) : ""; };
const dayhm = iso => { const d = t(iso); if (!d) return ""; const today = new Date().toDateString() === d.toDateString();
  return today ? hm(iso) : d.toLocaleString("fr-FR", {weekday:"short", day:"numeric", hour:"2-digit", minute:"2-digit", timeZone:"Europe/Paris"}); };
const ago = iso => { const d = t(iso); if (!d) return ""; const m = Math.round((Date.now() - d) / 60000);
  return m < 1 ? "à l'instant" : m < 60 ? `il y a ${m} min` : m < 1440 ? `il y a ${Math.round(m/60)} h` : `il y a ${Math.round(m/1440)} j`; };
const left = iso => { const d = t(iso); if (!d) return ""; const m = Math.ceil((d - Date.now()) / 60000);   // time until: "2 j 5 h", "5 h 12", "40 min"
  if (m <= 0) return ""; const j = Math.floor(m / 1440), h = Math.floor(m % 1440 / 60), mn = m % 60;
  return j ? `${j} j${h ? ` ${h} h` : ""}` : h ? `${h} h ${String(mn).padStart(2, "0")}` : `${mn} min`; };
const usd = n => n == null ? "" : "$" + Number(n).toFixed(n < 10 ? 2 : 0);
const dur = (a, b) => { const x = t(a), y = b ? t(b) : new Date(); if (!x || !y) return ""; const m = Math.round((y - x) / 60000);
  return m < 60 ? `${m} min` : `${Math.floor(m/60)} h ${String(m%60).padStart(2,"0")}`; };

async function post(path, body) {
  const r = await fetch(path, {method:"POST", headers:{"Content-Type":"application/json","X-Guildery":"1"}, body:JSON.stringify(body)});
  if (r.status === 401) { location.reload(); return {}; }   // logged out: the login page
  const j = await r.json().catch(() => ({}));
  if (r.status === 403 && j.remote) { location.reload(); return {}; }   // remote access closed: its 403 page
  if (!r.ok) throw new Error(j.error || r.statusText);
  return j;
}
async function send(key, path, body, after) {
  if (busy[key]) return;
  busy[key] = true; render();
  try { const j = await post(path, body); after && after(j); }
  catch (e) { ux({k: "error", tab: uxTab(tab), path, msg: e.message}); alert(e.message); }
  finally { busy[key] = false; render(); }
}

// A short notice, bottom right, gone after ~5 s or on a click; action {label, run}: a link in it.
function toast(msg, action) {
  let box = document.getElementById("toasts");
  if (!box) {
    box = document.createElement("div");
    Object.assign(box, {id: "toasts", className: "toasts"});
    box.setAttribute("role", "status");
    document.body.append(box);
  }
  const el = document.createElement("div"), m = document.createElement("span");
  el.className = "toast"; m.textContent = msg; el.append(m);
  if (action) {
    const b = document.createElement("button");
    b.textContent = action.label; b.onclick = () => action.run(); el.append(b);
  }
  const timer = setTimeout(() => el.remove(), 5000);
  el.onclick = () => { clearTimeout(timer); el.remove(); };
  box.append(el);
}

// ------------------------------------------------------------- derived state

// The ledger: each session's scope as bin/guildery spawn recorded it (items
// pr-<n>, issue-<n>, release-<v>, ask-<key>, proposal-<id>). PR and issue
// numbers share GitHub's namespace, so a number matches either.
const itemNum = k => { const m = /^(?:pr|issue)-(\d+)$/.exec(k || ""); return m && m[1]; };
// An umbrella issue has several PRs, each on its own branch: a session that
// reaches a PR only through such an issue is its own if it runs in the PR's
// worktree (or in none, a conversation about the issue).
const prOwns = (pr, s) => ((s.scope || {}).items || []).some(k => itemNum(k) === String(pr.number))
  || !/\/worktrees\//.test(s.cwd || "") || (s.cwd || "").endsWith("/" + pr.head);
const prKeys = pr => [pr.number, ...(pr.issues || [])];
function sessionsOn(keys, from = S.running, pr = null) {
  const set = new Set(keys.map(String));
  return (from || []).filter(s => ((s.scope || {}).items || []).some(k => set.has(k) || set.has(itemNum(k))) && (!pr || prOwns(pr, s)));
}
// Workers (chantiers, bin/guildery's `worker`) only: what moves a card between stages.
function sessionsFor(nums, pr) { return sessionsOn(nums, S.running, pr).filter(s => s.worker); }
// A record's live process: an omp row names its running record (gid), a legacy Claude row has its id.
const hostOf = id => { const host = (S.factory || {}).host || []; return host.find(h => h.gid === id) || host.find(h => h.session_id === id); };
const STEP = {tool: "🔧", error: "⚠️", say: "💬", result: "↩", prompt: "👤"};
function prStage(pr) {
  if (pr.state === "MERGED") return ["merged", "intégrée " + dayhm(pr.merged)];
  const runs = sessionsFor(prKeys(pr), pr);
  const b = runs.find(s => s.role.startsWith("build") || s.role.startsWith("fix"));
  if (b) return ["building", `musicien au travail depuis ${dur(b.started_at)}`];
  const r = runs.find(s => s.role.startsWith("review"));
  if (r) return ["review", `revue en cours depuis ${dur(r.started_at)}`];
  if (pr.draft) return ["building", "brouillon"];
  // His verdict: approved, it waits on the merge; his changes or question newer than the last Guildery review send it back
  // to construction (« fixes »: prBlock's governor); « hold » stays « Pour toi ».
  const rev = pr.review, v = liveVerdict(pr);
  if (v && v.verdict === "approve") return ["mergeq", `approuvée le ${dayhm(v.at)} : attend ci-fast vert puis le merge`];
  if (v && (v.verdict === "changes" || v.verdict === "question") && (!rev || t(v.at) > t(rev.at))) return ["fixes", `tes retours du ${dayhm(v.at)}`];
  if (!rev) return ["review", "jamais revue par la Guildery"];
  if (pr.last_commit && t(pr.last_commit) > t(rev.at)) return ["review", `commits poussés ${ago(pr.last_commit)}, pas encore revus`];
  if (rev.base_blocked) return ["fixes", `bloquée par la base, ${rev.base_wait ? "attend " + rev.base_wait : "attend un correctif"}`];
  if (rev.needs_fixes) return ["fixes", `revue du ${dayhm(rev.at)} : corrections demandées`];
  // A PR that changes a screen (bin/console's demo_due) enters « Pour toi » once its demo-<n> session has ended with
  // its media (prDemos: named after the PR or one of its issues): « Preuve » while one runs, media or not (a demo he asks
  // again on a ready card included), or while none exists yet.
  const d = sessionsOn(prKeys(pr), S.running, pr).find(s => /^demo-/.test(s.role || ""));
  if (d) return ["proving", `démo en cours depuis ${dur(d.started_at)}`];
  if (pr.demo_due && !prDemoMedia(pr).length) return ["proving", "revue OK, démo à faire"];
  return ["ready", `revue OK ${ago(rev.at)}`];
}
// The open asks that wait on him about this release (proposal 2026-10-08-d3): unanswered (!a.reply, as counts() and the
// Boîte), naming its version (a whole token: 1.3.1 doesn't take 1.3.13) or one of its numbers in their question only,
// not in their options or context, where a transverse decision cites a release in passing.
function relAsks(rel) {
  const nums = new Set([...rel.prs.flatMap(p => [p.number, ...(p.issues || [])]), ...rel.issues.map(i => i.number)].map(String));
  const v = rel.version.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"), ver = new RegExp(`(?<![\\d.])${v}(?!\\.?\\d)`);
  return (S.asks.open || []).filter(a => !a.reply && (ver.test(a.question || "")
    || [...(a.question || "").matchAll(/#(\d{3,5})/g)].some(m => nums.has(m[1]))));
}
function counts() {
  const rels = S.releases || [];
  let ready = 0;
  rels.forEach(r => { if (isLot(r)) ready += lotForYou(r);   // a lot's PRs are bin/auto-merge's, its merge is his
    else r.prs.forEach(p => { if (prStage(p)[0] === "ready" && !liveVerdict(p)) ready++; }); });
  const asks = (S.asks.open || []).filter(a => !a.reply).length;
  const self = (S.improvements || []).filter(i => i.who === "director").length;   // waiting on him: a Go, a commit
  const inbox = inboxGroups().reduce((s, g) => s + g.n, 0), seen = convSeen();
  const dept = Object.fromEntries((S.roster || []).map(d => [d.id, deptForYou(d.id, seen)]));   // id → its « N pour toi »
  return {releases: ready, decisions: asks, self, chat: chatUnread(), inbox, dept};
}
const chatUnread = () => (S.threads || []).filter(m => m.who === "guildery" && subjectOf(m.thread) === "dept-governor" && t(m.at) > t(lastSeenChat())).length;
function lastSeenChat() {
  try { let v = localStorage.getItem("chatSeen"); if (!v) { v = new Date().toISOString(); localStorage.setItem("chatSeen", v); } return v; }
  catch { return new Date().toISOString(); }
}
function markChatSeen() { try { localStorage.setItem("chatSeen", new Date().toISOString()); } catch {} }
// « Vu » per conversation (dept-<id>*, the « N pour toi » of Pupitres): its `last` when it was last shown;
// "*" holds the first visit, the mark of those never shown (as chatSeen). One browser's memory.
function convSeen() {
  try { const m = JSON.parse(localStorage.getItem("convSeen") || "{}"); if (!m["*"]) { m["*"] = new Date().toISOString(); localStorage.setItem("convSeen", JSON.stringify(m)); } return m; }
  catch { return {"*": new Date().toISOString()}; }
}
function markConvSeen(id) {
  const c = threadInfo(id), m = convSeen();
  if (!c || m[id] === c.last) return;
  m[id] = c.last;
  try { localStorage.setItem("convSeen", JSON.stringify(m)); } catch {}
}

// ------------------------------------------------------------- header

// One row: brand · tabs · a status summary that opens « État » (governor,
// workers, cost, connection, quota, machine, budget) · the kill switch as a
// power switch (« Concerts »'s is in « État » and Réglages › Marche). Narrower screens put the tabs on a second row;
// on a phone the brand's menu stands for them and the switch is in « État »
// only (one row, all of it sticky; a paused head and « Orchestre arrêté » say what is off).
let stateOpen = false;
const ICON = {
  pause: '<path d="M6 3.5v9M10 3.5v9"/>',
  chev: '<path d="M4 6l4 4 4-4"/>',
  refresh: '<path d="M13 8a5 5 0 1 1-1.5-3.6M13 2.5v2.8h-2.8"/>',
  chat: '<path d="M3 3.5h10a1 1 0 0 1 1 1v6a1 1 0 0 1-1 1H8.2L5 14v-2.5H3a1 1 0 0 1-1-1v-6a1 1 0 0 1 1-1z"/>',
  alarm: '<circle cx="8" cy="9" r="4.6"/><path d="M8 6.8V9l1.5 1.1M2.6 4.3l2.1-1.8M13.4 4.3l-2.1-1.8"/>',
  offline: '<path d="M2.5 2.5l11 11M6 9.2a3 3 0 0 1 2-.7M3.4 6.6A6.6 6.6 0 0 1 6 5.1M12.6 6.6a6.6 6.6 0 0 0-2.5-1.4M8 12h.01"/>',
  // The header's tabs (NAV icon); the Boîte's Maestro sub-tab has chat.
  inbox: '<path d="M2 9.5l1.7-5.4a1 1 0 0 1 1-.6h6.6a1 1 0 0 1 1 .6L14 9.5v3a1 1 0 0 1-1 1H3a1 1 0 0 1-1-1z"/><path d="M2 9.5h3.3l.9 1.6h3.6l.9-1.6H14"/>',
  releases: '<path d="M2.5 2.5h5.3l5.7 5.7a1.2 1.2 0 0 1 0 1.7l-3.6 3.6a1.2 1.2 0 0 1-1.7 0L2.5 7.8z"/><circle cx="5.6" cy="5.6" r="1"/>',
  self: '<path d="M13.5 6.5A5.5 5.5 0 0 0 3.3 5M2.5 9.5A5.5 5.5 0 0 0 12.7 11M3 2.2v2.9h2.9M13 13.8v-2.9h-2.9"/>',
  departments: '<circle cx="8" cy="4.6" r="1.6"/><path d="M4.8 13a3.2 3.2 0 0 1 6.4 0"/><circle cx="2.8" cy="7" r="1.2"/><circle cx="13.2" cy="7" r="1.2"/><path d="M1 12.8a2.3 2.3 0 0 1 2-2.4M15 12.8a2.3 2.3 0 0 0-2-2.4"/>',
  settings: '<path d="M2.5 4.5h1.3M7.2 4.5h6.3M2.5 11.5h6.3M12.2 11.5h1.3"/><circle cx="5.5" cy="4.5" r="1.7"/><circle cx="10.5" cy="11.5" r="1.7"/>',
  idea: '<path d="M6 13.5h4M6.8 15.2h2.4M8 1.5a4.5 4.5 0 0 0-2.7 8.1c.5.4.7.9.7 1.5v.4h4v-.4c0-.6.2-1.1.7-1.5A4.5 4.5 0 0 0 8 1.5z"/>',
  // lucide's pin at 2/3 (viewBox 24 → 16): ico("pin", "fill") full for a pinned card, bare outline for the button off.
  pin: '<path d="M8 11.3v3.4"/><path d="M6 7.17a1.33 1.33 0 0 1-.74 1.19l-1.19.6a1.33 1.33 0 0 0-.74 1.19v.52a.67.67 0 0 0 .67.67h8a.67.67 0 0 0 .67-.67v-.52a1.33 1.33 0 0 0-.74-1.19l-1.19-.6A1.33 1.33 0 0 1 10 7.17V4.67a.67.67 0 0 1 .67-.67 1.33 1.33 0 0 0 0-2.67H5.33a1.33 1.33 0 0 0 0 2.67.67.67 0 0 1 .67.67z"/>',
};
const ico = (n, cls = "") => `<svg class="ico ${cls}" viewBox="0 0 16 16" aria-hidden="true">${ICON[n]}</svg>`;
const heat = pct => pct >= 90 ? "red" : pct >= 70 ? "hot" : "";
const workers = () => (S.running || []).filter(s => s.worker).length;
// The global pool (proposal 2026-10-06-d24, bin/console « pool »): sessions running, concerts and
// improve-* together, over the pool P; poolTitle() the detail, for a title.
const poolUsed = () => { const p = S.pool || {}; return (p.w ?? workers()) + (p.m || 0); };
const poolTitle = () => { const p = S.pool || {};
  return `en tout ${poolUsed()}/${p.pool ?? "?"} (pool global) · concerts ${p.w ?? workers()}/${p.chantiers ?? S.max_workers ?? "?"}${p.borrowed ? `, dont ${p.borrowed} sur des places d'amélioration` : ""}`
    + ` · auto-amélioration ${p.m || 0}/${p.improve ?? "?"}${p.q ? `, ${p.q} Go en file` : ""}`; };
const BUDGET_KEYS = ["week", "five_hour"], BLV = {week: "Semaine", five_hour: "Fenêtre de 5 h"};
const BMODES = {
  week: [["burn", "🔥 Tout consommer", "Plus de rythme hebdo, arrêt à 99 %."],
         ["normal", "Rythme normal", "Les règles de guildery.conf : 1/7 par jour, arrêt à 95 %."],
         ["frugal", "🌙 Économe", "Plus de drive : la Guildery répond seulement. Plafond hebdo facultatif."]],
  five_hour: [["burn", "🔥 Tout consommer", "Drive à chaque tick : on lance jusqu'à 90 % de la fenêtre. Le rythme hebdo reste, sauf si la semaine brûle aussi."],
              ["normal", "Règles normales", "On lance jusqu'à 90 % de la fenêtre, à toute heure."],
              ["frugal", "🌙 Garder la fenêtre", "Plus de lancement passé un plafond de la fenêtre, à toute heure (40 % par défaut)."]],
};
const budgetLevel = k => S.budget && S.budget[k] && S.budget[k].active ? S.budget[k] : null;
const budgetTitle = (k, mode) => (BMODES[k].find(([m]) => m === mode) || [0, mode])[1];
function quota() {
  const q = S.quota || {}, w = q.week || {}, f = q.five_hour || {};
  const a = (/(\d+(?:\.\d+)?)% allowed/.exec(q.pace || "") || [])[1];   // "15.4% allowed"
  return {w, f, allowed: a == null ? null : Math.min(100, +a),
    wTitle: (q.pace || "") + (w.resets_at ? " · remise à zéro " + dayhm(w.resets_at) : ""),
    fTitle: f.resets_at ? "fenêtre de 5 h, remise à zéro " + hm(f.resets_at) : ""};
}
function gov() {
  const g = S.governor;
  if (g.running) return {cls: "busy", pulse: true, long: "Maestro au travail", short: "Maestro au travail"};
  if (g.inbox) return {cls: "wait", long: `${g.inbox} message${g.inbox > 1 ? "s" : ""} en attente`, short: `${g.inbox} en attente`};
  return {cls: "idle", long: "Maestro au repos", short: "Maestro au repos", wake: true};
}
const meter = (label, pct, title, mark) => `<span class="meter" title="${esc(title)}"><span class="ml">${label}</span>
  <span class="track"><span class="fill ${heat(pct)}" style="width:${Math.min(100, pct || 0)}%"></span>${mark != null ? `<span class="mark" style="left:${mark}%"></span>` : ""}</span>
  <span class="mv">${pct == null ? "?" : Math.round(pct) + " %"}</span></span>`;
const ring = (label, pct, title, {mark, text, sub, cls} = {}) => `<span class="ring ${cls ?? heat(pct)}" title="${esc(title)}"><svg viewBox="0 0 20 20" aria-hidden="true">
    <circle class="bg" cx="10" cy="10" r="7.5"/><circle class="fg" cx="10" cy="10" r="7.5" pathLength="100" stroke-dasharray="${Math.max(.01, Math.min(100, pct || 0))} 100"/>
    ${mark != null ? `<circle class="mk" cx="10" cy="10" r="7.5" pathLength="100" stroke-dasharray="1.5 100" stroke-dashoffset="${-(mark - .75)}"/>` : ""}</svg>
  <span class="rv"><b>${text != null ? esc(text) : pct == null ? "?" : Math.round(pct) + " %"}</b>${sub ? `<i>${esc(sub)}</i>` : ""}</span><small>${label}</small></span>`;

// Stopped: his pause (operating/PAUSE) or the weekly quota's hard stop (runtime/quota.hardstop,
// bin/tick); nothing starts either way and « Reprendre » lifts both. null when running.
const halt = () => S.paused.on ? {label: "En pause", text: S.paused.text}
  : S.hardstop.on ? {label: "Arrêt de quota", text: S.hardstop.text} : null;
// The heartbeat stopped (bin/console heartbeat()): no tick for stale_min, so nothing moves by itself.
// Its age in minutes, null while it beats (or on a console too old to say, or while the page hears
// nothing: its heartbeat is then as old as the rest, and « Hors ligne » says so).
const beatStopped = () => { const b = S.heartbeat; if (!b || stateOld()) return null;
  const m = b.last ? Math.floor((Date.now() - t(b.last)) / 60000) : Infinity; return m >= b.stale_min ? m : null; };
const beatSince = m => m === Infinity ? "n'a jamais tourné" : `ne tourne plus depuis ${m >= 120 ? Math.floor(m / 60) + " h" : m + " min"}`;
function renderBar() {
  const {w, f, allowed, wTitle, fTitle} = quota(), g = gov(), h = halt(), paused = !!h, hb = hostBad();
  const head = paused ? {cls: "bad", icon: ico("pause"), long: h.label, short: h.label}
    : !live ? {cls: "stale", icon: ico("offline"), long: "Hors ligne", short: "Hors ligne"}
    : beatStopped() != null ? {cls: "bad", icon: ico("alarm"), long: "Tick arrêté", short: "Tick arrêté"}
    : {cls: g.cls, icon: `<span class="dot ${g.pulse ? "live" : ""} ${hb.length ? "warn" : ""}"></span>`, long: g.long, short: g.short};
  const hdr = document.querySelector("header"), c = counts(), at = navParent(tab), dec = navBadge(navParent("decisions").n, c);
  hdr.classList.toggle("paused", paused);
  // The instance's name and tagline (guildery.conf § Instance; without instance.conf: Guildery, none).
  const brand = S.instance_name || "Guildery", tagline = S.instance_tagline || "", title = `${brand}${tagline ? " · " + tagline : ""} · console`;
  if (document.title !== title) document.title = title;
  // The brand carries the decisions waiting on him: seen from every view, the phone's included.
  morph(document.getElementById("bar"), `<span class="brandwrap" onfocusout="navBlur(event)">
      <button class="brand" aria-expanded="${navOpen}" ${navOpen ? 'aria-controls="navmenu"' : ""} aria-label="Menu de navigation" onclick="navToggle()"
        onkeydown="if(event.key==='ArrowDown'){event.preventDefault();navToggle(true)}"
        title="Toute la navigation${dec.title ? " · " + esc(dec.title) : ""}"><img src="${esc(imgUrl("logo"))}" alt="" onerror="this.remove()"><span class="bn">${esc(brand)}${tagline ? `<small>${esc(tagline)}</small>` : ""}</span>${dec.html}${ico("chev", "chev")}</button>
      ${navOpen ? navMenu(c, at) : ""}</span>
    <span class="cluster">
      ${consoleStale() ? `<button class="bnew" onclick="reloadConsole()" title="La console a changé sur le serveur (${esc(S.console_rev)}, chargée : ${esc(pageRev.rev)}) : recharger la page"><span class="hide-m">Nouvelle version · </span>Recharger</button>`
        : stateOld() ? `<button class="bnew" onclick="reloadConsole()" title="Plus de nouvelles du serveur : la page se reconnecte d'elle-même ; recharger la page">Recharger</button>` : ""}
      <button class="summary" aria-expanded="${stateOpen}" onclick="stateOpen=!stateOpen;render()" title="État, quota, machine et consigne de budget${hb.length ? " · machine : " + esc(hb.map(m => m.short).join(", ")) : ""}${S.remote && S.remote.on ? " · accès distant ouvert" : ""}${S.build_off.on ? " · orchestre à l'arrêt" : ""}${S.verify_off.on ? " · répétitions à l'arrêt" : ""}">
        <span class="head ${head.cls}">${head.icon}<span class="hide-m">${head.long}</span><span class="show-m">${head.short}</span></span>
        <span class="sep"></span>
        <span class="rings">${ring("semaine", w.utilization, wTitle, {mark: allowed, sub: left(w.resets_at)})}${ring("5 h", f.utilization, fTitle, {sub: left(f.resets_at)})}${ring("concerts", (S.pool || {}).pool ? poolUsed() / S.pool.pool * 100 : null, poolTitle(), {text: `${poolUsed()}/${(S.pool || {}).pool ?? "?"}`, cls: "occ"})}${machineRing()}</span>
        ${BUDGET_KEYS.map(k => { const l = budgetLevel(k); return l ? `<span class="bmode" title="${BLV[k]} : ${esc(budgetTitle(k, l.mode))} jusqu'à ${dayhm(l.until_local)}">${l.mode === "burn" ? "🔥" : "🌙"}${k === "five_hour" ? "<small>5h</small>" : ""}</span>` : ""; }).join("")}
        ${S.remote && S.remote.on ? `<span class="bremote" title="Accès distant ouvert depuis ${dayhm(S.remote.since)}${S.remote.until_by === "window" ? `, fermé à ${hm(S.remote.until)} (fin de plage)` : left(S.remote.until) ? `, fermé dans ${left(S.remote.until)} sans usage` : ""} : Réglages › Accès distant">VPN ouvert</span>` : ""}
        ${S.build_off.on ? `<span class="bstop" title="Orchestre à l'arrêt : aucun concert ne démarre, les conversations continuent${S.build_off.text ? ` (${esc(S.build_off.text)})` : ""} : État › Concerts">Orchestre arrêté</span>` : ""}
        ${improveOff() ? `<span class="bstop" title="Auto-amélioration en pause : tableau gelé, ni Go, ni Recadrer, ni idée, ni landing${S.improve_off.text ? ` (${esc(S.improve_off.text)})` : ""} : État › Auto-amélioration">Auto-amélioration suspendue</span>` : ""}
        ${S.verify_off.on ? `<span class="bstop" title="Répétitions à l'arrêt : la file de vérification ne prend aucune demande, elles attendent${S.verify_off.text ? ` (${esc(S.verify_off.text)})` : ""} : État › Répétitions">Répétitions arrêtées</span>` : ""}
        ${ico("chev", "chev")}</button>
      <button class="power" role="switch" aria-checked="${!paused}" onclick="togglePause()"
        title="${paused ? `${h.label} : clique pour reprendre` : "En marche : clique pour mettre en pause (rien de nouveau ne démarre)"}"><span class="sw"></span>${paused ? h.label : "En marche"}</button>

    </span>`);
  const tabs = document.getElementById("tabs");
  morph(tabs, NAV.map(p => {
    const on = p === at.p, b = navBadge(p, c);
    return `<button class="${on ? "on" : ""}" ${on ? 'aria-current="page"' : ""} ${b.title ? `title="${esc(b.title)}"` : ""} onclick="go('${p.k}')">${ico(p.icon)}${p.l}${b.html}</button>`;
  }).join(""));
  hdr.classList.remove("tworow");   // one row while the tabs fit beside the summary
  if (tabs.scrollWidth > tabs.clientWidth + 1) hdr.classList.add("tworow");
  document.documentElement.style.setProperty("--hdrh", hdr.offsetHeight + "px");
  stripKeep(tabs);
}
// Keep the current entry of a scrolled strip in view (the header's tabs, the departments' band).
function stripKeep(strip) {
  const on = strip && strip.querySelector(".on");
  if (!on || strip.scrollWidth <= strip.clientWidth) return;
  const l = on.offsetLeft - 16, r = on.offsetLeft + on.offsetWidth - strip.clientWidth + 40;
  if (strip.scrollLeft > l) strip.scrollLeft = l; else if (strip.scrollLeft < r) strip.scrollLeft = r;
}
// The brand's menu: the whole tree in links, the current entry marked, the badges included. Closed by
// a choice, Esc (the focus back on the brand), a click or the focus elsewhere; ↑ ↓ move in it.
function navMenu(c, at) {
  const link = (n, cls, on, icon = "") => `<a href="#${esc(n.k)}" class="${cls} ${on ? "on" : ""}" ${on ? 'aria-current="page"' : ""} onclick="event.preventDefault();navPick('${esc(n.k)}')">${icon}${esc(n.l)}${navBadge(n, c).html}</a>`;
  return `<nav class="navmenu" id="navmenu" aria-label="Toute la navigation" onkeydown="navKey(event)">${NAV.map(p => { const kids = navKids(p);
    return `<div class="nm-g ${p.compact ? "compact" : ""}">${link(p, "nm-p" + (p === at.p ? " in" : ""), !kids.length && p === at.p, ico(p.icon))}
      ${kids.length ? `<ul>${kids.map(n => `<li>${link(n, "", !!at.n && at.n.k === n.k)}</li>`).join("")}</ul>` : ""}</div>`; }).join("")}</nav>`;
}
function navToggle(open = !navOpen) {
  navOpen = open; render();
  const m = document.getElementById("navmenu");
  if (m) (m.querySelector("[aria-current]") || m.querySelector("a")).focus();
}
function navClose(back) {
  if (!navOpen) return;
  navOpen = false; render();
  if (back) document.querySelector("header .brand").focus();
}
function navPick(k) { navOpen = false; go(k); document.querySelector("header .brand").focus(); }
function navBlur(e) { if (navOpen && e.relatedTarget && !e.currentTarget.contains(e.relatedTarget)) navClose(); }
function navKey(e) {
  const as = [...document.querySelectorAll("#navmenu a")], i = as.indexOf(document.activeElement);
  const j = {ArrowDown: i + 1, ArrowUp: i - 1, Home: 0, End: as.length - 1}[e.key];
  if (j == null) return;
  e.preventDefault(); as[(j + as.length) % as.length].focus();
}
// The machine's vital signs (bin/console host()): a bad one turns the summary's dot to warn.
const hostBad = () => ((S.host || {}).measures || []).filter(m => m.level === "bad");
// The header's « machine » ring: the CPU measure alone (the exposure has its own signal, the summary's dot):
// filled with the CPU pressure (% of the time a task waits for a CPU, avg60), else load / cores; coloured by its level.
const machineRing = () => {
  const h = S.host || {}, ms = h.measures || [], c = ms.find(m => m.key === "cpu"), w = ms.find(m => m.key === h.worst);
  const ok = c && typeof c.load === "number" && c.cores > 0;
  const pct = !c ? null : typeof c.pressure === "number" ? c.pressure : ok ? Math.min(100, c.load / c.cores * 100) : null;
  const title = (c ? `CPU : ${c.value}` : "CPU : aucune mesure lisible") + (w && w.key !== "cpu" ? ` · ${w.short}` : "");
  return ring("machine", pct, title, {cls: c ? {warn: "hot", bad: "red"}[c.level] || "" : "",
    sub: ok ? `charge ${(Math.round(c.load * 10) / 10).toString().replace(".", ",")}/${c.cores}` : ""});
};
const hostRows = () => { const h = S.host || {}, ms = h.measures || [];
  return `${ms.map(m => `<div class="sp-row"><span>${esc(m.label)}</span><b class="${esc(m.level)}">${esc(m.value)}</b></div>`).join("")
    || `<div class="sp-row"><span class="small muted">aucune mesure lisible</span></div>`}
    <div class="sp-note">${h.at ? `lu ${dayhm(h.at)}` : "jamais lu"}</div>`; };
// État › Quota, the curves: bin/observe's hourly samples (GET /api/quota/history,
// 30 days), loaded when the panel opens, then once an hour while it stays open
// (render runs every 30 s). Inline SVG, no library. A missing hour stays a gap.
let qhist = null, qhistAt = 0, qhistRange = "week";
const QH_RANGES = [["week", "semaine en cours"], ["7", "7 j"], ["30", "30 j"]];
const QH_HOLD = 90;   // FIVE_HOUR_HOLD_PCT (guildery.conf): spawns hold above it
const QH_HOUR = new Intl.DateTimeFormat("en-GB", {hour: "2-digit", hourCycle: "h23", timeZone: "Europe/Paris"});
function quotaHistLoad() {
  if (Date.now() - qhistAt < 3600e3) return;
  qhistAt = Date.now();
  fetch("/api/quota/history?days=30").then(r => r.ok ? r.json() : null).then(j => { if (j) { qhist = j; render(); } }).catch(() => {});
}
// The allowance as bin/usage computes it, at the sample's hour of its own week:
// (hours since the reset + 24) / 168. PACE_UNTIL and the budget instructions aside.
const qhAllowed = s => isNaN(s.r) ? null : Math.min(100, ((s.t - s.r) / 3600e3 + 168 + 24) / 168 * 100);
function quotaCharts() {
  quotaHistLoad();
  const pick = `<div class="sp-row"><span>Historique</span><b><span class="seg">${QH_RANGES.map(([k, l]) =>
    `<button class="small ${qhistRange === k ? "sel" : ""}" onclick="qhistRange='${k}';render()">${l}</button>`).join("")}</span></b></div>`;
  if (!qhist) return pick + `<div class="sp-note">chargement des relevés…</div>`;
  const all = qhist.map(s => ({t: Date.parse(s.ts), r: Date.parse(s.week_resets), w: s.week, f: s.five_hour})).filter(s => !isNaN(s.t));
  const now = Date.now(), weekReset = Date.parse((S.quota.week || {}).resets_at) || (all.length ? all[all.length - 1].r : NaN);
  const [x0, x1] = qhistRange === "week" ? [weekReset - 168 * 3600e3, weekReset] : [now - qhistRange * 86400e3, now];
  const pts = all.filter(s => qhistRange === "week" ? Math.abs(s.r - weekReset) <= 3600e3 : s.t >= x0 && s.t <= x1);
  if (pts.length < 2) return pick + `<div class="sp-note">Pas encore assez de relevés${qhistRange === "week" ? " cette semaine" : ""}.</div>`;
  const W = 400, PT = 8, PH = 60, H = PT + PH + 12, X = t => ((t - x0) / (x1 - x0) * W).toFixed(1), Y = v => (PT + (1 - Math.min(100, Math.max(0, v)) / 100) * PH).toFixed(1);
  // A line breaks on a missing hour; the week's also on a reset (a vertical line where it fell).
  const resets = [], gap = pts.map((s, i) => { const p = pts[i - 1]; return !p || Math.floor(s.t / 3600e3) - Math.floor(p.t / 3600e3) > 1; });
  const reset = pts.map((s, i) => { const p = pts[i - 1], r = !!p && Math.abs(s.r - p.r) > 3600e3;
    if (r) resets.push(Math.min(s.t, Math.max(p.t, p.r)));
    return r; });
  const line = (v, week) => { let d = "", on = false;
    pts.forEach((s, i) => { const y = v(s);
      if (y == null) { on = false; return; }
      const cont = on && !gap[i] && !(week && reset[i]);
      d += cont ? `L${X(s.t)},${Y(y)}` : `M${X(s.t)},${Y(y)}l0,0`; on = true; });
    return d; };
  const days = [];   // Paris midnights
  for (let t = Math.ceil(x0 / 3600e3) * 3600e3; t <= x1; t += 3600e3) if (QH_HOUR.format(t) === "00") { days.push(t); t += 22 * 3600e3; }
  const wday = t => new Date(t).toLocaleDateString("fr-FR", {weekday: "short", timeZone: "Europe/Paris"});
  const dayLabel = t => qhistRange !== "30" ? wday(t) : wday(t) === "lun." ? new Date(t).toLocaleDateString("fr-FR", {day: "numeric", month: "numeric", timeZone: "Europe/Paris"}) : "";
  const when = t => new Date(t).toLocaleString("fr-FR", {weekday: "short", ...(qhistRange === "week" ? {} : {day: "numeric"}), hour: "2-digit", minute: "2-digit", timeZone: "Europe/Paris"});
  const bw = budgetLevel("week"), paced = /paced over/.test(S.quota.pace || "");
  const caveat = bw || paced ? ` (permis au rythme normal${bw ? ` : consigne « ${budgetTitle("week", bw.mode)} » en cours` : ""}${paced ? ", hors PACE_UNTIL" : ""})` : "";
  const tip = s => { const a = qhAllowed(s), r = v => v == null ? "?" : Math.round(v);
    return `${when(s.t)} · semaine ${r(s.w)} % / permis ${r(a)} % · 5 h ${r(s.f)} %${caveat}`; };
  const hw = Math.max(.5, 3600e3 / (x1 - x0) * W);
  const chart = (series, ref, refLabel, cuts = []) => `<svg class="qh" viewBox="0 0 ${W} ${H}" role="img">
    ${days.map(t => `<line class="day" x1="${X(t)}" x2="${X(t)}" y1="${PT}" y2="${PT + PH}"/>${dayLabel(t) ? `<text x="${(+X(t) + 2).toFixed(1)}" y="${H - 2}">${dayLabel(t)}</text>` : ""}`).join("")}
    <line class="ax" x1="0" x2="${W}" y1="${PT + PH}" y2="${PT + PH}"/>
    ${pts.map(s => `<rect class="hv" x="${(+X(s.t) - hw / 2).toFixed(1)}" y="${PT}" width="${hw.toFixed(1)}" height="${PH}"><title>${esc(tip(s))}</title></rect>`).join("")}
    ${ref != null && !isNaN(ref) ? `<line class="cap" x1="0" x2="${W}" y1="${Y(ref)}" y2="${Y(ref)}"/><text class="cap" x="${W}" y="${+Y(ref) - 2}" text-anchor="end">${esc(refLabel)}</text>` : ""}
    ${cuts.map(t => `<line class="rst" x1="${X(t)}" x2="${X(t)}" y1="${PT}" y2="${PT + PH}"/>`).join("")}
    ${series}</svg>`;
  const cap = +S.weekly_hard_pct;
  return pick + `<div class="qhl">Semaine <span>— utilisé · ┄ permis${cap ? ` · <i class="k-cap">┄ plafond ${cap} %</i>` : ""}${resets.length ? ` · <i class="k-rst">│ remise à zéro</i>` : ""}</span></div>
    ${chart(`<path class="allow" d="${line(qhAllowed, true)}"/><path class="used" d="${line(s => s.w, true)}"/>`, cap || null, `plafond ${cap} %`, resets)}
    <div class="qhl">Fenêtre de 5 h <span>— utilisé · <i class="k-cap">┄ seuil ${QH_HOLD} %</i></span></div>
    ${chart(`<path class="used" d="${line(s => s.f)}"/>`, QH_HOLD, `seuil ${QH_HOLD} %`)}`;
}
// Réglages › Machine and › Usage (proposal 2026-10-04-d50): read on the tab only, never in /api/state.
// Loaded when the tab opens (not drawn for over a minute: render runs every 30 s), then once an hour.
const histAt = {}, histSeen = {};
function histLoad(k, url, set) {
  const n = Date.now(), due = n - (histSeen[k] || 0) > 60e3 || n - (histAt[k] || 0) >= 3600e3;
  histSeen[k] = n;
  if (!due) return;
  histAt[k] = n;
  fetch(url).then(r => r.ok ? r.json() : null).then(j => { if (j) { set(j); render(); } }).catch(() => {});
}
const paris = (t, o) => new Date(t).toLocaleDateString("fr-FR", {...o, timeZone: "Europe/Paris"});
const axisDay = (t, short) => short ? paris(t, {weekday: "short"}) : paris(t, {weekday: "short"}) === "lun." ? paris(t, {day: "numeric", month: "numeric"}) : "";
// One hourly curve on [x0, x1], drawn like the quota curves: a gap for an hour without a sample, the
// thresholds dashed (refs: [value, class, label]), the chantiers running as bars behind it (0 to wmax).
function hourChart(pts, val, ymax, refs, x0, x1, wmax, tip) {
  const W = 400, PT = 8, PH = 60, H = PT + PH + 12, X = t => ((t - x0) / (x1 - x0) * W).toFixed(1), hr = t => Math.floor(t / 3600e3);
  const Y = v => (PT + (1 - Math.min(ymax, Math.max(0, v)) / ymax) * PH).toFixed(1), hw = Math.max(.5, 3600e3 / (x1 - x0) * W);
  let d = "", prev = null;
  for (const s of pts) { const v = val(s);
    if (v == null) { prev = null; continue; }
    d += prev && hr(s.t) - hr(prev.t) <= 1 ? `L${X(s.t)},${Y(v)}` : `M${X(s.t)},${Y(v)}l0,0`; prev = s; }
  const days = [], short = x1 - x0 <= 8 * 86400e3;   // Paris midnights
  for (let t = Math.ceil(x0 / 3600e3) * 3600e3; t <= x1; t += 3600e3) if (QH_HOUR.format(t) === "00") { days.push(t); t += 22 * 3600e3; }
  return `<svg class="qh" viewBox="0 0 ${W} ${H}" role="img">
    ${days.map(t => `<line class="day" x1="${X(t)}" x2="${X(t)}" y1="${PT}" y2="${PT + PH}"/>${axisDay(t, short) ? `<text x="${(+X(t) + 2).toFixed(1)}" y="${H - 2}">${axisDay(t, short)}</text>` : ""}`).join("")}
    ${pts.filter(s => s.workers > 0).map(s => { const h = Math.min(1, s.workers / wmax) * PH;
      return `<rect class="wk" x="${(+X(s.t) - hw / 2).toFixed(1)}" y="${(PT + PH - h).toFixed(1)}" width="${hw.toFixed(1)}" height="${h.toFixed(1)}"/>`; }).join("")}
    <line class="ax" x1="0" x2="${W}" y1="${PT + PH}" y2="${PT + PH}"/>
    ${refs.filter(([v]) => v != null).map(([v, cls, l]) => `<line class="${cls}" x1="0" x2="${W}" y1="${Y(v)}" y2="${Y(v)}"/><text class="${cls}" ${cls === "warnl" ? `x="2" text-anchor="start"` : `x="${W}" text-anchor="end"`} y="${+Y(v) - 2}">${esc(l)}</text>`).join("")}
    ${pts.map(s => `<rect class="hv" x="${(+X(s.t) - hw / 2).toFixed(1)}" y="${PT}" width="${hw.toFixed(1)}" height="${PH}"><title>${esc(tip(s))}</title></rect>`).join("")}
    <path class="used" d="${d}"/></svg>`;
}
// Réglages › Machine: bin/observe's hourly host.sample (GET /api/host/history, 30 days), one curve per measure.
let hhist = null, hhistRange = 7;
const HOST_CHARTS = [   // [host.sample key, title, unit, HOST_LIMITS key]
  ["cpu_wait_pct", "CPU en attente", " %", "cpu"], ["load", "Charge", "", null], ["mem_avail_pct", "RAM disponible", " %", "mem"],
  ["swap_pct", "Swap utilisé", " %", "swap"], ["disk_root_pct", "Disque /", " %", "disk"], ["disk_home_pct", "Disque Guildery", " %", "disk"],
  ["temp_cpu", "Température CPU", " °C", "temp_cpu"], ["temp_nvme", "Température NVMe", " °C", "temp_nvme"],
  ["temp_gpu", "Température GPU", " °C", "temp_gpu"], ["gpu_util_pct", "GPU utilisé", " %", null]];
function machineCharts() {
  histLoad("host", "/api/host/history?days=30", j => { hhist = j; });
  const pick = `<div class="sp-row"><span>Historique horaire</span><b><span class="seg">${[7, 30].map(d =>
    `<button class="small ${hhistRange === d ? "sel" : ""}" onclick="hhistRange=${d};render()">${d} j</button>`).join("")}</span></b></div>`;
  if (!hhist) return pick + `<div class="sp-note">chargement des relevés…</div>`;
  const x1 = Date.now(), x0 = x1 - hhistRange * 86400e3, all = hhist.samples || [];
  const pts = all.map(s => ({...s, t: Date.parse(s.ts)})).filter(s => s.t >= x0 && s.t <= x1);
  if (pts.length < 2) return pick + `<div class="sp-note">Pas encore assez de relevés : bin/observe en prend un par heure${all.length ? `, le premier ${dayhm(all[0].ts)}` : ""}.</div>`;
  const wmax = Math.max(1, +S.max_workers || 0, ...pts.map(s => s.workers || 0)), num = v => String(v).replace(".", ",");
  const when = t => new Date(t).toLocaleString("fr-FR", {weekday: "short", day: "numeric", hour: "2-digit", minute: "2-digit", timeZone: "Europe/Paris"});
  return pick + HOST_CHARTS.map(([k, title, unit, lim]) => {
    const has = pts.filter(s => s[k] != null);
    if (!has.length) return "";
    const [warn, bad] = (hhist.limits || {})[lim] || [], cores = Math.max(0, ...has.map(s => s.cores || 0));
    const ymax = k === "load" ? Math.max(cores, ...has.map(s => s.load)) * 1.1 : 100;
    const refs = k === "load" ? [[cores || null, "lim", `${cores} cœurs`]] : [[warn, "warnl", `${num(warn)}${unit}`], [bad, "cap", `${num(bad)}${unit}`]];
    const tip = s => `${when(s.t)} · ${s[k] == null ? "?" : num(s[k]) + unit} · ${s.workers ?? "?"} concert${s.workers > 1 ? "s" : ""}`;
    return `<div class="qhl">${esc(title)} <span>— ${num(has[has.length - 1][k])}${unit} au dernier relevé${warn != null || bad != null ? ` · <i class="k-cap">┄ seuils</i>` : ""} · ▮ concerts (0 à ${wmax})</span></div>
      ${hourChart(pts, s => s[k], ymax, refs, x0, x1, wmax, tip)}`;
  }).join("") + `<div class="sp-note">Un relevé par heure (bin/observe, au battement) ; un trou : pas de relevé cette heure-là (Guildery en pause, machine éteinte). Seuils : HOST_LIMITS, bin/lib/host.py.</div>`;
}
// Réglages › Usage: the ended sessions (GET /api/usage/history?days=N), per day and per model, effort, poste, role.
let uhist = {}, uhistDays = 30;
const secs = s => { if (s == null) return ""; if (s < 90) return `${s} s`; const m = Math.round(s / 60);
  return m < 90 ? `${m} min` : `${Math.floor(m / 60)} h ${String(m % 60).padStart(2, "0")}`; };
const USAGE_TABLES = [["by_model", "Modèle", "par famille : claude-opus-5-5 et opus confondus"],
  ["by_effort", "Effort", "« défaut omp » : aucun effort passé à la session, celui d'omp par défaut"],
  ["by_purpose", "Poste", "bin/lib/usage_split.py"], ["by_role", "Rôle", "le rôle avant son premier tiret : build, review, dept, governor…"]];
function usageStats() {
  const days = uhistDays, u = uhist[days];
  histLoad("usage-" + days, `/api/usage/history?days=${days}`, j => { uhist[days] = j; });
  const pick = `<div class="sp-row"><span>Période</span><b><span class="seg">${[7, 30].map(d =>
    `<button class="small ${days === d ? "sel" : ""}" onclick="uhistDays=${d};render()">${d} j</button>`).join("")}</span></b></div>`;
  if (!u) return pick + `<div class="sp-note">lecture des sessions…</div>`;
  const s = u.sessions, n = u.by_day.length, W = 400, PT = 8, PH = 60, H = PT + PH + 12, bw = W / n;
  const ymax = Math.max(1, ...u.by_day.map(d => d.cost_usd)), noon = d => Date.parse(d + "T12:00:00");
  const bars = `<svg class="qh" viewBox="0 0 ${W} ${H}" role="img">${u.by_day.map((d, i) => { const h = d.cost_usd / ymax * PH, lb = axisDay(noon(d.day), n <= 8);
      return `<rect class="bar" x="${(i * bw + bw * .1).toFixed(1)}" y="${(PT + PH - h).toFixed(1)}" width="${(bw * .8).toFixed(1)}" height="${Math.max(h, 0).toFixed(1)}"><title>${esc(`${paris(noon(d.day), {weekday: "short", day: "numeric", month: "numeric"})} · ${d.n} sessions · ${usd(d.cost_usd) || "$0"} · durée médiane ${secs(d.dur_median_s) || "?"}, moyenne ${secs(d.dur_mean_s) || "?"}`)}</title></rect>`
        + (lb ? `<text x="${(i * bw + 1).toFixed(1)}" y="${H - 2}">${lb}</text>` : ""); }).join("")}
    <line class="ax" x1="0" x2="${W}" y1="${PT + PH}" y2="${PT + PH}"/><text x="0" y="${PT - 1}">${usd(ymax)}</text></svg>`;
  const table = ([k, title, note]) => `<h3 class="small" style="margin:1rem 0 .3rem">${title} <span class="muted">· ${esc(note)}</span></h3>
    <table class="list"><tr><th>${title}</th><th class="right">Sessions</th><th class="right">Coût total</th><th class="right">Coût moyen</th><th class="right">Durée médiane</th></tr>
    ${u[k].map(r => `<tr><td>${esc(r.key)}</td><td class="right">${r.n}</td><td class="right">${usd(r.cost_usd) || "$0"}</td><td class="right">${usd(r.cost_mean_usd)}</td><td class="right">${secs(r.dur_median_s)}</td></tr>`).join("")
      || `<tr><td colspan="5" class="muted">aucune session</td></tr>`}</table>`;
  return pick + `<div class="sp-row"><span>Depuis le ${paris(noon(u.since), {day: "numeric", month: "long"})}</span><b>${s.n} sessions · ${usd(s.cost_usd) || "$0"} · durée médiane ${secs(s.dur_median_s) || "?"}, moyenne ${secs(s.dur_mean_s) || "?"}</b></div>
    <div class="qhl">Coût par jour <span>— survole une barre : sessions, durées</span></div>${bars}
    ${USAGE_TABLES.map(table).join("")}
    <div class="sp-note">Les $ sont l'équivalent API que rapporte chaque session, pas le % de quota : le quota, ce sont les courbes au-dessus. Sessions terminées (runtime/sessions), comptées au jour de leur fin.</div>`;
}
function statePanel() {
  if (!stateOpen) { if (tab !== "settings/usage") qhistAt = 0; return ""; }   // reopened: the curves reload (Réglages › Usage draws them too)
  const {w, f, allowed, wTitle, fTitle} = quota(), g = gov(), h = halt(), paused = !!h;
  return `<div class="statepanel panel" role="dialog" aria-label="État de la Guildery">
    <div class="sp-h">État</div>
    <div class="sp-row"><span>Guildery</span><b><button class="power" role="switch" aria-checked="${!paused}" aria-label="Guildery en marche" onclick="togglePause()"
      title="${paused ? `${h.label} : clique pour reprendre` : "En marche : clique pour mettre en pause (rien de nouveau ne démarre)"}"><span class="sw"></span></button></b></div>
    <div class="sp-row"><span>Maestro</span><b class="${g.cls}">${g.pulse ? `<span class="dot live"></span>` : ""}${g.long}
      ${g.wake ? `<button class="small" title="Réveiller le maestro maintenant : il fait un tour de drive" onclick="wakeGov()">${ico("alarm")} Réveiller</button>` : ""}</b></div>
    <div class="sp-row"><span>Concerts</span><b><span title="${esc(poolTitle())}">${poolUsed()}/${esc((S.pool || {}).pool ?? "?")}</span>
      <button class="small" title="concerts en cours ; leur nombre, le modèle, l'effort et le budget des musiciens : Réglages › Concerts" onclick="stateOpen=false;go('settings/factory')">régler</button>
      <button class="power build" role="switch" aria-checked="${!S.build_off.on}" aria-label="Concerts en marche" onclick="toggleBuild()"
        title="${S.build_off.on ? "Orchestre à l'arrêt : clique pour relancer les concerts" : "Concerts en marche : clique pour arrêter l'orchestre (aucun concert ne démarre, les conversations continuent)"}"><span class="sw"></span></button></b></div>
    <div class="sp-row"><span>Répétitions</span><b><span class="small muted">${S.verify_off.on ? "à l'arrêt" : "en marche"}</span>
      ${verifySwitch()}</b></div>
    <div class="sp-row"><span>Auto-amélioration</span><b><span class="small muted">${improveOff() ? "en pause" : "en marche"}</span>
      <button class="power build" role="switch" aria-checked="${!improveOff()}" aria-label="Auto-amélioration en marche" onclick="toggleImprove()"
        title="${improveOff() ? "Auto-amélioration en pause : clique pour relancer le tableau" : "Auto-amélioration en marche : clique pour la mettre en pause (tableau gelé : ni Go, ni idée, ni landing ; les correctifs à la main sur la Guildery attendent aussi)"}"><span class="sw"></span></button></b></div>
    <div class="sp-row"><span>Coût aujourd'hui</span><b>${usd(S.cost_today)}</b></div>
    <div class="sp-row"><span>Connexion</span><b class="${live ? "" : "stale"}">${live ? "en direct" : "hors ligne"} · ${hm(S.now)}</b></div>
    <div class="sp-h">Quota</div>
    <div class="meters">${meter("semaine", w.utilization, wTitle, allowed)}${meter("5 h", f.utilization, fTitle)}</div>
    <div class="sp-note">${allowed != null ? `Permis à ce stade de la semaine : ${allowed} % (repère sur la jauge). ` : ""}${w.resets_at ? `Semaine remise à zéro ${dayhm(w.resets_at)}${left(w.resets_at) ? ` (dans ${left(w.resets_at)})` : ""}. ` : ""}${f.resets_at ? `Fenêtre de 5 h remise à zéro ${dayhm(f.resets_at)}${left(f.resets_at) ? ` (dans ${left(f.resets_at)})` : ""}.` : w.resets_at ? "Fenêtre de 5 h pas encore entamée." : ""}</div>
    <div class="sp-row"><span class="small muted">${S.quota && S.quota.fetched_at ? `lu ${dayhm(S.quota.fetched_at * 1000)}` : "jamais lu"}</span><b>
      <button class="small" title="Relire le quota maintenant, sans attendre le cache (changement de compte, fenêtre remise à zéro)" ${busy.quota ? "disabled" : ""} onclick="send('quota','/api/quota/refresh',{})">${ico("refresh")} ${busy.quota ? "Lecture…" : "Actualiser"}</button></b></div>
    ${quotaCharts()}
    <div class="sp-h">Machine</div>
    ${hostRows()}
    ${S.remote ? `<div class="sp-row"><span>Accès distant</span><b class="${S.remote.on ? "warn" : "ok"}">${S.remote.on ? "ouvert" : "fermé"}
      <button class="small" title="Appareils autorisés, ouverture et fermeture : Réglages › Accès distant" onclick="stateOpen=false;go('settings/remote')">régler</button></b></div>` : ""}
    <div class="sp-h">Consigne de budget</div>
    ${BUDGET_KEYS.map(k => { const l = budgetLevel(k);
      return `<div class="sp-row"><span>${BLV[k]}</span><b>${l ? `${esc(budgetTitle(k, l.mode))} jusqu'à ${dayhm(l.until_local)}` : "normal"}</b></div>`; }).join("")}
    <div class="sp-row"><span></span><b><button class="small" title="Réglages › Budget" onclick="stateOpen=false;go('settings/budget')">Régler…</button></b></div>
  </div>`;
}
// Accès distant, in Réglages › Accès distant (class Remote in bin/console): opened by « Ouvrir » (desktop, on the LAN) or on Discord
// (`REMOTE ON`) or at the start of the time window, closed by « Couper », by Discord (`REMOTE OFF`) or after idle_min without a
// remote request (never during the window). A cut by hand (« Couper », `REMOTE OFF` even with the access closed) suspends the
// window, at every start and whatever it is set to, until the next opening by hand, `REMOTE ON` or « Ouvrir » (r.suspended).
// « Ouvrir », « Autoriser… », « Retirer », the delay and the window are LAN-only (the console refuses them to a remote client):
// hidden when the page is served to one (S.client.remote, from the connection's address).
const REMOTE_ACTIVE_MIN = 5;   // a device is « actif » with a request in the last 5 min
const REMOTE_WHY = {closed: "accès fermé", unknown: "adresse inconnue"};
const REMOTE_IDLE_CHOICES = [15, 30, 60, 120, 240];   // minutes; the console accepts 5–720
const REMOTE_DAYS = ["lun", "mar", "mer", "jeu", "ven", "sam", "dim"];   // ISO 1 (lundi) … 7
const remoteWindowText = w => !w ? "aucune" : `${w.start}–${w.end}${w.end < w.start ? " (passe minuit)" : ""} · ${
  w.days.length === 7 ? "tous les jours" : w.days.map(d => REMOTE_DAYS[d - 1]).join(" ")}`;
function remoteRows() {
  const r = S.remote;
  if (!r) return "";
  const lan = S.client && S.client.remote === false, off = busy.remote ? "disabled" : "";
  const active = d => d.last && Date.now() - new Date(d.last) < REMOTE_ACTIVE_MIN * 60000;
  return `<div class="sp-row"><span>VPN</span><b class="${r.on ? "warn" : "ok"}">${r.on ? `Ouvert depuis ${dayhm(r.since)}` : "Fermé"}
      ${r.on ? `<button class="small" title="Fermer l'accès distant maintenant et suspendre la plage horaire jusqu'à ta prochaine ouverture à la main : « Ouvrir » (desktop) ou Discord (REMOTE ON)" ${off} onclick="closeRemote()">Couper</button>`
        : lan && r.devices.length ? `<button class="small" title="Ouvrir l'accès distant aux appareils autorisés ; fermé après ${r.idle_min} min sans usage" ${off} onclick="openRemote()">Ouvrir</button>` : ""}</b></div>
    ${r.on ? `<div class="sp-row"><span>Fermeture</span><b>${r.until_by === "window" ? `à ${hm(r.until)} (fin de plage)` : left(r.until) ? `dans ${left(r.until)} sans usage` : "imminente"}</b></div>` : ""}
    <div class="sp-row"><span>Délai sans usage</span><b>${lan ? `<select ${off} aria-label="Délai sans usage" onchange="setRemote({idle_min: +this.value})">${
      [...new Set([...REMOTE_IDLE_CHOICES, r.idle_min])].sort((a, b) => a - b).map(m => `<option value="${m}" ${m === r.idle_min ? "selected" : ""}>${m} min</option>`).join("")}</select>` : `${r.idle_min} min`}</b></div>
    <div class="sp-row"><span>Plage horaire</span><b>${esc(remoteWindowText(r.window))}${r.suspended ? ` · suspendue depuis ${dayhm(r.suspended.since)} (${
      r.suspended.by === "console" ? "« Couper »" : "REMOTE OFF"}) : REMOTE ON ou « Ouvrir » la réarme` : ""}
      ${lan ? `<button class="small" title="Ouvert du début à la fin de la plage (heure de Paris), sans fermeture par inactivité" ${off} onclick="editRemoteWindow()">${r.window ? "Modifier" : "Régler…"}</button>` : ""}
      ${lan && r.window ? `<button class="small" ${off} onclick="setRemote({window: null}, 'Désactiver la plage horaire ? Ouverture par Discord ou « Ouvrir » seulement.')">Désactiver</button>` : ""}</b></div>
    ${lan && choice.remoteWin ? `<div class="sp-row" style="flex-wrap:wrap;gap:6px"><span>
      <input type="time" aria-label="Début" value="${esc(choice.remoteWin.start)}" onchange="choice.remoteWin.start=this.value"> –
      <input type="time" aria-label="Fin" value="${esc(choice.remoteWin.end)}" onchange="choice.remoteWin.end=this.value">
      ${REMOTE_DAYS.map((n, i) => `<label class="chk"><input type="checkbox" ${choice.remoteWin.days.includes(i + 1) ? "checked" : ""} onchange="toggleRemoteDay(${i + 1}, this.checked)">${n}</label>`).join("")}</span>
      <b><button class="small primary" ${off} onclick="saveRemoteWindow()">Enregistrer</button> <button class="small" onclick="choice.remoteWin=null;render()">Annuler</button></b></div>` : ""}
    ${r.devices.map(d => `<div class="sp-row"><span>${esc(d.name)} <span class="small muted">${esc(d.ip)}</span></span><b class="${active(d) ? "ok" : ""}">${active(d) ? "actif · " : ""}${d.last ? ago(d.last) : "jamais vu"}
      ${lan && d.source === "console" ? `<button class="small" title="Retirer cet appareil des appareils autorisés" ${off} onclick="revokeRemote('${esc(d.ip)}')">Retirer</button>` : ""}</b></div>`).join("")
      || `<div class="sp-row"><span class="small muted">aucun appareil autorisé : l'accès distant est fermé à tous${lan && r.unknown.length ? " (autorise une adresse refusée ci-dessous)" : ""}</span></div>`}
    ${r.recent.length ? `<div class="sp-note">Refus récents : ${r.recent.slice(0, 5).map(x => `${esc(x.device || x.ip)} ${dayhm(x.at)} (${REMOTE_WHY[x.reason] || esc(x.reason)})`).join(" · ")}</div>` : ""}
    ${r.unknown.length ? `<div class="sp-note">Adresses inconnues refusées</div>${r.unknown.map(x => `<div class="sp-row"><span>${esc(x.ip)} <span class="small muted">× ${x.count} · ${dayhm(x.last)}</span></span><b>
      ${lan ? `<button class="small" title="Autoriser cet appareil (un nom te sera demandé) ; il entre tant que l'accès est ouvert" ${off} onclick="authoriseRemote('${esc(x.ip)}')">Autoriser…</button>` : ""}</b></div>`).join("")}` : ""}
    <div class="sp-note">Ouverture depuis la console du desktop (LAN), Discord (REMOTE ON) ou au début de la plage horaire ; fermeture après ${r.idle_min} min sans usage, jamais pendant la plage. Une coupure à la main (« Couper », REMOTE OFF) suspend la plage jusqu'à ta prochaine ouverture à la main (REMOTE ON ou « Ouvrir »). Délai et plage se règlent depuis le LAN seulement.</div>`;
}
function closeRemote() {
  if (!confirm("Couper l'accès distant ? La plage horaire reste suspendue jusqu'à ta prochaine ouverture à la main : « Ouvrir » (desktop) ou Discord (REMOTE ON).")) return;
  send("remote", "/api/remote/close", {});
}
function openRemote() {
  if (!confirm(`Ouvrir l'accès distant aux appareils autorisés ? Il se ferme après ${S.remote.idle_min} min sans usage.`)) return;
  send("remote", "/api/remote/open", {});
}
function setRemote(body, ask) {
  if (ask && !confirm(ask)) return;
  send("remote", "/api/remote/settings", body);
}
function editRemoteWindow() {
  const w = S.remote.window;
  choice.remoteWin = w ? {start: w.start, end: w.end, days: [...w.days]} : {start: "08:00", end: "20:00", days: [1, 2, 3, 4, 5, 6, 7]};
  render();
}
function toggleRemoteDay(d, on) {
  const w = choice.remoteWin;
  w.days = on ? [...new Set([...w.days, d])].sort((a, b) => a - b) : w.days.filter(x => x !== d);
}
function saveRemoteWindow() {
  send("remote", "/api/remote/settings", {window: choice.remoteWin}, () => { choice.remoteWin = null; });
}
function authoriseRemote(ip) {
  const name = prompt(`Autoriser ${ip} : nom de l'appareil (ex. téléphone)`);
  if (name == null || !name.trim()) return;
  send("remote", "/api/remote/device", {ip, name: name.trim()});
}
function revokeRemote(ip) {
  const d = S.remote.devices.find(x => x.ip === ip);
  if (!confirm(`Retirer ${d ? d.name + " " : ""}(${ip}) des appareils autorisés ?`)) return;
  send("remote", "/api/remote/device/remove", {ip});
}
// « État » closes like a menu: Escape or a click elsewhere.
document.addEventListener("keydown", e => { if (e.key === "Escape" && stateOpen) { stateOpen = false; render(); } });
document.addEventListener("click", e => { if (stateOpen && !e.target.closest(".statepanel,.summary")) { stateOpen = false; render(); } });
window.addEventListener("resize", () => { if (S) renderBar(); });
// The « Idée » button (proposal 2026-10-06-d20), bottom left on every tab: a small pane drops an idea without
// leaving the screen that raised it; its draft is the board's, kept when the pane closes (Escape, a click
// elsewhere). On the board it focuses the board's own form; hidden on a phone's Boîte › Maestro (its composer).
let ideaOpen = false;
// Auto-amélioration en pause (operating/NO_IMPROVE: État › Auto-amélioration, or by hand): the board is frozen, no Go,
// no Recadrer, no new idea (bin/console refuses them too). Optional-safe: an older server sends no improve_off.
const improveOff = () => !!(S.improve_off || {}).on;
const ideaBoard = () => tab === "self" || tab === "self/board";
function renderFab() {
  if (improveOff()) { ideaOpen = false; return ""; }   // no new idea while the directive holds (operating/NO_IMPROVE)
  if (ideaBoard()) ideaOpen = false;
  return `<div class="fab ${tab === "chat" ? "onchat" : ""}" id="fab">
    ${ideaOpen ? `<div class="fab-pane panel" role="dialog" aria-label="Déposer une idée"><h2 class="sec">Déposer une idée</h2>
      <div class="form"><textarea data-draft="idea" autofocus placeholder="Une gêne, un geste de trop, une règle qui manque…"></textarea>
        <div><button class="primary" ${busy.idea ? "disabled" : ""} onclick="sendIdea()">Déposer</button></div></div></div>` : ""}
    <button class="fab-btn" aria-label="Déposer une idée" aria-expanded="${ideaOpen}" onclick="ideaFab()">${ico("idea")}<span>Idée</span></button></div>`;
}
function ideaFab() {
  const t = ideaBoard() && document.querySelector('main textarea[data-draft="idea"]');
  if (t) { t.focus({preventScroll: true}); t.scrollIntoView({block: "center", behavior: "smooth"}); return; }
  ideaOpen = !ideaOpen; render();
  if (ideaOpen) document.querySelector('.fab textarea[data-draft="idea"]')?.focus();
}
document.addEventListener("keydown", e => { if (e.key === "Escape" && ideaOpen) { e.stopImmediatePropagation(); ideaOpen = false; render(); document.querySelector(".fab-btn")?.focus(); } });
document.addEventListener("click", e => { if (ideaOpen && e.target.isConnected && !e.target.closest(".fab")) { ideaOpen = false; render(); } });
// A view's name as the tabs show it: « Réglages › Installation », the parent alone when it has no sub-tab.
const navLabel = route => { const {p, n} = navParent(route); return n && n.l !== p.l ? `${p.l} › ${n.l}` : p.l; };
// The screen an idea leaves from (bin/console /api/idea `screen`), only from the floating button's pane: the view
// and the conversation drawer open at the click. A context for AIOps' framing, never the idea's scope (Director, d29).
const ideaScreen = () => !ideaOpen ? null
  : {route: tab, label: navLabel(tab), drawer: thread ? {id: thread.id, title: thread.title || ""} : null};
function wakeGov() {
  if (halt()) return alert(`La Guildery est à l'arrêt (${halt().label.toLowerCase()}) : clique d'abord sur Reprendre.`);
  send("wake", "/api/wake", {});
}
function togglePause() {
  const on = !halt();
  if (on && !confirm("Mettre la Guildery en pause ? Rien de nouveau ne démarre (les sessions en cours continuent).")) return;
  send("pause", "/api/pause", {on});
}
// Orchestre à l'arrêt (operating/NO_BUILD): no chantier starts (bin/guildery, bin/tick),
// the conversations go on, so AIOps and AIR can repair the factory.
function toggleBuild() {
  const off = !S.build_off.on;
  if (off && !confirm("Arrêter l'orchestre ? Aucun concert ne démarre (les sessions en cours finissent) ; les conversations continuent.")) return;
  send("build", "/api/build", {off});
}
// Répétitions à l'arrêt (operating/NO_VERIFY): bin/verify's worker takes no new request, the
// run in the slot finishes and the requests wait in the queue; back on, the console starts a worker.
function toggleVerify() {
  const off = !S.verify_off.on;
  if (off && !confirm("Arrêter les Répétitions ? Le run en cours finit, les demandes attendent dans la file.")) return;
  send("verify", "/api/verify", {off});
}
function verifySwitch() {
  return `<button class="power build" role="switch" aria-checked="${!S.verify_off.on}" aria-label="Répétitions en marche" onclick="toggleVerify()"
    title="${S.verify_off.on ? "Répétitions à l'arrêt : clique pour relancer la file de vérification" : "Répétitions en marche : clique pour les arrêter (le run en cours finit, les demandes attendent)"}"><span class="sw"></span></button>`;
}
// Auto-amélioration en pause (operating/NO_IMPROVE): the board freezes (no improve-* spawn, landing,
// relance, instance-PR pass, retro, Go, Recadrer, idea); « Pas maintenant » and « Fermer » stay.
function toggleImprove() {
  const off = !improveOff();
  if (off && !confirm("Mettre l'auto-amélioration en pause ? Le tableau se fige : ni Go, ni Recadrer, ni idée, ni landing ; les correctifs à la main sur la Guildery attendent aussi (AGENTS.md). « Pas maintenant » et « Fermer » restent possibles.")) return;
  send("improve", "/api/improve", {off});
}
// Discord off: the replies stay in the console (bin/notify, bin/tick). Writing
// on Discord turns it back on.
function toggleDiscord() { send("discord", "/api/discord", {off: !S.discord_off.on}); }
// Notifications on this device (proposal 2026-10-04-d34): Web Push through /sw.js, the subscription
// kept by bin/push. On iOS only the console added to the home screen gets them, and the permission is
// asked on a click. PUSH.state: ios (not installed), unsupported, denied, on, off; msg: the last outcome.
const PUSH = {state: null, msg: ""};
const pushIOS = () => /iPhone|iPad|iPod/.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
const pushApp = () => matchMedia("(display-mode: standalone)").matches || navigator.standalone === true;
async function pushSub() {
  const reg = await navigator.serviceWorker.getRegistration("/");
  return reg ? reg.pushManager.getSubscription() : null;
}
async function pushCheck() {
  let s = "off";
  try {
    if (pushIOS() && !pushApp()) s = "ios";
    else if (!window.isSecureContext || !("serviceWorker" in navigator) || !("PushManager" in window) || !("Notification" in window)) s = "unsupported";
    else if (Notification.permission === "denied") s = "denied";
    else if (await pushSub()) s = "on";
  } catch (e) { PUSH.msg = e.message; }
  PUSH.state = s; render();
}
async function pushRun(what, fn) {
  if (busy.push) return;
  busy.push = true; PUSH.msg = ""; render();
  try { PUSH.msg = await fn(); }
  catch (e) { PUSH.msg = "Erreur : " + e.message; ux({k: "error", tab: uxTab(tab), path: "push/" + what, msg: e.message}); }
  finally { busy.push = false; await pushCheck(); }
}
function pushOn() {
  // The permission first, in the click itself (iOS refuses it after an await).
  const asked = Notification.requestPermission();
  pushRun("on", async () => {
    if (await asked !== "granted") throw new Error("autorisation refusée (réglages de l'appareil › Notifications)");
    const reg = await navigator.serviceWorker.register("/sw.js", {scope: "/"});
    await navigator.serviceWorker.ready;
    const r = await fetch("/api/push/key"), j = await r.json().catch(() => ({}));
    if (!r.ok || !j.key) throw new Error(j.error || r.statusText);
    const key = Uint8Array.from(atob(j.key.replace(/-/g, "+").replace(/_/g, "/")), c => c.charCodeAt(0));
    const sub = await reg.pushManager.getSubscription() || await reg.pushManager.subscribe({userVisibleOnly: true, applicationServerKey: key});
    const res = await post("/api/push/subscribe", {subscription: sub.toJSON()});
    return `Activées : ${res.devices} appareil${res.devices > 1 ? "s" : ""} abonné${res.devices > 1 ? "s" : ""}.`;
  });
}
function pushOff() {
  pushRun("off", async () => {
    const sub = await pushSub();
    if (sub) { await post("/api/push/unsubscribe", {endpoint: sub.endpoint}); await sub.unsubscribe(); }
    return "Désactivées sur cet appareil.";
  });
}
function pushTest() {
  pushRun("test", async () => {
    const j = await post("/api/push/test", {});
    return !j.devices ? "Aucun appareil abonné." : `Essai envoyé à ${j.sent}/${j.devices} appareil${j.devices > 1 ? "s" : ""}`
      + (j.failed ? ` · ${j.failed} en échec (runtime/logs/push.log)` : "") + (j.removed ? ` · ${j.removed} retiré${j.removed > 1 ? "s" : ""}` : "") + ".";
  });
}
function pushRow() {
  const s = PUSH.state, dis = busy.push ? "disabled" : "";
  const label = {ios: "app à installer", unsupported: "indisponibles ici", denied: "refusées", on: "activées", off: "désactivées"}[s] || "…";
  const btns = s === "on" ? `<button class="small" ${dis} onclick="pushTest()">Tester</button><button class="small" ${dis} onclick="pushOff()">Désactiver</button>`
    : s === "off" ? `<button class="small" ${dis} onclick="pushOn()">Activer</button>` : "";
  const note = s === "ios" ? "Ajoute la console à l'écran d'accueil (Partager › Sur l'écran d'accueil) pour recevoir les notifications."
    : s === "denied" ? "Refusées pour ce site : à réautoriser dans les réglages de l'appareil ou du navigateur."
    : s === "unsupported" ? "Ce navigateur ne reçoit pas de notifications push (HTTPS et service worker requis)." : "";
  return `<div class="sp-row"><span>Notifications sur cet appareil</span><b>${label}${btns}</b></div>`
    + [note, PUSH.msg].filter(Boolean).map(m => `<div class="sp-note">${esc(m)}</div>`).join("");
}
function go(k) { tab = k; location.hash = k; if (k === "chat") markChatSeen(); render(); window.scrollTo(0, 0); }

// ------------------------------------------------------------- inbox

// The Boîte (#inbox, proposal 2026-10-06-d27): what waits on him, one group per open release, the self-improvement,
// each department, the maestro, each line from what its view already reads (relMine, the board's who, deptForYou).
// The maestro's group holds only its decisions: its unread messages wait on nobody (proposal 2026-10-08-d23).
// Every line opens in the drawer, over the Boîte (proposal 2026-10-06-d30): a release step (openStep),
// a card, a conversation; its `open` is required (renderInbox has no other way out). A decision shows once: in
// its release, else its department, else the maestro's. Fixed priorities: INBOX_PRIO. The groups sort by their best
// priority, then version or name; the badge (counts().inbox) is the sum of the lines' n. The pinned cards head it (pinGroup).
const INBOX_PRIO = {1: ["bad", "bloque une release"], 2: ["acc", "attend ton verdict"], 3: ["vio", "auto-amélioration"], 4: ["", "à lire"]};
function inboxGroups() {
  const placed = new Set(), seen = convSeen(), imps = S.improvements || [], groups = [], js = JSON.stringify;
  const ask = (a, prio) => (placed.add(a.key), {prio, n: 1, hash: "decisions", label: "Décision : " + String((a.brief && a.brief.title) || a.question || a.raw).replace(/\s+/g, " ").slice(0, 140),
    open: `openThread(${js({id: "ask-" + a.key, to: "governor", title: "Ask du " + a.date})})`});
  (S.releases || []).forEach(rel => groups.push({key: "rel-" + rel.version, title: (isLot(rel) ? "Lot " : "Release ") + relLabel(rel), sort: rel.version, icon: ico("releases"),
    lines: relMine(rel).filter(l => !l.asks).map(l => ({...l, open: `openStep(${js(rel.version)},${js(l.step)}${l.kind ? "," + js(l.kind) : ""})`}))
      .concat(relAsks(rel).filter(a => !a.reply && !placed.has(a.key)).map(a => ask(a, 1)))}));
  const old = i => { const d = t(i.dropped_at || i.since); return d && Date.now() - d > 864e5; };
  groups.push({key: "self", title: "Auto-amélioration", sort: "Auto-amélioration", icon: ico("self"), lines: [
    ...imps.filter(i => i.who === "director").map(i => ({prio: 3, n: 1, label: i.title, note: i.why, hash: "self/board", open: `openImp(${js(i.id)})`})),
    ...imps.filter(i => i.stage === "dropped" && i.who !== "director" && old(i)).map(i => ({prio: 3, n: 1, label: "Idée à cadrer : " + i.title,
      note: "déposée " + ago(i.dropped_at || i.since), hash: "self/board", open: `openImp(${js(i.id)})`}))]});
  (S.roster || []).filter(d => d.id !== "governor").forEach(d => {   // the governor's conversations: the maestro's group
    const you = deptForYou(d.id, seen), subj = "dept-" + d.id;
    groups.push({key: subj, title: d.name, sort: d.name, icon: emblem(d.id, "av"), lines: [
      ...you.asks.filter(a => !placed.has(a.key)).map(a => ask(a, 2)),
      ...you.work.map(w => ({prio: w.stage === "framed" ? 2 : 4, n: 1, label: (w.stage === "framed" ? "Travail cadré : " : "Travail livré : ") + w.title,
        hash: "dept/" + d.id, open: `workOpen(${js(w.id)})`})),
      ...you.replies.map(c => ({prio: 4, n: 1, label: "Réponse non lue : " + (c.title || c.id), note: ago(c.last), hash: "dept/" + d.id,
        open: `convCur[${js(subj)}]=${js(c.id)};openThread(${js({id: subj, to: d.id, title: d.name})})`}))]});
  });
  groups.push({key: "maestro", title: "Maestro", sort: "Maestro", icon: ico("chat"),
    lines: (S.asks.open || []).filter(a => !a.reply && !placed.has(a.key)).map(a => ask(a, 2))});
  const out = groups.filter(g => g.lines.length).map(g => {
    g.lines.sort((a, b) => a.prio - b.prio);
    return Object.assign(g, {best: g.lines[0].prio, n: g.lines.reduce((s, l) => s + l.n, 0)});
  }).sort((a, b) => a.best - b.best || String(a.sort).localeCompare(String(b.sort), "fr", {numeric: true}));
  const pins = pinGroup();
  return pins ? [pins, ...out] : out;
}
// Pinned cards (proposal 2026-10-06-d36): the drawer keys he follows (S.pins, bin/console runtime/console-pins.json,
// every device's): proposal-<id>, pr-<n>, issue-<n> or a Travaux conversation's id. At the head of the Boîte, one line
// each whose card still exists, without priority nor weight in the badge (n 0); a full pin on its card (pinMark). Pinned and
// unpinned from its drawer only (pinBtn); a card gone (archived, closed, its release archived) hides its pin, never drops it.
const pinned = k => (S.pins || []).includes(k);
const pinMark = k => pinned(k) ? `<span class="pinmark" title="épinglée : en tête de la Boîte" aria-label="épinglée">${ico("pin", "fill")}</span>` : "";
const lastOf = (...isos) => isos.filter(x => t(x)).sort((a, b) => t(b) - t(a))[0] || "";
const relStageLabel = (rel, k) => PR_SUB[k] || (relStages(rel).find(x => x[0] === k) || [, k])[1];
// A pin's card as its Boîte line shows it: {label, stage, last, hash, open}; null when the card is gone.
function pinCard(k) {
  const js = JSON.stringify, conv = convsOf(k).map(c => c.last);
  let m = /^proposal-(.+)$/.exec(k);
  if (m) {   // a card of the board: not the closed nor the archived landed (impCards)
    const i = impCards().find(x => x.id === m[1]);
    return i && {label: i.title, stage: (IMP_STAGES.find(x => x[0] === i.stage) || [, i.stage])[1], last: lastOf(i.done_at || i.framed_at || i.since, ...conv),
      hash: "self/board", open: `openImp(${js(i.id)})`};
  }
  if ((m = /^pr-(\d+)$/.exec(k))) {
    const [p, rel] = findPR(+m[1]);
    return p && {label: `#${p.number} ${p.title}`, stage: `${relLabel(rel)} · ${relStageLabel(rel, prStage(p)[0])}`, last: lastOf(p.last_commit, p.updated, p.merged, ...conv),
      hash: "releases", open: `openThread(${js({id: k, to: "governor", title: "PR #" + p.number})})`};
  }
  if ((m = /^issue-(\d+)$/.exec(k))) {
    const [i, rel] = findIssue(+m[1]);
    if (!i) return null;
    const pr = rel.prs.find(p => (p.issues || []).includes(i.number));
    const stage = i.state !== "OPEN" ? "fermée" : pr ? `PR #${pr.number} · ${relStageLabel(rel, prStage(pr)[0])}` : relStageLabel(rel, issueStage(i, rel));
    return {label: `#${i.number} ${i.title}`, stage: `${relLabel(rel)} · ${stage}`, last: lastOf(...(i.comments || []).map(c => c.createdAt), ...conv),
      hash: "releases", open: `openThread(${js({id: k, to: "governor", title: "Issue #" + i.number})})`};
  }
  const w = (S.dept_work || []).find(x => x.id === k && x.stage !== "closed");
  return w ? {label: w.title, stage: `${nameOf(w.dept)} · ${(WORK_STAGES.find(x => x[0] === w.stage) || [, w.stage])[1]}`, last: w.last,
    hash: "departments/work", open: `workOpen(${js(w.id)})`} : null;
}
function pinGroup() {
  const lines = (S.pins || []).map(pinCard).filter(Boolean).map(c => ({prio: 0, n: 0, label: c.label, hash: c.hash, open: c.open,
    note: [c.stage, c.last && ago(c.last)].filter(Boolean).join(" · ")}));
  return lines.length ? {key: "pins", pins: true, title: "Épinglées", icon: ico("pin", "fill"), lines, best: 0, n: 0} : null;
}
// The drawer's pin key: its card's subject, or in a department's drawer the Travaux conversation shown (curConv's,
// without creating one); "" when the drawer holds no card (a key already pinned keeps its button, to unpin it).
function pinKey(th) {
  if (/^dept-/.test(th.id)) {
    const c = convCur[th.id] || (liveConvs(th.id)[0] || {}).id;
    return c && (pinned(c) || (S.dept_work || []).some(w => w.id === c && w.stage !== "closed")) ? c : "";
  }
  return /^(?:pr|issue)-\d+$|^proposal-./.test(th.id) && (pinned(th.id) || pinCard(th.id)) ? th.id : "";
}
function pinBtn(th) {
  const k = pinKey(th), on = !!k && pinned(k);
  return k ? `<button class="small pinbtn ${on ? "sel" : ""}" aria-pressed="${on}" ${busy.pin ? "disabled" : ""} data-k="${esc(k)}" onclick="togglePin(this.dataset.k)"
    aria-label="${on ? "Désépingler" : "Épingler"}" title="${on ? "ne plus la suivre en tête de la Boîte" : "la suivre en tête de la Boîte et la marquer sur ses tableaux"}">${ico("pin", on ? "fill" : "")}<span class="pl"> ${on ? "Désépingler" : "Épingler"}</span></button>` : "";
}
function togglePin(k) { send("pin", "/api/pin", {key: k, on: !pinned(k)}, j => { if (j.pins) S.pins = j.pins; }); }
const prioChip = (p, n) => `<span class="chip prio ${INBOX_PRIO[p][0]}" title="P${p} : ${INBOX_PRIO[p][1]}">P${p}${n ? ` · ${n}` : ""}</span>`;
// « Ouvrir l'étape → » in a release step's sheet: the step's page, the card unfolded; the anchor stays in the history (back: the Boîte).
function inboxGo(h) {
  const m = h.match(/^releases\/([^/]+)\//), rel = m && (S.releases || []).find(r => r.version === m[1]);
  if (rel && collapsed[rel.branch]) { collapsed[rel.branch] = false; store("collapsed", collapsed); }
  thread = null;
  go(h);
}
// A Boîte release line: its step in the drawer, over the Boîte (the hash stays). The sheet's subject is the step's own
// conversation (scope-, grill-, review-, straighten-<v>), release-<v> for Construction and Livraison, which have none;
// kind: which of Construction's lines (relMine's kind), its items stacked in the sheet.
const STEP_SUBJ = {scope: "scope", grill: "grill", review: "review", straight: "straighten"};
function openStep(v, k, kind) {
  const rel = (S.releases || []).find(r => r.version === v);
  if (!rel) return;
  stepTranscripts(rel, k);
  const id = `${STEP_SUBJ[k] || "release"}-${v}`, label = (stepsOf(rel).find(([x]) => x === k) || [, k])[1];
  openThread({id, to: agentOf(id), title: `${label} · ${isLot(rel) ? "Lot" : "Release"} ${relLabel(rel)}`, step: [v, k, kind]});
}
function renderInbox() {
  const gs = inboxGroups(), first = gs.findIndex(g => !g.pins);   // the first group that waits on him opens by default, as the pins
  const legend = `<p class="small muted">${[1, 2, 3, 4].map(p => `${prioChip(p)} ${INBOX_PRIO[p][1]}`).join(" · ")}</p>`;
  return subNav("inbox") + `<div class="inbox">${legend}${gs.map((g, i) => { const k = "inbox-" + g.key;
    const by = [1, 2, 3, 4].map(p => [p, g.lines.filter(l => l.prio === p).reduce((s, l) => s + l.n, 0)]).filter(([, n]) => n);
    const heads = g.pins ? `<span class="chip" title="épinglées : hors du compte de la Boîte">${g.lines.length}</span>` : by.map(([p, n]) => prioChip(p, n)).join("");
    return `<details class="panel ibox ${g.pins ? "pins" : "p" + g.best}" data-open="${esc(k)}" ${(opened[k] ?? (g.pins || i === first)) ? "open" : ""}>
      <summary><span class="caret">${ico("chev")}</span>${g.icon}<b>${esc(g.title)}</b><span class="ib-prios">${heads}</span></summary>
      <ul>${g.lines.map(l => `<li><a href="#${esc(l.hash)}" onclick="event.preventDefault();${esc(l.open)}">${l.prio ? prioChip(l.prio) : ""}<span class="ib-l">${esc(l.label)}</span>${l.note ? `<span class="muted small">${esc(l.note)}</span>` : ""}</a></li>`).join("")}</ul></details>`;
  }).join("")}${first < 0 ? `<div class="empty">Rien ne t'attend.</div>` : ""}</div>`;
}

// ------------------------------------------------------------- releases

// His verdict on a PR, unless it is « changes » or « question » and the PR has
// commits after it (proposal 2026-10-05-d8), or a « question » the maestro has
// handled (proposal 2026-10-06-d16: a question calls for an answer, not a commit):
// then it is spent, and the card asks for a verdict again. « approve » and « hold »
// stand until he changes them.
function liveVerdict(pr) {
  const v = S.verdicts[pr.number];
  if (v && (v.verdict === "changes" || v.verdict === "question") && pr.last_commit && t(pr.last_commit) > t(v.at)) return null;
  if (v && v.verdict === "question" && v.handled) return null;
  return v;
}
function verdictBox(pr, rel) {
  const v = liveVerdict(pr), past = v ? null : S.verdicts[pr.number];
  const key = "pr" + pr.number, sel = choice[key];
  const labels = {approve: isDeps(rel) ? "Bon pour main" : "Bon pour la release", changes: "Changements…", question: "Question…", proof: "Preuve…", hold: "En attente"};
  if (v && !sel) {
    return `<div class="sent ${v.handled ? "muted" : ""}">→ ${esc(labels[v.verdict] || v.verdict).replace("…", "")} · ${dayhm(v.at)} ${v.handled ? "(transmis au maestro)" : "(en attente du maestro)"}
      <button class="small" onclick="choice['${key}']='approve';render()">changer</button>
      <button class="small" onclick="choice['${key}']='proof';render()">preuve…</button></div>`;
  }
  const answered = past && past.verdict === "question" && past.handled && !(pr.last_commit && t(pr.last_commit) > t(past.at));
  const was = !past ? "" : answered ? `<div class="small muted">Ta question du ${dayhm(past.at)} : le maestro a répondu</div>`
    : `<div class="small muted">Ton verdict « ${esc(labels[past.verdict] || past.verdict).replace("…", "")} » du ${dayhm(past.at)} — la PR a bougé depuis (${dayhm(pr.last_commit)})</div>`;
  const btn = (k) => `<button class="small v-${k} ${sel === k ? "sel" : ""}" ${k === "proof" ? `style="grid-column:1 / -1" title="une capture ou une vidéo de cette PR, par une session démo"` : ""} onclick="choice['${key}']=${sel === k ? "null" : `'${k}'`};render()">${labels[k]}</button>`;
  return `${was}<div class="acts verdicts">${["approve", "changes", "question", "proof", "hold"].map(btn).join("")}</div>
    ${sel ? `<div class="form">${sel === "proof" ? proofRow(pr.number, pr, s => `Demandée : <code>${esc(proofLine(s))}</code>`) : ""}
      <textarea data-draft="${key}" placeholder="${sel === "approve" || sel === "hold" || sel === "proof" ? "Note (facultative)" : "Ta note (requise)"}"></textarea>
      <div><button class="primary small" ${busy[key] ? "disabled" : ""} onclick="sendVerdict(${pr.number},'${esc(rel.version)}')">${sel === "proof" ? "Demander" : "Envoyer"}</button>
      <button class="small" onclick="choice['${key}']=null;render()">annuler</button></div></div>` : ""}`;
}
// A question and a proof go to the card's conversation (pr-<n>): the maestro's answer lands in its drawer.
function sendVerdict(n, version) {
  const key = "pr" + n, v = choice[key], d = {pr: n, verdict: v, note: drafts[key] || "", release: version};
  if (v === "question" || v === "proof") d.thread = curConv("pr-" + n);
  if (v === "proof") d.proof = proofLine(proofOf(n));
  send(key, "/api/pr", d, () => { delete drafts[key]; choice[key] = null; if (v === "proof") delete proofPick[n]; });
}
// His last proof request on a PR (state.proof_asks, apart from his verdict: it stays when the PR moves) and where it
// stands: its demo-<n> session (n: the PR or one of its issues) held in runtime/spawn-queue/ (state.spawn_queue),
// running, or a media of the PR newer than the request; otherwise the maestro's turn.
function proofStatus(pr) {
  const a = (S.proof_asks || {})[pr.number];
  if (!a) return "";
  const roles = new Set(prKeys(pr).map(n => "demo-" + n));
  const q = (S.spawn_queue || []).find(e => roles.has(e.role)), run = (S.running || []).find(s => roles.has(s.role));
  const fresh = prDemos(pr).filter(d => d.kind !== "md" && t(d.mtime) > t(a.at)).map(d => d.path);
  const st = run ? `<span class="chip run"><span class="dot live"></span>démo en cours · ${esc(dur(run.started_at))}</span>`
    : q ? `<span class="chip warn" title="${esc(q.reason)}">en file depuis ${esc(dur(q.queued_at))}${q.reason ? ` (${esc(q.reason)})` : ""}</span>`
    : fresh.length ? `<button type="button" class="chip acc" title="Voir les démos" onclick="openDemos(${esc(JSON.stringify(fresh))}, 'pr-${pr.number}')">livrée ▶</button>`
    : `<span class="chip">${a.handled ? "transmise au maestro" : "en attente du maestro"}</span>`;
  return `<div class="small proof-ask" style="display:flex;flex-wrap:wrap;gap:.4rem;align-items:center;margin-top:.4rem"><span class="muted" title="${esc(a.line)}">Preuve demandée ${esc(dayhm(a.at))}</span>${st}</div>`;
}
// Every session running on a card, with its last step (the Orchestre tab reads
// the same transcripts); the card's drawer has the whole thread. The chip is short
// (proposal 2026-10-05-d3: « build · opus », the number is the card's); its title has
// the full name, and a click copies the session id (the data-copy handler).
const RUN_ROLE = {build: "build", demo: "démo", review: "revue"};
const runRole = s => s.thread ? "réponse" : RUN_ROLE[String(s.role).split("-")[0]] || String(s.role).replace(/-\d+$/, "");
const runModel = m => (String(m || "").match(/opus|sonnet|haiku/) || [String(m || "").split("/").pop()])[0];
function liveRuns(keys, pr) {
  const runs = sessionsOn(keys, S.running, pr);
  return runs.length ? `<div class="runs">${runs.map(s => { const h = hostOf(s.id) || {}, l = h.last;
    const tip = [`${s.role} · ${s.model}`, `session ${s.id}`, `depuis ${dur(s.started_at)}`, l ? `dernière étape : ${l.text}` : "", "clic : copier l'id de session"].filter(Boolean).join("\n");
    return `<div class="run"><button type="button" class="chip ${h.quiet ? "bad" : "run"}" data-copy="${esc(s.id)}" title="${esc(tip)}"><span class="dot ${h.busy ? "live" : ""}"></span>${esc(runRole(s))} · ${esc(runModel(s.model))}</button>
      <span class="step">${l ? `${STEP[l.kind] || "·"} ${esc(l.text)}` : `démarre… ${dur(s.started_at)}`}</span></div>`; }).join("")}</div>` : "";
}
// Where it stands and who acts next: bin/console issue_state (his request in
// its conversation, the governor's reply, its build-<n> session).
const issueWhy = i => i.why ? `<div class="why">${esc(i.why)}${i.at ? ` · ${esc(ago(i.at))}` : ""}${i.reply ? `<q>${esc(i.reply)}</q>` : ""}</div>` : "";
// A card folded to one line (proposal 2026-10-05-u2): #n, the title cut, its sub-stage (the why in its tooltip) with a
// live dot while a session runs on it, his chip when it waits on him, red CI; a click opens its drawer, which has the rest.
const FOLD_STAGE = {framing: "à cadrer", todo: "à construire", grilling: "au grill", blocked: "bloquée", queued: "en coulisses", building: "sur scène", review: "revue",
  fixes: "corrections", back: "tes retours", proving: "preuve", ready: "revue ok", mergeq: "approuvée", merged: "intégrée"};
const FOLD_TONE = {review: "vio", fixes: "warn", back: "warn", proving: "vio", mergeq: "ok"};
const foldLine = (n, url, title, k, why, live, end) => `<a href="${esc(url)}" target="_blank">#${n}</a><span class="ft" title="${esc(title)}">${esc(title)}</span>
  <span class="chip ${FOLD_TONE[k] || ""}" title="${esc(why || "")}">${live ? `<span class="dot live"></span>` : ""}${FOLD_STAGE[k]}</span>${end}`;
// fold: the card's section key (pipeline), its one-line form; none, the whole card. Folded, its who chip stays when it waits
// on him (the governor's reply) or when its build failed (bin/console issue_state). stage: its section; « Bloquée », its why
// is what it waits on (blockedWhy).
function issueCard(i, fold, stage) {
  if (stage === "blocked") i = {...i, ...blockedWhy(i), reply: ""};
  const open = cardClick({id: "issue-" + i.number, to: "governor", title: "Issue #" + i.number});
  if (fold) return `<div class="issue fold clickable ${i.who === "director" ? "mine" : ""}" ${open}>${pinMark("issue-" + i.number)}${foldLine(i.number, i.url, i.title, fold, i.why,
    sessionsOn([i.number]).length, i.who === "director" || i.stage === "failed" ? whoChip(i.who) : "")}</div>`;
  return `<div class="issue clickable ${i.who === "director" ? "mine" : ""}" ${open}>${pinMark("issue-" + i.number)}<a href="${esc(i.url)}" target="_blank">#${i.number}</a> ${esc(i.title)} ${talk("issue-" + i.number, "governor", "Issue #" + i.number)} ${demoChip(i.number)}
      ${(i.labels || []).slice(0, 2).map(l => `<span class="chip">${esc(l.name)}</span>`).join(" ")}${proofChip(i.proof)}${i.who ? whoChip(i.who) : ""}${gestChips(i)}${liveRuns([i.number])}${issueWhy(i)}</div>`;
}
// The proofs catalogue (operating/proofs.json, proposal 2026-10-06-d2) as bin/console sends it (state.proofs).
// An issue's `proof` is its body's `preuve:` line read against it, a PR's its issues' (bin/console attach_proofs).
const proofCat = () => S.proofs || {types: [], axes: {}, defaults: {}};
const proofType = id => proofCat().types.find(x => x.id === id);
// The proof asked, as a chip: its types and its contexts off the defaults; a line the catalogue can't read counts as absent.
function proofChip(p) {
  if (!p) return "";
  if (p.bad) return `<span class="chip warn" title="${esc(p.line + " : un id hors du catalogue ou une ligne mal formée, comptée comme absente")}">preuve illisible</span>`;
  const ctx = Object.values(p.axes || {}).map(v => v.join("+")).join(" · ");
  return `<span class="chip" title="${esc(p.line)}">preuve : ${esc(p.types.map(id => (proofType(id) || {}).label || id).join(", "))}${ctx ? " · " + esc(ctx) : ""}</span>`;
}
// The Go's « Preuve » row (issue drawer): the catalogue's types for inklyne (their `when` in the tooltip, the required
// ticked and frozen), and per axis its values once a ticked type is shown on screen. Prefilled by the issue's line,
// else its suggestions (proof_suggest); untouched, the Go carries nothing, touched it adds « Preuve : `<line>` ».
// A PR card's « Preuve… » (verdictBox) uses the same row, prefilled by the PR's line (its issues'): `base` = the PR.
const proofPick = {};   // issue or PR number → {types: Set, axes: {axis: Set}, touched}
function proofOf(n, base) {
  if (proofPick[n]) return proofPick[n];
  const c = proofCat(), i = base || findIssue(n)[0] || {}, p = i.proof && !i.proof.bad ? i.proof : null;
  const types = new Set([...c.types.filter(x => x.required && x.for.includes("inklyne")).map(x => x.id), ...(p ? p.types : i.proof_suggest || [])]);
  const axes = Object.fromEntries(Object.keys(c.axes).map(k => [k, new Set((p && p.axes[k]) || [c.defaults[k]])]));
  return proofPick[n] = {types, axes, touched: false};
}
const proofMedia = s => [...s.types].some(id => (proofType(id) || {}).axes);
function proofLine(s) {   // the `preuve:` line bin/console reads back (proof_of): ids in the catalogue's order, contexts off the defaults
  const c = proofCat(), ids = c.types.filter(x => s.types.has(x.id)).map(x => x.id);
  const ax = !proofMedia(s) ? [] : Object.entries(c.axes).filter(([k]) => !(s.axes[k].size === 1 && s.axes[k].has(c.defaults[k])))
    .map(([k, vs]) => `${k}s ${vs.filter(v => s.axes[k].has(v)).join(", ")}`);
  return "preuve: " + [ids.join(", "), ...ax].join(" · ");
}
function proofToggle(n, id) {
  const s = proofOf(n), x = proofType(id);
  if (!x || x.required) return;
  s.types.has(id) ? s.types.delete(id) : s.types.add(id);
  s.touched = true;
  render();
}
function proofAxis(n, k, v) {   // an axis keeps one value at least
  const s = proofOf(n), a = s.axes[k];
  if (!a || a.has(v) && a.size === 1) return;
  a.has(v) ? a.delete(v) : a.add(v);
  s.touched = true;
  render();
}
// foot(s): the line under the row (the Go's, by default).
function proofRow(n, base, foot) {
  const c = proofCat(), s = proofOf(n, base), ts = c.types.filter(x => x.for.includes("inklyne"));
  if (!ts.length) return "";
  const btn = (on, off, tip, click, label) => `<button type="button" class="small ${on ? "sel" : ""}" aria-pressed="${on}" ${off ? "disabled" : ""} title="${esc(tip)}" onclick="${click}">${esc(label)}</button>`;
  return `<div class="opts"><b class="small">Preuve</b>${ts.map(x => btn(s.types.has(x.id), x.required, x.when + (x.required ? " (due d'office)" : ""), `proofToggle(${n},'${esc(x.id)}')`, x.label)).join("")}</div>
    ${proofMedia(s) ? Object.entries(c.axes).map(([k, vs]) => `<div class="opts"><span class="small muted">${esc(k)}</span>${vs.map(v =>
      btn(s.axes[k].has(v), false, v === c.defaults[k] ? "défaut" : "", `proofAxis(${n},'${esc(k)}','${esc(v)}')`, v)).join("")}</div>`).join("") : ""}
    <div class="small muted">${foot ? foot(s) : s.touched ? `Envoyée avec le Go : <code>${esc(proofLine(s))}</code>` : "Non touchée, le Go part sans preuve et la ligne de l'issue reste."}</div>`;
}
// The board's gestures on an « À construire » card (proposal 2026-10-04-d48), each with an optional note, in the
// card's conversation (issue-<n>): Go asks the governor to build (bin/build still refuses until the release's grill
// passes), Recadrer asks Product, Capture QA, Maquette Design; Grill puts the card in its release's grill pool
// (bin/console grill_pool), which the next series asked from the grill tab takes. A gesture is off while its request
// waits for its department's turn, and between its sending and the state that carries it (askedGest). Each gesture's
// department: state.workflows issue_gestures (gestTo).
const GESTURES = {
  go: {l: "Go", chip: "construction demandée", ph: "Note pour le maestro (facultative)",
    text: (n, rel) => `Lance la construction de #${n} sur ${rel.branch} maintenant (bin/build), ou dis-moi ce qui bloque.`},
  reframe: {l: "Recadrer", chip: "recadrage demandé", ph: "Ce qu'il faut changer dans son périmètre ou son approche (facultatif)",
    text: (n, rel) => `Recadre #${n} (release ${rel.version}) : revois son périmètre ou son approche, et dis-moi ici ce que tu changes.`},
  grill: {l: "Grill", ph: "Ce que le grill doit creuser sur cette carte (facultatif)"},
  capture: {l: "Capture", chip: "capture demandée", ph: "Ce qu'il faut montrer (facultatif)",
    text: (n, rel) => `Reproduis le problème de #${n} sur ${rel.branch} et joins une capture d'écran ou une courte vidéo comme sa démo.`},
  mockup: {l: "Maquette", chip: "maquette demandée", ph: "Ce que la maquette doit trancher (facultatif)",
    text: n => `Fais une maquette de la solution prévue pour #${n}, ici dans la conversation.`},
};
const gestTo = k => (workflows().issue_gestures || {})[k];
const askedGest = {};   // "<to>-<n>" → the message id of his last request
function gestWaits(i, to) {
  const r = (i.requests || {})[to], a = askedGest[to + "-" + i.number];
  return (to === "governor" ? i.stage === "requested" : !!r && !r.handled) || !!a && a !== (r && r.id);
}
const inPool = (i, rel) => ((rel && rel.grill || {}).pool || []).find(p => p.number === i.number);
// « au grill » while the card is in the pool; his last request otherwise (or since).
function gestChips(i) {
  const rel = findIssue(i.number)[1], p = inPool(i, rel);
  const [to, r] = Object.entries(i.requests || {}).sort((a, b) => t(b[1].at) - t(a[1].at))[0] || [];
  const gk = r && (!p || t(r.at) > t(p.at)) && Object.keys(GESTURES).find(k => gestTo(k) === to), g = gk && GESTURES[gk];
  return (p ? `<span class="chip vio" title="${esc(p.note ? "Ta note : " + p.note : "dans le pool du grill de " + rel.version)}">au grill</span>` : "")
    + (g ? `<span class="chip ${r.handled ? "" : "acc"}" title="${esc(`${dayhm(r.at)} · ${r.handled ? "prise par" : "en attente de"} ${nameOf(to)}`)}">${g.chip}</span>` : "");
}
function issuePick(n, k) {
  const [i, rel] = findIssue(n), key = "gest" + n;
  if (k === "grill" && inPool(i, rel)) return send(key, "/api/grill/pool", {version: rel.version, issue: n, on: false}, () => { choice[key] = null; });
  choice[key] = choice[key] === k ? null : k;
  render();
}
function sendGesture(n) {
  const [i, rel] = findIssue(n), key = "gest" + n, k = choice[key], G = GESTURES[k], to = gestTo(k);
  if (!i || !G) return;
  const note = (drafts[key] || "").trim(), done = () => { delete drafts[key]; choice[key] = null; };
  if (k === "grill") return send(key, "/api/grill/pool", {version: rel.version, issue: n, on: true, note}, done);
  if (gestWaits(i, to)) return;
  const proof = k === "go" && proofPick[n] && proofPick[n].touched ? `\n\nPreuve : \`${proofLine(proofPick[n])}\`` : "";
  send(key, "/api/message", {text: G.text(n, rel) + (note ? `\n\nNote : ${note}` : "") + proof, to, release: rel.version, thread: curConv("issue-" + n)},
    j => { askedGest[to + "-" + n] = j.id; if (k === "go") delete proofPick[n]; done(); });
}
// A construction card no chantier is on (proposal 2026-10-04-d46): « en attente » and what holds it, the governor's
// last verdict on #N (dated: it dates from the last drive), else a full cap, else the draft alone. Also selfimprove.js.
const WAIT_CHIP = `<span class="chip wait" title="aucune session ne travaille sur cette carte">⏳ en attente</span>`;
function waitWhy(nums) {
  const f = S.factory || {}, v = f.verdict || {}, k = f.tick || {};
  for (const n of nums) {
    const re = new RegExp(`#${n}(?!\\d)`), l = (v.left || []).find(x => re.test(x.item || ""));
    if (l) return `${esc(l.why)} ${l.waiting_on ? whoChip(l.waiting_on) : ""} · verdict de ${esc(dayhm(v.at))}`;
  }
  return k.cap && k.workers >= k.cap ? `en attente d'une place : ${k.workers}/${k.cap} concerts` : "brouillon, aucune session";
}
function prCard(pr, rel, fold) {
  const [st, why] = prStage(pr);
  const ci = {failing: `<span class="chip bad" title="${esc((pr.ci_failing || []).join(", "))}">CI rouge</span>`,
              pending: `<span class="chip warn">CI en cours</span>`, ok: `<span class="chip ok">CI ok</span>`}[pr.ci] || "";
  const k = "pr-d-" + pr.number;
  const issues = (pr.issues || []).map(n => `<a href="https://github.com/${S.repo}/issues/${n}" target="_blank">#${n}</a>`).join(" ");
  const lot = isAuto(rel), mine = !lot && st === "ready" && !liveVerdict(pr);   // waiting on his verdict (an auto lot's: on bin/auto-merge)
  const idle = st === "building" && !sessionsFor(prKeys(pr), pr).length;
  if (fold) {   // « tes retours »: his changes or question sent it back (prStage)
    const v = liveVerdict(pr), back = st === "fixes" && v && (v.verdict === "changes" || v.verdict === "question") && (!pr.review || t(v.at) > t(pr.review.at));
    return `<div class="card fold clickable ${idle ? "waiting" : ""}" ${cardClick({id: "pr-" + pr.number, to: "governor", title: "PR #" + pr.number})}>${pinMark("pr-" + pr.number)}${foldLine(pr.number, pr.url, pr.title,
      back ? "back" : st, why, sessionsOn(prKeys(pr), S.running, pr).length, (mine ? whoChip("director") : "") + (pr.ci === "failing" ? ci : ""))}</div>`;
  }
  return `<div class="card clickable ${mine ? "mine" : ""} ${idle ? "waiting" : ""}" ${cardClick({id: "pr-" + pr.number, to: "governor", title: "PR #" + pr.number})}>
    <div class="t">${pinMark("pr-" + pr.number)}<a href="${esc(pr.url)}" target="_blank">#${pr.number}</a> ${esc(pr.title)} ${talk("pr-" + pr.number, "governor", "PR #" + pr.number)}</div>
    <div class="meta">${PR_SUB[st] ? `<span class="chip ${st === "fixes" ? "warn" : "vio"}">${PR_SUB[st]}</span>` : ""}${diffChip(pr)}${ci}
      ${pr.stacked_on ? `<a class="chip warn" href="https://github.com/${S.repo}/pull/${pr.stacked_on}" target="_blank" title="sa base est la branche de #${pr.stacked_on} : à merger après elle, puis à recibler sur ${esc(rel.branch)}">empilée sur #${pr.stacked_on}</a>` : ""}
      ${issues ? `<span class="small muted">${issues}</span>` : ""}${proofChip(pr.proof)}${prDemoChip(pr)}${mine ? whoChip("director") : ""}${idle ? WAIT_CHIP : ""}</div>
    <div class="why">${idle ? waitWhy([pr.number, ...(pr.issues || [])]) : esc(why)}</div>${liveRuns(prKeys(pr), pr)}
    ${st === "ready" && !lot || liveVerdict(pr) || choice["pr" + pr.number] ? verdictBox(pr, rel) : ""}${proofStatus(pr)}
    ${st !== "merged" ? `<details data-open="${k}" ${opened[k] ? "open" : ""}><summary>détails${st !== "ready" ? " · verdict" : ""}</summary>
      ${pr.tldr ? `<div class="small" style="margin-top:.3rem"><b>TL;DR</b> ${esc(pr.tldr)}</div>` : `<div class="small muted">Pas de TL;DR.</div>`}
      ${pr.size ? `<div class="small muted" style="margin-top:.2rem">${esc(pr.size)}</div>` : ""}
      ${pr.review ? `<div class="small" style="margin-top:.2rem"><a href="${esc(pr.review.url)}" target="_blank">Revue Guildery</a> · ${esc(pr.review.verdict)}</div>` : ""}
      ${(st !== "ready" || lot) && !liveVerdict(pr) && !choice["pr" + pr.number] ? verdictBox(pr, rel) : ""}
    </details>` : ""}
  </div>`;
}
// What the release changes for the user, written by the scout model (bin/console).
function relSummary(rel) {
  const m = rel.summary || {}, key = "sum-" + rel.version, run = m.busy || busy[key];
  const state = run ? "Rédaction…" : m.generated_at ? `rédigé ${dayhm(m.generated_at)}${m.stale ? " · le contenu a changé depuis" : ""}` : "pas encore rédigé";
  return `<div class="relsum"><p class="${m.text ? "" : "muted small"}">${m.text ? esc(m.text) : run ? "Rédaction du résumé…" : "Aucun résumé pour cette release."}</p>
    <div class="rs-foot small muted"><span>Ce que ça change pour l'utilisateur · ${state}</span>
      ${m.error ? `<span class="chip warn" title="${esc(m.error)}">dernière tentative en échec</span>` : ""}
      <button class="small" ${run ? "disabled" : ""} onclick="send('${key}','/api/release-summary',{version:'${esc(rel.version)}'})">${ico("refresh")} Régénérer</button></div></div>`;
}
// The release's general direction (« Priorité »), set by the Director: a short
// free text stored by bin/console in operating/release-priorities.json, read by
// Product for the cadrage and by the summary writer. Not a ranking of issues.
function relPriority(rel) {
  const m = rel.priority || {}, key = "prio-" + rel.version, v = esc(rel.version);
  if (drafts[key] == null) drafts[key] = m.text || "";
  return `<div class="relprio"><label class="small muted" for="${key}">Priorité</label>
    <input id="${key}" type="text" maxlength="200" data-draft="${key}" placeholder="Direction générale de la release : « Améliorer la densité des annotations »…"
      onkeydown="if(event.key==='Enter'){event.preventDefault();sendPriority('${v}')}">
    <button class="small" ${busy[key] ? "disabled" : ""} onclick="sendPriority('${v}')">Enregistrer</button></div>`;
}
function sendPriority(v) {
  const key = "prio-" + v;
  send(key, "/api/release-priority", {version: v, text: drafts[key] || ""});
}
// Milestone line: GitHub's milestone counts mix issues and PRs, and an issue
// only closes when the release reaches main, by the PR to main's Closes #N: say
// how many issues wait on that merge, and how many it wouldn't close.
function issueLine(rel) {
  const ms = rel.milestone;
  if (!ms) return " · pas de milestone";
  const iss = rel.issues, closed = iss.filter(i => i.state !== "OPEN").length;
  const merged = new Set(rel.prs.filter(p => p.state === "MERGED").flatMap(p => p.issues || []));
  const closes = new Set((rel.to_main || {}).closes || []);
  const waiting = iss.filter(i => i.state === "OPEN" && merged.has(i.number)), lost = rel.to_main ? waiting.filter(i => !closes.has(i.number)).length : 0;
  const pl = (n, w) => `${n} ${w}${n > 1 ? "s" : ""}`;
  return ` · milestone <a href="${esc(ms.url)}" target="_blank">${esc(ms.title)}</a> : ${closed}/${iss.length} issues fermées`
    + (waiting.length ? ` <span class="muted" title="GitHub ne ferme une issue qu'au merge dans main, par le Closes #N de la PR vers main">· ${waiting.length} avec PR intégrée</span>` : "")
    + (lost ? ` <a class="chip bad" href="#releases/${esc(rel.version)}/straight" title="la PR vers main ne les clôt pas : voir Mise au carré">${pl(lost, "issue")} ne se fermer${lost > 1 ? "ont" : "a"} pas au merge</a>` : "");
}
// An auto lot's line (no milestone): its routine runs (the Routines tab) and
// its issues still without a PR (a run that ended without one).
function lotLine(rel) {
  const runs = rel.runs || [], covered = new Set(rel.prs.flatMap(p => p.issues || []));
  const left = rel.issues.filter(i => i.state === "OPEN" && !covered.has(i.number)).length;
  return ` · <a href="#releases/${esc(rel.version)}/runs" onclick="event.preventDefault();pickStep('${esc(rel.version)}','runs')">${runs.length} run${runs.length > 1 ? "s" : ""} auto</a>`
    + (left ? ` <span class="muted">· ${left} issue${left > 1 ? "s" : ""} sans PR</span>` : "");
}
// A lot's direction (proposal 2026-10-08-d7), on its card and its Livraison: a directed lot's (« Lot auto » of
// « ＋ Nouvelle release », POST /api/lots/open) and its objectives, else the default lot's share (the active
// objectives no open directed lot holds); while open, its auto chantiers running, or that it waits: each auto
// mail goes to the open lot with the fewest running (bin/tick auto_lots), ties to the oldest.
function lotDirection(rel) {
  const title = id => ((S.routines || []).find(o => o.id === id) || {}).title;
  const goals = (rel.routines || []).map(id => `<code title="${esc(title(id) || "objectif absent de Réglages › Routines")}">${esc(id)}</code>`).join(" ");
  const head = rel.direction ? `<p><b>${esc(rel.direction)}</b></p><div class="rs-foot small muted"><span>Lot dirigé · ses objectifs : ${goals || "aucun"}</span></div>`
    : `<p class="muted small">Lot par défaut : les objectifs actifs de Réglages › Routines qu'aucun lot dirigé ouvert ne tient.</p>`;
  const n = rel.auto_running || 0, max = (S.workers_cfg || {}).auto_max;
  const run = !rel.live ? "" : n ? `<span class="chip ok">${n} concert${n > 1 ? "s" : ""} auto en cours</span>`
    : `<span class="chip wait" title="chaque concert auto part sur le lot ouvert qui en a le moins en cours, à égalité le plus ancien${max ? ` ; ${max} à la fois (Réglages › Routines)` : ""}">attend son concert auto</span>`;
  return `<div class="relsum">${head}${run ? `<div class="rs-foot small">${run}</div>` : ""}</div>`;
}
const frDay = d => { const x = new Date(d + "T12:00:00Z"); return isNaN(x) ? d : x.toLocaleDateString("fr-FR", {weekday: "long", day: "numeric", month: "long", timeZone: "Europe/Paris"}); };
let relScrolled = "";   // the deep link (#releases/<x.y.z>/<step>) already scrolled to
// The rail over two releases or more (En cours, Archives): one pill per
// release, its badges; a click scrolls to its card like the deep link
// (#releases/[archives/]<x.y.z>), the card in view is lit (railWatch). On a
// desktop, a strip on the line of « ＋ Nouvelle release » (.relbar), scrolled
// sideways, the bar sticky under the header (proposals 2026-10-05-d9, u1).
// Under 1000 px, a sticky strip of pills under the header. railSeen is the lit card's id, so a render keeps it lit.
let railSeen = "", railAt = 0, railObs = null, railCards = [], railTop = 0;
function relRail(kind, entries) {
  if (entries.length < 2) return "";
  return `<nav class="panel relrail" aria-label="Releases">${entries.map(([v, badges, label]) => {
    const id = kind + "-" + v, on = railSeen === id;
    return `<a href="#releases/${kind === "arch" ? "archives/" : ""}${esc(v)}" data-rail="${esc(id)}" class="${on ? "on" : ""}" ${on ? `aria-current="true"` : ""}
      aria-label="Aller à ${esc(label || v)}" onclick="return railGo(event,'${kind}','${esc(v)}')"><b>${esc(label || v)}</b>${badges}</a>`; }).join("")}</nav>`;
}
function railGo(e, kind, v) {
  if (e.button || e.ctrlKey || e.metaKey || e.shiftKey) return true;   // a new tab follows the link
  const id = kind + "-" + v;
  tab = "releases/" + (kind === "arch" ? "archives/" : "") + v;
  if (kind === "arch") { archScrolled = v; opened[id] = true; } else { relScrolled = v;
    const rel = (S.releases || []).find(r => r.version === v);
    if (rel && collapsed[rel.branch]) { collapsed[rel.branch] = false; store("collapsed", collapsed); } }
  history.replaceState(null, "", "#" + tab);
  railMark(id); railAt = Date.now();
  render();
  const el = document.getElementById(id);
  if (el) el.scrollIntoView({block: "start"});
  return false;
}
function railMark(id) {
  railSeen = id;
  document.querySelectorAll(".relrail a").forEach(a => {
    const on = a.dataset.rail === id;
    a.classList.toggle("on", on);
    if (on) a.setAttribute("aria-current", "true"); else a.removeAttribute("aria-current");
  });
}
// Called after each render: the card in view is the first one crossing the
// band under the header and, on a desktop, the sticky bar (its height in
// --relbarh, which the cards' scroll-margin-top adds too). The observer outlives
// the renders that keep the same cards (morph keeps them), else a re-render would
// relight what a click lit.
// A click's own scroll is left to the click (the last card may not reach the top).
function railWatch() {
  const bar = matchMedia("(min-width:1001px)").matches && document.querySelector("main>.relbar, main>.relrail"), barh = bar ? bar.offsetHeight : 0;
  document.documentElement.style.setProperty("--relbarh", barh + "px");
  // The sticky strip at any width (on a phone, the rail alone, sticky under the header): what the grill's « À répondre » sits under.
  const strip = bar || document.querySelector("main .relrail");
  document.documentElement.style.setProperty("--railh", (strip && getComputedStyle(strip).position === "sticky" ? strip.offsetHeight : 0) + "px");
  const rail = document.querySelector(".relrail");
  const cards = rail && window.IntersectionObserver ? [...rail.querySelectorAll("a")].map(a => document.getElementById(a.dataset.rail)).filter(Boolean) : [];
  const top = Math.round((parseFloat(getComputedStyle(document.documentElement).getPropertyValue("--hdrh")) || 56) + barh + 12);
  if (top === railTop && cards.length === railCards.length && cards.every((c, i) => c === railCards[i])) return;
  if (railObs) { railObs.disconnect(); railObs = null; }
  railCards = cards; railTop = top;
  if (!cards.length) return;
  const seen = new Set();
  railObs = new IntersectionObserver(es => {
    es.forEach(x => x.isIntersecting ? seen.add(x.target) : seen.delete(x.target));
    const cur = cards.find(c => seen.has(c));
    if (cur && cur.id !== railSeen && Date.now() - railAt > 400) railMark(cur.id);
  }, {rootMargin: `-${top}px 0px -55% 0px`});
  cards.forEach(c => railObs.observe(c));
}
// Under the tab (subNav): the releases in progress, and the archives
// (#releases/archives[/<x.y.z>]): the releases merged into main, each with
// its post-mortem. Atop the releases in progress, those merged but not yet live (prodBlock).
function renderReleases(arg) {
  if (arg === "archives" || (arg || "").startsWith("archives/")) return subNav("releases") + renderArchives(arg.slice(9));
  if (!S.releases) return subNav("releases") + prodBlock() + `<div class="panel" style="padding:1rem">${S.gh_error ? `<div class="banner bad">GitHub : ${esc(S.gh_error)}</div>` : "Lecture de GitHub…"}</div>`;
  if (arg) {
    const [v, k] = arg.split("/");
    if ([...REL_STEPS, ...LOT_STEPS].some(([x]) => x === k) && relTab[v] !== k) { relTab[v] = k; store("relTab", relTab); }
    if (relScrolled !== arg) setTimeout(() => { const el = document.getElementById("rel-" + v); if (!el) return; relScrolled = arg;   // a release just launched shows up a read later
      const sp = /^(grill|scope|review|straight|ship)$/.test(k) && matchMedia("(max-width:600px)").matches && el.querySelector(".steppanel");   // phone: open on the step, under the sticky header
      if (sp) window.scrollTo(0, sp.getBoundingClientRect().top + scrollY - (parseFloat(getComputedStyle(document.documentElement).getPropertyValue("--hdrh")) || 56)); else el.scrollIntoView({block: "start"}); });
  }
  const allShut = S.releases.length > 0 && S.releases.every(r => collapsed[r.branch] ?? false);
  const tools = `<div class="reltools"><span class="small muted">GitHub lu ${dayhm(S.gh_at)}</span>
      ${S.releases.length ? `<button class="small" onclick="toggleAllRel(${!allShut})">${allShut ? "Tout déplier" : "Tout replier"}</button>` : ""}
      <button class="small" ${busy.refresh ? "disabled" : ""} onclick="send('refresh','/api/refresh',{})">${ico("refresh")} ${busy.refresh ? "Lecture…" : "Rafraîchir"}</button>
      <button class="small ${choice.newrel ? "" : "primary"}" aria-expanded="${!!choice.newrel}" onclick="toggleNewRelease()">${choice.newrel ? "Fermer" : "＋ Nouvelle release"}</button>
      ${newIssueBtn("")}</div>`;
  const notes = (S.gh_error ? `<div class="banner warn">GitHub ne répond pas (${esc(S.gh_error)}). Données du ${dayhm(S.gh_at)}.</div>` : "")
    + (choice.newrel ? newRelease() : "") + (choice.newissue && choice.newissue.at === "" ? newIssue("") : "");
  if (!S.releases.length) return subNav("releases") + depsLaunch() + prodBlock() + tools + notes + `<div class="panel" style="padding:1rem" class="empty">Aucune branche release ouverte.</div>`;
  const rail = [];
  const list = S.releases.map(rel => {
    const stack = (S.stacks || []).find(s => s.branch === rel.branch);
    const cols = Object.fromEntries(STAGES.map(([k]) => [k, []]));
    rel.prs.forEach(p => cols[stageOf(prStage(p)[0])[0]].push(p));
    const covered = new Set(rel.prs.flatMap(p => p.issues || []));
    const todo = rel.issues.filter(i => i.state === "OPEN" && !covered.has(i.number));
    const n = rel.prs.length || 1;
    const seg = (k, color) => `<i style="width:${cols[k].length / n * 100}%;background:var(${color})"></i>`;
    const asks = relAsks(rel), lot = isLot(rel);
    const shipped = rel.prs.length && !rel.prs.some(p => p.state === "OPEN") && (lot || !todo.length);
    // A stack behind its branch keeps serving its last build until he asks for one (bin/stack want, from the panel
    // its chip opens: relFactsPop) or the release's final make ci is asked on its head (bin/stack refresh);
    // « demandée HH:MM » on the chip while the marker stands.
    const late = stackLate(rel, stack);
    const stackChip = lot ? "" : stack ? `${late ? `<button type="button" class="chip warn" title="${esc(stack.detail)} · déployée ${esc(stack.deployed)}, tête ${esc(rel.head.slice(0, 8))}" aria-expanded="${relPop[rel.version] === "stack"}" onclick="toggleRelPop('${esc(rel.version)}','stack')"><span class="dot"></span>stack en retard${stack.want ? ` · demandée ${esc(hm(stack.want))}` : ""}</button>`
      : `<span class="chip ${stack.status === "up" ? "ok" : stack.status === "building" ? "warn" : "bad"}" title="${esc(stack.detail)}"><span class="dot ${stack.status === "building" ? "live" : ""}"></span>stack ${esc(stack.status)} · ${dayhm(stack.at)}</span>`}
      ${S.portal && (stack.status === "up" || stack.deployed) ? `<a href="${esc(S.portal)}" target="_blank">tester →</a>` : ""}` : `<span class="chip">pas de stack</span>`;
    const current = !lot && rel.branch === S.release_branch ? `<span class="chip vio" title="RELEASE_BRANCH de guildery.conf : la base par défaut de bin/build">sur scène par défaut</span>` : "";
    const lotChips = isDeps(rel) ? `<span class="chip vio" title="les lots Dependabot frontend et backend du mois pris ensemble et rendus verts par la Guildery ; c'est toi qui merges : norms/L5-quality.md § « Mises à jour de dépendances »">deps</span>`
      : lot ? `<span class="chip vio" title="travail auto (sous AUTO_PATHS, les tests, et le périmètre que tu fixes sur chaque objectif, hors chemins protégés) lancé pour ne pas perdre le quota de la semaine : norms/L5-quality.md § « Branches auto/&lt;date&gt; »">auto</span>
      ${lotClosedChip(rel)}<span class="small muted">${rel.closed ? "livrée dans main une fois ses PR ouvertes finies" : `livrée dans main au reset du ${esc(frDay(rel.date))}`}</span>` : "";
    const ship = rel.to_main ? `<a class="chip acc" href="${esc(rel.to_main.url)}" target="_blank">PR vers main #${rel.to_main.number}</a>`
      : shipped && !lot ? `<span class="chip ok">complète : à toi de merger ${esc(rel.branch)} → main</span>` : "";
    const shut = collapsed[rel.branch] ?? false;
    const forYou = lot ? lotForYou(rel) : cols.ready.filter(p => !liveVerdict(p)).length;
    const badges = (forYou ? `<span class="chip acc">${forYou} pour toi</span>` : "") + (asks.length ? `<span class="chip warn">${asks.length} décision${asks.length > 1 ? "s" : ""}</span>` : "");
    rail.push([rel.version, (lot ? lotChip(rel) : "") + badges, relLabel(rel)]);
    const on = stepsOf(rel).some(([k]) => k === relTab[rel.version]) ? relTab[rel.version] : "build";
    const body = on === "build" ? `${isDeps(rel) ? depsBuild(rel) : pipeline(rel, cols, todo)}
      <div class="rel-foot">
        <div id="rel-${esc(rel.version)}-asks" style="scroll-margin-top:calc(var(--hdrh, 56px) + var(--relbarh, 0px) + 12px)"><h2 class="sec">Décisions liées ${asks.length ? `<span class="chip warn">${asks.length}</span>` : ""}</h2>
          ${asks.map(askCard).join("") || `<div class="empty">Aucune ask ouverte ne mentionne cette release.</div>`}</div>
        <div><h2 class="sec">Message sur ${esc(rel.version)}</h2>
          <div class="form"><textarea data-draft="rel-${esc(rel.version)}" placeholder="Direction, priorité, retour de test… (le maestro le reçoit avec la release en contexte)"></textarea>
          <div><button class="primary small" ${busy["rel-" + rel.version] ? "disabled" : ""} onclick="sendRelease('${esc(rel.version)}')">Envoyer</button></div></div></div>
      </div>` : `<div class="steppanel" role="tabpanel">${stepRunsBlock(rel, on)}${STEP_BODY[on](rel)}</div>`;
    return `<section class="panel release ${shut ? "closed" : ""}" id="rel-${esc(rel.version)}">
      <div class="rel-head">
        <div class="rel-title">
          <h2><button onclick="toggleRel('${esc(rel.branch)}')" aria-expanded="${!shut}"><span class="caret">${ico("chev")}</span>${esc(relLabel(rel))}</button></h2>
          <button type="button" class="copy hide-m" data-copy="${esc(rel.branch)}" title="copier le nom de la branche"><code>${esc(rel.branch)}</code></button>${current}${lotChips}${provChip(rel)}
          <span class="rel-acts">${relDemos(rel)}${ship}${talk("release-" + rel.version, "governor", "Release " + rel.version)}</span>
        </div>
        <div class="rel-sub">
          <span class="progress" title="${cols.merged.length} intégrées · ${cols.mergeq.length} en file de merge · ${cols.ready.length} pour toi · ${cols.proving.length} en preuve · ${cols.building.length} sur scène">
            ${seg("merged", "--ok")}${seg("mergeq", "--accent")}${seg("ready", "--violet")}${seg("proving", "--gray")}${seg("building", "--gray")}</span>
          <span>${isDeps(rel) ? depsLine(rel) : `<b class="num">${cols.merged.length}/${rel.prs.length}</b> PRs intégrées${lot ? lotLine(rel) : issueLine(rel)}`}</span>
          ${relFacts(rel, stackChip)}
        </div>
        ${relFactsPop(rel)}
        ${relPulse(rel, todo)}
        ${relTabs(rel, on)}
      </div>
      ${isDeps(rel) ? depsSummary(rel) : lot ? lotDirection(rel) : relSummary(rel) + relPriority(rel)}
      ${body}</section>`;
  }).join("");
  return subNav("releases") + depsLaunch() + prodBlock() + `<div class="relbar">${tools}${relRail("rel", rail)}</div>` + notes + `<div class="rellist">${list}</div>`;
}
// Without a deps lot open (proposal 2026-10-08-d8), atop En cours: the Dependabot frontend/backend PRs open onto main
// (S.deps, the last GitHub read) and « Lancer un lot de dépendances » (POST /api/deps/new: bin/tick deps_wake's mail
// to the maestro, who starts bin/build --deps), greyed with the reason the console would refuse it (bin/console deps_refusal).
function depsLaunch() {
  if ((S.releases || []).some(isDeps)) return "";
  const D = S.deps || {}, P = D.dependabot || [], why = D.refuse || "", k = "deps-new";
  return `<section class="panel" style="padding:.2rem 1rem .7rem;margin-bottom:16px"><div class="form"><div>
    <b>Dependabot : ${P.length} PR ouverte${P.length > 1 ? "s" : ""}</b>
    ${P.length ? `<span class="small">${P.map(p => `<a href="${esc(p.url)}" target="_blank" rel="noopener" title="${esc(p.title)}">#${p.number}</a>`).join(" ")}</span>` : ""}
    <button class="small" ${why || busy[k] ? "disabled" : ""} title="${esc(why || "le maestro lance bin/build --deps : une branche deps/<mois>, une PR vers main, label deps ; c'est toi qui merges")}" onclick="launchDeps()">Lancer un lot de dépendances</button>
    ${why ? `<span class="small muted">${esc(why)}</span>` : `<span class="small muted">frontend et backend ; actions, docker et devcontainers restent à toi</span>`}</div></div></section>`;
}
function launchDeps() {
  const P = (S.deps || {}).dependabot || [];
  if (!confirm(`Lancer un lot de dépendances (${P.map(p => "#" + p.number).join(", ")}) ? Le maestro démarre bin/build --deps.`)) return;
  send("deps-new", "/api/deps/new", {});
}
// A deps lot's line under its title: the Dependabot PRs it replaces, the bumps it withdraws.
function depsLine(rel) {
  const D = rel.dependabot || [], w = (rel.withdrawn || []).length;
  return `Dependabot ${D.map(p => `<a href="${esc(p.url)}" target="_blank" rel="noopener" title="${esc(p.title)}">#${p.number}</a>`).join(" ") || "<span class=\"muted\">aucune PR ouverte</span>"}`
    + (w ? ` <span class="muted">· ${w} retrait${w > 1 ? "s" : ""}</span>` : "");
}
// Its PR's TL;DR, where a release has its summary.
function depsSummary(rel) {
  const tm = rel.to_main || {};
  return `<div class="relsum"><p class="${tm.tldr ? "" : "muted small"}">${tm.tldr ? esc(tm.tldr) : tm.number ? "Pas de TL;DR dans la PR." : `Pas encore de PR vers main : bin/build --deps ${esc(rel.month)} l'ouvre.`}</p>
    <div class="rs-foot small muted"><span>Lot Dependabot ${esc(rel.month)} · norms/L5-quality.md § « Mises à jour de dépendances » · c'est toi qui merges</span></div></div>`;
}
// Its Construction: its PR to main as a release's PR (its review, his verdict when it is ready), the Dependabot PRs it
// replaces (« Remplace #N » in its body, else not named: arrived after the lot), the bumps its body lists as withdrawn.
function depsBuild(rel) {
  const pr = rel.prs.find(p => p.state === "OPEN"), D = rel.dependabot || [], W = rel.withdrawn || [];
  const txt = s => linkify(s, S.repo).replace(/`([^`]+)`/g, "<code>$1</code>");
  const card = pr ? prCard(pr, rel) : `<div class="empty">Pas encore de PR vers main : bin/build --deps ${esc(rel.month)} l'ouvre (label deps) une fois le lot vert, son make ci complet dans le corps.</div>`;
  const repl = D.map(p => `<div class="small" style="margin:.25rem 0"><a href="${esc(p.url)}" target="_blank" rel="noopener">#${p.number}</a> ${esc(p.title)}
    ${p.named ? `<span class="chip ok">remplacée</span>` : `<span class="chip warn" title="le corps de la PR ne dit pas « Remplace #${p.number} » : ouverte après le lot ?">pas citée</span>`}</div>`).join("")
    || `<div class="empty">Aucune PR Dependabot frontend/backend ouverte sur main.</div>`;
  const out = W.length ? `<ul class="small" style="margin:.3rem 0;padding-left:1.2em">${W.map(x => `<li style="margin:.25rem 0">${txt(x)}</li>`).join("")}</ul>`
    : `<div class="empty">Aucun retrait listé dans le corps de la PR.</div>`;
  return `<div class="steppanel"><div class="grid2"><div><h2 class="sec">PR vers main</h2>${card}</div>
    <div><h2 class="sec">PR Dependabot remplacées <span class="chip">${D.length}</span></h2>${repl}
      <p class="small muted">Dependabot les ferme de lui-même une fois main à ces versions.</p>
      <h2 class="sec" style="margin-top:1rem">Retraits <span class="chip">${W.length}</span></h2>${out}
      <p class="small muted">Gardés à leur version précédente, chacun devenu une issue sans milestone.</p></div></div></div>`;
}
// « Vers la prod »: the archived releases (not the auto lots) with a gate still open (bin/console
// gate_pending): archived at their merge, they stay in sight here until they are live.
const toProd = () => (S.archives || []).filter(a => !isLot(a) && a.gates_open);
function prodBlock() {
  const P = toProd();
  return P.length ? `<section class="panel" style="padding:1rem;margin-bottom:16px"><h2 class="sec">Vers la prod <span class="chip acc">${P.length}</span></h2>
    <p class="small muted" style="margin-top:0">Mergées dans main, pas encore en ligne : leurs portes, lues toutes les 10 min ou au clic.</p>
    ${P.map(a => `<div class="sig"><span style="white-space:nowrap"><a href="#releases/archives/${esc(a.version)}" onclick="archScrolled=''">${esc(relLabel(a))}</a></span>${archGates(a)}</div>`).join("")}</section>` : "";
}
// A release's stack is late when it is up on a commit that is not its branch's head.
const stackLate = (rel, stack) => !!stack && stack.status === "up" && !!stack.deployed && !!rel.head && !rel.head.startsWith(stack.deployed);
// « Reconstruire la stack » from the late stack chip's panel: POST /api/stack (bin/stack want), built by a coming tick.
function wantStack(v) { send("stack-" + v, "/api/stack", {release: v}, j => j.message && toast(j.message)); }
// The card's state line (proposal 2026-10-06-d18), right of its progress, in this order: its stack; its last
// `make ci` (rel.ci_runs) and its release notes (the notes check of rel.ship, none for a lot), a success in
// green (2026-10-06-u1), only the absence (no make ci) neutral; what its recorded sessions cost (rel.facts, the archive's count);
// how long it has been open (rel.opened_at; a lot dated on its coming reset shows no age).
// A click on the make ci or notes chip of a release (proposal 2026-10-08-d2), or on its late stack chip
// (2026-10-08-d19), opens relFactsPop under the line, another click folds it; a lot's opens its Livraison
// and launches nothing (its title says so, proposal 2026-10-08-d24).
function relFacts(rel, stackChip) {
  const v = rel.version, C = ciState(rel), N = notesState(rel);
  const ship = (which, cls, txt, title) => `<button type="button" class="chip ${cls}" title="${esc(isLot(rel) ? `${title}\nouvre la Livraison, ce clic ne lance rien` : title)}" ${isLot(rel)
    ? `onclick="pickStep('${esc(v)}','ship')"` : `aria-expanded="${relPop[v] === which}" onclick="toggleRelPop('${esc(v)}','${which}')"`}>${txt}</button>`;
  const ci = C.asked && !C.green ? ship("ci", "run", `make ci demandé ${esc(hm(C.asked))}`, C.detail) : ship("ci", C.cls, C.txt, C.detail);
  const notes = N ? ship("notes", N.cls, N.txt, N.detail) : "";
  const F = rel.facts || {};
  const cost = `<span class="chip" title="${esc([...Object.entries(F.by_kind || {}).map(([k, x]) => `${k} : ${x.count} · ${usd(x.cost_usd)}`),
    `${F.count || 0} session${F.count > 1 ? "s" : ""} enregistrée${F.count > 1 ? "s" : ""}, depuis le 2 oct. (scopes enregistrés depuis)`].join("\n"))}">${usd(F.cost_usd || 0)}</span>`;
  const o = t(rel.opened_at), days = o ? Math.floor((Date.now() - o) / 86400000) : -1;
  const age = days < 0 ? "" : `<span class="chip" title="ouverte le ${esc(o.toLocaleDateString("fr-FR", {day: "numeric", month: "long", year: "numeric", timeZone: "Europe/Paris"}))}">ouverte depuis ${days} j</span>`;
  return `<span class="relfacts">${stackChip}${ci}${notes}${cost}${age}</span>`;
}
// The last make ci of a release or a lot against its head (or the commit under it when the head only adds the
// ledger line: the run is on that one): its chip, its detail, green on the head or not, and rel.ci_requested.
// A lot not green on its head takes rel.ci_pending (bin/console ci_pending: queued, running, or awaited from
// its builder), its detail the Livraison's make ci line.
function ciState(rel) {
  const C = ciRun(rel), P = isLot(rel) && !C.green && rel.ci_pending;
  if (!P) return C;
  const line = ((rel.ship || {}).checks || []).find(c => c.id === "ci") || {};
  return {...C, cls: "run", txt: P.state === "queued" ? `make ci en file ${esc(hm(P.since))}` : P.state === "running" ? "make ci en cours" : "make ci attendu du builder",
    detail: [line.label, line.detail].filter(Boolean).join("\n")};
}
function ciRun(rel) {
  const Sh = rel.ship || {}, led = (Sh.checks || []).find(c => c.id === "ledger"), ledger = led && String(led.label || "").replace(/`/g, "");
  const same = (a, b) => !!a && !!b && (a.startsWith(b) || b.startsWith(a));
  const run = (rel.ci_runs || [])[0], L = (rel.ship_facts || {}).ledger || {}, asked = rel.ci_requested || null;
  if (!run) return {cls: "off", txt: "make ci aucun", green: false, asked,
    detail: [`Aucun make ci de ce${isLot(rel) ? " lot" : "tte release"}`, ledger].filter(Boolean).join("\n")};
  const cur = same(run.sha, rel.head) || (L.only_ledger && same(run.sha, L.parent));
  const [l, cls] = cur ? LAB_STATUS[run.status] || [run.status, "warn"] : ["périmé", "warn"];
  return {cls, txt: `make ci ${esc(l)}`, green: !!cur && run.status === "green", asked,
    detail: [`${dayhm(run.finished_at)} · ${String(run.sha || "").slice(0, 8)}${cur ? "" : ` (tête ${String(rel.head || "").slice(0, 8)})`}`,
      (run.failed || []).length ? `en échec : ${run.failed.join(", ")}` : "", ledger].filter(Boolean).join("\n")};
}
// A release's notes check (rel.ship), none for a lot.
function notesState(rel) {
  const Sh = rel.ship || {}, N = (Sh.checks || []).find(c => c.id === "notes"), left = (Sh.notes_left || []).length;
  if (isLot(rel) || !N) return null;
  return {N, cls: N.level === "ok" ? "ok" : N.level === "bad" ? "bad" : "warn", detail: String(N.label || "").replace(/`/g, ""),
    txt: N.level === "ok" ? "notes à jour" : N.level === "bad" ? "notes absentes" : left ? `notes : ${left} changement${left > 1 ? "s" : ""} après` : "notes illisibles"};
}
// The panel under a release's state line (proposal 2026-10-08-d2), closed by default: the chip's detail, readable
// on a phone where a title isn't, its gesture, and the way to the Livraison. relPop: version → "ci" | "notes" | "stack".
const relPop = {};
function toggleRelPop(v, which) { relPop[v] = relPop[v] === which ? "" : which; render(); }
function relFactsPop(rel) {
  const v = rel.version, on = relPop[v], N = on === "notes" && notesState(rel);
  const st = on === "stack" && (S.stacks || []).find(s => s.branch === rel.branch), late = st && stackLate(rel, st);
  if (isLot(rel) || !(on === "ci" || N || late)) return "";
  const txt = s => linkify(s, S.repo).replace(/`([^`]+)`/g, "<code>$1</code>");
  let body;
  if (on === "ci") body = `<div class="small">${esc(ciState(rel).detail).replace(/\n/g, "<br>")}</div>${ciAsk(rel)}`;
  else if (on === "stack") {
    const head = rel.head.slice(0, 8), k = "stack-" + v;
    body = `<div class="small">${esc(st.detail || "").replace(/\n/g, "<br>")}<div class="muted">déployée sur <code>${esc(st.deployed)}</code> contre la tête <code>${esc(head)}</code> de ${esc(rel.branch)}</div></div>
      <div class="form"><div>${st.want ? `<span class="chip warn">demandée à ${esc(hm(st.want))}</span>` : ""}<button class="small" ${st.want || busy[k] ? "disabled" : ""} onclick="wantStack('${esc(v)}')">Reconstruire la stack sur ${esc(head)}</button>
        <span class="small muted">redéployée sur la tête de la branche (pas un rebase) : 5 à 25 min, au prochain battement</span></div></div>`;
  } else {
    const Sh = rel.ship || {}, left = Sh.notes_left || [], k = "straight-notes-" + v, asked = (rel.straight || {}).notes_requested;
    const regen = N.N.level === "bad" || left.length;
    body = `<div class="small">${txt(N.N.label)}${N.N.detail ? `<div class="muted">${txt(N.N.detail)}</div>` : ""}</div>
      ${left.map(c => `<div class="small muted">${c.pr ? ghRef(c.pr) : `<code>${esc(c.sha.slice(0, 8))}</code>`} ${esc(c.subject)}</div>`).join("")}
      ${regen ? `<div class="form"><textarea data-draft="${esc(k)}" placeholder="Consigne (facultatif) : « réécris tout », « garde la puce sur l'export »…"></textarea>
        <div>${asked ? `<span class="chip warn">demandée ${esc(hm(asked))}</span>` : ""}<button class="small" ${asked || busy[k] ? "disabled" : ""} onclick="askNotes('${esc(v)}')">Régénérer les notes</button>
        ${left.length ? `<button class="small" ${busy["notes-" + v] ? "disabled" : ""} onclick="notesOk('${esc(v)}')">Les notes couvrent ${left.length > 1 ? "ces changements" : "ce changement"}</button>` : ""}</div></div>` : ""}`;
  }
  return `<div class="relfacts-pop">${body}<div><button class="small" onclick="pickStep('${esc(v)}','ship')">Voir la Livraison</button></div></div>`;
}
// « Nouvelle release » (improve-2026-10-19-d10): he picks the nature and a short name, proposed from the
// direction and his to change; the console suggests directions on demand (/api/release/suggest, the default
// model) and, on « Lancer », cuts release/<nature>-<nom> from main, opens its milestone of the same name, records
// the direction and opens the cadrage with Product (/api/release/new). Its number x.y.z is given at the
// Livraison (bin/release-rename --number); its card shows, meanwhile, the one it would take today.
const NATURES = {patch: ["Patch", "des corrections et de petits changements, jamais une grosse fonctionnalité ni une migration lourde"],
  minor: ["Mineure", "de nouvelles fonctionnalités autour d'un thème"],
  major: ["Majeure", "une rupture : refonte, changements incompatibles, migration lourde"]};
const NATURE_PREFIX = {patch: "patch", minor: "mineure", major: "majeure"};   // release_steps.PROVISIONAL's prefixes
const PROVISIONAL = /^(patch|mineure|majeure)-([a-z0-9][a-z0-9-]{0,22}[a-z0-9])$/;
const provisional = v => { const m = PROVISIONAL.exec(v || ""); return m && {nature: Object.keys(NATURE_PREFIX).find(k => NATURE_PREFIX[k] === m[1]), word: m[2]}; };
// A release not numbered yet: « numéro au départ », the one its nature would take today beside it (bin/console new_release_proposals).
function provChip(rel) {
  const p = provisional(rel.version), n = p && ((S.new_release || {}).proposals || {})[p.nature];
  return p ? `<span class="chip" title="son numéro x.y.z lui est donné au départ, à la Livraison${n ? ` ; aujourd'hui ce serait ${esc(n)}, à titre indicatif` : ""}">numéro au départ${n ? ` · ${esc(n)} aujourd'hui` : ""}</span>` : "";
}
// The short name proposed from the direction: its first significant word, without accents.
const NR_SKIP = new Set(["ameliorer", "ajouter", "corriger", "rendre", "faire", "mettre", "fiabiliser", "simplifier", "renforcer", "permettre",
  "offrir", "donner", "avec", "dans", "pour", "sans", "plus", "moins", "leur", "leurs", "entre", "vers", "chez", "sous", "toute", "toutes", "tous",
  "cette", "nouvelle", "nouvelles", "nouveau", "nouveaux", "premier", "premiere", "meilleur", "meilleure"]);
function nrWord(text) {
  const words = (text || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().split(/[^a-z0-9]+/);
  return (words.find(w => w.length >= 4 && !NR_SKIP.has(w)) || "").slice(0, 24);
}
function toggleNewRelease() {
  if (choice.newrel) delete choice.newrel;
  else { choice.newrel = {picks: [], nature: "patch"}; delete drafts["nr-word"]; }
  render();
}
function nrText(text) {   // the direction typed or taken: the short name follows it until he writes his own
  drafts["nr-text"] = text;
  if (!choice.newrel.wordSet) drafts["nr-word"] = nrWord(text);
  render();
}
function newRelease() {
  const N = S.new_release, c = choice.newrel;
  if (!N) return `<section class="panel newrel"><div class="small muted">Lecture de GitHub…</div></section>`;
  const nat = c.nature || "patch", word = (drafts["nr-word"] || "").trim(), name = `${NATURE_PREFIX[nat]}-${word}`, ok = PROVISIONAL.test(name);
  const G = N.suggest || {}, mine = G.nature === nat;
  const kinds = Object.entries(NATURES).map(([k, [label]]) => `<button class="${!c.lot && nat === k ? "sel" : ""}" onclick="delete choice.newrel.lot;choice.newrel.nature='${k}';render()">${label}</button>`).join("")
    + `<button class="${c.lot ? "sel" : ""}" title="un lot auto/&lt;date&gt;-&lt;n&gt; avec ses objectifs à lui et sa direction, validé à part dans main" onclick="choice.newrel.lot=true;render()">Lot auto</button>`;
  if (c.lot) return newLot(kinds);
  const open = (S.releases || []).filter(r => !isLot(r));   // an auto lot is no release of a version
  const sugg = !G.nature ? "" : `<div class="nr-sugg">
      <div class="small muted">Suggestions pour une ${esc((NATURES[G.nature] || [G.nature])[0].toLowerCase())}${G.at ? ` · ${dayhm(G.at)}` : ""}${!mine ? " (une autre nature que celle choisie)" : ""}</div>
      ${G.busy ? `<div class="small"><span class="dot live"></span> Réflexion à partir de L2, de la feuille de route de Product et des issues sans milestone…</div>` : ""}
      ${G.error ? `<div class="banner warn small">${esc(G.error)}</div>` : ""}
      ${(G.items || []).map((s, i) => `<div class="nr-card ${drafts["nr-text"] === s.text ? "on" : ""}">
        <div><b>${esc(s.text)}</b>${s.why ? `<div class="small muted">${esc(s.why)}</div>` : ""}
          ${(s.issues || []).length ? `<div class="small">${s.issues.map(ghRef).join(" ")}</div>` : ""}</div>
        <button class="small" onclick="takeSuggestion(${i})">Prendre</button></div>`).join("")}</div>`;
  return `<section class="panel newrel">
    <h2 class="sec" style="font-size:18px">Nouvelle release</h2>
    <div class="form">
      <div><span class="seg" role="group" aria-label="Nature">${kinds}</span>
        <label class="small muted" for="nr-word">Nom court</label>
        <input id="nr-word" class="nr-version" style="width:13em" type="text" maxlength="24" data-draft="nr-word" placeholder="banniere" oninput="choice.newrel.wordSet=!!this.value;drafts['nr-word']=this.value;render()"></div>
      <div class="small muted">Release ${esc(NATURES[nat][0].toLowerCase())} : ${esc(NATURES[nat][1])}.
        ${open.length ? ` Déjà ${open.length} en cours : ${open.map(r => esc(relLabel(r))).join(", ")}.` : ""}</div>
      <div class="small">${ok ? `<code>release/${esc(name)}</code> <span class="muted">· numéro au départ</span>` : `<span class="chip warn">nom court : 2 à 24 caractères a-z, 0-9 ou -, sans tiret au bord</span>`}</div>
      <div><label class="small muted" for="nr-text">Direction</label>
        <input id="nr-text" class="nr-text" type="text" maxlength="200" data-draft="nr-text" oninput="nrText(this.value)" placeholder="Direction générale : « Améliorer la densité des annotations »… (vide : Product t'aide à la définir)">
        <button class="small" ${G.busy || busy["nr-suggest"] ? "disabled" : ""} onclick="send('nr-suggest','/api/release/suggest',{nature:'${nat}'})">${G.busy ? "Suggestions…" : mine && (G.items || []).length ? "D'autres suggestions" : "Suggérer des directions"}</button></div>
      ${sugg}
      ${(c.picks || []).length ? `<div class="small">Pistes transmises à Product : ${c.picks.map(ghRef).join(" ")} <button class="small" onclick="choice.newrel.picks=[];render()">retirer</button></div>` : ""}
      <textarea data-draft="nr-note" placeholder="Pour Product (facultatif) : ce que tu veux y voir, ce qui doit attendre, une échéance…"></textarea>
      <div><button class="primary small" ${busy["nr-launch"] || !ok ? "disabled" : ""} onclick="launchRelease()">${busy["nr-launch"] ? "Lancement…" : `Lancer la release ${esc(ok ? relLabel({version: name}) : NATURES[nat][0])}`}</button>
        <span class="small muted">Coupe <code>release/${esc(ok ? name : NATURE_PREFIX[nat] + "-…")}</code> de main, ouvre son milestone et démarre le cadrage avec Product ; son numéro x.y.z lui est donné au départ.</span></div>
    </div></section>`;
}
// « Lot auto » (proposal 2026-10-08-d7): a directed lot, one or more active objectives of Réglages › Routines no
// open lot holds (a live lot's rel.routines; the server refuses them too) and a one-line direction. POST
// /api/lots/open writes runtime/auto-lots/auto-<day>-<n>.json; bin/tick feeds it only those objectives and sends
// each auto mail to the open lot with the fewest auto chantiers running, ties to the oldest.
function newLot(kinds) {
  const c = choice.newrel, held = new Map((S.releases || []).filter(r => isLot(r) && r.live)
    .flatMap(r => (r.routines || []).map(id => [id, r.branch])));
  const on = (S.routines || []).filter(o => o.enabled);
  c.lotPicks = (c.lotPicks || []).filter(id => !held.has(id) && on.some(o => o.id === id));
  const rows = on.map(o => { const h = held.get(o.id), sel = c.lotPicks.includes(o.id);
    return `<label class="nr-card ${sel ? "on" : ""}" style="cursor:${h ? "default" : "pointer"}${h ? ";opacity:.55" : ""}">
      <div><span><input type="checkbox" ${sel ? "checked" : ""} ${h ? "disabled" : ""} onchange="lotPick('${esc(o.id)}',this.checked)">
        <b>${esc(o.title)}</b> <span class="chip ${ROUTINE_PRIO_CHIP[o.priority] || ""}">${esc(o.priority)}</span> <code class="small">${esc(o.id)}</code>
        ${h ? `<span class="small muted">tenu par ${esc(h)}</span>` : ""}</span><div class="small muted">${esc(o.goal)}</div></div></label>`; }).join("");
  const n = c.lotPicks.length, ok = n && (drafts["lot-direction"] || "").trim();
  return `<section class="panel newrel">
    <h2 class="sec" style="font-size:18px">Nouveau lot auto</h2>
    <div class="form">
      <div><span class="seg" role="group" aria-label="Nature">${kinds}</span></div>
      <div class="small muted">Un lot auto/&lt;date&gt;-&lt;n&gt; à lui, livré dans main par sa propre PR, qui ne mêle pas ses objectifs à ceux des autres lots.
        Le premier lot reste prioritaire : chaque concert auto part sur le lot ouvert qui en a le moins en cours, à égalité le plus ancien ; à 1 « à la fois », celui-ci avance quand le premier n'a aucun concert en cours. Il vit jusqu'au reset.</div>
      <div><label class="small muted" for="lot-direction">Direction</label>
        <input id="lot-direction" class="nr-text" type="text" maxlength="200" data-draft="lot-direction" oninput="drafts['lot-direction']=this.value;render()" placeholder="En une ligne : « Couches du backend : services sans accès direct à la base »"></div>
      <div class="small muted">Ses objectifs (actifs, qu'aucun autre lot ouvert ne tient) :</div>
      ${rows || `<div class="small">Aucun objectif actif : Réglages › Routines.</div>`}
      <div><button class="primary small" ${busy["lot-open"] || !ok ? "disabled" : ""} onclick="openLot()">${busy["lot-open"] ? "Ouverture…" : `Ouvrir le lot (${n} objectif${n > 1 ? "s" : ""})`}</button>
        <span class="small muted">Écrit son marqueur ; la branche est coupée de main au premier concert du lot.</span></div>
    </div></section>`;
}
function lotPick(id, on) {
  const c = choice.newrel;
  c.lotPicks = (c.lotPicks || []).filter(x => x !== id).concat(on ? [id] : []);
  render();
}
function openLot() {
  const c = choice.newrel, direction = (drafts["lot-direction"] || "").trim();
  send("lot-open", "/api/lots/open", {direction, routines: c.lotPicks || []}, j => {
    delete drafts["lot-direction"];
    delete choice.newrel;
    toast(`Lot auto/${j.lot} ouvert : il paraît à la prochaine lecture de GitHub.`);
  });
}
function takeSuggestion(i) {
  const s = ((S.new_release || {}).suggest || {}).items[i];
  if (!s) return;
  choice.newrel.picks = s.issues || [];
  nrText(s.text);
}
function launchRelease() {
  const c = choice.newrel, name = `${NATURE_PREFIX[c.nature || "patch"]}-${(drafts["nr-word"] || "").trim()}`;
  if (!confirm(`Lancer la release ${name} ? La branche release/${name} est coupée de main et son milestone ouvert sur GitHub ; son numéro lui est donné au départ.`)) return;
  send("nr-launch", "/api/release/new", {version: name, text: drafts["nr-text"] || "", note: drafts["nr-note"] || "", issues: c.picks || []}, () => {
    ["nr-word", "nr-text", "nr-note"].forEach(k => delete drafts[k]);
    delete choice.newrel;
    go(`releases/${name}/scope`);
  });
}
// « ＋ Nouvelle issue » (proposal 2026-10-19-d6), in the Releases bar and the Cadrage's header: one form, a title,
// a description, a type (label type:<type>) and a release (its milestone, none, never a lot), the Cadrage's
// preselected. POST /api/issue/new creates it on GitHub; in a milestone, Product hears of it in scope-<x.y.z>.
const ISSUE_TYPES = ["bug", "feature", "improvement", "refactor", "chore"];
function newIssueBtn(at) {
  const on = !!choice.newissue && choice.newissue.at === at;
  return `<button class="small" aria-expanded="${on}" onclick="toggleNewIssue('${esc(at)}')">${on ? "Fermer" : "＋ Nouvelle issue"}</button>`;
}
function toggleNewIssue(at) {
  if (choice.newissue && choice.newissue.at === at) delete choice.newissue;
  else { choice.newissue = {at}; drafts["ni-version"] = at; }
  render();
}
function newIssue(v) {
  const open = (S.releases || []).filter(r => !isLot(r)), k = "ni-create";
  return `<section class="panel newrel">
    <h2 class="sec" style="font-size:18px">Nouvelle issue</h2>
    <div class="form">
      <div><label class="small muted" for="ni-title">Titre</label>
        <input id="ni-title" class="nr-text" type="text" maxlength="200" data-draft="ni-title" placeholder="En une ligne : « L'export PDF perd les annotations de marge »"></div>
      <textarea data-draft="ni-body" maxlength="20000" placeholder="Description (facultative) : le constat, ce qui est attendu…"></textarea>
      <div><label class="small muted">Type <select data-draft="ni-type"><option value="">choisir…</option>${ISSUE_TYPES.map(t => `<option value="${t}">${t}</option>`).join("")}</select></label>
        <label class="small muted">Release <select data-draft="ni-version"><option value="">aucune</option>${open.map(r => `<option value="${esc(r.version)}">${esc(r.version)}</option>`).join("")}</select></label></div>
      <div><button class="primary small" ${busy[k] ? "disabled" : ""} onclick="createIssue()">${busy[k] ? "Création…" : "Créer l'issue"}</button>
        <span class="small muted">Crée l'issue sur GitHub${v ? `, au milestone ${esc(v)} si tu le gardes : Product en est prévenu dans le cadrage` : " ; avec une release, elle entre à son milestone et Product en est prévenu"}.</span></div>
    </div></section>`;
}
function createIssue() {
  const body = {title: drafts["ni-title"] || "", body: drafts["ni-body"] || "", type: drafts["ni-type"] || "", version: drafts["ni-version"] || ""};
  send("ni-create", "/api/issue/new", body, j => {
    ["ni-title", "ni-body", "ni-type", "ni-version"].forEach(k => delete drafts[k]);
    delete choice.newissue;
    toast(`#${j.number} créée`, {label: "voir sur GitHub", run: () => window.open(j.url, "_blank", "noopener")});
  });
}
// An open issue without a PR: in construction once a chantier works on it (its builder before its PR); in a release,
// « à griller » while its grill gate is neither open nor waived or the card is in the grill pool (also when a request
// waits), « à cadrer » while a gesture of his to Product, QA or Design waits for that department's turn (gestWaits,
// d48's greyed buttons), « Bloquée » when the governor's drive won't start it (status:blocked, governor.md § Drive),
// else in the build queue: only what the next drive starts. An auto lot has no milestone, cadrage nor grill: « À construire ».
function issueStage(i, rel) {
  if (sessionsFor([i.number]).length) return "building";
  if (isLot(rel)) return "framing";
  const gate = (rel.grill || {}).gate || {};
  if (!(gate.open || gate.waived) || inPool(i, rel)) return "grilling";
  if (Object.entries(workflows().issue_gestures || {}).some(([k, to]) => k !== "go" && gestWaits(i, to))) return "framing";
  return (i.labels || []).some(l => l.name === "status:blocked") ? "blocked" : "queued";
}
// What a « Bloquée » issue waits on: the governor's last « Attend : <quoi> (#N) » comment when the state has it, else the issue.
function blockedWhy(i) {
  const c = (i.comments || []).filter(c => /^\s*Attend\s*:/.test(c.body || "")).pop();
  return c ? {why: c.body.trim().split("\n")[0], at: c.createdAt || null} : {why: "le maestro ne la lance pas : voir l'issue", at: null};
}
// The blocker a « Bloquée » card's why names (proposal 2026-10-08-d4): « X.Y.Z dans main » → main-X.Y.Z (ref: the PR to
// main of that release, else the line's closing « (#N) »), else its first #N, else « autre » (a form not foreseen, the
// fallback why without an « Attend : » comment). key: the end of its thread unblock-<version>-<key>; what: what they wait on.
function blockerOf(why) {
  let m = /(\d+\.\d+\.\d+)\s+dans\s+main/.exec(why);
  if (m) { const to = ((S.releases || []).find(r => r.version === m[1]) || {}).to_main;
    return {key: "main-" + m[1], what: m[1] + " dans main", ref: to ? String(to.number) : (/\(#(\d+)\)\W*$/.exec(why) || [])[1] || null}; }
  m = /#(\d+)/.exec(why);
  return m ? {key: m[1], what: "#" + m[1], ref: m[1]} : {key: "autre", what: "autre chose", ref: null};
}
// A release's « Bloquée » issues grouped by blocker, the biggest group first: [{key, what, ref, items}].
function blockGroups(issues) {
  const gs = new Map();
  for (const i of issues) { const b = blockerOf(blockedWhy(i).why); (gs.get(b.key) || gs.set(b.key, {...b, items: []}).get(b.key)).items.push(i); }
  return [...gs.values()].sort((a, b) => b.items.length - a.items.length || a.key.localeCompare(b.key));
}
// A group's head: what its cards wait on, how many, and « Débloquer », his conversation with the governor about that
// blocker (thread unblock-<version>-<key>, governor.md § « Unblocking with the Director »).
function blockHead(rel, g) {
  const id = `unblock-${rel.version}-${g.key}`, convs = convsOf(id), n = convs.reduce((a, t) => a + t.count, 0), live = convs.some(t => t.running);
  const ref = g.ref ? `<a href="https://github.com/${esc(S.repo)}/issues/${g.ref}" target="_blank" title="${esc(g.what)}">#${g.ref}</a>` : esc(g.what);
  return `<div class="small muted" style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:.25rem .5rem;margin:.5rem 0 .25rem">
    <span>attend ${ref} · ${g.items.length} carte${g.items.length > 1 ? "s" : ""}</span>
    <button class="small" style="white-space:nowrap" title="Discuter de ce blocage avec le maestro : lever, garder ou réordonner ces cartes" onclick="openThread(${esc(JSON.stringify({id, to: "governor", title: "Blocage : " + g.what}))})">${live ? `<span class="dot live"></span>` : ""}${ico("chat")} Débloquer${n ? ` · ${n}` : ""}</button></div>`;
}
// A lot keeps its own columns: its issues « À construire », its reviewed PRs wait on bin/auto-merge, not on him.
const LOT_STAGE = {framing: ["À construire", "Issues du lot sans PR : un run fini sans PR"],
  ready: ["Revue OK", "bin/auto-merge la fusionne si chaque règle tient (norms/L5-quality.md § « Branches auto/<date> » 4)"]};
const relStages = rel => !isLot(rel) ? STAGES
  : STAGES.filter(([k]) => !["grilling", "blocked", "queued"].includes(k)).map(([k, l, why]) => [k, ...(LOT_STAGE[k] || [l, why])]);
// The board's four columns (REL_COLS), most room to « Pour toi », each other one stacked sections (STAGES), each
// with its count; « Intégrées » folds to a list of PR numbers. The cards fold to one line (foldLine) outside « Pour toi »,
// where he acts, until « Déplier les cartes » (cardsOpen, per release branch, kept in this browser).
const cardsOpen = store("cardsOpen") || {};
function toggleCards(b) { cardsOpen[b] = !cardsOpen[b]; store("cardsOpen", cardsOpen); render(); }
const relByDate = (a, b) => (b.merged || b.updated || "").localeCompare(a.merged || a.updated || "");
// A section's issues in board order: « Bloquée » group by group (blockGroups), the others as the release lists them.
const stageIssues = (todo, at, k) => k === "blocked" ? blockGroups(todo.filter(i => at.get(i) === k)).flatMap(g => g.items) : todo.filter(i => at.get(i) === k);
function pipeline(rel, cols, todo) {
  const lot = isLot(rel), st = relStages(rel), at = new Map(todo.map(i => [i, issueStage(i, rel)]));
  const merged = cols.merged.sort(relByDate), mk = "m" + rel.branch, mopen = opened[mk];
  const toggle = `<button class="small" onclick="opened['${esc(mk)}']=${mopen ? 0 : 1};render()">${mopen ? "replier" : "déplier"}</button>`;
  const prLink = p => `<a href="${esc(p.url)}" target="_blank" title="${esc(p.title)}" onclick="event.preventDefault();openThread(${esc(JSON.stringify({id: "pr-" + p.number, to: "governor", title: "PR #" + p.number}))})">#${p.number}</a>`;
  const fold = k => !cardsOpen[rel.branch] && (lot || k !== "ready") && (lot && k === "framing" ? "todo" : k);
  const prCards = k => cols[k].sort(relByDate).map(p => prCard(p, rel, fold(k)));
  const groups = blockGroups(todo.filter(i => at.get(i) === "blocked"));
  const cards = k => (k === "blocked" ? groups.flatMap(g => g.items) : todo.filter(i => at.get(i) === k)).map(i => issueCard(i, fold(k), k)).concat(prCards(k));
  const items = Object.fromEntries(st.map(([k]) => [k, k === "merged" ? merged : cards(k)]));
  const blocked = () => { let o = 0;   // « Bloquée »: its cards (items.blocked, group by group) under their group's head, then its PRs if any
    return groups.map(g => `<div class="blockgrp">${blockHead(rel, g)}${items.blocked.slice(o, o += g.items.length).join("")}</div>`).join("") + items.blocked.slice(o).join(""); };
  const body = k => k === "blocked" ? blocked() : k !== "merged" ? items[k].join("") : (mopen ? merged.map(p => prCard(p, rel)).join("") : `<div class="prnums">${merged.map(prLink).join("")}</div>`) + toggle;
  const sec = ([k, l, why]) => `<h3 title="${esc(why)}"><span>${l}</span><span>${items[k].length || ""}</span></h3>
    ${items[k].length ? body(k) : `<div class="empty">—</div>`}`;
  const col = ([c, label, ks]) => { const ss = st.filter(([k]) => ks.includes(k) && !(lot && k === "mergeq" && !items.mergeq.length));
    if (c === "you") return `<div class="col ${lot ? "" : "you"}" role="group" aria-label="${esc(label)}">${sec(ss[0])}</div>`;
    return `<div class="col stacked ${ss.some(([k]) => items[k].length) ? "" : "empty-col"}" role="group" aria-label="${esc(label)}">
      ${ss.map(s => `<div class="sub ${items[s[0]].length ? "" : "empty-sub"}">${sec(s)}</div>`).join("")}</div>`; };
  return `<div class="cardsbar"><button class="small" aria-expanded="${!!cardsOpen[rel.branch]}" onclick="toggleCards('${esc(rel.branch)}')">${cardsOpen[rel.branch] ? "Replier les cartes" : "Déplier les cartes"}</button></div>
    <div class="pipeline ${mopen || items.mergeq.length ? "" : "mfold"}">${REL_COLS.map(col).join("")}</div>`;
}
// The deck of a PR's or an issue's drawer (selfimprove.js impDeck: its ‹ › and filters): the cards of the
// release holding it, in pipeline()'s order (section by section, issues first, then the PRs newest first),
// its sections (relStages) its columns; null when the drawer's item is no card there.
function relDeck(t) {
  const kind = t.id.split("-")[0], ref = +t.id.slice(t.id.indexOf("-") + 1);
  const rel = kind === "pr" ? findPR(ref)[1] : kind === "issue" ? findIssue(ref)[1] : null;
  if (!rel) return null;
  const covered = new Set(rel.prs.flatMap(p => p.issues || []));
  const todo = rel.issues.filter(i => i.state === "OPEN" && !covered.has(i.number)), at = new Map(todo.map(i => [i, issueStage(i, rel)]));
  const card = (k, n, col) => ({t: {id: k + "-" + n, to: "governor", title: (k === "pr" ? "PR #" : "Issue #") + n}, col});
  const st = relStages(rel), cards = st.flatMap(([k]) => stageIssues(todo, at, k).map(i => card("issue", i.number, k))
    .concat(rel.prs.filter(p => stageOf(prStage(p)[0])[0] === k).sort(relByDate).map(p => card("pr", p.number, k))));
  return cards.some(c => c.t.id === t.id) ? {cols: st, cards} : null;
}
function relDemos(rel) {
  const n = relMedia(rel.version).length;
  return n ? `<button type="button" class="chip acc" data-rel="${esc(rel.version)}" title="Voir les démos" onclick="openDemos(relMedia(this.dataset.rel), 'release-' + this.dataset.rel)">▶ ${n} démo${n > 1 ? "s" : ""}</button>` : "";
}
function toggleRel(b) { collapsed[b] = !(collapsed[b] ?? false); store("collapsed", collapsed); render(); }
function toggleAllRel(shut) { (S.releases || []).forEach(r => { collapsed[r.branch] = shut; }); store("collapsed", collapsed); render(); }
function sendRelease(v) {
  const key = "rel-" + v, text = (drafts[key] || "").trim();
  if (!text) return;
  send(key, "/api/message", {text: `[Release ${v}] ${text}`, release: v}, () => delete drafts[key]);
}

// ------------------------------------------------------------- release grill

// The Guildery's plan for one release put to the Director as questions (tab Grill, #releases/<x.y.z>/grill,
// bin/grill → bridge/grills/<x.y.z>.json): what is planned, how the Guildery goes
// about it, then each question with its context, the Guildery's approach and the
// answer it recommends. An answer goes into the grill's conversation (grill-<x.y.z>,
// beside), where the governor applies it and replies; a new series reads them.
const GRILL_THEMES = [["portee", "Portée"], ["approche", "Approche"], ["produit", "Décisions produit"], ["ordre", "Ordre et dépendances"],
  ["risques", "Risques et abus"], ["qualite", "Qualité et preuves"], ["revue", "Ta revue"], ["apres", "Après cette release"]];
const GRILL_ANSWERS = {agree: "D'accord", other: "Autrement", no: "Non, on ne le fait pas", dig: "À creuser", later: "Plus tard"};
// « Plus tard » and « À creuser » leave a question open (release_steps.py UNSETTLED): a high-stakes one so answered
// still holds the gate, so it stays in sight (grillGroups, grillDefault).
const grillSettled = a => !!a && !["later", "dig"].includes(a.answer);
const grillToSettle = (q, a) => !!a && q.stakes === "high" && !grillSettled(a);
// Where each question is (proposal 2026-10-19-d9), derived from his last answer `a` and the department's reply to it
// `f` (G.follow, bin/console grill_follow), never stored: unanswered; « À creuser » sent, no explanation yet (« Chez
// <département> »); « À creuser » explained, or « Plus tard », his to settle; settled, Product has yet to handle it;
// handled. The filters atop the grill's tab (grillStatusRow), the chip on each card.
const GRILL_STATUS = [["ask", "À répondre"], ["away", "Chez un département"], ["yours", "À toi de trancher"], ["apply", "À intégrer"], ["done", "Intégrée"]];
const GRILL_STATUS_CHIP = {away: "run", yours: "acc", apply: "wait", done: "ok"};
function grillStatus(q, a, f) {
  if (!a) return "ask";
  if (a.answer === "later" || (a.answer === "dig" && f)) return "yours";
  return a.answer === "dig" ? "away" : a.handled ? "done" : "apply";
}
// The department his answer goes to: « À creuser » to the question's owner, the rest to Product; a topic grill's all to its owner.
const grillTo = (v, q, a) => (a.answer === "dig" || v.startsWith("topic-")) && q.owner ? q.owner : "product";
const grillStatusText = (v, q, s) => s === "away" ? `Chez ${nameOf(grillTo(v, q, {answer: "dig"}))}` : (GRILL_STATUS.find(([k]) => k === s) || [, ""])[1];
// In sight without a filter: unanswered, his to settle, high-stakes still open (it holds the gate).
const grillDefault = (q, a, f) => ["ask", "yours"].includes(grillStatus(q, a, f)) || grillToSettle(q, a);
const grillFilter = {};   // grill key → the status shown alone (grillStatusRow), this page only
const grillCites = (q, n) => (q.refs || []).some(r => String(r) === String(n))   // release_steps.py cites
  || new RegExp(`#${n}(?!\\d)`).test(`${q.question || ""} ${q.context || ""}`);
const SERVED = ["bridge/review/", "bridge/meetings/", "memory/journal/", "memory/log/", "norms/"];   // bin/console SERVABLE
const grillRun = v => (S.running || []).find(s => s.role === "grill-" + v);
const grillOpen = rel => { const G = rel.grill || {}, qs = (G.doc && G.doc.questions) || [];
  return qs.filter(q => q && !(G.answers || {})[q.id]).length; };
const reviewRun = v => (S.running || []).find(s => s.role === "release-review-" + v);
const straightRun = v => (S.running || []).find(s => s.role === "straighten-" + v);
// Blockers of the review still standing: not resolved by a later round, not accepted by him.
const reviewBlockers = rel => { const R = rel.review || {}, fs = (R.doc && R.doc.findings) || [];
  return fs.filter(f => f && f.severity === "blocker" && f.status !== "resolved" && ((R.answers || {})[f.id] || {}).answer !== "accept").length; };
// The six steps of a release (Director 2026-10-02), the tabs of its card: the
// cadrage (scope and priorities, validated by him), the grill (bin/build refuses
// the release until it passes), the construction, the review once every PR is
// integrated, the mise au carré (rebase on main, tags, the PR to main), then
// his merge into main. A tab pulses while a session works on its step.
const REL_STEPS = [["scope", "Cadrage"], ["grill", "Grill"], ["build", "Construction"], ["review", "Revue"], ["straight", "Mise au carré"], ["ship", "Livraison"]];
const relTab = store("relTab") || {};   // version → the step shown
const STEP_ROLES = /^(grill|release-review|straighten)-/;
const relOf = s => String((s.scope || {}).release || "").replace(/^release\//, "").replace(/^(auto|deps)\//, "$1-").replace(/^v/, "");
// An auto lot (kind auto, auto/<date>[-<n>]: bin/console fetch_lots) shows as a release
// with its own steps: its routine runs, the construction, the review (its
// audit, « Ce que le lot a livré » first) and his merge into main. No cadrage,
// grill nor mise au carré: nothing of a lot reads a milestone.
// A deps lot (kind deps, deps/<YYYY-MM>: fetch_deps, proposal 2026-10-08-d8) is a lot too, with two steps: its
// Construction (its PR to main, its Guildery review and his verdict, the Dependabot PRs it replaces, the bumps it
// withdraws) and his merge (deps_ship_view). Its review is its PR's: no Revue step.
const LOT_STEPS = [["runs", "Routines"], ["build", "Construction"], ["review", "Revue"], ["ship", "Livraison"]];
const DEPS_STEPS = [["build", "Construction"], ["ship", "Livraison"]];
const isAuto = rel => !!rel && rel.kind === "auto";
const isDeps = rel => !!rel && rel.kind === "deps";
const isLot = rel => isAuto(rel) || isDeps(rel);
const stepsOf = rel => isDeps(rel) ? DEPS_STEPS : isAuto(rel) ? LOT_STEPS : REL_STEPS;
const relLabel = rel => isAuto(rel) ? rel.version.replace(/^auto-/, "auto ") : isDeps(rel) ? rel.version.replace(/^deps-/, "deps ")
  : provisional(rel.version) ? `${NATURES[provisional(rel.version).nature][0]} · ${provisional(rel.version).word}` : rel.version;
const lotChip = rel => isDeps(rel) ? `<span class="chip vio">deps</span>` : `<span class="chip vio">auto</span>`;
// The deps lot's PR waiting on his verdict (prStage ready, as a release's PR), none past his verdict.
const depsReady = rel => rel.prs.filter(p => p.state === "OPEN" && prStage(p)[0] === "ready" && !liveVerdict(p));
// What a lot waits on him for: an auto lot's merge once every check is green and the review's standing blockers; a deps
// lot's PR, for his verdict once reviewed, then for his merge: one thing for him either way.
const lotForYou = rel => isDeps(rel) ? (depsReady(rel).length || (rel.ship && rel.ship.ready) ? 1 : 0)
  : (rel.ship && rel.ship.ready ? 1 : 0) + reviewBlockers(rel);
// A closed lot (runtime/auto-lots, proposal 2026-10-06-d14): at AUTO_LOT_MAX_PRS merged PRs (bin/tick) or by him (closeLot).
const lotClosedChip = rel => rel.closed ? `<span class="chip wait" title="clos ${esc(dayhm(rel.closed.at))} : plus aucun concert auto n'y part, ses PR en vol y finissent ; le maestro ouvre sa PR vers main dès qu'il n'a plus de PR ouverte">clos (${rel.closed.by === "director" ? "toi" : "seuil"})</span>` : "";
// The sessions running for one step: its own session (grill-, release-review-,
// straighten-<x.y.z>) and the turns of its conversation; for the construction,
// the chantiers of the release that aren't a step's.
function stepRuns(rel, k) {
  const v = rel.version, run = S.running || [];
  const conv = subj => run.filter(s => s.thread && subjectOf(s.thread) === `${subj}-${v}`);
  const role = r => run.filter(s => s.role === `${r}-${v}`);
  if (k === "runs") return [];
  if (k === "scope") return conv("scope");
  if (k === "grill") return [...role("grill"), ...conv("grill")];
  if (k === "review") return [...role("release-review"), ...conv("review")];
  if (k === "straight") return [...role("straighten"), ...conv("straighten")];
  if (k === "ship") return rel.to_main ? sessionsOn([rel.to_main.number]) : [];
  const keys = new Set([...rel.prs.flatMap(prKeys), ...rel.issues.map(i => i.number)].map(String));
  return run.filter(s => s.worker && !STEP_ROLES.test(s.role) && (relOf(s) === v || ((s.scope || {}).items || []).some(x => keys.has(itemNum(x)))));
}
// Every session running for the release, whatever its step (its drawer).
function relRuns(rel) {
  const seen = new Set();
  return [...stepsOf(rel).flatMap(([k]) => stepRuns(rel, k)), ...sessionsOn(["release-" + rel.version])].filter(s => !seen.has(s.id) && seen.add(s.id));
}
function lotStepStates(rel) {
  const v = rel.version, R = rel.review || {}, Sh = rel.ship || {}, n = reviewBlockers(rel), runs = rel.runs || [];
  const merged = rel.prs.filter(p => p.state === "MERGED").length, open = rel.prs.length - merged;
  const pl = (k, w) => `${k} ${w}${k > 1 ? "s" : ""}`;
  const dl = ((R.doc || {}).delivered || []).filter(x => x && typeof x === "object"), ok = dl.filter(x => x.verified === true).length;
  const verdict = {ready: ["ok", "prête"], "fix-first": ["bad", pl(n, "bloquant")], rethink: ["bad", "à repenser"]};
  const review = reviewRun(v) ? ["cur", "audit en cours"] : R.requested != null ? ["cur", "demandée"]
    : R.doc ? (n === 0 && R.doc.verdict !== "rethink" ? ["ok", R.stale ? "faite · le lot a bougé" : R.unchanged ? `faite · contenu inchangé depuis ${R.unchanged}` : `${ok}/${dl.length} effets vérifiés`] : verdict[R.doc.verdict] || ["bad", pl(n, "bloquant")])
    : rel.to_main ? ["cur", "à lancer"] : ["todo", "dès la PR vers main"];
  const bad = (Sh.checks || []).filter(c => c.level !== "ok");
  return {runs: [runs.length ? "ok" : "todo", runs.length ? `${pl(runs.length, "run")} · ${pl(runs.filter(r => r.state === "merged").length, "fusionnée")}` : "aucun run"],
    build: open ? ["cur", `${merged}/${rel.prs.length} intégrées · ${open} ouverte${open > 1 ? "s" : ""}`] : ["ok", `${pl(merged, "PR")} intégrée${merged > 1 ? "s" : ""}`],
    review,
    ship: Sh.ready ? ["ok", "tout est vert : à toi de merger"] : !rel.to_main ? ["todo", rel.closed ? (rel.prs.some(p => p.state === "OPEN") ? "PR vers main après ses PR ouvertes" : "PR vers main à ouvrir") : `PR vers main le ${rel.date.slice(8)}/${rel.date.slice(5, 7)}`]
      : [bad.some(c => c.level === "bad") ? "bad" : "cur", `${pl(bad.length, "point")} avant le merge`]};
}
// A deps lot's two steps: its PR (prStage, as a release's PR; his verdict « Bon pour main » never merges it) and his merge.
function depsStepStates(rel) {
  const Sh = rel.ship || {}, pr = rel.prs.find(p => p.state === "OPEN"), bad = (Sh.checks || []).filter(c => c.level !== "ok");
  const pl = (k, w) => `${k} ${w}${k > 1 ? "s" : ""}`, [st, why] = pr ? prStage(pr) : ["", ""], v = pr && liveVerdict(pr);
  const build = !pr ? ["todo", "PR vers main à ouvrir"] : st === "ready" ? (v ? ["ok", "ton verdict : en attente"] : ["cur", "revue OK : ton verdict"])
    : st === "mergeq" ? ["ok", "bonne pour main selon toi"] : st === "fixes" ? ["bad", why] : st === "proving" ? ["ok", "revue OK"] : ["cur", why];
  const ship = Sh.ready ? ["ok", "tout est vert : à toi de merger"] : !rel.to_main ? ["todo", "après la PR vers main"]
    : [bad.some(c => c.level === "bad") ? "bad" : "cur", `${pl(bad.length, "point")} avant le merge`];
  return {build, ship};
}
function stepStates(rel) {
  if (isDeps(rel)) return depsStepStates(rel);
  if (isLot(rel)) return lotStepStates(rel);
  const v = rel.version, G = rel.grill || {}, R = rel.review || {}, gate = G.gate || {}, P = rel.scope || {}, X = rel.straight || {};
  const merged = rel.prs.filter(p => p.state === "MERGED").length, todo = (R.todo || []).length, n = reviewBlockers(rel);
  const pl = (k, w) => `${k} ${w}${k > 1 ? "s" : ""}`;
  const added = (P.added || []).length, recheck = (P.recheck || []).length;   // an entry needs no revalidation, an exit does (bin/console scope_view)
  const scope = P.agreed ? (recheck ? ["cur", `${pl(recheck, "changement")} à revalider`] : ["ok", `validé · ${P.agreed.covers.length} issues${added ? ` · +${pl(added, "entrée")}` : ""}`])
    : (P.issues || []).length ? ["cur", `${P.issues.length} issues · à valider`] : ["todo", "milestone vide"];
  const grill = gate.waived ? ["ok", "levé"] : gate.open ? ["ok", "passé"] : grillRun(v) ? ["cur", "série en préparation"] : !G.doc ? ["todo", G.requested != null ? "demandé" : "à faire"]
    : ["cur", `${pl((gate.unanswered || []).length + (gate.pending || []).length, "question")} à fort enjeu`];
  const build = R.integrated ? ["ok", `${merged}/${rel.prs.length} intégrées`] : !gate.open && todo ? ["bad", `${todo} issue${todo > 1 ? "s" : ""} bloquée${todo > 1 ? "s" : ""} par le grill`]
    : ["cur", `${merged}/${rel.prs.length} intégrées${todo ? ` · ${todo} à construire` : ""}`];
  const verdict = {ready: ["ok", "prête"], "fix-first": ["bad", pl(n, "bloquant")], rethink: ["bad", "à repenser"]};
  const review = reviewRun(v) ? ["cur", "en cours"] : R.requested != null ? ["cur", "demandée"]
    : R.doc ? (n === 0 && R.doc.verdict !== "rethink" ? ["ok", R.stale ? "faite · la branche a bougé" : "prête"] : verdict[R.doc.verdict] || ["bad", pl(n, "bloquant")])
    : R.integrated ? ["cur", "à lancer"] : ["todo", "après intégration"];
  const straight = straightRun(v) ? ["cur", "en cours"] : X.requested != null ? ["cur", "demandée"]
    : !X.open ? ["ok", "en ordre"] : [X.level === "bad" ? "bad" : "cur", `${pl(X.open, "point")} à reprendre`];
  const tm = rel.to_main, Sh = rel.ship || {}, open = (Sh.checks || []).filter(c => c.level !== "ok");
  const ship = Sh.ready ? ["ok", "tout est vert : à toi de merger"]
    : !tm ? ["todo", R.integrated ? "pas de PR vers main" : "plus tard"]
    : [open.some(c => c.level === "bad") ? "bad" : "cur", `${pl(open.length, "point")} avant le merge`];
  return {scope, grill, build, review, straight, ship};
}
function relTabs(rel, on) {
  const st = stepStates(rel);
  return `<nav class="steps" role="tablist" aria-label="Étapes ${isLot(rel) ? "du lot" : "de la release"}">${stepsOf(rel).map(([k, label], i) => {
    const runs = stepRuns(rel, k), [cls, txt] = st[k];
    return `<button role="tab" aria-selected="${on === k}" class="step ${cls} ${on === k ? "on" : ""}" onclick="pickStep('${esc(rel.version)}','${k}')">
      <b>${i + 1} · ${label}${runs.length ? `<span class="dot live" title="${esc(runs.map(s => s.thread ? "réponse en cours" : s.role).join(", "))}"></span>` : ""}</b><span>${esc(txt)}</span></button>`;
  }).join("")}</nav>`;
}
// A tab opens on its step; a session working on it shows first, its thread open.
// at: an element to scroll to once the step shows (its « Décisions liées » for the decisions chip), after the
// card's own scroll (renderReleases' setTimeout).
function pickStep(v, k, at) {
  relTab[v] = k; store("relTab", relTab);
  const rel = (S.releases || []).find(r => r.version === v);
  if (rel && collapsed[rel.branch]) { collapsed[rel.branch] = false; store("collapsed", collapsed); }
  if (rel) stepTranscripts(rel, k);
  tab = relScrolled = `releases/${v}/${k}`;
  history.replaceState(null, "", "#" + tab);
  render();
  if (at) setTimeout(() => document.getElementById(at)?.scrollIntoView({block: "start"}));
}
// A step shown (its tab, its Boîte sheet): the transcripts of the sessions working on it, fetched once.
function stepTranscripts(rel, k) {
  if (k !== "build") stepRuns(rel, k).forEach(s => { const h = hostOf(s.id);
    if (h && h.session_id && !s.thread && !opened["tr-" + h.session_id]) { opened["tr-" + h.session_id] = true; fetchTranscript(h.session_id); } });
}
function stepRunsBlock(rel, k) {
  const runs = stepRuns(rel, k);
  return runs.length ? `<div class="stepruns"><h2 class="sec">En cours <span class="chip run"><span class="dot live"></span>${runs.length} session${runs.length > 1 ? "s" : ""}</span></h2>${runs.map(liveSession).join("")}</div>` : "";
}
// Under the card's head, open or folded (proposal 2026-10-05-d4): « En activité », the sessions running for the
// release by kind (in the order of the steps), and « En attente », what waits on him (acc) then on the Guildery;
// each chip opens its step. A session counts in the step where it shows (stepRuns), else by its role; a group
// opens its sessions' own step over Construction (a PR's review shows there, the release's in Revue).
const PULSE_KINDS = [["scope", "cadrage"], ["grill", "grill"], ["build", "build"], ["review", "revue"], ["demo", "démo"], ["straight", "mise au carré"], ["talk", "réponse"], ["other", "autre"]];
function pulseKind(s, k) {
  if (["scope", "grill", "review", "straight"].includes(k)) return k;
  const r = s.role || "";
  return /^(build|fix)-/.test(r) ? "build" : /^(release-)?review-/.test(r) ? "review" : /^demo-/.test(r) ? "demo" : s.thread ? "talk" : "other";
}
// What a release waits on him for, one line each {prio, label, hash, step, n} (proposal 2026-10-06-d27): its card's « En
// attente » chips in acc (relPulse) and its group in the Boîte (inboxGroups), which lists the decisions one by one
// instead of the line marked asks. prio: 1 holds the release, 2 waits on his verdict (INBOX_PRIO). Construction's
// lines carry {kind, items}: the drawer keys of what they count, stacked in the Boîte's sheet (buildSheet).
function relMine(rel) {
  const v = rel.version, lot = isLot(rel), deps = isDeps(rel), P = rel.scope || {}, gate = (rel.grill || {}).gate || {}, n = reviewBlockers(rel), asks = relAsks(rel);
  const covered = new Set(rel.prs.flatMap(p => p.issues || []));
  const todo = rel.issues.filter(i => i.state === "OPEN" && !covered.has(i.number));
  const ready = deps ? depsReady(rel) : lot ? [] : rel.prs.filter(p => prStage(p)[0] === "ready" && !liveVerdict(p)), forYou = lot && !deps ? lotForYou(rel) : ready.length;
  // The explanations of his « À creuser » received (grillStatus yours), his to settle whatever the stakes; the
  // high-stakes ones among them leave the « fort enjeu » line, not to count them twice.
  const G = rel.grill || {}, expl = grillRun(v) ? [] : (((G.doc || {}).questions) || [])
    .filter(q => q && q.id && ((G.answers || {})[q.id] || {}).answer === "dig" && (G.follow || {})[q.id]).map(q => q.id);
  const hq = grillRun(v) ? 0 : (gate.unanswered || []).filter(id => !expl.includes(id)).length, answered = todo.filter(i => i.who === "director");
  const pl = (k, w) => `${k} ${w}${k > 1 ? "s" : ""}`;
  const line = (prio, step, label, k, x) => ({prio, step, label, n: k, hash: `releases/${v}/${step}`, ...x});
  return [
    !P.agreed && (P.issues || []).length && line(1, "scope", "périmètre à valider", 1),
    P.agreed && (P.recheck || []).length && line(1, "scope", "périmètre à revalider depuis ta validation", 1),
    hq && line(1, "grill", `${pl(hq, "question")} de grill à fort enjeu`, hq),
    expl.length && line(1, "grill", `${pl(expl.length, "explication")} reçue${expl.length > 1 ? "s" : ""} : à toi de trancher`, expl.length),
    (!lot || deps) && forYou && line(2, "build", `${forYou} PR pour toi`, forYou, {kind: "prs", items: ready.map(p => "pr-" + p.number)}),
    lot && n && line(1, "review", `${pl(n, "bloquant")} de revue`, n),   // a lot's lotForYou: its blockers, its merge
    asks.length && line(1, "build", `${pl(asks.length, "décision")} liée${asks.length > 1 ? "s" : ""}`, asks.length, {asks: true}),
    answered.length && line(2, "build", `${pl(answered.length, "carte")} : le maestro a répondu sans lancer`, answered.length, {kind: "answered", items: answered.map(i => "issue-" + i.number)}),
    (rel.ship || {}).ready && line(1, "ship", "bon pour main", 1)].filter(Boolean);
}
function relPulse(rel, todo) {
  const v = rel.version, steps = stepsOf(rel).map(([k]) => [k, stepRuns(rel, k)]), groups = {};
  const chip = (cls, k, txt, title, at) => `<button type="button" class="chip ${cls}" onclick="pickStep('${esc(v)}','${k}'${at ? `,'${esc(at)}'` : ""})"${title ? ` title="${esc(title)}"` : ""}>${txt}</button>`;
  relRuns(rel).forEach(s => {
    const k = (steps.find(([, r]) => r.some(x => x.id === s.id)) || ["build"])[0];
    const g = groups[pulseKind(s, k)] ||= {k, runs: []};
    g.runs.push(s); if (g.k === "build") g.k = k;
  });
  const live = PULSE_KINDS.filter(([g]) => groups[g]).map(([g, label]) => chip("", groups[g].k, `<span class="dot live"></span>${groups[g].runs.length} ${label}`,
    groups[g].runs.map(s => `${s.thread ? "réponse" : s.role} · ${s.model}`).join(", "))).join("");
  const pl = (n, w) => `${n} ${w}${n > 1 ? "s" : ""}`;
  const G = rel.grill || {}, gate = G.gate || {}, R = rel.review || {}, X = rel.straight || {};
  const hp = (gate.pending || []).length, gest = to => todo.filter(i => gestWaits(i, to)).length;
  const [go, reframe, capture, mockup] = ["go", "reframe", "capture", "mockup"].map(k => gest(gestTo(k)));
  const theirs = [
    go && ["build", `${go} Go en attente du maestro`],
    reframe && ["build", `${pl(reframe, "recadrage")} en attente de Product`],
    capture && ["build", `${pl(capture, "capture")} en attente de QA`],
    mockup && ["build", `${pl(mockup, "maquette")} en attente de Design`],
    hp && ["grill", `${pl(hp, "réponse")} de grill à appliquer par Product`],
    G.requested != null && !grillRun(v) && ["grill", "grill demandé"],
    R.requested != null && !reviewRun(v) && ["review", "revue demandée"],
    X.requested != null && !straightRun(v) && ["straight", "mise au carré demandée"]];
  const wait = [...relMine(rel).map(l => chip("acc", l.step, esc(l.label), "à toi", l.asks && `rel-${v}-asks`)), ...theirs.filter(Boolean).map(([k, txt]) => chip("", k, esc(txt)))].join("");
  return `<div class="relpulse"><div><b>En activité</b>${live || `<span class="muted">rien ne tourne</span>`}</div>
          <div><b>En attente</b>${wait || `<span class="muted">rien</span>`}</div></div>`;
}
// A requested step starts at the next tick once a chantier is free (it takes
// one), unless the tick holds (5-hour window, pause, quota): then the chip says
// why it waits (runtime/drive/state.json).
function requestedChip(what) {
  const t = (S.factory || {}).tick || {}, nob = S.build_off.on, held = nob || ["hold", "hard-stop", "paused", "quota-unknown"].includes(t.decision);
  const workers = (S.running || []).filter(s => s.worker).length, cap = +S.max_workers || 0;
  return held ? `<span class="chip warn" title="${esc(nob ? S.build_off.text : t.reason || "")}">${what} · en attente : ${esc(nob ? "orchestre à l'arrêt" : t.decision === "hold" ? "fenêtre de 5 h au-dessus du seuil" : t.decision === "paused" ? "Guildery en pause" : t.decision === "quota-unknown" ? "quota inconnu" : "quota de la semaine atteint")}</span>`
    : cap && workers >= cap ? `<span class="chip warn" title="une étape de release prend un concert : elle démarre quand l'un d'eux finit">${what} · en attente d'un concert libre (${workers}/${cap})</span>`
    : `<span class="chip">${what} · démarre au prochain battement</span>`;
}
function ghRef(n) { n = parseInt(n, 10); return Number.isFinite(n) ? `<a href="https://github.com/${S.repo}/issues/${n}" target="_blank" rel="noopener">#${n}</a>` : ""; }
function grillAnswerLabel(q, a) {
  const o = (q.options || []).find(x => x && x.key === a);
  return o ? `${o.key} — ${o.label}` : GRILL_ANSWERS[a] || a;
}
// « Montre-moi » (proposal 2026-10-07-d17): a question's media are the bridge/review files named <x.y.z>-q<n>
// (bin/console demos(): grill, q); a visual asked of Design (G.visuals: by him or by the griller) newer than
// the last of them is « en préparation ». Neither is an answer: the card stays to settle.
const grillMedia = (v, id) => (S.demos || []).filter(d => d.grill === v && d.q === id && d.kind !== "md").map(d => d.path);
function grillVisual(v, id, vis) {
  const m = grillMedia(v, id), last = Math.max(0, ...(S.demos || []).filter(d => m.includes(d.path)).map(d => +t(d.mtime) || 0));
  const chip = m.length ? `<button type="button" class="chip acc" title="Voir les démos" onclick="openDemos(grillMedia('${esc(v)}', '${esc(id)}'))">▶ ${m.length} démo${m.length > 1 ? "s" : ""}</button>` : "";
  const wait = vis && (+t(vis.at) || 0) > last ? `<span class="chip run" title="${vis.by === "director" ? "demandée par toi" : "préparée d'office par le griller"} ${esc(dayhm(vis.at))}"><span class="dot live"></span>démo en préparation (Design)</span>` : "";
  return chip || wait ? `<div class="small" style="display:flex;flex-wrap:wrap;gap:.4rem;align-items:center;margin:.4rem 0">${chip}${wait}</div>` : "";
}
// A question's answer cycle on its card (proposals 2026-10-19-d7, -d9): his last answer, then the department's reply
// to it (f: G.follow, its first 600 characters; the whole in the conversation beside). « Ta réponse : À creuser » →
// « <porteur> lit… » → « expliquée par <porteur> »: an explanation, or any reply to a question his to settle, shows its
// first 3 lines, « lire plus » for the rest, the answer buttons right under it (grillCard); any other reply stays folded
// in its step, « intégrée par Product » once handled.
function grillCycle(v, q, a, key, s, f) {
  const who = esc(nameOf((f && f.from) || grillTo(v, q, a))), you = `<li><span class="muted">Ta réponse :</span> <b>${esc(grillAnswerLabel(q, a.answer))}</b> <span class="muted">${dayhm(a.at)}</span></li>`;
  if (!f) return `<ol class="gq-cycle">${you}${!a.handled ? `<li class="live"><span class="dot live"></span><b>${who}</b> lit…</li>`
    : s === "done" ? `<li>intégrée par <b>${who}</b></li>` : ""}</ol>`;
  const said = `${s === "done" ? "intégrée par" : a.answer === "dig" ? "expliquée par" : "réponse de"} <b>${who}</b> <span class="muted">${dayhm(f.at)}</span>`;
  const text = md(f.text) + (f.text.length >= 600 ? `<p class="muted">… la suite dans la conversation.</p>` : "");
  if (s !== "yours") return `<ol class="gq-cycle">${you}<li><details data-open="gqr-${esc(key)}" ${opened["gqr-" + key] ? "open" : ""}><summary>${said}</summary>
      <div class="md gq-said">${text}</div></details></li></ol>`;
  const k = "gqx-" + key, o = opened[k];
  return `<ol class="gq-cycle">${you}<li>${said}</li></ol>
    <div class="gq-expl"><div class="md gq-said clamp ${o ? "open" : ""}">${text}</div>
      <button class="small" aria-expanded="${o ? "true" : "false"}" onclick="opened['${esc(k)}']=!opened['${esc(k)}'];render()">${o ? "réduire" : "lire plus"}</button></div>`;
}
// An explanation that holds in its 3 lines gets .fits: no fade, no « lire plus » (as impClampFit, measured after each render).
function grillClampFit() {
  document.querySelectorAll(".gq-expl .clamp").forEach(el => {
    if (!el.getClientRects().length) return;
    el.classList.toggle("fits", !el.classList.contains("open") && el.scrollHeight <= el.clientHeight + 1);
  });
}
window.addEventListener("resize", grillClampFit);
function grillCard(v, q, a, vis, f) {
  const key = `gq-${v}-${q.id}`, sel = choice[key], rec = q.recommendation || {};
  const opts = (Array.isArray(q.options) ? q.options : []).filter(o => o && o.key);
  const pick = k => `onclick="choice['${esc(key)}']=${sel === k ? "null" : `'${esc(k)}'`};render()"`;
  const stakes = q.stakes === "high" ? `<span class="chip warn">enjeu fort</span>` : q.stakes === "low" ? `<span class="chip">enjeu faible</span>` : "";
  const deps = (q.depends_on || []).length ? `<span>après ${q.depends_on.map(esc).join(", ")}</span>` : "";
  const owner = q.owner && deptOf(q.owner) ? `<span class="chip" title="département qui porte la question">${emblem(q.owner, "av")}${esc(nameOf(q.owner))}</span>` : "";
  const s = grillStatus(q, a, f), by = a ? nameOf(grillTo(v, q, a)) : "", tip = {away: "« À creuser » envoyé : le département qui porte la question t'explique ici et dans la conversation",
    yours: "l'explication est là, ou « Plus tard » : à toi de trancher", apply: `réponse tranchée : ${by} l'intègre`, done: `réponse intégrée par ${by}`}[s];
  const status = s === "ask" ? "" : `<span class="chip ${GRILL_STATUS_CHIP[s]}" title="${esc(tip)}${grillToSettle(q, a) ? " ; à fort enjeu, elle tient la construction tant qu'elle n'est pas tranchée" : ""}">${esc(grillStatusText(v, q, s))}</span>`;
  const head = `<div class="small muted gq-meta"><b>${esc(q.id)}</b>${q.round > 1 ? `<span>série ${esc(q.round)}</span>` : ""}${status}${stakes}${owner}${(q.refs || []).map(ghRef).join(" ")}${deps}</div>
    <div class="q">${linkify(q.question, S.repo)}</div>
    ${q.context ? `<div class="why">${linkify(q.context, S.repo)}</div>` : ""}${grillVisual(v, q.id, vis)}
    ${q.approach ? `<div class="why"><b>Approche de la Guildery :</b> ${linkify(q.approach, S.repo)}</div>` : ""}`;
  // His to settle (« À creuser » explained, « Plus tard »): the explanation and the answer buttons, without a click.
  // « répondre à nouveau » opens them on any other answered card, nothing preselected (gqa-).
  const cycle = a ? grillCycle(v, q, a, key, s, f) : "", again = opened["gqa-" + key];
  if (a && !sel && !again && s !== "yours") return `<div class="ask gq${grillToSettle(q, a) ? "" : " done"}" id="${esc(key)}">${head}${cycle}
    <div class="sent"><button class="small" onclick="opened['gqa-${esc(key)}']=1;render()">répondre à nouveau</button></div></div>`;
  const optBtns = opts.map(o => `<button class="${sel === o.key ? "sel" : ""} ${rec.key === o.key ? "rec" : ""}" ${pick(o.key)}><b>${esc(o.key)}</b>
      <span>${linkify(o.label, S.repo)}${rec.key === o.key ? `<span class="rec-tag">recommandé</span>` : ""}</span>
      ${o.effect ? `<span class="eff">${linkify(o.effect, S.repo)}</span>` : ""}</button>`).join("");
  const ph = {other: "Ce que tu veux à la place (requis)", no: "Pourquoi (facultatif)", dig: "Ce qui te manque pour trancher (facultatif)", visual: "Ce que tu veux voir (facultatif) : « toute la page sur téléphone »"}[sel] || "Note (facultative)";
  return `<div class="ask gq" id="${esc(key)}">${head}${cycle}
    ${opts.length ? `<div class="opts stack">${optBtns}</div>` : ""}
    ${rec.text ? `<div class="recwhy"><b>${opts.length ? "Pourquoi " + esc(rec.key || "") : "Recommandé"} :</b> ${linkify(rec.text, S.repo)}</div>` : ""}
    <div class="opts">${opts.length ? "" : `<button class="${sel === "agree" ? "sel" : ""}" ${pick("agree")} ${rec.text ? "" : "disabled"}>D'accord</button>`}
      <button class="${sel === "other" ? "sel" : ""}" ${pick("other")}>Autrement…</button>
      ${v.startsWith("topic-") ? "" : `<button class="${sel === "no" ? "sel" : ""}" ${pick("no")} title="Rien de ce que la question propose ne se fait : Product le retire du plan de la release">Non, on ne le fait pas</button>`}
      <button class="${sel === "dig" ? "sel" : ""}" ${pick("dig")} title="${esc(nameOf(q.owner || "product"))} t'explique ici et dans la conversation, sans rien changer">À creuser</button>
      <button class="${sel === "later" ? "sel" : ""}" ${pick("later")}>Plus tard</button>
      ${v.startsWith("topic-") ? "" : `<button class="${sel === "visual" ? "sel" : ""}" ${pick("visual")} title="Design te prépare une démo ou un prototype de l'écran ; ce n'est pas une réponse, la carte reste à trancher">Montre-moi</button>`}
      ${again && !sel ? `<button class="small" onclick="opened['gqa-${esc(key)}']=0;render()">annuler</button>` : ""}</div>
    ${sel ? `<div class="form"><textarea data-draft="${esc(key)}" placeholder="${ph}"></textarea>
      <div><button class="primary small" ${busy[key] ? "disabled" : ""} onclick="sendGrill('${esc(v)}','${esc(q.id)}')">${sel === "visual" ? "Demander à Design" : "Envoyer"}</button>
      <button class="small" onclick="choice['${esc(key)}']=null;opened['gqa-${esc(key)}']=0;render()">annuler</button></div></div>` : ""}</div>`;
}
// An answer sent, the console brings the next question still his (grillOpenIds, in the order before the send: the
// one after this, else the first); « Montre-moi » is no answer, nothing moves. The refresh that then takes the
// answered card away shifts the page by its height: the card brought is centered again then (grillHeld).
function sendGrill(v, id) {
  const key = `gq-${v}-${id}`, c = choice[key], note = (drafts[key] || "").trim();
  if (c === "other" && !note) return alert("Dis ce que tu veux à la place.");
  const topic = v.startsWith("topic-");   // a topic grill's answer goes to its owner (renderTopicGrill)
  if (c === "visual") return send(key, "/api/grill/visual", {version: v, question: id, note, thread: curConv("grill-" + v)},
       () => { delete drafts[key]; choice[key] = null; });
  const {qs, ans, themes, follow} = grillOf(v), open = grillOpenIds(qs, ans, themes, follow), i = open.indexOf(id), rest = open.filter(x => x !== id);
  const next = rest.length ? rest[Math.max(i, 0) % rest.length] : null;
  send(key, topic ? "/api/grill/topic/answer" : "/api/grill/answer", {[topic ? "topic" : "version"]: v, question: id, choice: c, note, thread: curConv("grill-" + v)},
       () => { delete drafts[key]; choice[key] = null; opened["gqa-" + key] = 0;
         if (next) { grillHold = {v, id: next, from: id, until: Date.now() + 15000}; requestAnimationFrame(() => grillGoto(v, next)); } });   // after send's render
}
// The card sendGrill brought, held until the answered one leaves (a render) or 15 s; his own wheel, touch or key lets go.
let grillHold = null;
["wheel", "touchmove", "keydown"].forEach(e => addEventListener(e, () => { grillHold = null; }, {passive: true}));
function grillHeld() {
  const h = grillHold;
  if (!h || Date.now() > h.until) { grillHold = null; return; }
  if (document.getElementById(`gq-${h.v}-${h.from}`)) return;   // not gone yet: nothing shifted
  grillHold = null;
  const el = document.getElementById(`gq-${h.v}-${h.id}`);
  if (el) el.scrollIntoView({block: "center"});
}
function askGrill(v) {
  const k = "grill-focus-" + v;
  send(k, "/api/grill", {version: v, note: drafts[k] || ""}, () => delete drafts[k]);
}
// The cards he put « au grill » (GESTURES) prefill the next series' note, « Série sur #a, #b : <notes> », as long as
// he hasn't written his own (poolPre: the last prefill); /api/grill empties the pool once the series is asked.
const poolPre = {};
const grillPoolNote = pool => pool.length ? `Série sur ${pool.map(p => "#" + p.number).join(", ")}`
  + (pool.some(p => p.note) ? ` : ${pool.filter(p => p.note).map(p => `#${p.number} ${p.note}`).join(" ; ")}` : "") : "";
function grillSource(s) {
  if (/^https?:\/\//.test(s.url || "")) return `<a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.label || s.url)}</a>`;
  const p = String(s.path || "");
  return SERVED.some(x => p.startsWith(x)) && !p.includes("..") ? `<a href="/files/${p.split("/").map(encodeURIComponent).join("/")}" target="_blank" rel="noopener">${esc(s.label || p)}</a>`
    : `<span>${esc(s.label || "")} <code>${esc(p)}</code></span>`;
}
// A grill's themes: the base ones (GRILL_THEMES, TOPIC_THEMES), then any other its questions name.
const grillThemes = (base, qs) => [...base, ...[...new Set(qs.map(q => q.theme))].filter(t => !base.some(([k]) => k === t)).map(t => [t, t || "Autres"])];
// A grill by its key (a release's version, a topic grill's name): its questions, his answers, the replies to them, its themes.
function grillOf(v) {
  const topic = v.startsWith("topic-"), G = topic ? topicOf(v) : ((S.releases || []).find(r => r.version === v) || {}).grill;
  const qs = ((G && G.doc && G.doc.questions) || []).filter(q => q && q.id);
  return {qs, ans: (G && G.answers) || {}, follow: (G && G.follow) || {}, themes: grillThemes(topic ? TOPIC_THEMES : GRILL_THEMES, qs)};
}
// The questions still his, in grillGroups' order (by theme, those his to settle first in theme): the unanswered, and
// those « À toi de trancher » (grillStatus yours) whatever their stakes.
function grillOpenIds(qs, ans, themes, follow = {}) {
  const st = q => grillStatus(q, ans[q.id], follow[q.id]);
  return themes.flatMap(([k]) => qs.filter(q => q.theme === k && ["ask", "yours"].includes(st(q)))
    .sort((x, y) => (st(y) === "yours") - (st(x) === "yours"))).map(q => q.id);
}
// « À répondre (n) » atop the questions, sticky under the header (console.css .gq-todo): a chip per question still
// his, warn when high-stakes, « à trancher » when left open; a click brings its card. Nothing once none is left.
function grillTodo(v, qs, ans, themes, follow = {}) {
  const ids = grillOpenIds(qs, ans, themes, follow), byId = Object.fromEntries(qs.map(q => [q.id, q]));
  return ids.length ? `<nav class="gq-todo" aria-label="Questions à répondre"><span class="small muted">À répondre (${ids.length})</span>${ids.map(id => { const q = byId[id];
    return `<button type="button" class="chip${q.stakes === "high" ? " warn" : ""}" title="${esc(String(q.question || "").slice(0, 160))}" onclick="grillGoto('${esc(v)}','${esc(id)}')">${esc(id)}${ans[id] ? " · à trancher" : ""}</button>`; }).join("")}</nav>` : "";
}
// Atop a grill's tab (proposal 2026-10-19-d9): one filter per status with its count, the questions of that status alone
// once picked (by theme still), all of them again on a second click. A column board of 30 to 40 questions doesn't fit 390 px.
function grillStatusRow(v, qs, ans, follow) {
  const n = {}, on = grillFilter[v];
  qs.forEach(q => { const s = grillStatus(q, ans[q.id], follow[q.id]); n[s] = (n[s] || 0) + 1; });
  return `<nav class="impcols gq-status" aria-label="Où en est chaque question">${GRILL_STATUS.map(([k, label]) =>
    `<button type="button" class="${on === k ? "on" : ""}" aria-pressed="${on === k}" ${n[k] || on === k ? "" : "disabled"} onclick="grillPick('${esc(v)}','${k}')"><span>${label}</span><b>${n[k] || 0}</b></button>`).join("")}</nav>`;
}
function grillPick(v, k) {
  grillFilter[v] = grillFilter[v] === k ? null : k;
  render();
  document.getElementById("gqs-" + v)?.scrollIntoView({block: "start"});
}
// A grill's questions by theme (release and topic grills): those of the status picked (grillStatusRow); else the
// unanswered ones, those his to settle whatever their stakes (first in their theme), the high-stakes ones still open,
// the one he answers again; the others only behind « voir aussi les répondues ».
// A theme counts as answered its settled answers only.
function grillGroups(v, qs, ans, themes, visuals = {}, follow = {}) {
  const all = opened["grill-all-" + v], on = grillFilter[v], st = q => grillStatus(q, ans[q.id], follow[q.id]);
  const shown = qs.filter(q => on ? st(q) === on : all || grillDefault(q, ans[q.id], follow[q.id]) || choice[`gq-${v}-${q.id}`] || opened[`gqa-gq-${v}-${q.id}`]);
  const rank = q => st(q) === "yours" ? 0 : grillToSettle(q, ans[q.id]) ? 1 : 2;
  return themes.map(([k, label]) => {
    const mine = qs.filter(q => q.theme === k), items = shown.filter(q => q.theme === k).sort((x, y) => rank(x) - rank(y));
    return items.length ? `<h3 class="gq-theme">${esc(label)} <span class="muted">${mine.filter(q => grillSettled(ans[q.id])).length}/${mine.length}</span></h3>${items.map(q => grillCard(v, q, ans[q.id], visuals[q.id], follow[q.id])).join("")}` : "";
  }).join("");
}
// The gate's reason (release_steps.py grill_gate, parts joined by « ; »), each qN a link to its card, each issue
// « bloquées hors grill » a link to the question that cites it, if any (#2016 → q7).
function grillReason(v, reason, qs) {
  const to = (id, txt) => `<a href="#" onclick="return grillGoto('${esc(v)}','${esc(id)}')">${txt}</a>`;
  return reason.split(" ; ").map(part => part.startsWith("bloquées hors grill")
    ? esc(part).replace(/#(\d+)/g, (x, n) => { const q = qs.find(q => grillCites(q, n)); return q ? to(q.id, `${x} → ${esc(q.id)}`) : x; })
    : esc(part).replace(/\bq\d+\b/g, id => qs.some(q => q.id === id) ? to(id, id) : id)).join(" ; ");
}
function grillGoto(v, id) {
  const card = () => document.getElementById(`gq-${v}-${id}`);
  if (!card()) { opened["grill-all-" + v] = 1; grillFilter[v] = null; render(); }   // among the answered, or out of the status picked
  const el = card();
  if (el) el.scrollIntoView({block: "center", behavior: "smooth"});
  return false;
}
function grillBody(rel) {
  const v = rel.version;
  const G = rel.grill || {}, g = G.doc, ans = G.answers || {}, follow = G.follow || {}, run = grillRun(v), fk = "grill-focus-" + v;
  const waiting = run || G.requested != null || busy[fk], pool = G.pool || [], pre = grillPoolNote(pool);
  if (pre !== poolPre[v] && [undefined, "", poolPre[v]].includes(drafts[fk])) drafts[fk] = pre;
  poolPre[v] = pre;
  const qs = ((g && g.questions) || []).filter(q => q && q.id), answered = qs.filter(q => grillSettled(ans[q.id])).length;
  const state = run ? `<span class="chip run"><span class="dot live"></span>série ${(g && g.round || 0) + 1} en préparation · ${dur(run.started_at)}</span>`
    : G.requested != null ? requestedChip("série demandée")
    : g ? `<span class="chip">série ${esc(g.round || 1)} · préparée ${dayhm(g.generated_at)}</span>` : "";
  const head = `<section class="panel grill-head">
      <h2 class="sec" style="font-size:18px">Grill ${state}</h2>
      ${g && g.plan && g.plan.review_minutes ? `<div class="small muted">~${esc(g.plan.review_minutes)} min de revue prévues</div>` : ""}
      <div class="banner small ${(G.gate || {}).open ? "ok" : "warn"}" style="margin:.6rem 0 0">${(G.gate || {}).open
        ? (G.gate.waived ? `Grill levé par toi pour cette release : ${esc(G.gate.waived)}. bin/build ne la bloque pas.` : "Construction ouverte : chaque question à fort enjeu est tranchée et appliquée par Product.")
        : `<span>Construction bloquée (bin/build refuse cette release) : ${grillReason(v, (G.gate || {}).reason || "pas encore de grill", qs)}. Elle s'ouvre quand chaque question à fort enjeu a une réponse tranchée (pas « plus tard » ni « à creuser ») que Product a appliquée.</span>`}</div>
      ${G.failed ? `<div class="banner bad small" style="margin:.6rem 0 0">Le lancement de la série a échoué : ${esc(G.failed)}</div>` : ""}
      ${G.uncovered && G.uncovered.length ? `<div class="banner warn small" style="margin:.6rem 0 0">La release a bougé depuis cette série : ${G.uncovered.map(ghRef).join(" ")} n'y ${G.uncovered.length > 1 ? "sont" : "est"} pas. Une nouvelle série les lira.</div>` : ""}
      ${g ? "" : `<p class="small">Le grill met sous tes yeux le plan de la Guildery pour cette release : ce qui est prévu, comment elle s'y prend, puis 12 à 20 questions, chacune avec son contexte, l'approche prévue, la réponse recommandée et le département qui la porte (Product, Tech, QA, Design, Security, Marketing). Product prépare la série en consultant chaque département, applique tes réponses et te répond dans la conversation du grill ; « À creuser » va au porteur de la question, qui t'explique. Une série suivante creuse ce que tes réponses ont ouvert. Une série = une session opus (6 $ au plus).</p>`}
      ${pool.length ? `<div class="small" style="margin-top:.6rem">Au grill (marquées dans « À construire ») : ${pool.map(p => ghRef(p.number)).join(" ")}</div>` : ""}
      <div class="form"><textarea data-draft="${esc(fk)}" placeholder="Sur quoi insister (facultatif) : « les cas d'abus du lien public », « l'ordre des PRs »…"></textarea>
        <div><button class="primary small" ${waiting ? "disabled" : ""} onclick="askGrill('${esc(v)}')">${g ? "Nouvelle série de questions" : "Préparer le grill"}</button>
        ${g && g.focus ? `<span class="small muted">Focus de cette série : ${linkify(g.focus, S.repo)}</span>` : ""}</div></div>
    </section>`;
  if (!g) return grillWide(head, grillConv(v));
  const p = g.plan || {}, ap = g.approach || {}, list = (xs, tag = "ul") => (xs || []).length ? `<${tag}>${xs.map(x => `<li>${linkify(x, S.repo)}</li>`).join("")}</${tag}>` : "";
  const plan = `<section class="panel grill-sec"><h2 class="sec">Ce qui est prévu</h2>
      ${p.goal ? `<p>${linkify(p.goal, S.repo)}</p>` : ""}${p.nature ? `<p class="small muted">${linkify(p.nature, S.repo)}</p>` : ""}
      ${(p.scope || []).map(s => `<div class="sig"><span>${ghRef(s.ref)} <b>${esc(s.title || "")}</b> ${s.what ? `<span class="muted">· ${linkify(s.what, S.repo)}</span>` : ""}</span>${s.status ? `<b class="muted">${esc(s.status)}</b>` : ""}</div>`).join("")}
      ${(p.out_of_scope || []).length ? `<div class="small muted" style="margin-top:.6rem">Hors de cette release</div>${list(p.out_of_scope)}` : ""}
    </section>
    <details class="panel grill-sec grill-how" data-open="grill-how-${esc(v)}" ${opened["grill-how-" + v] ? "open" : ""}>
      <summary><span class="caret">${ico("chev")}</span><b>Comment la Guildery s'y prend</b><span class="muted">${[[ap.steps, "étape"], [ap.risks, "risque"]]
        .filter(([xs]) => (xs || []).length).map(([xs, w]) => ` · ${xs.length} ${w}${xs.length > 1 ? "s" : ""}`).join("")}</span></summary>
      ${ap.summary ? `<p>${linkify(ap.summary, S.repo)}</p>` : ""}
      ${(ap.steps || []).length ? `<div class="small muted">Étapes</div>${list(ap.steps, "ol")}` : ""}
      ${(ap.assumptions || []).length ? `<div class="small muted">Ce que le plan tient pour acquis</div>${list(ap.assumptions)}` : ""}
      ${(ap.risks || []).length ? `<div class="small muted">Risques</div>${list(ap.risks)}` : ""}
    </details>`;
  const all = opened["grill-all-" + v], on = grillFilter[v], hidden = on ? 0 : qs.filter(q => !grillDefault(q, ans[q.id], follow[q.id])).length;
  const themes = grillThemes(GRILL_THEMES, qs);
  const groups = grillGroups(v, qs, ans, themes, G.visuals, follow);
  const questions = `<section class="grill-qs" id="gqs-${esc(v)}"><h2 class="sec">Questions <span class="chip ${answered === qs.length ? "ok" : "acc"}">${answered}/${qs.length} répondues</span>
      ${hidden ? `<button class="small" onclick="opened['grill-all-${esc(v)}']=${all ? 0 : 1};render()">${all ? "masquer les répondues" : hidden > 1 ? `voir aussi les ${hidden} répondues` : "voir aussi la répondue"}</button>` : ""}</h2>
      ${grillTodo(v, qs, ans, themes, follow)}
      ${g.done ? `<div class="banner small">${linkify(g.done, S.repo)}</div>` : ""}
      ${groups || `<div class="empty">${on ? grillNone(on) : qs.length ? "Tout est répondu. Une nouvelle série creusera ce que tes réponses ont ouvert." : "Aucune question dans cette série."}</div>`}</section>`;
  const sources = (g.sources || []).length ? `<details class="small grill-src" data-open="grill-src-${esc(v)}" ${opened["grill-src-" + v] ? "open" : ""}><summary class="muted">Sources lues (${g.sources.length})</summary>
      <div class="links">${g.sources.map(grillSource).join("")}</div></details>` : "";
  return grillWide(grillStatusRow(v, qs, ans, follow) + head + plan + questions + sources, grillConv(v));
}
const grillNone = on => `Aucune question « ${esc((GRILL_STATUS.find(([k]) => k === on) || [, on])[1])} » : un second clic sur le filtre les montre toutes.`;
function grillConv(v) {
  return grillSide("grill-" + v, {chatId: "chat-grill-" + v, title: "Conversation du grill",
    placeholder: "Conteste l'approche, pousse une question… « @tech … » pour t'adresser à Tech (Ctrl+Entrée)",
    empty: "Tes réponses aux questions arrivent ici : Product les applique au plan de la release, avec le département qui porte la question, et te dit ce qui a changé. « À creuser » va droit au porteur."});
}
// A grill's page (release and topic grills, proposal 2026-10-19-d7): its questions over the main width, the conversation
// a 360 px column beside them over 1000 px, folded on his click into a « Conversation (n non lus) » rail that reopens it
// (store grillConvOff: every grill, this browser); under 1000 px one column as before, never folded (console.css .grill-wide).
const grillConvOff = () => !!store("grillConvOff");
function grillConvFold(off) { store("grillConvOff", off); render(); }
const grillWide = (main, side) => `<div class="grillpage grill-wide${grillConvOff() ? " conv-off" : ""}"><div>${main}</div>${side}</div>`;
// Unread: the replies since the conversation was last shown (markConvSeen, once it is laid out: not while folded).
function grillSide(subj, o) {
  const id = curConv(subj), s = convSeen(), since = t(s[id] || s["*"]);
  const n = threadMsgs(id).filter(m => m.who === "guildery" && t(m.at) > since).length, unread = n ? ` (${n} non lu${n > 1 ? "s" : ""})` : "";
  return `<section class="panel convo grill-conv"><button type="button" class="gq-rail${n ? " unread" : ""}" onclick="grillConvFold(false)" title="Rouvrir la conversation">${ico("chat")}<span>Conversation${unread}</span></button>
    ${convPanel(subj, {...o, tools: `<button class="chip gq-fold" style="border:0" onclick="grillConvFold(true)" title="Replier la conversation : les questions prennent toute la largeur">Replier</button>`})}</section>`;
}

// A topic grill (bin/grill topic, Director 2026-10-03): one feature agents get
// wrong, put to him as questions by its owner, Product (what it is for, its
// rules) or Tech (how it is thought out and built), from inklyne's code, docs
// and issues (bridge/grills/topic-<slug>.json). No release, no build gate, no
// judge. Its answers go to the owner (thread grill-topic-<slug>), which then
// has the feature's durable doc rewritten in an inklyne PR he reviews.
// Asked from the department's page; shown at #dept/<owner>/grill/topic-<slug>.
const topicDepts = () => workflows().topic_owners || [];   // state.workflows topic_owners
const TOPIC_THEMES = [["usage", "Usage"], ["conception", "Conception"], ["implementation", "Implémentation"], ["flou", "Zones floues"]];
const topicOf = name => (S.topic_grills || []).find(t => t.name === name);
function topicChip(T) {
  const qs = ((T.doc && T.doc.questions) || []).filter(q => q && q.id), n = qs.filter(q => grillSettled((T.answers || {})[q.id])).length;
  return grillRun(T.name) ? `<span class="chip run"><span class="dot live"></span>série en préparation</span>`
    : T.requested != null ? `<span class="chip">demandé</span>` : T.failed ? `<span class="chip bad">échec</span>`
    : `<span class="chip ${qs.length && n === qs.length ? "ok" : "acc"}">${n}/${qs.length} répondues</span>`;
}
function topicGrillsPanel(id) {
  const k = "topic-new-" + id, mine = (S.topic_grills || []).filter(t => t.owner === id);
  const form = `<div class="form"><input data-draft="${k}-subject" placeholder="Sujet : « la marge et les annotations »" style="width:100%">
      <textarea data-draft="${k}-note" placeholder="Note (facultative) : ce que les agents comprennent mal, sur quoi insister…"></textarea>
      <div><button class="primary small" ${busy[k] ? "disabled" : ""} onclick="askTopicGrill('${esc(id)}')">Préparer le grill</button>
      <button class="small" onclick="opened['${k}']=0;render()">annuler</button></div></div>`;
  return `<section class="panel" style="padding:1rem;margin-bottom:16px"><h2 class="sec">Grills thématiques</h2>
      <p class="small muted" style="margin-top:0">Une feature que les agents comprennent mal, mise à plat en questions par ${esc(nameOf(id))} depuis le code, les docs et les issues d'inklyne. Tes réponses tranchées finissent dans une PR qui réécrit sa doc, que tu relis. Une série = une session opus (6 $ au plus).</p>
      ${mine.map(t => `<div class="sig"><span><a href="#dept/${esc(id)}/grill/${esc(t.name)}">${esc(t.subject)}</a></span>${topicChip(t)}</div>`).join("")}
      ${opened[k] ? form : `<div style="margin-top:.5rem"><button class="small" onclick="opened['${k}']=1;render()">Grill sur un sujet…</button></div>`}</section>`;
}
function askTopicGrill(id) {
  const k = "topic-new-" + id, subject = (drafts[k + "-subject"] || "").trim();
  if (!subject) return alert("Donne un sujet.");
  send(k, "/api/grill/topic", {subject, dept: id, note: drafts[k + "-note"] || ""}, j => {
    delete drafts[k + "-subject"]; delete drafts[k + "-note"]; opened[k] = 0;
    if (j.topic) go(`dept/${id}/grill/${j.topic}`); });
}
function askTopicSeries(name) {
  const k = "topic-focus-" + name;
  send(k, "/api/grill/topic", {topic: name, note: drafts[k] || ""}, () => delete drafts[k]);
}
function renderTopicGrill(id, name) {
  const T = topicOf(name), back = `<p class="small"><a href="#dept/${esc(id)}">← ${esc(nameOf(id))}</a></p>`;
  if (!T) return back + `<div class="empty">Grill thématique introuvable : il apparaît dès que la demande est enregistrée.</div>`;
  const g = T.doc, ans = T.answers || {}, follow = T.follow || {}, run = grillRun(name), fk = "topic-focus-" + name, waiting = run || T.requested != null || busy[fk];
  const qs = ((g && g.questions) || []).filter(q => q && q.id).map(q => ({...q, owner: T.owner})), answered = qs.filter(q => grillSettled(ans[q.id])).length;
  const open = qs.filter(q => q.stakes === "high" && !grillSettled(ans[q.id])).length;
  const state = run ? `<span class="chip run"><span class="dot live"></span>série ${(g && g.round || 0) + 1} en préparation · ${dur(run.started_at)}</span>`
    : T.requested != null ? requestedChip("série demandée")
    : g ? `<span class="chip">série ${esc(g.round || 1)} · préparée ${dayhm(g.generated_at)}</span>` : "";
  const head = `<section class="panel grill-head">
      <h2 class="sec" style="font-size:18px">Grill · ${esc(T.subject)} ${state}</h2>
      <div class="small muted">Tenu par ${emblem(T.owner, "av")}${esc(nameOf(T.owner))} · pas une release : aucun gate de construction</div>
      ${g ? `<div class="banner small ${open ? "warn" : "ok"}" style="margin:.6rem 0 0">${open
        ? `${open} question${open > 1 ? "s" : ""} à fort enjeu sans réponse tranchée : la doc de la feature attend qu'elles le soient.`
        : `Chaque question à fort enjeu est tranchée : une fois tes réponses appliquées, ${esc(nameOf(T.owner))} fait ouvrir par le maestro la PR inklyne qui réécrit la doc de la feature. Tu la relis avant le merge.`}</div>` : ""}
      ${T.failed ? `<div class="banner bad small" style="margin:.6rem 0 0">Le lancement de la série a échoué : ${esc(T.failed)}</div>` : ""}
      ${g ? "" : `<p class="small">${esc(nameOf(T.owner))} lit le code, les docs et les issues d'inklyne sur ce sujet, relève ce qui est flou ou contradictoire, puis te pose les questions (usage, conception, implémentation, zones floues), chacune avec son contexte et la réponse recommandée.</p>`}
      <div class="form"><textarea data-draft="${esc(fk)}" placeholder="Sur quoi insister (facultatif)"></textarea>
        <div><button class="primary small" ${waiting ? "disabled" : ""} onclick="askTopicSeries('${esc(name)}')">${g ? "Nouvelle série de questions" : "Relancer la préparation"}</button>
        ${g && g.focus ? `<span class="small muted">Focus de cette série : ${esc(g.focus)}</span>` : ""}</div></div>
    </section>`;
  const conv = grillSide("grill-" + name, {chatId: "chat-grill-" + name, title: "Conversation du grill",
    placeholder: `Conteste, précise… (Ctrl+Entrée)`,
    empty: `Tes réponses aux questions arrivent ici : ${nameOf(T.owner)} les note pour la doc de la feature et te dit ce qu'il en fait.`});
  if (!g) return back + grillWide(head, conv);
  const s = g.summary || {}, list = xs => (xs || []).length ? `<ul>${xs.map(x => `<li>${linkify(x, S.repo)}</li>`).join("")}</ul>` : "";
  const summary = `<section class="panel grill-sec"><h2 class="sec">Ce que disent les sources</h2>
      ${[["what", "À quoi elle sert"], ["design", "Comment elle est pensée"], ["implementation", "Comment elle est construite"]].map(([k, l]) => s[k] ? `<div class="small muted">${l}</div><p>${linkify(s[k], S.repo)}</p>` : "").join("")}
      ${(s.docs || []).length ? `<div class="small muted">Les docs</div>${list(s.docs.map(x => `${x.path || ""} · ${x.state || ""} : ${x.says || ""}`))}` : ""}
      ${s.target_doc ? `<div class="small muted">La doc à réécrire</div><p>${linkify(s.target_doc, S.repo)}</p>` : ""}</section>`;
  const all = opened["grill-all-" + name], on = grillFilter[name], hidden = on ? 0 : qs.filter(q => !grillDefault(q, ans[q.id], follow[q.id])).length;
  const themes = grillThemes(TOPIC_THEMES, qs);
  const groups = grillGroups(name, qs, ans, themes, {}, follow);
  const questions = `<section class="grill-qs" id="gqs-${esc(name)}"><h2 class="sec">Questions <span class="chip ${answered === qs.length ? "ok" : "acc"}">${answered}/${qs.length} répondues</span>
      ${hidden ? `<button class="small" onclick="opened['grill-all-${esc(name)}']=${all ? 0 : 1};render()">${all ? "masquer les répondues" : "voir aussi les répondues"}</button>` : ""}</h2>
      ${grillTodo(name, qs, ans, themes, follow)}
      ${g.done ? `<div class="banner small">${linkify(g.done, S.repo)}</div>` : ""}
      ${groups || `<div class="empty">${on ? grillNone(on) : qs.length ? "Tout est répondu." : "Aucune question dans cette série."}</div>`}</section>`;
  const sources = (g.sources || []).length ? `<details class="small grill-src"><summary class="muted">Sources lues (${g.sources.length})</summary>
      <div class="links">${g.sources.map(grillSource).join("")}</div></details>` : "";
  return back + grillWide(grillStatusRow(name, qs, ans, follow) + head + summary + questions + sources, conv);
}

// ------------------------------------------------------------- release review

// The review of the whole release once every PR is integrated (tab Revue, #releases/<x.y.z>/review,
// bin/release-review → bridge/release-reviews/<x.y.z>.json): a verdict, seven
// dimensions, the findings with their proposals. He triages each finding (fix
// in this release, follow-up issue, accept, dig) into the review's conversation
// (review-<x.y.z>, beside), where the governor acts on it; a later round reads
// the commits since and marks what they resolved.
const REVIEW_DIMS = [["direction", "Direction produit"], ["implementation", "Implémentation"], ["debt", "Dette technique"],
  ["refactoring", "Refactorisations"], ["tests", "Tests"], ["risks", "Risques"], ["readiness", "Prête pour main"]];
const REVIEW_ANSWERS = {fix: "Corriger dans la release", "follow-up": "Issue de suivi", accept: "Accepter", dig: "À creuser"};
const SEVERITY = {blocker: ["bad", "bloquant", "Bloquants"], should: ["warn", "à faire", "À faire"], nit: ["", "détail", "Détails"]};
const DIM_VERDICT = {ok: ["ok", "ok"], concern: ["warn", "à surveiller"], blocker: ["bad", "bloquant"]};
function findingCard(v, f, a) {
  const key = `rf-${v}-${f.id}`, sel = choice[key], [scls, slabel] = SEVERITY[f.severity] || ["", f.severity || ""];
  const dim = (REVIEW_DIMS.find(([k]) => k === f.dimension) || [0, f.dimension || ""])[1];
  const pick = k => `onclick="choice['${esc(key)}']=${sel === k ? "null" : `'${esc(k)}'`};render()"`;
  const resolved = f.status === "resolved";
  const head = `<div class="small muted gq-meta"><b>${esc(f.id)}</b><span class="chip ${scls}">${esc(slabel)}</span><span>${esc(dim)}</span>
      ${f.effort ? `<span>effort ${esc(f.effort)}</span>` : ""}${f.round > 1 ? `<span>passe ${esc(f.round)}</span>` : ""}${(f.refs || []).map(ghRef).join(" ")}
      ${resolved ? `<span class="chip ok">résolu</span>` : ""}</div>
    <div class="q">${linkify(f.title, S.repo)}</div>
    ${f.detail ? `<div class="why">${linkify(f.detail, S.repo)}</div>` : ""}
    ${(f.evidence || []).length ? `<div class="ev">${f.evidence.map(e => `<code>${esc(e)}</code>`).join(" ")}</div>` : ""}
    ${f.proposal ? `<div class="why"><b>Proposition :</b> ${linkify(f.proposal, S.repo)}</div>` : ""}`;
  if (resolved && !sel) return `<div class="ask gq done" id="${esc(key)}">${head}</div>`;
  if (a && !sel) return `<div class="ask gq done" id="${esc(key)}">${head}
    <div class="sent">→ ${esc(REVIEW_ANSWERS[a.answer] || a.answer)} · ${dayhm(a.at)} ${a.handled ? "· transmis au maestro" : "· en attente du maestro"}
      <button class="small" onclick="choice['${esc(key)}']='fix';render()">changer</button></div></div>`;
  const ph = {dig: "Ce qui te manque pour trancher (facultatif)", fix: "Précision pour le musicien (facultatif)"}[sel] || "Note (facultative)";
  return `<div class="ask gq" id="${esc(key)}">${head}
    <div class="opts">${Object.entries(REVIEW_ANSWERS).map(([k, l]) => `<button class="${sel === k ? "sel" : ""} ${f.recommendation === k ? "rec" : ""}" ${pick(k)}>${l}${f.recommendation === k ? `<span class="rec-tag">recommandé</span>` : ""}</button>`).join("")}</div>
    ${sel ? `<div class="form"><textarea data-draft="${esc(key)}" placeholder="${ph}"></textarea>
      <div><button class="primary small" ${busy[key] ? "disabled" : ""} onclick="sendFinding('${esc(v)}','${esc(f.id)}')">Envoyer</button>
      <button class="small" onclick="choice['${esc(key)}']=null;render()">annuler</button></div></div>` : ""}</div>`;
}
function sendFinding(v, id) {
  const key = `rf-${v}-${id}`;
  send(key, "/api/review/answer", {version: v, finding: id, choice: choice[key], note: (drafts[key] || "").trim(), thread: curConv("review-" + v)},
       () => { delete drafts[key]; choice[key] = null; });
}
function askReview(v) {
  const k = "review-note-" + v;
  send(k, "/api/review", {version: v, note: drafts[k] || ""}, () => delete drafts[k]);
}
function reviewBody(rel) {
  const v = rel.version;
  const R = rel.review || {}, r = R.doc, ans = R.answers || {}, run = reviewRun(v), nk = "review-note-" + v, lot = isLot(rel);
  const waiting = run || R.requested != null || busy[nk];
  const state = run ? `<span class="chip run"><span class="dot live"></span>passe ${(r && r.round || 0) + 1} en cours · ${dur(run.started_at)}</span>`
    : R.requested != null ? requestedChip("demandée")
    : r ? `<span class="chip">passe ${esc(r.round || 1)} · ${dayhm(r.generated_at)}</span>` : "";
  const why = R.integrated || lot ? "" : [R.open_prs && R.open_prs.length ? `PRs pas encore intégrées : ${R.open_prs.map(ghRef).join(" ")}` : "",
    R.todo && R.todo.length ? `issues sans PR : ${R.todo.map(ghRef).join(" ")}` : "", rel.prs.length ? "" : "aucune PR"].filter(Boolean).join(" · ");
  const rv = r && r.reviewed || {};
  const head = `<section class="panel grill-head">
      <h2 class="sec" style="font-size:18px">Revue ${state}</h2>
      ${r ? `<div class="small muted">Revu ${esc(rv.base || "origin/main")}…<code>${esc(String(rv.head || "").slice(0, 8))}</code>${rv.commits ? ` · ${esc(rv.commits)} commits` : ""}${rv.files ? ` · ${esc(rv.files)} fichiers` : ""}${rv.additions != null ? ` · +${esc(rv.additions)} −${esc(rv.deletions)}` : ""}${(rv.prs || []).length ? ` · ${rv.prs.length} PRs` : ""}</div>` : ""}
      ${R.stale ? `<div class="banner warn small" style="margin:.6rem 0 0">La branche a bougé depuis cette passe (<code>${esc(String(rel.head || "").slice(0, 8))}</code>) : une nouvelle passe relit ce qui a changé et marque ce qui est résolu.</div>`
        : R.unchanged ? `<div class="small muted" style="margin:.6rem 0 0">Lot rebasé depuis cette passe, contenu inchangé depuis <code>${esc(R.unchanged)}</code> : elle reste valable.</div>` : ""}
      ${R.failed ? `<div class="banner bad small" style="margin:.6rem 0 0">Le lancement de la revue a échoué : ${esc(R.failed)}</div>` : ""}
      ${r ? "" : lot ? `<p class="small">L'audit lit le lot entier : chaque fichier sous AUTO_PATHS ou le périmètre de son objectif (Réglages › Routines) et fidèle à sa routine, tout test affaibli (assertion retirée ou desserrée, skip, test supprimé, timeout ou tolérance relâchés, mock à la place du comportement réel), les chemins protégés, les collisions avec les releases ouvertes. Il re-mesure l'effet annoncé par chaque PR sur la tête du lot contre main (durées, couverture, répétitions du test instable) : « Ce que le lot a livré ». Il démarre seul dès que la PR vers main existe et que le contenu du lot a changé (un rebase sans changement ne relance rien) ; tu peux le lancer avant. Une passe = une session opus (5 $ au plus).</p>`
        : `<p class="small">La revue lit la release entière une fois toutes ses PRs intégrées : va-t-elle dans la direction produit voulue (L2, décisions du grill), est-elle bien implémentée, augmente-t-elle la dette technique, laisse-t-elle des refactorisations à faire ? Chaque constat vient avec sa preuve et une proposition ; tu choisis de le corriger dans la release, d'en faire une issue de suivi ou de l'accepter. Une passe = une session opus (5 $ au plus).</p>`}
      ${why ? `<div class="banner small" style="margin:.6rem 0 0">Pas encore : ${why}.</div>` : ""}
      <div class="form"><textarea data-draft="${esc(nk)}" placeholder="Sur quoi insister (facultatif) : « la dette du module sharing », « la cohérence mobile »…"></textarea>
        <div><button class="primary small" ${waiting || (!R.integrated && !lot) ? "disabled" : ""} onclick="askReview('${esc(v)}')">${r ? "Nouvelle passe" : lot ? "Lancer l'audit" : "Lancer la revue"}</button></div></div>
    </section>`;
  if (!r) return `<div class="grillpage"><div>${head}</div>${reviewConv(v)}</div>`;
  const [vcls, vlabel] = {ready: ["ok", "Prête pour main"], "fix-first": ["bad", "À corriger d'abord"], rethink: ["bad", "À repenser"]}[r.verdict] || ["", r.verdict || ""];
  const dims = r.dimensions || [], list = xs => (xs || []).length ? `<ul>${xs.map(x => `<li>${linkify(x, S.repo)}</li>`).join("")}</ul>` : "";
  const overview = `<section class="panel grill-sec"><h2 class="sec">Verdict <span class="chip ${vcls}">${esc(vlabel)}</span></h2>
      ${r.summary ? `<p>${linkify(r.summary, S.repo)}</p>` : ""}
      <div class="dims">${REVIEW_DIMS.map(([k, l]) => { const d = dims.find(x => x && x.id === k); if (!d) return "";
        const [c, t] = DIM_VERDICT[d.verdict] || ["", d.verdict || ""];
        return `<div class="dim ${c}"><div><b>${esc(l)}</b> <span class="chip ${c}">${esc(t)}</span></div><div class="small">${linkify(d.summary || "", S.repo)}</div></div>`; }).join("")}</div>
    </section>
    ${(r.debt && ((r.debt.added || []).length || (r.debt.removed || []).length)) ? `<section class="panel grill-sec"><h2 class="sec">Dette technique</h2>
      ${(r.debt.added || []).length ? `<div class="small muted">Ajoutée par la release</div>${list(r.debt.added)}` : ""}
      ${(r.debt.removed || []).length ? `<div class="small muted">Retirée</div>${list(r.debt.removed)}` : ""}</section>` : ""}`;
  const fs = (r.findings || []).filter(f => f && f.id), all = opened["review-all-" + v];
  const settled = f => f.status === "resolved" || ans[f.id];
  const shown = fs.filter(f => all || !settled(f) || choice[`rf-${v}-${f.id}`]), nset = fs.filter(settled).length;
  const groups = Object.entries(SEVERITY).map(([k, [, , l]]) => { const items = shown.filter(f => f.severity === k);
    return items.length ? `<h3 class="gq-theme">${esc(l)} <span class="muted">${fs.filter(f => f.severity === k && settled(f)).length}/${fs.filter(f => f.severity === k).length}</span></h3>${items.map(f => findingCard(v, f, ans[f.id])).join("")}` : ""; }).join("");
  const findings = `<section class="grill-qs"><h2 class="sec">Constats <span class="chip ${nset === fs.length ? "ok" : "acc"}">${nset}/${fs.length} tranchés</span>
      ${nset ? `<button class="small" onclick="opened['review-all-${esc(v)}']=${all ? 0 : 1};render()">${all ? "masquer les tranchés" : nset > 1 ? `voir aussi les ${nset} tranchés` : "voir aussi le tranché"}</button>` : ""}</h2>
      ${groups || `<div class="empty">${fs.length ? "Tout est tranché." : "Aucun constat."}</div>`}</section>`;
  const extra = [(r.checked || []).length && `<details class="small grill-src" data-open="rv-ok-${esc(v)}" ${opened["rv-ok-" + v] ? "open" : ""}><summary class="muted">Vérifié et correct (${r.checked.length})</summary>${list(r.checked)}</details>`,
    (r.metrics || []).length && `<details class="small grill-src" data-open="rv-m-${esc(v)}" ${opened["rv-m-" + v] ? "open" : ""}><summary class="muted">Mesures (${r.metrics.length})</summary>${list(r.metrics)}</details>`,
    (r.sources || []).length && `<details class="small grill-src" data-open="rv-src-${esc(v)}" ${opened["rv-src-" + v] ? "open" : ""}><summary class="muted">Sources lues (${r.sources.length})</summary><div class="links">${r.sources.map(grillSource).join("")}</div></details>`]
    .filter(Boolean).join("");
  return `${lot ? deliveredTable(rel) : ""}<div class="grillpage"><div>${head}${overview}${findings}${extra}</div>${reviewConv(v)}</div>`;
}
// « Ce que le lot a livré »: the audit's `delivered` (operating/prompts/release-reviewer.md
// « Lot auto »), one row per merged PR: what changed, the effect it announced, the
// effect re-measured on the lot head against main, verified or not (inside the noise: not).
function deliveredTable(rel) {
  const r = (rel.review || {}).doc || {}, dl = (Array.isArray(r.delivered) ? r.delivered : []).filter(x => x && typeof x === "object");
  if (!dl.length) return "";
  const ok = dl.filter(x => x.verified === true).length, seen = new Set(dl.map(x => +x.pr));
  const late = rel.prs.filter(p => p.state === "MERGED" && !seen.has(p.number)).map(p => p.number);
  const rows = dl.map(x => `<tr class="${x.verified === true ? "" : "unv"}"><td>${ghRef(x.pr)}</td>
      <td>${esc(x.routine || "")}${x.target ? `<div class="small muted">${esc(x.target)}</div>` : ""}</td>
      <td class="w f">${linkify(x.what || "", S.repo)}</td><td class="f" data-l="annoncé">${linkify(x.claimed || "", S.repo)}</td>
      <td class="f" data-l="mesuré">${linkify(x.measured || "", S.repo)}</td>
      <td>${x.verified === true ? `<span class="chip ok">✓ vérifié</span>` : `<span class="chip warn">non vérifié</span>`}</td></tr>`).join("");
  return `<section class="panel grill-sec" style="margin-bottom:16px"><h2 class="sec">Ce que le lot a livré <span class="chip ${ok === dl.length ? "ok" : "warn"}">${ok}/${dl.length} effets vérifiés</span></h2>
    <p class="small muted">Chaque PR fusionnée sur ${esc(rel.branch)}, l'effet qu'elle annonce et celui que l'audit a re-mesuré sur la tête du lot contre main, répétitions comprises : un écart dans le bruit reste non vérifié.${late.length ? ` ${late.length} PR fusionnée${late.length > 1 ? "s" : ""} sans ligne ici (fusionnée${late.length > 1 ? "s" : ""} depuis cet audit, ou omise${late.length > 1 ? "s" : ""}) : ${late.slice(0, 30).map(ghRef).join(" ")}${late.length > 30 ? " …" : ""}. Une nouvelle passe ${late.length > 1 ? "les" : "la"} lit.` : ""}</p>
    <div class="lotwrap"><table class="list lot"><thead><tr><th>PR</th><th>Routine</th><th>Ce qui a changé</th><th>Effet annoncé</th><th>Effet mesuré</th><th>Vérifié</th></tr></thead>
    <tbody>${rows}</tbody></table></div></section>`;
}
// An auto lot's Routines: one row per run of memory/log/routines.jsonl (bin/console fetch_lots), newest first.
const RUN_STATE = {merged: ["ok", "PR fusionnée"], open: ["run", "PR ouverte"], closed: ["warn", "PR fermée"], none: ["", "sans PR"]};
function runsBody(rel) {
  const runs = rel.runs || [], by = {};
  runs.forEach(x => { by[x.routine] = (by[x.routine] || 0) + 1; });
  const rows = runs.slice().reverse().map(x => { const [c, l] = RUN_STATE[x.state] || ["", x.state];
    return `<tr><td class="nw">${esc(dayhm(x.at))}</td><td>${esc(x.routine)}</td><td class="w f">${linkify(x.target, S.repo)}</td>
      <td data-l="issue">${ghRef(x.issue) || "—"}</td><td data-l="PR">${ghRef(x.pr) || "—"}</td>
      <td><span class="chip ${c}">${esc(l)}</span>${x.note ? `<div class="small muted">${esc(x.note)}</div>` : ""}</td></tr>`; }).join("");
  return `<section class="panel grill-sec"><h2 class="sec">Routines <span class="chip">${runs.length} run${runs.length > 1 ? "s" : ""}</span></h2>
    <p class="small muted">Les concerts auto lancés pour ne pas perdre le quota de la semaine (memory/log/routines.jsonl), le plus récent en premier${runs.length ? " : " + Object.entries(by).map(([k, n]) => `${esc(k)} ${n}`).join(" · ") : ""}.</p>
    ${runs.length ? `<div class="lotwrap"><table class="list lot"><thead><tr><th>Heure</th><th>Routine</th><th>Cible</th><th>Issue</th><th>PR</th><th>État</th></tr></thead><tbody>${rows}</tbody></table></div>`
      : `<div class="empty">Aucun run auto pour ce lot.</div>`}</section>`;
}
function reviewConv(v) {
  return `<section class="panel convo grill-conv">${convPanel("review-" + v, {chatId: "chat-review-" + v, title: "Conversation de la revue",
    placeholder: "Conteste un constat, demande une précision… (Ctrl+Entrée)",
    empty: "Tes choix sur les constats arrivent ici : le maestro ouvre les issues, lance les corrections et te dit où elles en sont."})}</section>`;
}

// ------------------------------------------------------------- cadrage

// The release's scope (department.md *Cadrage*): its milestone's issues by
// priority with their department and PR, grouped by subject (their sujet:*
// label, in the order of each one's first issue, « Sans sujet » last; a
// milestone without any keeps one table), the release's nature, and his
// validation (a `scope:` message, `covers:` the numbers he saw). Product leads
// the cadrage's conversation (scope-<x.y.z>) and moves the issues; Tech, QA and
// Marketing speak in it when Product or he asks them (SCOPE_VOICES).
const PRIO_CLS = {critical: "bad", high: "warn", medium: "acc", low: ""};
function scopeBody(rel) {
  const v = rel.version, P = rel.scope || {}, rows = P.issues || [], a = P.agreed, k = "scope-note-" + v;
  // « Présente-moi ce cadrage »: off while the conversation waits on a reply (a message not yet handled, a turn running) and on an empty milestone.
  const cid = curConv("scope-" + v), kp = "scope-present-" + v, ti = threadInfo(cid);
  const replying = busy[kp] || busy["th-" + cid] || (ti && ti.running) || threadMsgs(cid).some(m => m.inbound && !m.handled);
  const nature = NATURES[P.nature] ? `${NATURES[P.nature][0].toLowerCase()} : ${NATURES[P.nature][1]}` : "";
  const dept = id => { const d = deptOf(id); return `<span class="chip">${d ? emblem(d.id) : ""}${esc(d ? d.name : id)}</span>`; };
  const row = i => `<tr>
      <td style="white-space:nowrap">${ghRef(i.number)}</td>
      <td class="small">${esc(i.title)}${i.state !== "OPEN" ? ` <span class="chip ok">fermée</span>` : ""}${i.sujets ? ` <span class="chip warn" title="${esc(i.sujets.join(" · "))}">deux sujets</span>` : ""} ${demoChip(i.number)}</td>
      <td>${i.priority ? `<span class="chip ${PRIO_CLS[i.priority] || ""}">${esc(i.priority)}</span>` : `<span class="chip warn" title="pas de priority:*">sans priorité</span>`}</td>
      <td>${i.depts.length ? i.depts.map(dept).join(" ") : `<span class="chip warn">sans département</span>`}${i.depts.length > 1 ? ` <span class="chip bad">double</span>` : ""}</td>
      <td class="small muted">${esc(i.type || "")}</td>
      <td>${i.pr === "merged" ? `<span class="chip ok">PR intégrée</span>` : i.pr === "open" ? `<span class="chip run">PR en cours</span>` : `<span class="chip">à construire</span>`}</td></tr>`;
  const groups = [];
  rows.forEach(i => { let g = groups.find(x => x.name === i.sujet); if (!g) groups.push(g = {name: i.sujet, rows: []}); g.rows.push(i); });
  groups.sort((x, y) => (x.name === "") - (y.name === ""));
  const block = g => `<h3 class="gq-theme" style="flex-wrap:wrap;align-items:baseline">${esc(g.name || "Sans sujet")} <span class="chip">${g.rows.length} issue${g.rows.length > 1 ? "s" : ""}</span>
      <span class="small muted">${g.rows.filter(i => i.state !== "OPEN").length} fermées · ${g.rows.filter(i => i.pr === "merged").length} PR intégrées</span></h3>
    <table class="list">${g.rows.map(row).join("")}</table>`;
  const table = !rows.length ? `<div class="empty">Le milestone ${esc(v)} n'a pas encore d'issue : propose-en dans la conversation, Product les y range.</div>`
    : groups.some(g => g.name) ? groups.map(block).join("") : `<table class="list">${rows.map(row).join("")}</table>`;
  // What moved since his validation: + #N / − #N titled (always there), and on his click a summary by the
  // default model (/api/scope/summary), « périmé » once the moved numbers differ from the ones it covers.
  // Entries are shown for information; only `recheck` (an exit) asks him to validate again.
  const M = P.moved || [], R = P.recheck || [], C = P.change_summary, ks = "scope-sum-" + v;
  const fresh = !!(C && C.text && !C.busy && JSON.stringify(C.moved) === JSON.stringify(M));
  const moves = [...(P.added || []).map(i => `<li>+ ${ghRef(i.number)} ${esc(i.title)}</li>`),
    ...(P.removed || []).map(i => `<li>− ${ghRef(i.number)} ${esc(i.title || "(titre inconnu)")} <span class="muted">${i.milestone ? `→ milestone ${esc(i.milestone)}` : "· dans aucune autre release ouverte"}</span></li>`)].join("");
  const sum = C && C.text && !C.busy ? `<div style="margin:.3rem 0 0">${fresh ? "" : `<span class="chip warn" title="écrit pour ${(C.moved || []).map(n => "#" + n).join(" ")}">périmé</span> `}${linkify(C.text, S.repo)} <span class="muted">· ${dayhm(C.at)}</span></div>` : "";
  const since = a && M.length ? `<div style="flex-basis:100%">Depuis ta validation du ${esc(t(a.at).toLocaleString("fr-FR", {day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "Europe/Paris"}))} (${a.covers.length} issues${a.handled ? "" : ", en attente de Product"}) :
      <ul style="margin:.3rem 0;padding-left:.4rem;list-style:none">${moves}</ul>
      <div><button class="small" ${busy[ks] || (C && C.busy) ? "disabled" : ""} onclick="send('${esc(ks)}','/api/scope/summary',{version:'${esc(v)}'})">${C && C.busy ? "Résumé en cours…" : C && C.text ? (fresh ? "Refaire le résumé" : "Refaire le résumé (périmé)") : "Résumer les changements"}</button>${C && C.error && !C.busy ? ` <span class="chip bad">Le résumé a échoué : ${esc(C.error)}</span>` : ""}</div>
      ${sum}${R.length ? `<div style="margin:.3rem 0 0">Valide à nouveau quand il te convient.</div>` : ""}</div>` : "";
  const status = a ? `<div class="banner small ${R.length ? "warn" : M.length ? "" : "ok"}" style="margin:.6rem 0 0">${since || `Périmètre validé ${dayhm(a.at)} (${a.covers.length} issues)${a.handled ? "" : " · en attente de Product"}.`}</div>` : "";
  const head = `<section class="panel grill-head">
      <h2 class="sec" style="font-size:18px">Cadrage et priorisation ${nature ? `<span class="chip">${esc(P.nature)}</span>` : ""}</h2>
      ${nature ? `<div class="small muted">Release ${esc(nature)}.</div>` : ""}
      <p class="small">Ce que la release contient et dans quel ordre, avant son grill : tu en discutes avec Product (priorités générales, issues à ajouter ou à sortir, ordre), qui demande leur avis à Tech, QA et Marketing dans la conversation et range le milestone. Tu peux t'adresser à chacun directement. Tu valides le périmètre quand il te convient ; rien n'est construit avant.</p>
      ${status}
      <div style="margin-top:.6rem">${newIssueBtn(v)}</div>
      ${choice.newissue && choice.newissue.at === v ? newIssue(v) : ""}
      <div class="form"><textarea data-draft="${esc(k)}" placeholder="Note avec ta validation (facultatif) : « #1922 peut glisser à la suivante si ça coince »…"></textarea>
        <div><button class="primary small" ${busy[k] || !rows.length ? "disabled" : ""} onclick="agreeScope('${esc(v)}','${fresh ? esc(C.at) : ""}')">${a ? "Valider à nouveau ce périmètre" : "Valider ce périmètre"}</button>
        <button class="small" ${replying || !rows.length ? "disabled" : ""} onclick="presentScope('${esc(v)}')">Présente-moi ce cadrage</button></div></div>
    </section>
    <section class="panel grill-sec"><h2 class="sec">Issues du milestone <span class="chip">${rows.length}</span></h2>${table}</section>`;
  return `<div class="grillpage"><div>${head}</div><section class="panel convo grill-conv">${convPanel("scope-" + v, {chatId: "chat-scope-" + v, title: "Conversation du cadrage",
    placeholder: "Priorités, issues à ajouter ou sortir, ordre… « @tech … » pour t'adresser à Tech (Ctrl+Entrée)",
    empty: "Dis à Product ce que doit porter cette release : il propose un périmètre, demande leur avis à Tech, QA et Marketing, range le milestone et te répond ici."})}</section></div>`;
}
function agreeScope(v, summaryAt) {
  const k = "scope-note-" + v;
  send(k, "/api/scope/agree", {version: v, note: drafts[k] || "", thread: curConv("scope-" + v), summary_at: summaryAt || ""}, () => delete drafts[k]);
}
const SCOPE_PRESENT = "Présente-moi ce cadrage, par sujet : pour chacun, ce qu'il porte et pourquoi, ses issues et pour chacune si elle a un shape GRID: PASS ; puis ce que tu as écarté et pourquoi, l'ordre et ses raisons, les risques, ce qui reste à éclaircir.";
// A fixed message to the cadrage's lead (Product), in its current conversation, sent as sendConv does.
function presentScope(v) {
  const subj = "scope-" + v, id = curConv(subj);
  convCur[subj] = id;
  if ((threadInfo(id) || {}).archived) post("/api/conversation", {thread: id, archived: false});
  send("scope-present-" + v, "/api/message", {text: SCOPE_PRESENT, thread: id, to: agentOf(subj), attachments: []});
}

// ------------------------------------------------------------- mise au carré

// What stands between the release and a clean merge into main, read from
// GitHub and the live stack (bin/console straight_view): the branch against
// main, the PR to main (state, Closes #N, notes), labels and milestones. « Mettre
// au carré » asks bin/straighten for a session that fixes them (a chantier).
const CK_ICON = {ok: "✓", info: "·", warn: "!", bad: "✕"};
function straightBody(rel) {
  const v = rel.version, X = rel.straight || {}, d = X.doc, run = straightRun(v), k = "straight-note-" + v;
  const waiting = run || X.requested != null || busy[k];
  const rank = {bad: 0, warn: 1, info: 2, ok: 3};
  const checks = (X.checks || []).slice().sort((a, b) => rank[a.level] - rank[b.level]);
  const state = run ? `<span class="chip run"><span class="dot live"></span>en cours · ${dur(run.started_at)}</span>` : X.requested != null ? requestedChip("demandée")
    : d ? `<span class="chip">dernière passe ${dayhm(d.generated_at)}</span>` : "";
  const rows = checks.map(c => `<div class="ck ${esc(c.level)}"><span class="ic">${CK_ICON[c.level] || "·"}</span><span>${esc(c.label)}${(c.nums || []).length ? ` <span class="small">${c.nums.slice(0, 20).map(ghRef).join(" ")}${c.nums.length > 20 ? " …" : ""}</span>` : ""}${c.detail ? `<div class="small muted">${linkify(c.detail, S.repo)}</div>` : ""}</span></div>`).join("");
  const report = d ? `<section class="panel grill-sec"><h2 class="sec">Dernière mise au carré <span class="small muted">${dayhm(d.generated_at)}${d.head ? ` · <code>${esc(String(d.head).slice(0, 8))}</code>` : ""}</span></h2>
      ${d.summary ? `<p>${linkify(d.summary, S.repo)}</p>` : ""}
      ${(d.done || []).length ? `<div class="small muted">Fait</div><ul>${d.done.map(x => `<li>${linkify(x.what || "", S.repo)}</li>`).join("")}</ul>` : ""}
      ${(d.left || []).length ? `<div class="small muted">Laissé</div><ul>${d.left.map(x => `<li>${linkify(x.why || "", S.repo)} ${x.who ? whoChip(x.who) : ""}</li>`).join("")}</ul>` : ""}</section>` : "";
  const head = `<section class="panel grill-head">
      <h2 class="sec" style="font-size:18px">Mise au carré ${state}</h2>
      <p class="small">Avant ton merge dans main : la branche rebasée sur main, chaque issue et PR étiquetée et au milestone, la PR vers main à jour (notes, <code>Closes #N</code> de chaque issue, sortie du brouillon une fois la revue sans bloquant), la stack sur le dernier commit. Une passe = une session (concert devops, 2 $ au plus) qui corrige ce qu'elle peut et te dit ce qui reste.</p>
      ${X.failed ? `<div class="banner bad small" style="margin:.6rem 0 0">Le lancement a échoué : ${esc(X.failed)}</div>` : ""}
      <div class="form"><textarea data-draft="${esc(k)}" placeholder="Consigne (facultatif) : « ne touche pas à la description de #1965 »…"></textarea>
        <div><button class="primary small" ${waiting ? "disabled" : ""} onclick="askStraighten('${esc(v)}')">${d ? "Nouvelle passe" : "Mettre au carré"}</button>
        <span class="small muted">${X.open ? `${X.open} point${X.open > 1 ? "s" : ""} à reprendre` : "Rien à reprendre"}</span></div></div>
    </section>
    <section class="panel grill-sec"><h2 class="sec">Contrôles <span class="small muted">lus sur GitHub ${dayhm(S.gh_at)}</span></h2><div class="checks">${rows || `<div class="empty">Pas encore lu.</div>`}</div></section>`;
  return `<div class="grillpage"><div>${head}${straightNotes(rel)}${report}</div><section class="panel convo grill-conv">${convPanel("straighten-" + v, {chatId: "chat-straighten-" + v, title: "Conversation de la mise au carré",
    placeholder: "Une question sur un contrôle, une consigne… (Ctrl+Entrée)",
    empty: "Le maestro te répond ici sur ce que la mise au carré a fait ou laissé."})}</section></div>`;
}
function askStraighten(v) {
  const k = "straight-note-" + v;
  send(k, "/api/straighten", {version: v, note: drafts[k] || ""}, () => delete drafts[k]);
}
// The release notes, as the Livraison checks them (rel.ship's notes check: absent, older than N changes, up to
// date), and « Régénérer les notes » (proposal 2026-10-07-d21): a message to the maestro in the conversation
// beside, who opens Marketing's work (L5 § Release gates 4). One request per edit of the notes: notes_requested
// (bin/console straight_view) holds the button until they are edited again.
function straightNotes(rel) {
  const v = rel.version, Sh = rel.ship || {}, N = (Sh.checks || []).find(c => c.id === "notes");
  if (isLot(rel) || !N) return "";
  const k = "straight-notes-" + v, asked = (rel.straight || {}).notes_requested, left = Sh.notes_left || [];
  const level = N.level === "ok" ? "ok" : N.level === "bad" ? "bad" : "warn";
  const commits = left.map(c => `<div class="muted">${c.pr ? ghRef(c.pr) : `<code>${esc(c.sha.slice(0, 8))}</code>`} ${esc(c.subject)}</div>`).join("");
  return `<section class="panel grill-sec"><h2 class="sec">Notes de release ${asked ? `<span class="chip warn">demandée ${esc(hm(asked))}</span>` : ""}</h2>
      <div class="checks"><div class="ck ${level}"><span class="ic">${CK_ICON[level]}</span><span>${esc(N.label)}${N.detail
        ? `<div class="small muted">${linkify(N.detail, S.repo).replace(/`([^`]+)`/g, "<code>$1</code>")}</div>` : ""}${commits ? `<div class="small" style="margin-top:.3rem">${commits}</div>` : ""}</span></div></div>
      ${level === "ok" ? "" : `<div class="form" style="margin-top:.6rem"><textarea data-draft="${esc(k)}" placeholder="Consigne (facultatif) : « réécris tout », « garde la puce sur l'export »…"></textarea>
        <div><button class="small" ${asked || busy[k] ? "disabled" : ""} onclick="askNotes('${esc(v)}')">Régénérer les notes</button>
        <span class="small muted">${asked ? "le maestro a la demande ; le bouton revient à la prochaine édition des notes" : "Marketing les met à jour des seuls changements non couverts, Product valide chaque puce"}</span></div></div>`}</section>`;
}
function askNotes(v) {
  const k = "straight-notes-" + v;
  send(k, "/api/straighten/notes", {version: v, note: drafts[k] || "", thread: curConv("straighten-" + v)}, () => delete drafts[k]);
}

// ------------------------------------------------------------- livraison

// Every make ci of the release or the auto lot, newest first (bin/console release_ci_runs: the
// queue's runs and the ledgers read back from its branch), not only the one the ledger check reads:
// an error or a relaunch shows here without opening the Répétitions tab. LAB_STATUS, labSecs: lab.js.
function shipCiRuns(rel) {
  const runs = rel.ci_runs || [], what = isLot(rel) ? "du lot" : "de la release";
  const cmd = isDeps(rel) ? `bin/verify deps ${esc(rel.month)}` : isAuto(rel) ? `bin/verify auto ${esc(rel.branch.replace(/^auto\//, ""))}` : `bin/verify release ${esc(rel.version)}`;
  if (!runs.length) return `<p class="small muted">Aucun <code>make ci</code> ${what} pour l'instant (<code>${cmd}</code>).</p>`;
  return `<h3 class="small" style="margin:.8rem 0 .3rem">Runs <code>make ci</code> ${what} <span class="muted">· ${runs.length} · détail dans <a href="#lab">les Répétitions</a></span></h3>
    <table class="list">${runs.map(x => { const [l, cls] = LAB_STATUS[x.status] || [x.status, ""];
      const why = (x.failed || []).length ? x.failed.map(c => `<span class="chip bad">${esc(c)}</span>`).join(" ") : x.reason ? `<span class="muted">${esc(x.reason)}</span>` : "";
      return `<tr><td class="small muted" style="white-space:nowrap" title="${esc(x.finished_at || "")}">${dayhm(x.finished_at)}</td>
        <td><code class="small">${esc(String(x.sha || "").slice(0, 8))}</code></td><td><span class="chip ${cls}">${esc(l)}</span></td>
        <td class="small" style="white-space:nowrap" title="durée">${labSecs(x.duration_s)}</td>
        <td class="small muted" style="white-space:nowrap" title="attente en file">${x.wait_s != null ? `attente ${labSecs(x.wait_s)}` : x.source === "ledger" ? "à la main" : ""}</td>
        <td class="small">${why}</td><td class="small"><a href="#lab">Répétitions</a></td></tr>`; }).join("")}</table>`;
}

// « Demander le make ci final » (proposal 2026-10-08-d2), under the runs and in the card's make ci panel: a message
// to the maestro, who queues it once review, mise au carré and the PRs onto the release allow it, else answers what
// blocks in the Mise au carré's conversation. None for a lot, nor on a green run of the head; greyed while
// rel.ci_requested (bin/console ci_requested: his request until a newer run or head, or the queue's run of it).
function ciAsk(rel) {
  const C = ciState(rel), v = rel.version, k = "ci-" + v;
  if (isLot(rel) || C.green) return "";
  return `<div class="form" style="margin-top:.5rem"><div>${C.asked ? `<span class="chip run">make ci demandé ${esc(hm(C.asked))}</span>` : ""}
    <button class="small" ${C.asked || busy[k] ? "disabled" : ""} onclick="askCi('${esc(v)}')">Demander le make ci final</button>
    <span class="small muted">${C.asked ? "le maestro l'a : il le lance par la file ou répond dans la Mise au carré ce qui bloque"
      : "le maestro vérifie revue, mise au carré et PR ouvertes, puis le lance par la file (jusqu'à 2 h)"}</span></div></div>`;
}
function askCi(v) { send("ci-" + v, "/api/ship/ci", {version: v, thread: curConv("straighten-" + v)}); }

// His merge of release/<x.y.z> into main (a squash, L5 *Git flow*): every
// condition bin/console ship_view checks (the earlier steps, the PR to main, the
// ledger line on a green `make ci`, the release notes), and the merge button,
// live only when all are green (the server checks again). Merged, the release
// leaves the board for Releases › Archives on its own and bin/postmortem writes
// how it went.
function shipBody(rel) {
  const v = rel.version, tm = rel.to_main, Sh = rel.ship || {}, k = "merge-" + v;
  const stack = (S.stacks || []).find(s => s.branch === rel.branch);
  const txt = s => linkify(s, S.repo).replace(/`([^`]+)`/g, "<code>$1</code>");
  const left = Sh.notes_left || [];
  const ack = left.length ? `<div class="small" style="margin-top:.3rem">
      ${left.map(c => `<div class="muted">${c.pr ? ghRef(c.pr) : `<code>${esc(c.sha.slice(0, 8))}</code>`} ${esc(c.subject)}</div>`).join("")}
      <button class="small" style="margin-top:.3rem" ${busy["notes-" + v] ? "disabled" : ""} onclick="notesOk('${esc(v)}')">Les notes couvrent ${left.length > 1 ? "ces changements" : "ce changement"}</button></div>` : "";
  const row = c => `<div class="ck ${c.level === "ok" ? "ok" : c.level === "bad" ? "bad" : "warn"}"><span class="ic">${CK_ICON[c.level] || "!"}</span><span>${c.step
      ? `<a href="#" onclick="event.preventDefault();pickStep('${esc(v)}','${esc(c.step)}')">${esc(c.label)}</a>` : txt(c.label)}${c.detail
      ? `<div class="small muted">${txt(c.detail)}</div>` : ""}${c.id === "notes" ? ack : ""}</span></div>`;
  const checks = `<div class="checks">${(Sh.checks || []).map(row).join("")}</div>`;
  const head = tm ? `<p><a class="chip acc" href="${esc(tm.url)}" target="_blank" rel="noopener">PR vers main #${tm.number}</a> ${esc(tm.title)}
      <span class="small muted">${esc((tm.merge_state || "").toLowerCase())} · ${isDeps(rel) ? `remplace ${(rel.dependabot || []).filter(p => p.named).map(p => "#" + p.number).join(" ") || "aucune PR Dependabot citée"}`
        : `fermera ${(tm.closes || []).length}/${rel.issues.filter(i => i.state === "OPEN").length} issues`} · tête <code>${esc((rel.head || "").slice(0, 8))}</code></span></p>`
    : isDeps(rel) ? `<div class="banner warn small">Pas encore de PR vers main : bin/build --deps ${esc(rel.month)} l'ouvre (label deps) une fois le lot vert, son make ci complet dans le corps.</div>`
    : isLot(rel) ? `<div class="banner warn small">Pas encore de PR vers main : le maestro l'ouvre ${rel.closed ? "dès que le lot clos n'a plus de PR ouverte" : `à l'échéance (${esc(frDay(rel.date))}) ou dès qu'il est clos et n'a plus de PR ouverte`}, le lot rebasé sur main, avec chaque PR et chaque test supprimé ou skippé.</div>`
    : `<div class="banner warn small">Pas encore de PR vers main : la mise au carré la crée en brouillon.</div>`;
  const open = (Sh.checks || []).filter(c => c.level !== "ok").length;
  const cap = isAuto(rel) ? `<div class="form" style="margin:.6rem 0"><div><b class="num" title="PR fusionnées sur ${esc(rel.branch)} / AUTO_LOT_MAX_PRS (guildery.conf) : à ce seuil le tick clôt le lot et les concerts auto suivants partent sur le lot suivant">${rel.prs.filter(p => p.state === "MERGED").length} / ${rel.max_prs} PR</b>
      ${rel.closed ? lotClosedChip(rel) : rel.merged_main ? "" : `<button class="small" ${busy["lot-close-" + v] ? "disabled" : ""} onclick="closeLot('${esc(v)}')">Clore ce lot et en ouvrir un nouveau</button>`}</div>
      <div class="small">${rel.direction ? `Direction : <b>${esc(rel.direction)}</b> · ses objectifs : ${(rel.routines || []).map(id => `<code>${esc(id)}</code>`).join(" ") || "aucun"}`
        : "Lot par défaut : les objectifs actifs qu'aucun lot dirigé ouvert ne tient"}</div></div>` : "";
  return `<section class="panel grill-sec"><h2 class="sec">Livraison</h2>${head}${cap}${checks}${shipCiRuns(rel)}${ciAsk(rel)}
      ${stack && S.portal ? `<p class="small">Dernier essai sur la stack live (${esc(stack.status)} · ${esc(stack.deployed || "")}) : <a href="${esc(S.portal)}" target="_blank">tester →</a></p>` : ""}
      <div class="form" style="margin-top:.6rem"><div><button class="primary small" ${Sh.ready && tm && !busy[k] ? "" : "disabled"} onclick="mergeRelease('${esc(v)}')">${busy[k] ? "Merge…" : `Merger ${esc(rel.branch)} dans main`}</button>
        <span class="small muted">${Sh.ready ? "squash, un commit dans main" : `${open} point${open > 1 ? "s" : ""} encore ouvert${open > 1 ? "s" : ""} ci-dessus`}</span></div></div>
      <div class="banner small" style="margin-top:.6rem">${isLot(rel) ? "Une fois mergé, le lot passe de lui-même dans Releases › Archives (sans post-mortem)." : "Une fois mergée, elle passe d'elle-même dans Releases › Archives et son post-mortem s'écrit."}</div></section>`;
}

// ------------------------------------------------------------- archives

// The releases merged into main, archived at the merge (bin/console archive →
// bridge/archives/<x.y.z>.release.json, the release as the board last showed
// it) and the post-mortem of each (bin/postmortem → <x.y.z>.json), newest
// first. #releases/archives/<x.y.z> opens one.
const PM_VERDICT = {smooth: ["ok", "sans accroc"], bumpy: ["warn", "avec des détours"], rough: ["bad", "difficile"]};
const postmortemRun = v => (S.running || []).find(s => s.role === "postmortem-" + v);
let archScrolled = "";
function renderArchives(arg) {
  const A = S.archives || [];
  if (arg && archScrolled !== arg) {
    archScrolled = arg; opened["arch-" + arg] = true;
    setTimeout(() => { const el = document.getElementById("arch-" + arg); el && el.scrollIntoView({block: "start"}); });
  }
  if (!A.length) return `<div class="empty">Aucune release archivée. Une release mergée dans main passe ici d'elle-même et son post-mortem s'écrit.</div>`;
  return `<p class="small muted" style="margin:0 0 12px">Les releases mergées dans main, archivées au merge, chacune avec son post-mortem. La plus récente en premier.</p>`
    + relRail("arch", A.map(a => { const [vc, vl] = a.postmortem ? PM_VERDICT[a.postmortem.verdict] || ["", a.postmortem.verdict || ""] : ["", ""];
        return isLot(a) ? [a.version, lotChip(a), relLabel(a)] : [a.version, vl ? `<span class="chip ${vc}">${esc(vl)}</span>` : ""]; }))
    + `<div class="rellist">${A.map((a, i) => archiveCard(a, i === 0)).join("")}</div>`;
}
// A release's gates after its merge (bin/console refresh_gates, every 10 min while one is open):
// each one's time and the gap from the one before; the first open one says when it was last
// read, a warning 24 h after the merge. A release archived before the gates were followed has no
// `live` (gates_backfilled: a read time would not be when the page changed). A click on the open
// gate, or on that untracked `live`, checks now (POST /api/gates/check); for the latter, live_seen
// says whether the page showed it at that click, never when it went live.
const GATES = [["merged", "mergée"], ["packages", "paquets"], ["published", "publiée"], ["live", "en ligne"]];
const ddhm = iso => { const d = t(iso); return d ? d.toLocaleString("fr-FR", {day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit", timeZone: "Europe/Paris"}) : ""; };
function archGates(a) {
  const g = a.gates;
  if (!g) return "";
  let prev = "", open = false;
  const late = Date.now() - t(g.merged) > 864e5, v = a.version, run = busy["gates-" + v];
  const check = (cls, title, l, txt) => `<button type="button" class="chip ${cls}" ${run ? "disabled" : ""} title="${esc(title)} · clic : vérifier maintenant"
    onclick="event.preventDefault();checkGates('${esc(v)}')">${l} : ${run ? "vérification…" : txt}</button>`;
  return `<span class="gates small">${GATES.map(([k, l]) => {
    if (g[k]) { const s = `<span class="chip ok" title="${esc(g[k])}">${l} ${dayhm(g[k])}${prev ? ` · ${dur(prev, g[k])}` : ""}</span>`; prev = g[k]; return s; }
    if (k === "live" && a.gates_backfilled) { const s = a.live_seen;
      if (s && s.seen) return `<span class="chip ok" title="constatée au clic, l'heure de mise en ligne n'est pas connue">${l} : constatée le ${ddhm(s.at)}</span>`;
      return s ? check("warn", "la page des notes ne la montrait pas à ce clic", l, `absente de la page à ${hm(s.at)}`)
        : check("", "archivée avant le suivi des portes : l'heure de mise en ligne ne peut plus être lue", l, "non suivie"); }
    if (open) return `<span class="chip next">${l}</span>`;
    open = true;
    return check(late ? "warn" : "acc", late ? "plus de 24 h après le merge : la release attend à cette porte" : "vérifiée toutes les 10 min",
      l, a.gates_checked ? `vérifié à ${hm(a.gates_checked)}` : "pas encore vérifié");
  }).join(" → ")}</span>`;
}
function checkGates(v) { send("gates-" + v, "/api/gates/check", {version: v}); }
function archiveCard(a, first) {
  const v = a.version, pm = a.postmortem, M = a.merged_main || {}, ss = a.sessions || {}, key = "arch-" + v, nk = "pm-note-" + v, lot = isLot(a);
  const run = postmortemRun(v), waiting = run || a.requested != null || busy[nk];
  const prs = a.prs || [], iss = a.issues || [], merged = prs.filter(p => p.state === "MERGED").length, closed = iss.filter(i => i.state !== "OPEN").length;
  const [vc, vl] = pm ? PM_VERDICT[pm.verdict] || ["", pm.verdict || ""] : ["", ""];
  const state = isDeps(a) ? `<span class="chip vio" title="lot deps : pas de post-mortem">lot deps</span>`
    : lot ? `<span class="chip vio" title="lot auto : pas de post-mortem">lot auto</span>`
    : run ? `<span class="chip run"><span class="dot live"></span>post-mortem en cours · ${dur(run.started_at)}</span>`
    : a.requested != null ? requestedChip("post-mortem demandé")
    : pm ? `<span class="chip ${vc}">${esc(vl)}</span>` : a.failed ? `<span class="chip bad">post-mortem en échec</span>` : `<span class="chip">pas de post-mortem</span>`;
  const list = xs => (xs || []).length ? `<ul>${xs.map(x => `<li>${linkify(x, S.repo)}</li>`).join("")}</ul>` : "";
  const owner = o => o === "director" ? "Directeur" : ((S.roster || []).find(d => d.id === o) || {}).name || o;
  const why = x => `<li>${x.ref ? ghRef(x.ref) + " " : ""}${linkify(x.why || x.title || "", S.repo)}</li>`;
  const arr = x => Array.isArray(x) ? x : [], decided = arr(pm && pm.decisions).filter(g => g && typeof g === "object");
  const decision = (x, k) => `<details class="small" data-open="${esc(k)}" ${opened[k] ? "open" : ""}><summary>${linkify(x.decision || "", S.repo)}</summary>
      ${x.answer ? `<div><span class="muted">Ta réponse :</span> ${linkify(x.answer, S.repo)}</div>` : ""}
      <div class="muted">${[x.from && esc(x.from), x.at && esc(x.at), ...arr(x.refs).map(ghRef)].filter(Boolean).join(" · ")}</div></details>`;
  const facts = `<section><div class="small">
      ${M.url ? `<a class="chip ok" href="${esc(M.url)}" target="_blank" rel="noopener">mergée dans main #${esc(M.number)}</a>` : ""}
      ${a.milestone ? `<a class="chip" href="${esc(a.milestone.url)}" target="_blank" rel="noopener">milestone ${esc(a.milestone.title)}</a>` : ""}
      <span class="chip" title="${esc(Object.entries(ss.by_kind || {}).map(([k, x]) => `${k} : ${x.count} · ${usd(x.cost_usd)}`).join("\n"))}">${ss.count || 0} session${ss.count > 1 ? "s" : ""} enregistrée${ss.count > 1 ? "s" : ""} · ${usd(ss.cost_usd || 0)}</span>
      ${isAuto(a) ? `<span class="chip">${(a.runs || []).length} run${(a.runs || []).length > 1 ? "s" : ""} auto</span>` : ""}${relDemos(a)}${talk("release-" + v, "governor", "Release " + v)}</div>
      ${(a.withdrawn || []).length ? `<div class="small" style="margin-top:.4rem"><b>Retraits :</b><ul>${a.withdrawn.map(x => `<li>${linkify(x, S.repo).replace(/`([^`]+)`/g, "<code>$1</code>")}</li>`).join("")}</ul></div>` : ""}
      ${a.priority ? `<p class="small"><b>Priorité :</b> ${esc(a.priority)}</p>` : ""}
      ${a.summary ? `<div class="relsum"><p>${esc(a.summary)}</p><div class="small muted">Ce que ça a changé pour l'utilisateur</div></div>` : ""}
      ${a.note ? `<p class="small muted">Ta note à l'archivage : ${esc(a.note)}</p>` : ""}</section>`;
  const report = !pm ? "" : `<section><h2 class="sec">Post-mortem <span class="chip ${vc}">${esc(vl)}</span><span class="small muted">${dayhm(pm.generated_at)}</span></h2>
      ${pm.summary ? `<p>${linkify(pm.summary, S.repo)}</p>` : ""}</section>
    ${decided.length ? `<section><h2 class="sec">Décisions</h2>${decided.map((g, i) => `<div class="pm-item"><b>${esc(g.theme || "")}</b>
        ${g.summary ? `<p>${linkify(g.summary, S.repo)}</p>` : ""}
        ${arr(g.items).map((x, j) => decision(x || {}, `pm-d-${v}-${i}-${j}`)).join("")}</div>`).join("")}</section>` : ""}
    ${pm.delivery ? `<section><h2 class="sec">Livré</h2><p class="small">${esc(pm.delivery.shipped ?? "?")} livrés sur ${esc(pm.delivery.planned ?? "?")} prévus</p>
      ${(pm.delivery.out || []).length ? `<div class="small muted">Sortis de la release</div><ul>${pm.delivery.out.map(why).join("")}</ul>` : ""}
      ${(pm.delivery.unplanned || []).length ? `<div class="small muted">Entrés sans être prévus</div><ul>${pm.delivery.unplanned.map(why).join("")}</ul>` : ""}</section>` : ""}
    ${(pm.went_well || []).length ? `<section><h2 class="sec">Ce qui a bien marché</h2>${list(pm.went_well)}</section>` : ""}
    ${(pm.went_wrong || []).length ? `<section><h2 class="sec">Ce qui a coincé</h2>${pm.went_wrong.map(x => `<div class="pm-item bad"><b>${linkify(x.what || "", S.repo)}</b>
        ${x.impact ? `<div><span class="muted">Coût :</span> ${linkify(x.impact, S.repo)}</div>` : ""}
        ${x.cause ? `<div><span class="muted">Cause :</span> ${linkify(x.cause, S.repo)}</div>` : ""}
        ${(x.evidence || []).length ? `<div class="small muted">${x.evidence.map(e => linkify(e, S.repo)).join(" · ")}</div>` : ""}</div>`).join("")}</section>` : ""}
    ${(pm.lessons || []).length ? `<section><h2 class="sec">Leçons</h2>${pm.lessons.map(l => `<div class="pm-item ok"><b>${esc(l.id || "")}</b> ${linkify(l.lesson || "", S.repo)}
        ${l.action ? `<div><span class="muted">À changer :</span> ${linkify(l.action, S.repo)}</div>` : ""}
        <div class="small muted">${l.owner ? `<span class="chip">${esc(owner(l.owner))}</span> ` : ""}${l.kind ? esc(l.kind) : ""}${l.target ? ` · <code>${esc(l.target)}</code>` : ""}</div></div>`).join("")}</section>` : ""}
    ${(pm.follow_ups || []).length ? `<section><h2 class="sec">Reste à faire</h2><ul>${pm.follow_ups.map(why).join("")}</ul></section>` : ""}
    ${[(pm.timeline || []).length && `<details class="small grill-src" data-open="pm-tl-${esc(v)}" ${opened["pm-tl-" + v] ? "open" : ""}><summary class="muted">Chronologie (${pm.timeline.length})</summary><ol>${pm.timeline.map(e => `<li><b>${esc(e.at || "")}</b> ${linkify(e.event || "", S.repo)}</li>`).join("")}</ol></details>`,
      (pm.numbers || []).length && `<details class="small grill-src" data-open="pm-n-${esc(v)}" ${opened["pm-n-" + v] ? "open" : ""}><summary class="muted">Chiffres (${pm.numbers.length})</summary>${list(pm.numbers)}</details>`,
      (pm.gaps || []).length && `<details class="small grill-src" data-open="pm-g-${esc(v)}" ${opened["pm-g-" + v] ? "open" : ""}><summary class="muted">Pas vérifié (${pm.gaps.length})</summary>${list(pm.gaps)}</details>`,
      (pm.sources || []).length && `<details class="small grill-src" data-open="pm-s-${esc(v)}" ${opened["pm-s-" + v] ? "open" : ""}><summary class="muted">Sources lues (${pm.sources.length})</summary><div class="links">${pm.sources.map(grillSource).join("")}</div></details>`]
      .filter(Boolean).join("")}`;
  const ask = `<section>${a.failed ? `<div class="banner bad small">Le lancement du post-mortem a échoué : ${esc(a.failed)}</div>` : ""}
      ${!pm && !waiting && !a.failed ? `<div class="banner small">Pas encore de post-mortem.</div>` : ""}
      <div class="form"><textarea data-draft="${esc(nk)}" placeholder="${pm ? "Pourquoi le réécrire, sur quoi insister (facultatif)…" : "Sur quoi insister (facultatif)…"}"></textarea>
      <div><button class="small ${pm ? "" : "primary"}" ${waiting ? "disabled" : ""} onclick="askPostmortem('${esc(v)}')">${pm ? "Réécrire le post-mortem" : "Lancer le post-mortem"}</button></div></div></section>`;
  const prList = prs.length ? `<details class="small grill-src" data-open="pm-pr-${esc(v)}" ${opened["pm-pr-" + v] ? "open" : ""}><summary class="muted">PRs (${merged}/${prs.length} intégrées) · issues (${closed}/${iss.length} fermées)</summary>
      <ul>${prs.map(p => `<li><a href="${esc(p.url)}" target="_blank" rel="noopener">#${esc(p.number)}</a> ${esc(p.title)}${p.state !== "MERGED" ? ` <span class="chip warn">${esc(String(p.state).toLowerCase())}</span>` : ""}</li>`).join("")}</ul></details>` : "";
  return `<details class="panel archive" id="arch-${esc(v)}" data-open="${esc(key)}" ${opened[key] ?? first ? "open" : ""}>
    <summary><h2><span class="caret">${ico("chev")}</span>${esc(relLabel(a))}</h2>${state}
      <span class="small muted">mergée ${dayhm(M.merged)} · ${merged} PRs · ${closed}/${iss.length} issues fermées · archivée ${dayhm(a.archived_at)}</span>${lot ? "" : archGates(a)}</summary>
    <div class="arch-body">${facts}${report}${prList}${lot ? "" : ask}</div></details>`;
}
function askPostmortem(v) {
  const k = "pm-note-" + v;
  send(k, "/api/postmortem", {version: v, note: drafts[k] || ""}, () => delete drafts[k]);
}
function notesOk(v) { send("notes-" + v, "/api/ship/notes-ok", {version: v}); }
function mergeRelease(v) {
  const rel = (S.releases || []).find(r => r.version === v);
  if (!rel || !rel.to_main || !confirm(`Merger ${rel.branch} dans main (#${rel.to_main.number}, squash, tête ${String(rel.head).slice(0, 8)}) ?`)) return;
  send("merge-" + v, "/api/ship/merge", {version: v, head: rel.head});
}
// « Clore ce lot et en ouvrir un nouveau » (POST /api/lots/close): its marker, by him; the next auto chantier
// goes to the next lot of the week, its PRs in flight finish here, the maestro opens its PR to main once none is open.
function closeLot(v) {
  const rel = (S.releases || []).find(r => r.version === v);
  if (!rel || !confirm(`Clore ${rel.branch} ? Plus aucun concert auto n'y part (le suivant ouvre un nouveau lot) ; ses PR ouvertes y finissent, puis le maestro ouvre sa PR vers main.`)) return;
  send("lot-close-" + v, "/api/lots/close", {version: v});
}
const STEP_BODY = {scope: scopeBody, grill: grillBody, runs: runsBody, review: reviewBody, straight: straightBody, ship: shipBody};

// ------------------------------------------------------------- decisions

// The card the Director's reader wrote for this ask (bin/brief), or the raw ask
// while it is being read. Option letters are the ask's own: a click answers it.
function briefState(a) {
  const reading = (S.running || []).some(s => s.role === "brief-" + a.key);
  if (a.redo) return `<span class="chip">${reading ? "relecture en cours" : "relecture demandée"}</span>`;
  if (!a.brief) return `<span class="chip">${reading ? "en relecture" : "pas encore relue"}</span>`;
  const b = a.brief, secs = Math.max(15, Math.round((b.words || 0) / 3.3 / 5) * 5);
  if (b.verdict === "bounced") return `<span class="chip warn" title="${esc(b.missing || "")}">contexte incomplet · renvoyée au maestro</span>`;
  return `<span class="chip ok" title="${esc(b.reader_note || "")}">relue · ~${secs} s de lecture</span>`;
}
function askCard(a) {
  const key = "ask" + a.key, sel = choice[key], b = a.brief;
  const title = b?.title || a.question || a.raw;
  if (a.reply && !sel) {
    return `<div class="ask clickable" ${cardClick({id: "ask-" + a.key, to: "governor", title: "Ask du " + a.date})}>
      <div class="small muted">${esc(a.date)} ${talk("ask-" + a.key, "governor", "Ask du " + a.date)}</div><div class="q">${linkify(title, S.repo)}</div>
      <div class="sent">→ réponse envoyée ${dayhm(a.reply.at)} ${a.reply.handled ? "· transmise, le maestro va cocher l'ask" : "· en attente du maestro"}
      <button class="small" onclick="choice['${key}']='other';render()">répondre à nouveau</button></div></div>`;
  }
  const pick = k => `onclick="choice['${key}']=${sel === k ? "null" : `'${k}'`};render()"`;
  const eff = Object.fromEntries((b?.options || []).map(o => [o.key, o]));
  const rec = b?.recommendation?.key;
  // An ask written without "A) … / B) …" still gets buttons: the card's options.
  const raw = a.options.length ? a.options : (b?.options || []).map(o => ({key: o.key, label: o.label}));
  const opts = raw.map(o => {
    const e = eff[o.key];
    return `<button class="${sel === o.key ? "sel" : ""} ${rec === o.key ? "rec" : ""}" ${pick(o.key)}><b>${esc(o.key)}</b>
      <span>${linkify(e?.label || o.label, S.repo)}${rec === o.key ? `<span class="rec-tag">recommandé</span>` : ""}</span>
      ${e?.effect ? `<span class="eff">${linkify(e.effect, S.repo)}</span>` : ""}</button>`;
  }).join("");
  const body = b ? `
    ${b.question && b.question !== b.title ? `<div class="qq">${linkify(b.question, S.repo)}</div>` : ""}
    ${b.context ? `<div class="why">${linkify(b.context, S.repo)}</div>` : ""}
    ${b.why_now ? `<div class="why"><b>Pourquoi maintenant :</b> ${linkify(b.why_now, S.repo)}</div>` : ""}
    ${(b.situation || []).length ? `<ul class="sit">${b.situation.map(x => `<li>${linkify(x, S.repo)}</li>`).join("")}</ul>` : ""}
    ${b.verdict === "bounced" && b.missing ? `<div class="why"><b>Il manque :</b> ${esc(b.missing)}</div>` : ""}`
    : a.context ? `<div class="ctx">${linkify(a.context, S.repo)}</div>` : "";
  const links = (b?.links || []).filter(l => /^https?:\/\//.test(l.url || ""));
  return `<div class="ask clickable" ${cardClick({id: "ask-" + a.key, to: "governor", title: "Ask du " + a.date})}>
    <div class="small muted">${esc(a.date)} · ${ago(a.date + "T12:00:00")} ${briefState(a)} ${talk("ask-" + a.key, "governor", "Ask du " + a.date)}</div>
    <div class="q">${linkify(title, S.repo)}</div>${body}
    <div class="opts ${b ? "stack" : ""}">${opts}</div>
    ${b?.recommendation?.why ? `<div class="recwhy">${b.recommendation.by === "reader" ? "Le lecteur recommande" : "Recommandé"} ${esc(rec || "")} : ${linkify(b.recommendation.why, S.repo)}</div>` : ""}
    ${links.length ? `<div class="links">${links.map(l => `<a href="${esc(l.url)}" target="_blank" rel="noopener">${esc(l.label || l.url)}</a>`).join("")}</div>` : ""}
    <div class="opts">
      <button class="${sel === "other" ? "sel" : ""}" ${pick("other")}>Autre / recadrer</button>
      <button class="${sel === "later" ? "sel" : ""}" ${pick("later")}>Pas maintenant</button>
      ${b && !a.redo ? `<button class="${sel === "unclear" ? "sel" : ""}" ${pick("unclear")} title="Le lecteur refait la carte avec ta remarque">Pas assez clair</button>` : ""}</div>
    ${sel ? `<div class="form"><textarea data-draft="${key}" placeholder="${sel === "other" ? "Ta réponse (requise)" : sel === "unclear" ? "Qu'est-ce qui te manque, ou qu'est-ce qui est de trop ? (requis)" : "Note (facultative)"}"></textarea>
      <div><button class="primary small" ${busy[key] ? "disabled" : ""} onclick="${sel === "unclear" ? "sendUnclear" : "sendAsk"}('${a.key}')">${sel === "unclear" ? "Faire relire" : "Envoyer"}</button>
      <button class="small" onclick="choice['${key}']=null;render()">annuler</button></div></div>` : ""}
    ${b ? `<details class="raw" data-open="raw${key}" ${opened["raw" + key] ? "open" : ""}><summary class="small muted">ask brute du maestro</summary><div>${linkify(a.raw, S.repo)}</div></details>` : ""}</div>`;
}
function sendUnclear(k) {
  const key = "ask" + k;
  if (!(drafts[key] || "").trim()) return alert("Dis au lecteur ce qui te manque.");
  send(key, "/api/brief", {key: k, note: drafts[key]}, () => { delete drafts[key]; choice[key] = null; });
}
function sendAsk(k) {
  const key = "ask" + k;
  // The answer goes into the ask's conversation; the card stays in place and shows it.
  // No drawer at send: a toast « Ouvrir » keeps the governor's reply one click away.
  const subj = "ask-" + k, a = (S.asks.open || []).find(x => x.key === k) || {};
  send(key, "/api/ask", {key: k, choice: choice[key], note: drafts[key] || "", thread: curConv(subj)}, () => {
    delete drafts[key]; choice[key] = null;
    if (!thread || thread.id !== subj)
      toast("Réponse envoyée · le maestro la traite", {label: "Ouvrir", run: () => openThread({id: subj, to: "governor", title: "Ask du " + (a.date || "")})});
  });
}
function renderDecisions() {
  const open = S.asks.open || [];
  const waiting = open.filter(a => !a.reply), sent = open.filter(a => a.reply);
  return subNav("releases") + `<div class="dec">
    <p class="small muted">Chaque ask est relue par le lecteur Director avant d'arriver ici : assez de contexte pour décider, assez court pour être lu en moins de deux minutes. Si une carte ne te suffit pas, « Pas assez clair » la fait refaire avec ta remarque.</p>
    <h2 class="sec">Asks ouvertes (${waiting.length})</h2>
    ${waiting.map(askCard).join("") || `<div class="empty">Rien n'attend ta décision.</div>`}
    ${sent.length ? `<h2 class="sec" style="margin-top:1rem">Répondues, pas encore cochées</h2>${sent.map(askCard).join("")}` : ""}
    <details data-open="closed-asks" ${opened["closed-asks"] ? "open" : ""} style="margin-top:1rem"><summary class="muted">Dernières asks fermées</summary>
      ${(S.asks.closed || []).map(a => `<div class="small" style="padding:.35rem 0;border-bottom:1px solid var(--line)">${convsOf("ask-" + a.key).length ? talk("ask-" + a.key, "governor", "Ask du " + a.date) + " " : ""}${linkify(a.raw, S.repo)}</div>`).join("")}</details>
  </div>`;
}

// ------------------------------------------------------------- conversation

// The governor's main chat: the same conversations as Discord.
const subjectOf = id => id.replace(/-\d{8}-\d{6}$/, "");
function renderChat() {
  const off = S.discord_off.on;
  return subNav("inbox") + `<div class="chatbar">
      <button class="power discord" role="switch" aria-checked="${!off}" onclick="toggleDiscord()"
        title="${off ? "Clique pour rallumer Discord" : "Clique pour couper Discord (la nuit, quand tu pilotes depuis la console)"}"><span class="sw"></span>Discord</button>
      <span class="small ${off ? "" : "muted"}">${off ? "<b>Coupé</b> : les réponses restent ici, rien n'est posté sur Discord. Un message que tu y écris le rallume, <code>DISCORD ON</code> aussi."
        : "Les réponses partent aussi sur Discord. Pour le couper depuis Discord : <code>DISCORD OFF</code>."}</span>
      <span class="spacer"></span>
      <button class="small ${opened["chat-how"] ? "sel" : ""}" aria-expanded="${!!opened["chat-how"]}" onclick="opened['chat-how']=!opened['chat-how'];render()">Comment ça marche</button>
    </div>
    ${opened["chat-how"] ? chatHow(off) : ""}
    <div class="panel convo">${convPanel("dept-governor", {placeholder: "Écris au maestro (Ctrl+Entrée pour envoyer). PAUSE et RESUME passent par le bouton en haut."})}</div>`;
}
// How the main chat works, for the Director to come back to (operating/runtime.md has the details).
function chatHow(off) {
  const flow = (...xs) => `<div class="flow">${xs.map((x, i) => i % 2 ? `<span>${x}</span>` : `<b>${x}</b>`).join("")}</div>`;
  return `<section class="panel how"><h2 class="sec">Comment ça marche</h2>
    ${flow("Toi, sur Discord", "→", "Responder", "→", "bridge/inbox/", "←", "Toi, dans la console")}
    ${flow("Battement", "→", "Tour du maestro", "→", "bridge/outbox/", "→", "Battement", "→", off ? "Console seulement (Discord coupé)" : "Discord + console")}
    <dl>
      <dt>Le responder</dt><dd>Une session Claude Code toujours allumée, avec le plugin Discord (service <code>guildery-responder</code>, tmux <code>guildery</code>). Il ne fait que <b>relayer</b> : il recopie ton message tel quel dans <code>bridge/inbox/</code> et réveille le battement. Il ne répond lui-même qu'à <code>PAUSE</code>, <code>RESUME</code>, <code>DISCORD OFF</code>, <code>DISCORD ON</code> et <code>status</code>. Il ne mène pas les conversations et ne poste jamais les réponses.</dd>
      <dt>La console</dt><dd>Écrit ton message directement dans <code>bridge/inbox/</code>, sans passer par Discord.</dd>
      <dt>Le battement</dt><dd><code>bin/tick</code>, chaque minute ou aussitôt réveillé. Il range chaque message dans sa conversation (<code>/new</code> en ouvre une nouvelle, <code>@tech …</code> va au département), lance un tour, puis publie les réponses.</dd>
      <dt>Un tour</dt><dd><code>bin/converse</code> : une session omp du maestro, reprise à chaque message de la même conversation, donc elle garde le fil. Elle écrit sa réponse dans <code>bridge/outbox/</code>. Ces sessions tournent à côté du responder, une conversation à la fois par agent.</dd>
      <dt>La publication</dt><dd>Le battement poste chaque réponse sur Discord avec le bot (<code>bin/notify</code>), en fil sous ton message, puis la range dans <code>bridge/outbox/sent/</code>. La console lit <code>bridge/</code> : elle montre tout, posté ou non.</dd>
      <dt>Discord coupé</dt><dd>L'interrupteur ci-dessus, ou sur Discord le message <code>DISCORD OFF</code> (fichier <code>operating/DISCORD_OFF</code>). Plus rien n'est posté : les réponses restent dans la console et ne sont pas renvoyées quand tu rallumes. Les annonces des stacks et l'alerte de quota ne vont alors que dans <code>runtime/logs/notify.log</code>. Allumé ou coupé, elles et les réponses arrivent aussi en notification sur les appareils abonnés (Réglages › Marche, <code>bin/push</code>). Pour rallumer : l'interrupteur, <code>DISCORD ON</code> sur Discord, ou n'importe quel message que tu y écris. Le responder répond toujours à PAUSE, RESUME, DISCORD OFF/ON et status.</dd>
      <dt>Privé</dt><dd>Les discussions d'une carte, d'un département ou d'une étape de release (${ico("chat")}) restent toujours dans la console.</dd>
    </dl></section>`;
}

// ------------------------------------------------------------- activity

const EV = {
  "session.start": ["▶", "démarre"], "session.end": ["■", "termine"], "message.director": ["✉", "toi"],
  "message.guildery": ["✉", "Guildery"], "mail.governor": ["✉", "courrier interne"], "handled.director": ["✓", "lu"],
  "handled.guildery": ["✓", "posté"], "handled.governor": ["✓", "traité"],
  "tick.wake": ["⏰", "réveil du maestro"], "tick.hold": ["⏸", "attente quota"], "tick.error": ["⚠", "erreur"],
  "pr.opened": ["⇡", "PR ouverte"], "pr.pushed": ["⇡", "commits poussés"], "pr.reviewed": ["✎", "revue Guildery"],
  "pr.merged": ["⇣", "PR intégrée"], "pr.closed": ["✕", "PR fermée"], "ask.open": ["?", "ask ouverte"],
  "ask.closed": ["✓", "ask fermée"], "pause.on": ["⏸", "pause"], "pause.off": ["▶", "reprise"], "quota.sample": ["%", "quota"],
  "host.sample": ["▦", "machine"], "build.off": ["⏸", "orchestre à l'arrêt"], "build.on": ["▶", "concerts relancés"],
};
function evText(e) {
  switch (e.kind) {
    case "session.start": return `<b>${esc(e.role)}</b> <span class="muted">${esc(e.model)} · ${esc(e.id)}</span>`;
    case "session.end": return `<b>${esc(e.role)}</b> ${esc(e.status)} · ${usd(e.cost_usd)} · ${e.duration_s ? Math.round(e.duration_s / 60) + " min" : ""} <span class="muted">${esc((e.result || "").slice(0, 140))}</span>`;
    case "tick.wake": return `${esc(e.reason)} · ${esc(e.model)}`;
    case "pr.reviewed": return `#${e.pr} → ${esc(e.verdict)}`;
    case "quota.sample": return `semaine ${e.week_pct}% · 5 h ${e.five_hour_pct}%`;
    case "host.sample": return `charge ${String(e.load).replace(".", ",")} / ${e.cores} · swap ${e.swap_pct ?? "?"} % · ${e.workers} concert${e.workers > 1 ? "s" : ""}`;
    default: return linkify(e.title || e.excerpt || e.text || e.detail || e.stack || e.from || e.file || "", S.repo) + (e.pr && !e.title ? ` #${e.pr}` : "");
  }
}
let evFilter = "all";
function renderActivity() {
  const run = S.running || [];
  const groups = {all: () => true, sessions: e => e.kind.startsWith("session"), prs: e => e.kind.startsWith("pr."),
    bridge: e => /^(message|mail|handled|ask)/.test(e.kind), loop: e => /^(tick|pause|build|quota|stack)/.test(e.kind)};
  const evs = (S.events || []).filter(groups[evFilter]).slice().reverse();
  return `<div class="grid2"><div>
    <section class="panel" style="padding:1rem;margin-bottom:16px"><h2 class="sec">En cours (${run.length})</h2>
      ${run.length ? `<table class="list"><tr><th>Rôle</th><th>Modèle</th><th>Depuis</th><th>Dossier</th></tr>${run.map(s =>
        `<tr><td><b>${esc(s.role)}</b><div class="small muted">${esc(s.id.slice(0, 8))}</div></td><td>${esc(s.model)}</td><td>${dur(s.started_at)}</td>
          <td class="small muted">${esc((s.cwd || "").split("/").slice(-1)[0])}</td></tr>`).join("")}</table>` : `<div class="empty">Aucune session en cours.</div>`}</section>
    <section class="panel" style="padding:1rem;margin-bottom:16px"><h2 class="sec">Sessions récentes</h2>
      <table class="list"><tr><th>Rôle</th><th>Statut</th><th class="right">Coût</th><th>Durée</th></tr>${(S.sessions || []).slice(0, 30).map(s => {
        const k = "s" + s.id;
        return `<tr><td><b>${esc(s.role)}</b> <span class="small muted">${esc(s.model)} · ${dayhm(s.started_at)}</span>
          ${s.result ? `<details data-open="${k}" ${opened[k] ? "open" : ""}><summary class="small muted">résultat</summary><div class="md small">${md(s.result)}</div></details>` : ""}</td>
          <td><span class="chip ${s.status === "done" ? "ok" : s.status === "failed" || s.status === "lost" ? "bad" : ""}">${esc(s.status)}</span></td>
          <td class="right">${usd(s.cost_usd)}</td><td class="small">${dur(s.started_at, s.ended_at)}</td></tr>`;
      }).join("")}</table></section>
    <section class="panel" style="padding:1rem"><h2 class="sec">Battement (tick.log)</h2>
      <pre class="tick">${esc((S.tick || []).join("\n"))}</pre></section>
  </div><div>
    <section class="panel" style="padding:1rem"><h2 class="sec">Journal des événements (aujourd'hui et hier)</h2>
      <div class="opts" style="margin:0 0 .6rem">${Object.keys(groups).map(g => `<button class="small ${evFilter === g ? "sel" : ""}" onclick="evFilter='${g}';render()">${{all: "tout", sessions: "sessions", prs: "PRs", bridge: "échanges", loop: "boucle"}[g]}</button>`).join("")}</div>
      ${evs.map(e => `<div class="ev"><span class="muted">${hm(e.ts)}</span><span class="k">${(EV[e.kind] || ["·"])[0]} ${esc((EV[e.kind] || [, e.kind])[1])}</span><span class="d">${evText(e)}</span></div>`).join("") || `<div class="empty">Rien d'enregistré.</div>`}
      <p class="small muted">Écrit par <code>bin/observe</code> à chaque battement et à chaque changement vu par la console. Compacté chaque soir (revue du jour), puis chaque jeudi (rétro et propositions).</p></section>
  </div></div>`;
}

// ------------------------------------------------------------- journal, demos

async function openDoc(path) {
  doc = path; docText = "chargement…"; render();
  const r = await fetch("/api/doc?path=" + encodeURIComponent(path));
  docText = r.ok ? (await r.json()).text : "Introuvable.";
  render();
}
function renderJournal() {
  const ds = S.docs || [];
  if (!doc && ds.length) { const first = ds.find(d => d.kind === "daily") || ds.find(d => d.kind === "journal") || ds[0]; setTimeout(() => openDoc(first.path)); doc = first.path; }
  const sec = (kind, label) => {
    const items = ds.filter(d => d.kind === kind);
    return `<div class="dl-h">${label}</div>` +
      (items.map(d => `<button class="${doc === d.path ? "on" : ""}" onclick="openDoc('${esc(d.path)}')">${esc(d.name)}</button>`).join("") || `<div class="empty">—</div>`);
  };
  return `<div class="docs"><div class="panel doclist" style="padding:.6rem">
      ${sec("committee", "Comités de pilotage")}${sec("weekly", "Rétros hebdomadaires")}${sec("daily", "Revues du soir")}${sec("meeting", "Réunions")}${sec("journal", "Journal du maestro")}</div>
    <article class="panel md" style="padding:1rem 1.3rem;min-width:0">${md(docText)}</article></div>`;
}
// A demo belongs to a ticket by its file name (`pr-<n>-…`, the number may be the
// PR or one of its issues) and to a release through that ticket, else through
// `release-<x.y.z>` in its name. A subfolder (`promo/`) is a collection.
let demoMemo = null;
function demoIndex() {
  if (demoMemo && demoMemo.S === S) return demoMemo.list;
  const prs = {}, byIssue = {}, issues = {};
  (S.releases || []).forEach(rel => {
    rel.prs.forEach(p => { prs[p.number] = [p, rel]; (p.issues || []).forEach(i => byIssue[i] = byIssue[i] || p.number); });
    rel.issues.forEach(i => issues[i.number] = [i, rel]);
  });
  const list = (S.demos || []).map(d => {
    const hit = d.num == null ? null : prs[d.num] || prs[byIssue[d.num]] || null;
    const pr = hit && hit[0], iss = !pr && d.num != null && issues[d.num] ? issues[d.num][0] : null;
    const rel = hit ? hit[1] : iss ? issues[d.num][1] : null;
    const num = pr ? pr.number : d.num;
    return {...d, pr, issue: iss, release: rel ? rel.version : d.release,
      ticket: num != null ? "pr-" + num : d.folder ? "dir-" + d.folder : d.release ? "release-" + d.release : "other",
      nums: pr ? [pr.number, ...(pr.issues || [])] : num != null ? [num] : []};
  });
  // A pair's two halves (bin/console demos(): pair, side) point at each other: same folder, kind and key.
  const half = (d, s) => `${d.folder}|${d.kind}|${d.pair}|${s}`;
  const halves = new Map(list.filter(d => d.side === "avant" || d.side === "apres").map(d => [half(d, d.side), d.path]));
  list.forEach(d => { d.mate = d.side === "avant" || d.side === "apres" ? halves.get(half(d, d.side === "avant" ? "apres" : "avant")) || null : null; });
  demoMemo = {S, list};
  return list;
}
const demosOf = n => demoIndex().filter(d => d.nums.includes(+n));
const demoKinds = {video: "vidéos", image: "captures", md: "notes"};
const demoView = Object.assign({by: "ticket", release: "", kind: "", ticket: ""}, store("demoView") || {});
function setDemoView(k, v) { demoView[k] = v; store("demoView", demoView); render(); }
const verCmp = (a, b) => (b || "").localeCompare(a || "", undefined, {numeric: true});
// A ticket's or a release's media (notes aside), for its chip: they open in the gallery, over the view.
const prMedia = n => demosOf(n).filter(d => d.kind !== "md").map(d => d.path);
const relMedia = v => demoIndex().filter(d => d.release === v && d.kind !== "md").map(d => d.path);
const mediaChip = (k, open, label) => k ? `<button type="button" class="chip acc" title="Voir les démos" onclick="${open}">▶ ${k} ${label || "démo" + (k > 1 ? "s" : "")}</button>` : "";
const demoChip = (n, label) => mediaChip(prMedia(n).length, `openDemos(prMedia(${n}), 'pr-${n}')`, label);
// A PR's demos (proposal 2026-10-22-d1): those whose name carries its number or one of its issues' (d.num, read in the
// name, not demoIndex's attachment to the first PR citing the issue), so every PR of a split issue shows the issue's
// proof, and a sibling PR's own (pr-<other PR>-…) stay off it. Its card's chip, its drawer, its proof status and its
// stage read them, so the four agree.
const prDemos = pr => { const ns = prKeys(pr); return demoIndex().filter(d => ns.includes(d.num)); };
const prDemoMedia = pr => prDemos(pr).filter(d => d.kind !== "md").map(d => d.path);
const prDemoChip = pr => mediaChip(prDemoMedia(pr).length, `openDemos(prDemoMedia(findPR(${pr.number})[0]), 'pr-${pr.number}')`);
// A demo in a list is a thumbnail: a click opens it in the gallery.
const demoThumb = d => d.kind === "video"
  ? `<video src="/files/${esc(d.path)}#t=0.1" muted playsinline preload="metadata"></video><span class="play">▶</span>`
  : `<img src="/files/${esc(d.path)}" alt="${esc(d.name)}" loading="lazy">`;
const demoExpect = t => t ? `<div class="dexpect" title="ce qui doit changer, ce qui ne doit pas bouger">${esc(t)}</div>` : "";
function demoFig(d) {
  return `<figure class="panel" data-key="demo-${esc(d.path)}"><button class="dthumb" data-demo="${esc(d.path)}" onclick="openGallery(this)" title="Ouvrir dans la galerie">${demoThumb(d)}</button>
    <figcaption class="small"><b>${esc(d.name)}</b> <span class="muted">${dayhm(d.mtime)}</span>${demoExpect(d.expect)}</figcaption></figure>`;
}
// A pair (proposal 2026-10-08-d25): Avant | Après in one figure, the expected change below; either half opens both side by side.
function demoPair(a, b) {
  const half = (d, label) => `<button class="dthumb" data-demo="${esc(d.path)}" onclick="openGallery(this)" title="Ouvrir avant/après côte à côte">${demoThumb(d)}<span class="dside ${d.side}">${label}</span></button>`;
  return `<figure class="panel dpair" data-key="demo-${esc(a.path)}"><div class="dpair-row">${half(a, "Avant")}${half(b, "Après")}</div>
    <figcaption class="small"><b>${esc(a.pair)}</b> <span class="muted">${dayhm(b.mtime)}</span>${demoExpect(a.expect || b.expect)}</figcaption></figure>`;
}
const demoDocs = {};
function toggleDemoNote(path, missing = "Introuvable.") {
  const k = "dn-" + path;
  opened[k] = !opened[k];
  if (opened[k] && demoDocs[path] == null) {
    demoDocs[path] = "chargement…";
    fetch("/api/doc?path=" + encodeURIComponent(path)).then(r => r.ok ? r.json() : {text: missing})
      .then(j => { demoDocs[path] = j.text; render(); });
  }
  render();
}
function demoBlock(ds, byName = true) {   // the notes of one ticket (read in place), then its media in file order, a pair at its avant
  const media = ds.filter(d => d.kind !== "md"), notes = ds.filter(d => d.kind === "md");
  if (byName) media.sort((a, b) => a.name.localeCompare(b.name, undefined, {numeric: true}));
  const by = new Map(media.map(d => [d.path, d]));
  const fig = d => !by.has(d.mate) ? demoFig(d) : d.side === "avant" ? demoPair(d, by.get(d.mate)) : "";
  return notes.map(d => `<div class="dnote"><button class="small ${opened["dn-" + d.path] ? "sel" : ""}" onclick="toggleDemoNote('${esc(d.path)}')">📝 ${esc(d.name)}</button>
        <span class="small muted">${dayhm(d.mtime)}</span>
        ${opened["dn-" + d.path] ? `<div class="md small panel">${md(demoDocs[d.path])}</div>` : ""}</div>`).join("")
    + (media.length ? `<div class="demos">${media.map(fig).join("")}</div>` : "");
}
function ticketHead(d) {
  const gh = n => `<a href="https://github.com/${S.repo}/issues/${n}" target="_blank">#${n}</a>`;
  if (d.pr) {
    const p = d.pr;
    return `<a href="${esc(p.url)}" target="_blank">#${p.number}</a> ${esc(p.title)}
      <span class="chip">${esc(stageLabel(prStage(p)[0]))}</span>
      ${(p.issues || []).map(gh).map(a => `<span class="small muted">${a}</span>`).join(" ")}
      ${talk("pr-" + p.number, "governor", "PR #" + p.number)}`;
  }
  if (d.issue) return `${gh(d.issue.number)} ${esc(d.issue.title)} ${talk("issue-" + d.issue.number, "governor", "Issue #" + d.issue.number)}`;
  if (d.ticket.startsWith("pr-")) return `${gh(d.ticket.slice(3))} <span class="small muted">hors des releases ouvertes</span>`;
  if (d.ticket.startsWith("dir-")) return `📁 ${esc(d.folder)}`;
  if (d.ticket.startsWith("release-")) return `Notes de release ${esc(d.release)}`;
  return "Sans ticket";
}
function groupBy(ds, key) {
  const g = new Map();
  ds.forEach(d => { const k = key(d); g.has(k) || g.set(k, []); g.get(k).push(d); });
  return [...g.entries()];
}
function renderDemos(arg) {
  if (arg) {   // #demos/pr-2011 or #demos/release-1.3.10: a link from a ticket or a release
    if (arg.startsWith("release-")) Object.assign(demoView, {release: arg.slice(8), ticket: ""});
    else Object.assign(demoView, {ticket: arg, release: ""});
    store("demoView", demoView);
    history.replaceState(null, "", "#demos"); tab = "demos";
  }
  const all = demoIndex(), v = demoView, q = (drafts["demo-q"] || "").trim().toLowerCase();
  const rels = [...new Set(all.map(d => d.release).filter(Boolean))].sort(verCmp);
  const tk = v.ticket && all.find(d => d.ticket === v.ticket || d.nums.includes(+v.ticket.slice(3)));
  const ds = all.filter(d => (!v.release || (v.release === "none" ? !d.release : d.release === v.release))
    && (!v.kind || d.kind === v.kind)
    && (!v.ticket || d.ticket === v.ticket || d.nums.includes(+v.ticket.slice(3)))
    && (!q || [d.name, d.folder, d.pr && d.pr.title, d.issue && d.issue.title, ...d.nums.map(n => "#" + n)].join(" ").toLowerCase().includes(q)));
  const seg = (k, opts) => `<span class="seg">${opts.map(([val, l]) => `<button class="small ${v[k] === val ? "sel" : ""}" onclick="setDemoView('${k}','${val}')">${l}</button>`).join("")}</span>`;
  const bar = `<div class="dbar panel">
      ${seg("by", [["ticket", "par ticket"], ["release", "par release"], ["date", "par date"]])}
      <select onchange="setDemoView('release', this.value)"><option value="">toutes les releases</option>
        ${rels.map(r => `<option value="${esc(r)}" ${v.release === r ? "selected" : ""}>${esc(r)}</option>`).join("")}
        <option value="none" ${v.release === "none" ? "selected" : ""}>hors release</option></select>
      ${seg("kind", [["", "tout"], ...Object.entries(demoKinds)])}
      <input type="search" data-draft="demo-q" placeholder="chercher : #2011, titre, fichier…" oninput="drafts['demo-q']=this.value;render()">
      ${v.ticket ? `<span class="chip acc">ticket ${tk ? `#${tk.nums[0] || v.ticket.slice(3)}` : esc(v.ticket)} <button class="talk" style="padding:0" onclick="setDemoView('ticket','')" title="retirer ce filtre">✕</button></span>` : ""}
      <span class="spacer"></span><span class="small muted">${ds.length}/${all.length} fichiers</span></div>`;
  if (!ds.length) return subNav("releases") + bar + `<div class="empty">${all.length ? "Aucune démo ne correspond à ces filtres." : "Aucune démo dans bridge/review/."}</div>`;
  const tickets = list => groupBy(list, d => d.ticket).map(([k, g]) =>
    `<div class="dgroup"><h3>${ticketHead(g[0])}<span class="spacer"></span><span class="small muted">${dayhm(g[0].mtime)}</span></h3>${demoBlock(g)}</div>`).join("");
  let body;
  if (v.by === "date") body = demoBlock(ds, false);
  else if (v.by === "release") body = groupBy(ds, d => d.release || "").sort((a, b) => !a[0] - !b[0] || verCmp(a[0], b[0])).map(([r, g]) =>
      `<section class="panel drel"><h2 class="sec">${r ? `Release ${esc(r)} ${(S.releases || []).some(x => x.version === r) ? "" : `<span class="chip">livrée</span>`}` : "Hors release"}
        <span class="small muted">${g.length} fichiers</span></h2>${tickets(g)}</section>`).join("");
  else body = `<section class="panel drel">${tickets(ds)}</section>`;
  return subNav("releases") + bar + `<div class="demoview">${body}</div>`;
}

// ------------------------------------------------------------- demo gallery

// The demos shown around the one clicked (the filtered Démos view, or the
// ticket's in a card's drawer), in their order. ←/→ or the strip switch the
// active pane; « Côte à côte » shows A beside B, « Superposer » wipes B over A
// (two captures: before/after, light/dark). A pair's half opens side by side, A = avant, B = après.
// Items holding pairs (proposal 2026-10-19-d3) go by pair: Sujet then Langue/Thème/Format chips, ←/→ and the
// strip move both panes to the next pair, subject by subject; a file without its other half stays, alone.
let gal = null, galSeen = "";   // gal: {paths, a, b, on: "a"|"b", mode: "one"|"two"|"wipe", full, x, all}
function galOpen(g) {   // on the file's pair when it has one: avant | après side by side, the file's pane active
  gal = {b: null, on: "a", mode: "one", full: false, x: 50, ...g};
  const mate = galMate(gal.a);
  if (mate) Object.assign(gal, mate.side === "avant" ? {a: mate.path, b: gal.a, on: "b"} : {b: mate.path});
  if (mate || galUnits(galItems())) gal.mode = "two";   // a file alone shows in one pane all the same, the pairs after it in two
  render();
}
function openGallery(el) {
  const scope = el.closest(".detail, .demoview") || document;
  galOpen({paths: [...new Set([...scope.querySelectorAll("[data-demo]")].map(e => e.dataset.demo))], a: el.dataset.demo});
}
// From a chip: tab, thread, hash and scroll stay; `all` (pr-N, release-X) is the Démos tab's address for the same set.
function openDemos(paths, all) { galOpen({paths, a: paths[0], all}); }
// bin/console demos()'s variant axes, their values in order (a width after them, the narrowest first).
const GAL_AXES = [["lang", "Langue", ["fr", "en"]], ["theme", "Thème", ["clair", "sombre"]], ["device", "Format", ["mobile", "desktop"]]];
const galRank = (k, x) => { const o = GAL_AXES.find(a => a[0] === k)[2].indexOf(x); return x == null ? -1 : o >= 0 ? o : 10 + +x; };
const galVal = (k, x) => k === "device" && /^\d+$/.test(x) ? x + " px" : x;
function galUnits(items) {   // {units, groups, at: path -> unit}, or null when no pair (the gallery of files, as before)
  const by = new Map(items.map(d => [d.path, d])), units = [], taken = new Set();
  items.forEach(d => {
    if (taken.has(d.path)) return;
    const m = d.mate && by.get(d.mate), [av, ap] = !m ? [d, null] : d.side === "avant" ? [d, m] : [m, d];
    if (m) taken.add(m.path);
    units.push({av, ap, path: av.path, v: av.variant || {}, subj: `${av.ticket || ""}|${av.subject || av.name}`});
  });
  if (!units.some(u => u.ap)) return null;
  const num = new Intl.Collator(undefined, {numeric: true});
  units.sort((x, y) => num.compare(x.subj, y.subj)
    || GAL_AXES.reduce((c, [k]) => c || galRank(k, x.v[k]) - galRank(k, y.v[k]), 0) || num.compare(x.path, y.path));
  const many = new Set(units.map(u => u.av.ticket)).size > 1;   // a release's set: the subject says its ticket
  const groups = groupBy(units, u => u.subj).map(([key, list]) => ({key, list, pairs: list.filter(u => u.ap).length,
    label: (many && list[0].av.nums && list[0].av.nums.length ? `#${list[0].av.nums[0]} ` : "") + (list[0].av.subject || list[0].av.name)}));
  const at = new Map();
  units.forEach(u => { at.set(u.av.path, u); if (u.ap) at.set(u.ap.path, u); });
  return {units: groups.flatMap(g => g.list), groups, at};
}
function galGo(u) {   // both panes on unit u: its avant left, its après right; a file alone in one pane
  Object.assign(gal, {a: u.av.path, b: u.ap ? u.ap.path : null, on: "a"});
  render();
}
function galBest(list, want) {   // the unit of list nearest the variant `want` (most axes kept), a pair first
  let best = null, score = -1;
  list.forEach(u => { const s = GAL_AXES.reduce((n, [k]) => n + (u.v[k] === want[k]), 0) + (u.ap ? .5 : 0); if (s > score) [best, score] = [u, s]; });
  return best;
}
function galSubject(i) {   // another subject, the current variant kept when it has it
  const U = galUnits(galItems()), cur = U && U.at.get(gal.a), g = U && U.groups[i];
  if (g && cur) galGo(galBest(g.list, cur.v));
}
function galAxis(k, x) {   // another value of one axis in the subject, the other axes kept when it can
  const U = galUnits(galItems()), cur = U && U.at.get(gal.a), g = cur && U.groups.find(g => g.key === cur.subj);
  const list = g ? g.list.filter(u => u.v[k] === x) : [];
  if (list.length) galGo(galBest(list, cur.v));
}
function galItems() {   // gal.extra: items outside bridge/review/'s index (a department's deliverables)
  const by = new Map(demoIndex().map(d => [d.path, d]));
  return gal.paths.map(p => by.get(p) || (gal.extra || {})[p]).filter(Boolean);
}
function galMate(p, image) {   // the other half of p's pair among the gallery's items (a capture for « Superposer »)
  const ds = galItems(), d = ds.find(x => x.path === p), m = d && d.mate && ds.find(x => x.path === d.mate);
  return m && (!image || m.kind === "image" && d.kind === "image") ? m : null;
}
function galNext(from, dir, ok = () => true) {   // the next item after `from` that passes ok, wrapping; `from` itself if none
  const ds = galItems(), i = ds.findIndex(d => d.path === from);
  for (let s = 1; s < ds.length; s++) { const d = ds[(i + dir * s + ds.length * s) % ds.length]; if (ok(d)) return d.path; }
  return from;
}
function galStep(dir, pane = gal.on) {   // superposed, only captures can take a pane; by pair, both panes move
  const U = galUnits(galItems());
  if (U) { const n = U.units.length, i = U.units.indexOf(U.at.get(gal.a)); galGo(U.units[(i + dir + n) % n]); return; }
  gal[pane] = galNext(gal[pane], dir, d => gal.mode !== "wipe" || d.kind === "image"); gal.on = pane; render();
}
function galPick(path, other) {   // the strip: the active pane, or the other one (Shift); by pair, the pair
  const U = galUnits(galItems());
  if (U) { galGo(U.at.get(path)); return; }
  const pane = gal.mode === "one" ? "a" : other ? (gal.on === "a" ? "b" : "a") : gal.on;
  gal[pane] = path; gal.on = pane; render();
}
function galFocus(pane) { if (gal.mode !== "one" && gal.on !== pane) { gal.on = pane; render(); } }
function galMode(m) {   // B: the other half of A's pair if it has one, else the next item
  const kind = p => (galItems().find(d => d.path === p) || {}).kind, mate = m !== "one" && galMate(gal.a, m === "wipe");
  const pickB = ok => {
    if (mate) [gal.a, gal.b] = mate.side === "avant" ? [mate.path, gal.a] : [gal.a, mate.path];
    else gal.b = galNext(gal.a, 1, ok);
    gal.on = "b";
  };
  if (m === "one") { if (gal.on === "b") [gal.a, gal.b] = [gal.b, gal.a]; gal.on = "a"; }
  else if (mate && gal.mode === "one") pickB();
  else if (m === "wipe" && (kind(gal.b) !== "image" || gal.b === gal.a)) pickB(d => d.kind === "image");
  else if (!gal.b || gal.b === gal.a) pickB();
  gal.mode = m; render();
}
function galSwap() { [gal.a, gal.b] = [gal.b, gal.a]; render(); }
function galClose() { gal = null; render(); }
function galWipe(ev, el, down) {
  if (down) el.setPointerCapture(ev.pointerId);
  else if (!ev.buttons) return;
  const r = el.getBoundingClientRect();
  gal.x = Math.round(Math.min(100, Math.max(0, (ev.clientX - r.left) / r.width * 100)) * 10) / 10;
  el.style.setProperty("--x", gal.x + "%");
}
function galPlayBoth() { document.querySelectorAll(".gal-media video").forEach(v => { v.currentTime = 0; v.play().catch(() => {}); }); }
// Side by side, the panes scroll together (two full-page captures at 100 %).
// A pane moved by the other one doesn't echo back: a shorter one would pull the first up.
const galQuiet = new Set();
function galSync(el) {
  if (galQuiet.delete(el)) return;
  document.querySelectorAll(".gal-media").forEach(m => {
    if (m === el) return;
    const was = [m.scrollTop, m.scrollLeft];
    m.scrollTop = el.scrollTop; m.scrollLeft = el.scrollLeft;
    if (m.scrollTop !== was[0] || m.scrollLeft !== was[1]) galQuiet.add(m);
  });
}
function renderGallery() {
  if (!gal) return "";
  const items = galItems();
  if (!items.length) { gal = null; return ""; }
  const get = p => items.find(d => d.path === p);
  if (!get(gal.a)) gal.a = items[0].path;
  if (gal.b && !get(gal.b)) gal.b = galNext(gal.a, 1);
  const A = get(gal.a), B = gal.mode !== "one" ? get(gal.b) : null;
  const mode = !B ? "one" : gal.mode === "wipe" && (A.kind !== "image" || B.kind !== "image") ? "two" : gal.mode;
  const two = mode !== "one", cur = gal[gal.on] || gal.a;
  const U = galUnits(items), CU = U && U.at.get(gal.a), CG = CU && U.groups.find(g => g.key === CU.subj);
  const src = d => `/files/${esc(d.path)}`;
  const ref = d => d.nums.length ? `<span class="chip">#${d.nums[0]}</span>` : d.folder ? `<span class="chip">${esc(d.folder)}</span>` : "";
  const media = (d, k) => d.kind === "video"
    ? `<video data-key="gal-${k}-${esc(d.path)}" src="${src(d)}" controls playsinline preload="metadata"></video>`
    : `<img data-key="gal-${k}-${esc(d.path)}" src="${src(d)}" alt="${esc(d.name)}">`;
  const half = d => (d.side === "avant" || d.side === "apres") && d.mate && get(d.mate) ? d.side : null;   // a pair's half here
  const sideName = s => s === "avant" ? "Avant" : "Après";
  const label = (d, k, cls = "") => half(d) ? `<span class="gal-side ${half(d)} ${cls}">${sideName(half(d))}</span>`
    : `<span class="chip ${k === "a" ? "acc" : "vio"} ${cls}">${k.toUpperCase()}</span>`;
  const pane = (d, k) => `<section class="gal-pane ${two && gal.on === k ? "on" : ""}" data-key="gal-pane-${k}" onclick="galFocus('${k}')">
      ${half(d) ? `<div class="gal-band ${half(d)}">${sideName(half(d))}</div>` : ""}
      <div class="gal-ph">${two && !half(d) ? label(d, k) : ""}
        <b title="${esc(d.path)}">${esc(d.name)}</b><span class="muted hide-m">${dayhm(d.mtime)}</span>${ref(d)}<span class="spacer"></span>
        <button class="small" onclick="galStep(-1,'${k}')" title="précédente (←)">‹</button><button class="small" onclick="galStep(1,'${k}')" title="suivante (→)">›</button>
        <a class="small" href="${src(d)}" target="_blank" title="ouvrir le fichier seul">↗</a></div>
      <div class="gal-media" onscroll="galSync(this)">${media(d, k)}</div></section>`;
  const wipe = () => `<section class="gal-pane" data-key="gal-pane-wipe">
      <div class="gal-ph">${label(A, "a")}<b title="${esc(A.path)}">${esc(A.name)}</b><span class="spacer"></span>
        <span class="muted hide-m">glisse sur l'image</span><span class="spacer"></span><b title="${esc(B.path)}">${esc(B.name)}</b>${label(B, "b")}</div>
      <div class="gal-media"><div class="gal-wipe" style="--x:${gal.x}%" onpointerdown="galWipe(event,this,true)" onpointermove="galWipe(event,this)">
        <img data-key="gal-wa-${esc(A.path)}" src="${src(A)}" alt="A" draggable="false"><img data-key="gal-wb-${esc(B.path)}" src="${src(B)}" alt="B" draggable="false"><i></i>
        ${label(A, "a", "l")}${label(B, "b", "r")}</div></div></section>`;
  const seg = (val, label, off, tip) => `<button class="small ${mode === val ? "sel" : ""}" ${off ? "disabled" : ""} title="${tip}" onclick="galMode('${val}')">${label}</button>`;
  const images = items.filter(d => d.kind === "image").length;
  const shown = two ? [A, B] : [A];
  const offTwo = U ? !CU.ap : items.length < 2, offWipe = U ? !CU.ap || CU.av.kind !== "image" || CU.ap.kind !== "image" : A.kind !== "image" || images < 2;
  const top = `<div class="gal-top">
      <span class="seg">${seg("one", "Une", false, "une démo à la fois")}${seg("two", "Côte à côte", offTwo, "A à gauche, B à droite")}${seg("wipe", "Superposer", offWipe, "B glissé sur A (deux captures)")}</span>
      ${shown.some(d => d.kind === "image") ? `<span class="seg"><button class="small ${gal.full ? "" : "sel"}" onclick="gal.full=false;render()" title="l'image entière à l'écran">Ajuster</button><button class="small ${gal.full ? "sel" : ""}" onclick="gal.full=true;render()" title="taille réelle, défilement synchronisé">100 %</button></span>` : ""}
      ${two ? `<button class="small" onclick="galSwap()" title="échanger A et B">⇄ A/B</button>` : ""}
      ${two && A.kind === "video" && B.kind === "video" ? `<button class="small" onclick="galPlayBoth()">▶ A et B depuis 0</button>` : ""}
      <span class="spacer"></span>${gal.all ? `<a class="small" href="#demos/${esc(gal.all)}">tout voir dans Démos →</a>` : ""}
      <span class="small muted hide-m">${two && !U ? "vignette : panneau actif · Maj+clic : l'autre · " : ""}← → · Échap</span>
      <span class="small muted">${U ? `${U.units.indexOf(CU) + 1} / ${U.units.length}` : `${items.findIndex(d => d.path === cur) + 1} / ${items.length}`}</span>
      <button class="small" onclick="galClose()" title="fermer (Échap)">✕</button></div>`;
  const row = (name, chips) => `<div class="gal-row"><span class="muted">${name}</span><span class="seg">${chips}</span></div>`;
  const pick = !CG ? "" : `<div class="gal-pick small">${row("Sujet", U.groups.map((g, i) =>
      `<button class="small ${g === CG ? "sel" : ""}" title="${g.pairs} paire${g.pairs > 1 ? "s" : ""}${g.list.length > g.pairs ? ` · ${g.list.length - g.pairs} sans paire` : ""}" onclick="galSubject(${i})">${esc(g.label)}${g.pairs ? ` <span class="muted">${g.pairs}</span>` : ""}</button>`).join(""))}
    ${GAL_AXES.map(([k, name]) => {
      const vals = [...new Set(CG.list.map(u => u.v[k]).filter(Boolean))].sort((x, y) => galRank(k, x) - galRank(k, y));
      return vals.length ? row(name, vals.map(x => `<button class="small ${CU.v[k] === x ? "sel" : ""}" onclick="galAxis('${k}','${esc(x)}')">${esc(galVal(k, x))}</button>`).join("")) : "";
    }).join("")}</div>`;
  const expects = [...new Set(shown.map(d => d.expect).filter(Boolean))].map(t => `<div class="gal-expect small"><b>À regarder</b> ${esc(t)}</div>`).join("");
  const strip = U ? U.groups.map(g => `<span class="gal-sg" title="${esc(g.label)}">${esc(g.label)}</span>` + g.list.map(u => {
      const vs = GAL_AXES.map(([k]) => u.v[k] && galVal(k, u.v[k])).filter(Boolean).join(" · ");
      return `<button class="${u === CU ? "a cur" : ""}" data-key="gs-${esc(u.path)}" data-gal="${esc(u.path)}" title="${esc(u.ap ? u.av.pair : u.av.name)}" onclick="galPick(this.dataset.gal)">${demoThumb(u.ap || u.av)}${vs ? `<span class="vtag">${esc(vs)}</span>` : ""}</button>`;
    }).join("")).join("")
    : items.map(d => {
      const t = d.path === gal.a ? "a" : two && d.path === gal.b ? "b" : "";
      return `<button class="${t} ${d.path === cur ? "cur" : ""}" data-key="gs-${esc(d.path)}" data-gal="${esc(d.path)}" title="${esc(d.name)}" onclick="galPick(this.dataset.gal, event.shiftKey)">${demoThumb(d)}${two && t ? `<span class="tag ${t}">${t.toUpperCase()}</span>` : ""}</button>`;
    }).join("");
  return `<div class="gal ${gal.full ? "full" : ""} ${mode === "one" && A.kind === "video" ? "vid" : ""}" role="dialog" aria-modal="true" aria-label="Galerie des démos" data-key="gal">${top}${pick}${expects}
    <div class="gal-stage ${mode === "two" ? "two" : ""}">${mode === "wipe" ? wipe() : pane(A, "a") + (two ? pane(B, "b") : "")}</div>
    ${(U ? U.units.length : items.length) > 1 ? `<div class="gal-strip">${strip}</div>` : ""}</div>`;
}
// Before the page's own Escape (which closes a drawer the gallery may sit on).
window.addEventListener("keydown", e => {
  if (!gal) return;
  if (e.key === "Escape") { e.stopImmediatePropagation(); galClose(); return; }
  if (e.target.closest && e.target.closest("input,textarea,select,video")) return;   // a focused video seeks with the arrows
  if (e.key === "ArrowLeft" || e.key === "ArrowRight") { e.preventDefault(); galStep(e.key === "ArrowLeft" ? -1 : 1); }
}, true);
// Phone turned to landscape on one video: .gal.vid fills the screen (console.css), and the video's own full screen
// is tried too (proposal 2026-10-06-d48); without a recent gesture Chrome Android refuses it and iPhone Safari has
// no element full screen: the refusal is silent, the layout stands. Back to portrait leaves it.
const galLand = matchMedia("(orientation: landscape)");
galLand.addEventListener("change", () => {
  const fs = document.fullscreenElement;
  if (!galLand.matches) { if (fs && fs.closest && fs.closest(".gal")) document.exitFullscreen().catch(() => {}); return; }
  const v = gal && matchMedia("(pointer: coarse)").matches && document.querySelector(".gal.vid video");
  if (v && v.requestFullscreen && !fs) v.requestFullscreen().catch(() => {});
});

// ------------------------------------------------------------- PR diff
// A PR's diff read in the console (proposal 2026-10-06-d49): its +N −M chip opens it full screen, from
// GET /api/pr/diff (the inklyne checkout, not GitHub). dv: {pr, got: {ctx: response}, err: {ctx: text}, open:
// {path: bool}, memo: {key: html}}. A file's body is built only when open, and kept (memo) so the periodic renders
// redo nothing; lock and generated files start folded. Closed by ✕, Escape or back (its own history entry).
let dv = null;
const dvPrefs = Object.assign({side: false, wrap: false, ctx: "3"}, store("diffPrefs") || {});
const DV_FOLD = /(^|\/)package-lock\.json$|\.lock$|\.min\.|\.snap$/;
const dvWide = () => innerWidth > 900;
// The +N −M of a PR's card (files: and its detail's file count), a button to its diff.
const diffChip = (pr, files) => `<button type="button" class="chip dchip" title="lire le diff" aria-label="lire le diff (+${pr.additions} −${pr.deletions})" onclick="openDiff(${+pr.number})">+${pr.additions} −${pr.deletions}${files && pr.files ? ` · ${pr.files} fichiers` : ""}</button>`;
function openDiff(n) {
  const [pr] = findPR(n);
  if (!pr) return;
  dv = {pr: {number: pr.number, title: pr.title, url: pr.url, head: pr.head}, got: {}, err: {}, open: {}, memo: {}};
  history.pushState({diff: n}, "");
  diffLoad();
}
async function diffLoad() {
  const d = dv, ctx = dvPrefs.ctx;
  render();
  if (d.got[ctx] || d.err[ctx] || d.busy === ctx) return;
  d.busy = ctx;
  try {
    const r = await fetch(`/api/pr/diff?n=${d.pr.number}&ctx=${ctx}`);
    if (r.status === 401) { location.reload(); return; }
    const j = await r.json().catch(() => ({}));
    if (r.ok && j.files) d.got[ctx] = j; else d.err[ctx] = j.error || r.statusText;
  } catch (e) { d.err[ctx] = e.message; }
  if (d.busy === ctx) d.busy = null;
  if (dv === d) render();
}
function diffClose() { if (history.state && history.state.diff) history.back(); else { dv = null; render(); } }
window.addEventListener("popstate", () => { if (dv) { dv = null; render(); } });
if (history.state && history.state.diff) history.replaceState(null, "");   // reloaded on a diff's entry: the view is gone
function diffPref(k, v) { dvPrefs[k] = v; store("diffPrefs", dvPrefs); if (k === "ctx") diffLoad(); else render(); }
const dvOpen = f => dv.open[f.path] ?? !DV_FOLD.test(f.path);
function diffToggle(i) { const f = dv.got[dvPrefs.ctx].files[i]; dv.open[f.path] = !dvOpen(f); render(); }
function diffJump(i) {
  const f = dv.got[dvPrefs.ctx].files[i];
  if (!dvOpen(f)) { dv.open[f.path] = true; render(); }
  const el = document.getElementById("dvf-" + i);
  if (el) el.scrollIntoView({block: "start"});
}
function diffRows(h, side) {   // one hunk's rows; side by side, a run of − beside the run of + that follows it
  const num = n => `<td class="dn">${n ?? ""}</td>`, cls = {"+": "d-add", "-": "d-del", " ": ""};
  const code = l => `<td class="dc ${cls[l.t]}">${esc(l.text)}</td>`;
  if (!side) return h.lines.map(l => `<tr class="${cls[l.t]}">${num(l.old)}${num(l.new)}<td class="dc">${esc(l.text)}</td></tr>`).join("");
  const half = (l, k) => l ? `<td class="dn ${cls[l.t]}">${l[k] ?? ""}</td>${code(l)}` : `<td class="dn dx"></td><td class="dc dx"></td>`;
  const rows = [], L = h.lines;
  for (let i = 0; i < L.length;) {
    if (L[i].t === " ") { rows.push([L[i], L[i]]); i++; continue; }
    const del = [], add = [];
    while (i < L.length && L[i].t === "-") del.push(L[i++]);
    while (i < L.length && L[i].t === "+") add.push(L[i++]);
    for (let k = 0; k < Math.max(del.length, add.length); k++) rows.push([del[k], add[k]]);
  }
  return rows.map(([a, b]) => `<tr>${half(a, "old")}${half(b, "new")}</tr>`).join("");
}
function diffBody(f, i, side) {
  const key = `${dv.pr.number}|${dvPrefs.ctx}|${side}|${i}`;   // also its data-memo: morph leaves it unvisited
  if (dv.memo[key]) return dv.memo[key];
  const span = side ? 4 : 3;
  const body = f.binary ? `<div class="small muted dv-note">Fichier binaire : pas de diff texte.</div>`
    : !f.hunks.length ? `<div class="small muted dv-note">${f.status === "R" ? "Renommé sans changement de contenu." : "Aucune ligne changée (mode ou fichier vide)."}</div>`
    : `<div class="dv-scroll" data-memo="${esc(key)}"><table class="dt ${side ? "side" : ""}">${side ? `<colgroup><col class="cn"><col><col class="cn"><col></colgroup>` : ""}${f.hunks.map(h =>
        `<tr class="dh"><td colspan="${span}">${esc(h.header)}</td></tr>${diffRows(h, side)}`).join("")}</table></div>`;
  return (dv.memo[key] = body);
}
function renderDiff() {
  if (!dv) return "";
  const {pr} = dv, ctx = dvPrefs.ctx, d = dv.got[ctx], err = dv.err[ctx], side = dvPrefs.side && dvWide();
  const seg = (k, v, label, tip, off) => `<button class="small ${dvPrefs[k] === v ? "sel" : ""}" ${off ? "disabled" : ""} title="${tip}" onclick='diffPref("${k}", ${JSON.stringify(v)})'>${label}</button>`;
  const files = d ? d.files : [];
  const add = files.reduce((s, f) => s + f.additions, 0), del = files.reduce((s, f) => s + f.deletions, 0);
  const tag = f => f.status === "A" ? `<span class="chip ok">ajouté</span>` : f.status === "D" ? `<span class="chip bad">supprimé</span>` : f.status === "R" ? `<span class="chip vio">renommé</span>` : "";
  const name = f => f.previous ? `<span class="muted">${esc(f.previous)} →</span> ${esc(f.path)}` : esc(f.path);
  const counts = f => f.binary ? `<span class="chip">binaire</span>` : `<span class="d-n"><span class="d-a">+${f.additions}</span> <span class="d-d">−${f.deletions}</span></span>`;
  const short = s => esc(s).replace(/\b([0-9a-f]{8})[0-9a-f]{32}\b/g, "$1");   // a sha in the base: its 8 first
  const top = `<div class="dv-top">
      <b class="dv-title"><a href="${esc(pr.url)}" target="_blank">#${pr.number}</a> ${esc(pr.title)}</b>
      <button class="small" onclick="diffClose()" title="fermer (Échap)">✕</button></div>
    <div class="dv-bar">
      <span class="small muted"><code title="${esc(d ? d.base : "")}">${d ? short(d.base) : "…"}</code> ← <code>${esc(pr.head)}</code>${d ? ` · <code title="${esc(d.sha)}">${esc(d.sha.slice(0, 8))}</code>` : ""}</span>
      ${d ? `<span class="small">${counts({additions: add, deletions: del})} · ${files.length} fichier${files.length > 1 ? "s" : ""}</span>` : ""}
      <a class="small" href="${esc(pr.url)}/files" target="_blank">GitHub ↗</a><span class="spacer"></span>
      <span class="seg">${seg("side", false, "Unifié", "une colonne")}${seg("side", true, "Côte à côte", dvWide() ? "avant à gauche, après à droite" : "au-dessus de 900 px", !dvWide())}</span>
      <span class="seg">${seg("wrap", false, "Sans retour", side ? "côte à côte : toujours replié" : "défilement horizontal", side)}${seg("wrap", true, "Retour à la ligne", side ? "côte à côte : toujours replié" : "les longues lignes repliées", side)}</span>
      <span class="seg">${seg("ctx", "3", "3 lignes", "3 lignes de contexte")}${seg("ctx", "fn", "Fonction", "la fonction autour de chaque changement")}${seg("ctx", "all", "Fichier entier", "tout le fichier autour des changements")}</span></div>`;
  const list = files.map((f, i) => `<button class="dv-fl" data-key="dvl-${i}" onclick="diffJump(${i})" title="${esc(f.previous ? f.previous + " → " + f.path : f.path)}">
      <span class="dv-p">${name(f)}</span>${tag(f)}${counts(f)}</button>`).join("");
  const main = err ? `<div class="banner bad small">Diff indisponible : ${esc(err)}. <a href="${esc(pr.url)}/files" target="_blank">Fichiers sur GitHub</a></div>`
    : !d ? `<div class="small muted dv-note">chargement…</div>`
    : !files.length ? `<div class="small muted dv-note">Aucun fichier changé.</div>`
    : files.map((f, i) => { const open = dvOpen(f);
      return `<section class="dv-file" id="dvf-${i}" data-key="dvf-${i}">
        <button class="dv-fh" aria-expanded="${open}" onclick="diffToggle(${i})"><span class="dv-chev">${open ? "▾" : "▸"}</span><span class="dv-p">${name(f)}</span>${tag(f)}${counts(f)}</button>
        ${open ? diffBody(f, i, side) : ""}</section>`; }).join("");
  return `<div class="dv ${dvPrefs.wrap ? "wrap" : ""}" role="dialog" aria-modal="true" aria-label="Diff de la PR #${pr.number}" data-key="dv">${top}
    <div class="dv-body">${files.length ? `<nav class="dv-files" aria-label="Fichiers">${list}</nav>` : ""}<div class="dv-main">${main}</div></div></div>`;
}
window.addEventListener("keydown", e => { if (dv && e.key === "Escape") { e.stopImmediatePropagation(); diffClose(); } }, true);

// ------------------------------------------------------------- budget

const parisLocal = d => new Intl.DateTimeFormat("sv-SE", {timeZone: "Europe/Paris", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit"}).format(d).replace(" ", "T");
function budgetDeadline(k) {   // the level's own reset: the week's, else the 5-hour window's (else now + 5 h)
  const r = k === "week" ? S.quota.week && S.quota.week.resets_at : S.quota.five_hour && S.quota.five_hour.resets_at;
  return parisLocal(r ? new Date(r) : new Date(Date.now() + 5 * 3600e3));
}
function parisToIso(local) {   // "YYYY-MM-DDTHH:MM" in Paris → ISO with offset
  const guess = new Date(local + ":00Z");
  const off = new Date(guess.toLocaleString("en-US", {timeZone: "Europe/Paris"})) - new Date(guess.toLocaleString("en-US", {timeZone: "UTC"}));
  return new Date(guess - off).toISOString();
}
const budgetChoice = k => choice["budget-" + k] || (budgetLevel(k) ? budgetLevel(k).mode : "normal");
// One level of the instruction: its three modes, its deadline, its cap.
function budgetLevelForm(k) {
  const cur = budgetLevel(k), mode = budgetChoice(k), dk = "budget-" + k;
  if (drafts[dk + "-until"] == null) drafts[dk + "-until"] = cur ? cur.until_local.slice(0, 16) : budgetDeadline(k);
  if (drafts[dk + "-cap"] == null && cur && cur.cap_pct) drafts[dk + "-cap"] = String(cur.cap_pct);
  return `<h3 class="lvl">${BLV[k]} <span class="small muted" style="font-weight:400">${cur ? `· en vigueur : ${esc(budgetTitle(k, cur.mode))} jusqu'à ${dayhm(cur.until_local)}` : "· normal"}</span></h3>
    <div class="modes">${BMODES[k].map(([m, t, txt]) => `<button class="${mode === m ? "sel" : ""}" onclick="choice['${dk}']='${m}';render()"><b>${t}</b><div class="small muted">${txt}</div></button>`).join("")}</div>
    ${mode !== "normal" ? `<div class="row">
      <label>Jusqu'à (Paris)<input type="datetime-local" data-draft="${dk}-until"></label>
      ${mode === "frugal" ? `<label>Plafond ${k === "week" ? "semaine" : "fenêtre"} (%)<input type="number" min="1" max="99" data-draft="${dk}-cap" placeholder="${k === "week" ? 95 : 40}" style="width:6rem"></label>` : ""}
    </div>` : ""}`;
}
function renderBudget() {
  const burn = BUDGET_KEYS.some(k => budgetChoice(k) === "burn"), note = S.budget && S.budget.note;
  if (drafts["budget-workers"] == null && S.budget && S.budget.max_workers && BUDGET_KEYS.some(budgetLevel)) drafts["budget-workers"] = String(S.budget.max_workers);
  return `<section class="panel budget"><h2 class="sec">Consigne de budget</h2>
    <div class="bstats"><span class="chip ${halt() ? "bad" : "ok"}">${halt() ? halt().label.toLowerCase() : "actif"}</span><span class="chip">${esc(gov().long)}</span>
      <span class="chip">${workers()}/${esc(S.max_workers)} concerts</span><span class="chip">${usd(S.cost_today)} aujourd'hui</span>
      <span class="chip ${live ? "" : "warn"}">${live ? "en direct" : "hors ligne"} · ${hm(S.now)}</span></div>
    <p class="small muted" style="margin-top:0">${esc(S.quota.pace || "")}${note && BUDGET_KEYS.some(budgetLevel) ? ` — ${esc(note)}` : ""}</p>
    ${BUDGET_KEYS.map(budgetLevelForm).join("")}
    ${burn ? `<div class="row"><label>Pool global<input type="number" min="1" max="24" data-draft="budget-workers" placeholder="${esc((S.pool || {}).pool ?? "")}" style="width:6rem" title="sessions à la fois, concerts et auto-amélioration ; la part de l'auto-amélioration ne change pas"></label>
      <span class="small muted">Tant qu'un niveau est sur « Tout consommer » : drive à chaque battement${budgetChoice("week") === "frugal" ? " (sauf semaine économe)" : ""}.</span></div>` : ""}
    <div class="form"><textarea data-draft="budget-note" placeholder="Consigne pour le maestro (facultatif) : « on consomme la fenêtre jusqu'à 15h, priorité aux bugs de 1.3.12 »"></textarea>
      <div><button class="primary" ${busy.budget ? "disabled" : ""} onclick="sendBudget()">Appliquer</button>
      <span class="small muted">Appliqué tout de suite par la boucle (comme la pause) ; le maestro reçoit aussi la consigne. Chaque niveau expire seul à son échéance.</span></div></div>
  </section>`;
}
function sendBudget() {
  const body = {note: drafts["budget-note"] || "", max_workers: drafts["budget-workers"] || ""};
  for (const k of BUDGET_KEYS) {
    const mode = budgetChoice(k);
    body[k] = {mode};
    if (mode === "normal") continue;
    if (!drafts[`budget-${k}-until`]) return alert(`Choisis une échéance pour « ${BLV[k]} ».`);
    body[k].until = parisToIso(drafts[`budget-${k}-until`]);
    body[k].cap_pct = mode === "frugal" ? drafts[`budget-${k}-cap`] || "" : "";
  }
  send("budget", "/api/budget", body, () => {
    for (const d of ["note", "workers", ...BUDGET_KEYS.flatMap(k => [k + "-until", k + "-cap"])]) delete drafts["budget-" + d];
    BUDGET_KEYS.forEach(k => { choice["budget-" + k] = null; });
  });
}

// ------------------------------------------------------------- réglages

// Proposal 2026-10-04-d18: every setting of the console under one tab, one sub-tab per family, with the
// same functions as the shortcuts left where they were (État, a department's page, 🔊, Analytics).
function renderSettings(sub = "") {
  const nav = subNav("settings"), pane = (h, body) => `<section class="panel setpane"><h2 class="sec">${h}</h2>${body}</section>`;
  if (sub === "budget") return nav + renderBudget();
  if (sub === "factory") return nav + (workersPanel() || `<div class="empty">Réglages des concerts pas encore lus.</div>`);
  if (sub === "routines") return nav + routinesPanel();
  if (sub === "usage") return nav + pane("Quota Claude", quotaCharts()) + pane("Sessions", usageStats());
  if (sub === "machine") return nav + pane("Machine maintenant", hostRows()) + pane("Historique", machineCharts());
  if (sub === "remote") return nav + pane("Accès distant", remoteRows() || `<div class="empty">État de l'accès distant pas encore lu.</div>`);
  if (sub === "models") return nav + pane("Modèle et effort par défaut", (S.roster || []).map(d =>
      `<div class="sp-row" style="flex-wrap:wrap"><a href="#dept/${esc(d.id)}">${esc(d.name)}</a><div class="convcfg small" style="background:none;border:0;padding:0">${deptDefaults(d.id)}</div></div>`).join("") + `
    <div class="small muted" style="margin-top:.6rem">Pour toutes les conversations d'un département, sauf celles réglées à part (🤖 ⚙ dans la conversation) ;
      sauf aussi les tours de drive du maestro (haiku quand la semaine est en avance) et les cartes d'Auto-amélioration d'AIOps
      (${esc((S.models || {}).slow || "slow")} · high, réglables une à une via 🤖 ⚙). Les musiciens : Réglages › Concerts.</div>`);
  if (sub === "connections") return nav + connPanels(pane);
  if (sub === "skin") return nav + pane("Apparence", skinsPanel() + imageryPanel());
  if (sub === "install") return nav + installPanel();
  if (sub === "browser") { const on = uxOn();
    return nav + pane("Ce navigateur", `<p class="small muted" style="margin-top:0">Gardés dans ce navigateur : un autre appareil a les siens.</p>
      ${ttsPanel()}
      <div class="sig"><span>Suivi UX <span class="small muted">(onglets, clics, jamais ce que tu écris : <a href="#self/usage">Analytics</a>)</span></span><b><span class="chip ${on ? "ok" : "warn"}">${on ? "actif" : "coupé"}</span>
        <button class="small" onclick="uxToggle()">${on ? "Couper ici" : "Rallumer"}</button></b></div>`); }
  const g = gov(), h = halt(), paused = !!h, off = S.discord_off.on;
  return nav + pane("Marche", `<div class="sp-row"><span>Guildery</span><b>${paused ? h.label.toLowerCase() : "en marche"}
      <button class="power" role="switch" aria-checked="${!paused}" aria-label="Guildery en marche" onclick="togglePause()"
        title="${paused ? `${h.label} : clique pour reprendre` : "En marche : clique pour mettre en pause (rien de nouveau ne démarre)"}"><span class="sw"></span></button></b></div>
    <div class="sp-row"><span>Concerts</span><b>${S.build_off.on ? "orchestre à l'arrêt" : "en marche"}
      <button class="power build" role="switch" aria-checked="${!S.build_off.on}" aria-label="Concerts en marche" onclick="toggleBuild()"
        title="${S.build_off.on ? "Orchestre à l'arrêt : clique pour relancer les concerts" : "Concerts en marche : clique pour arrêter l'orchestre (aucun concert ne démarre, les conversations continuent)"}"><span class="sw"></span></button></b></div>
    <div class="sp-row"><span>Discord</span><b>${off ? "coupé" : "allumé"}
      <button class="power discord" role="switch" aria-checked="${!off}" aria-label="Discord allumé" onclick="toggleDiscord()"
        title="${off ? "Clique pour rallumer Discord" : "Clique pour couper Discord (la nuit, quand tu pilotes depuis la console)"}"><span class="sw"></span></button></b></div>
    ${pushRow()}
    <div class="sp-row"><span>Maestro</span><b class="${g.cls}">${g.pulse ? `<span class="dot live"></span>` : ""}${g.long}
      ${g.wake ? `<button class="small" title="Réveiller le maestro maintenant : il fait un tour de drive" onclick="wakeGov()">${ico("alarm")} Réveiller</button>` : ""}</b></div>
    <div class="sp-note">${off ? "Discord coupé : les réponses restent dans la console ; un message que tu y écris le rallume, <code>DISCORD ON</code> aussi." : "Les réponses partent aussi sur Discord ; <code>DISCORD OFF</code> le coupe depuis Discord."}</div>`);
}

// Réglages › Apparence (proposal 2026-10-06-d15): the instance's skin (bin/console skins(): one file
// bridge/console/skin-<id>.css each, linked before console.css), for all its devices. A click posts
// /api/skin and swaps the page's <link> at once; every state carries S.skin, so the instance's other
// devices swap theirs at their next state (gotState → skinApply), without a reload.
function skinApply(id) {
  const l = document.querySelector('link[rel="stylesheet"][href^="/skin-"]'), href = `/skin-${id}.css`;
  if (id && l && l.getAttribute("href") !== href) l.setAttribute("href", href);
}
async function skinPick(id) {
  if (id === S.skin) return;
  skinApply(id);
  await send("skin", "/api/skin", {skin: id}, j => { S.skin = j.skin; });
  skinApply(S.skin);   // refused: back to the instance's
}
function skinsPanel() {
  const L = S.skins || [];
  return `<p class="small muted" style="margin-top:0">Pour toute l'instance : ses autres appareils suivent à leur prochaine lecture de l'état.</p>
    ${L.length ? `<div class="skins">${L.map(s => { const on = s.id === S.skin;
      return `<button class="skin ${on ? "sel" : ""}" aria-pressed="${on}" ${busy.skin ? "disabled" : ""} onclick="skinPick('${esc(s.id)}')">
        <span class="swatch"><i style="background:${esc(s.bg)}"></i><i style="background:${esc(s.accent)}"></i></span>
        <b>${esc(s.name)}${on ? " · choisi" : ""}</b><span class="small muted">${esc(s.description)}</span></button>`; }).join("")}</div>`
      : `<div class="empty">Aucun skin lu.</div>`}`;
}

// Réglages › Apparence › Imagerie (proposal 2026-10-06-d19): the logo and the emblems, one slot each
// (bin/console imagery_slots()). « Remplacer » posts the PNG to /api/imagery?slot=, « Rétablir » drops the
// instance's (back to the engine's). Every image URL carries ?v=S.imagery_rev, so each device shows a
// replaced image at its next state; the tab, the installed app and the pushes at their next load.
const imgUrl = slot => `/${slot}.png?v=${encodeURIComponent((S || {}).imagery_rev || 0)}`;
function imageryPick(slot) {
  const i = document.createElement("input");
  Object.assign(i, {type: "file", accept: "image/png,.png"});
  i.onchange = () => i.files[0] && imageryUpload(slot, i.files[0]);
  i.click();
}
async function imageryUpload(slot, f) {
  const key = "img-" + slot;
  if (busy[key]) return;
  if (f.size > ATT_BYTES) return alert("Image trop grosse (5 Mo au plus).");
  busy[key] = true; render();
  try {
    const r = await fetch("/api/imagery?slot=" + encodeURIComponent(slot), {method: "POST", headers: {"Content-Type": "image/png", "X-Guildery": "1"}, body: f});
    if (r.status === 401) return location.reload();
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(j.error || r.statusText);
    Object.assign(S, j);
  } catch (e) { ux({k: "error", tab: uxTab(tab), path: "/api/imagery", msg: e.message}); alert(e.message); }
  finally { busy[key] = false; render(); }
}
const imageryReset = slot => send("img-" + slot, "/api/imagery/reset", {slot}, j => Object.assign(S, j));
function imageryPanel() {
  const L = S.imagery || [];
  return `<h3 class="imgh">Imagerie</h3>
    ${L.length ? `<div class="imagery">${L.map(m => { const dis = busy["img-" + m.slot] ? "disabled" : "";
      return `<div class="imgslot"><img src="${esc(imgUrl(m.slot))}" alt="" onerror="this.style.visibility='hidden'"><b>${esc(m.label)}</b>
        <span class="acts"><button class="small" ${dis} onclick="imageryPick('${esc(m.slot)}')">Remplacer</button>${m.custom
          ? `<button class="small" ${dis} onclick="imageryReset('${esc(m.slot)}')">Rétablir</button>` : ""}</span></div>`; }).join("")}</div>`
      : `<div class="empty">Aucun emplacement lu.</div>`}
    <p class="small muted">PNG carré, pris tel quel (logo 512 px, emblèmes 256 px avec transparence). Les pastilles suivent sur tous les appareils à leur prochaine lecture de l'état ; l'onglet et l'icône de l'app installée gardent l'ancienne image jusqu'à une heure (cache) ou une réinstallation.</p>`;
}

// Réglages › Installation (proposal 2026-10-06-d13): an instance on this machine in three steps, each
// a bin/console POST /api/install/<action>, one at a time on the server (S.install.busy): prérequis
// (bin/doctor, line by line with the command that brings each missing tool), configuration
// (bin/instance-new --here, then the console restarts to read instance.conf), vérification
// (bin/instance-new --check, in the background, its lines pushed as they come). Not installed, the page
// opens here instead of Releases (installLand); installed, step 2 becomes the « Instance » form (proposal
// 2026-10-06-d40: POST /api/instance, the keys changed only, then the console restarts) and doctor and the check run
// again; the departments stay read-only there. LAN or loopback only: a remote device gets no button.
let installLanded = false, installRestart = false;
function installLand() {   // the first state: not installed and no anchor asked for, this view instead of the home
  if (installLanded || !S.install) return;
  installLanded = true;
  if (!S.install.installed && !location.hash.slice(1)) { tab = "settings/install"; history.replaceState(null, "", "#settings/install"); }
}
const installDepts = () => choice["install-depts"] || (choice["install-depts"] = (S.install.depts || []).map(d => d.id));
function installToggle(id, on) {
  const L = installDepts().filter(x => x !== id);
  choice["install-depts"] = on ? [...L, id] : L;
  render();
}
function installConfigure() {
  const name = (drafts["install-name"] || "").trim();
  if (!name) return alert("Donne un nom à l'instance.");
  send("inst-configure", "/api/install/configure", {name, repo: (drafts["install-repo"] || "").trim(),
    product_dir: (drafts["install-pdir"] || "").trim(), depts: [...new Set(["governor", ...installDepts()])]}, () => { installRestart = true; });
}
// The « Instance » form: its fields prefilled from the effective values (S.install.values), the modules' switches.
const INST_FIELDS = [["INSTANCE_NAME", "Nom", "requis"], ["INSTANCE_TAGLINE", "Devise", "vide : aucune"],
  ["PRODUCT_NAME", "Produit", "son nom"], ["PRODUCT_PITCH", "Pitch du produit", "une ligne : ce qu'il fait"],
  ["INKLYNE_REPO", "Dépôt (owner/name)", "vide : aucun"], ["INKLYNE_DIR", "Dossier du produit", "vide : aucun"],
  ["RELEASE_NOTES_URL", "Page des notes de version", "https://…"]];
const INST_MODULES = {verify: "Vérification des PR (bin/verify)", stacks: "Stacks de test (bin/stack)",
  "release-watch": "Mise en ligne des releases (bin/release-watch)", discord: "Courrier sortant sur Discord"};
let instSaved = null;   // the keys sent by the last save, until the restarted console reads them back
const instOff = () => choice["inst-off"] || (choice["inst-off"] = (S.install.modules || []).filter(m => !m.on).map(m => m.id));
const instModules = L => (S.install.modules || []).map(m => m.id).filter(id => L.includes(id)).join(" ");
function instModule(id, on) {
  const L = instOff().filter(x => x !== id);
  choice["inst-off"] = on ? L : [...L, id];
  render();
}
function instChanges() {
  const V = S.install.values || {}, body = {};
  for (const [k] of INST_FIELDS) { const v = (drafts["inst-" + k] ?? V[k] ?? "").trim(); if (v !== (V[k] || "")) body[k] = v; }
  const off = instModules(instOff());
  if (off !== instModules((V.MODULES_OFF || "").split(/\s+/))) body.MODULES_OFF = off;
  return body;
}
function instanceSave() {
  const body = instChanges();
  if (!Object.keys(body).length) return toast("Rien n'a changé.");
  send("inst-instance", "/api/instance", body, j => { if (j.restarting) instSaved = body; });
}
function installStep(n, title, status, body) {
  return `<section class="panel setpane"><h2 class="sec">${n}. ${title} ${status}</h2>${body}</section>`;
}
function installPanel() {
  const I = S.install || {}, remote = !!(S.client && S.client.remote), on = I.installed, D = I.doctor, C = I.check;
  const chip = (cls, txt) => `<span class="chip ${cls}">${esc(txt)}</span>`;
  const dis = k => busy["inst-" + k] || I.busy ? "disabled" : "";
  const run = k => I.busy === k || busy["inst-" + k];
  const btn = (k, label, path) => remote ? "" : `<button class="small" ${dis(k)} onclick="send('inst-${k}', '${path}', {})">${run(k) ? "En cours…" : label}</button>`;
  if (on) installRestart = false;

  const missing = D ? D.rows.filter(r => !r.ok).length : 0;
  const doctor = installStep(1, "Prérequis",
    run("doctor") ? chip("run", "en cours") : !D ? chip("", "à lancer") : D.ok ? chip("ok", "tout est là") : chip("bad", `${missing || "?"} manquant${missing > 1 ? "s" : ""}`),
    `<p class="small muted" style="margin-top:0">Les outils dont le moteur a besoin sur cette machine (<code>bin/doctor</code>) ; rien n'est installé à ta place : lance chaque commande indiquée dans un terminal, puis relance.</p>
    ${D ? D.rows.map(r => `<div class="sig"><span>${esc(r.name)}${r.ok ? "" : `<br><code class="small">${esc(r.hint)}</code>`}</span><b>${chip(r.ok ? "ok" : "bad", r.ok ? "ok" : "manquant")}</b></div>`).join("")
      + (D.out ? `<pre class="small">${esc(D.out)}</pre>` : "") + `<p class="small muted">Lu ${esc(ago(D.at))}.</p>` : ""}
    ${btn("doctor", D ? "Relancer doctor" : "Lancer doctor", "/api/install/doctor")}`);
  const conf = I.conf || {}, V = I.values || {};
  if (on) for (const [k] of INST_FIELDS) if (drafts["inst-" + k] == null) drafts["inst-" + k] = V[k] || "";
  if (instSaved && Object.entries(instSaved).every(([k, v]) => (V[k] || "") === v)) instSaved = null;   // read back
  const depts = `<div class="sig"><span>Départements</span><b>${esc((S.roster || []).map(d => d.name).join(", "))}</b></div>`;
  const configure = installStep(2, on ? "Instance" : "Configuration",
    on ? (run("instance") || instSaved ? chip("run", instSaved ? "redémarrage" : "en cours") : chip("ok", "installée"))
      : run("configure") || installRestart ? chip("run", installRestart ? "redémarrage" : "en cours") : chip("", "à faire"),
    on && remote ? INST_FIELDS.map(([k, label]) => `<div class="sig"><span>${esc(label)}</span><b>${esc(V[k]) || `<span class="muted">vide</span>`}</b></div>`).join("")
        + `<div class="sig"><span>Modules</span><b>${esc((I.modules || []).filter(m => m.on).map(m => m.id).join(", ") || "aucun")}</b></div>${depts}
        <p class="small muted">Modifiable depuis le LAN seulement (console du desktop).</p>`
    : on ? `<p class="small muted" style="margin-top:0">${Object.keys(conf).length ? "Lue dans <code>instance.conf</code>, sinon <code>guildery.conf</code>." : `Pas d'<code>instance.conf</code> : les valeurs de <code>guildery.conf</code> ; « Enregistrer » le crée avec les seules valeurs changées.`}</p>
      <div class="row" style="flex-wrap:wrap;gap:.6rem">${INST_FIELDS.map(([k, label, ph]) => `<label>${esc(label)}<input data-draft="inst-${k}" placeholder="${esc(ph)}" autocomplete="off"${k === "INKLYNE_DIR" || k === "PRODUCT_PITCH" || k === "RELEASE_NOTES_URL" ? ` style="min-width:18rem"` : ""}></label>`).join("")}</div>
      <div class="sp-h">Modules</div>
      ${(I.modules || []).map(m => { const live = !instOff().includes(m.id);
        return `<div class="sp-row"><span>${esc(INST_MODULES[m.id] || m.id)} <code class="small">${esc(m.id)}</code></span><b>${live ? "actif" : "coupé"}
          <button class="power" role="switch" aria-checked="${live}" aria-label="Module ${esc(m.id)} actif" onclick="instModule('${esc(m.id)}', ${!live})"
            title="${live ? "Actif : clique pour le couper au prochain battement" : "Coupé : clique pour le rallumer"}"><span class="sw"></span></button></b></div>`; }).join("")}
      ${depts}
      <p class="small muted">Départements en lecture seule ici (<code>departments/roster.json</code>).</p>
      ${instSaved ? `<div class="banner small">Enregistré : la console redémarre pour relire <code>instance.conf</code>, la page suit d'elle-même.</div>` : ""}
      <button class="primary" ${dis("instance")} onclick="instanceSave()">${run("instance") ? "En cours…" : "Enregistrer"}</button>
      <p class="small muted">Écrit dans <code>instance.conf</code> les seules valeurs changées (un commit « instance: réglages » sur un fork), puis la console redémarre (quelques secondes). Le prochain battement prend la nouvelle configuration ; le responder et les sessions déjà en cours gardent l'ancienne jusqu'à leur relance.</p>`
    : installRestart ? `<div class="banner small">Configurée : la console redémarre pour lire <code>instance.conf</code>, la page suit d'elle-même.</div>`
    : remote ? `<p class="small muted">Depuis le LAN seulement (console du desktop).</p>`
    : `<p class="small muted" style="margin-top:0">Écrit <code>instance.conf</code>, coupe les départements et le circuit de release, et fait un commit « instance &lt;Nom&gt; » dans ce dossier (<code>bin/instance-new --here</code>) ; rien n'est poussé. La console redémarre ensuite pour lire sa configuration.</p>
      <div class="row" style="flex-wrap:wrap;gap:.6rem">
        <label>Nom<input data-draft="install-name" placeholder="Mauricio" autocomplete="off"></label>
        <label>Dépôt du produit (owner/name)<input data-draft="install-repo" placeholder="facultatif : acme/produit" autocomplete="off"></label>
        <label>Dossier du produit<input data-draft="install-pdir" placeholder="facultatif : /Users/moi/produit" autocomplete="off" style="min-width:18rem"></label></div>
      <div class="opts" style="margin:.6rem 0">${(I.depts || []).map(d => { const gov = d.id === "governor", sel = gov || installDepts().includes(d.id);
        return `<label class="chk"><input type="checkbox" ${sel ? "checked" : ""} ${gov ? "disabled title=\"Requis : le destinataire par défaut du battement\"" : `onchange="installToggle('${esc(d.id)}', this.checked)"`}>${esc(d.name)}</label>`; }).join("")}</div>
      <button class="primary" ${dis("configure")} onclick="installConfigure()">${run("configure") ? "En cours…" : "Configurer"}</button>`);
  const inklyne = C && C.inklyne || [];
  const check = installStep(3, "Vérification",
    !C ? chip("", on ? "à lancer" : "après la configuration") : C.status === "running" ? chip("run", "en cours")
      : C.ok ? chip("ok", "ok") : chip("bad", `échec${(C.failed || []).length ? ` (${C.failed.join(", ")})` : ""}`),
    `<p class="small muted" style="margin-top:0"><code>bin/instance-new --check</code> : doctor, les tests, puis un vrai battement dans une copie de ce dossier, sans réseau ; échoue si un appel nomme inklyne. Plusieurs minutes, le CPU le sent.</p>
    ${inklyne.length ? `<div class="banner bad small">Appels qui nomment inklyne :<pre class="small">${esc(inklyne.join("\n"))}</pre></div>` : ""}
    ${C ? `<details ${C.status === "running" ? "open" : ""}><summary class="small">Sortie (${C.lines.length} lignes) · ${esc(ago(C.at))}</summary><pre class="small" style="max-height:24rem;overflow:auto">${esc(C.lines.join("\n"))}</pre></details>` : ""}
    ${on ? btn("check", C ? "Relancer la vérification" : "Lancer la vérification", "/api/install/check") : ""}`);
  return doctor + configure + check;
}

// Réglages › Connexions (proposals 2026-10-07-d3, 2026-10-08-d11): the Anthropic accounts of the two engines, in
// clear, read on the tab only (bin/console GET /api/connections, never in /api/state). Claude Code: its one account
// (a login replaces it), the one the quota gauge and the pacing read (bin/usage), « Connecter » / « Changer de
// compte » (a confirm names the account replaced) / « Déconnecter »; omp: its accounts with their week and 5-hour
// window, « Ajouter un compte » (omp holds several; no omp logout: omp has no command for it). A login runs the CLI
// on the server, its authorisation page opens in a new tab (opened at the click, so no popup blocker), the code or
// redirect URL pasted goes back to the CLI (…/login/code). The URL stays in connFlow (never in an attribute, a label
// nor ux()), the code in a draft dropped once sent. LAN or loopback only: a remote device sees the state without the
// buttons.
let conns = null, connFlow = null;   // connFlow: {engine, url?, opened?, error?, out?}
const CONN_NAME = {claude: "Claude Code", omp: "omp"};
function connHint() {
  if (!conns || !conns.claude) return "Claude Code, omp";
  const n = ((conns.omp || {}).accounts || []).length;
  return `Claude Code ${conns.claude.logged_in ? "connecté" : conns.claude.error ? "?" : "déconnecté"} · ${n} compte${n > 1 ? "s" : ""} omp`;
}
async function connCall(key, path, body) {
  if (busy[key]) return null;
  busy[key] = true; render();
  try { return await post(path, body); }
  catch (e) { ux({k: "error", tab: uxTab(tab), path, msg: e.message}); alert(e.message); return null; }
  finally { busy[key] = false; render(); }
}
async function connLogin(engine) {
  if (busy["conn-" + engine]) return;
  const cl = (conns && conns.claude) || {};
  if (engine === "claude" && cl.logged_in && !confirm(`Claude Code ne garde qu'un compte : te connecter avec un autre remplace `
    + `${cl.account || "le compte actuel"} ; la jauge et le pacing liront le nouveau.`)) return;
  const w = window.open("about:blank", "_blank");   // in the click's own gesture; null when the browser blocks it
  connFlow = {engine}; delete drafts["conn-code"];
  const j = await connCall("conn-" + engine, `/api/connections/${engine}/login`, {});
  if (!j || !j.ok) { if (w) w.close(); connFlow = j ? {engine, error: j.error, out: j.out} : null; render(); return; }
  connFlow = {engine, url: j.url, opened: !!w, min: Math.round(j.timeout_s / 60)};
  if (w) { w.opener = null; w.location.href = j.url; }
  render();
}
function connOpen() { if (connFlow && connFlow.url) window.open(connFlow.url, "_blank", "noopener"); }
async function connCode() {
  const engine = connFlow && connFlow.engine, code = (drafts["conn-code"] || "").trim();
  if (!engine) return;
  if (!code) return alert("Colle le code ou l'URL de retour.");
  const j = await connCall("conn-code", `/api/connections/${engine}/login/code`, {code});
  if (!j) return;
  if (!j.pending) delete drafts["conn-code"];
  if (j.status) conns = j.status;
  connFlow = j.ok ? null : {...connFlow, url: j.pending ? connFlow.url : null, error: j.error, out: j.out};
  if (j.ok) toast(`${CONN_NAME[engine]} : compte connecté`);
  render();
}
async function connLogout() {
  if (!confirm("Déconnecter Claude Code ? La jauge de quota et le pacing lisent ce compte : sans lui le quota devient inconnu "
    + "(le maestro passe en scout) jusqu'à une nouvelle connexion. Les sessions omp ne changent pas.")) return;
  const j = await connCall("conn-logout", "/api/connections/claude/logout", {});
  if (!j) return;
  if (j.status) conns = j.status;
  if (!j.ok) alert(j.error);
  render();
}
function connFlowBox(engine) {
  const f = connFlow && connFlow.engine === engine ? connFlow : null;
  if (!f) return "";
  const close = `<button class="small" onclick="connFlow=null;delete drafts['conn-code'];render()">Fermer</button>`;
  if (!f.url && !f.error) return `<div class="banner small conn-flow">Lancement de la connexion ${esc(CONN_NAME[engine])}…</div>`;
  return `<div class="banner small conn-flow${f.error ? " bad" : ""}">
    ${f.error ? `<p style="margin-top:0"><b>${esc(f.error)}</b></p>` : ""}
    ${f.out ? `<pre class="small">${esc(f.out)}</pre>` : ""}
    ${f.url ? `<p style="margin-top:0">1. ${f.opened ? "La page d'autorisation d'Anthropic s'est ouverte dans un nouvel onglet." : "Ouvre la page d'autorisation d'Anthropic."}
        <button class="small" onclick="connOpen()">${f.opened ? "La rouvrir" : "Ouvrir la page d'autorisation"}</button><br>
      2. Connecte-toi avec le compte voulu, puis colle ici le code affiché ou l'URL de retour.</p>
      <div class="conn-acts conn-code"><input data-draft="conn-code" placeholder="Code ou URL de retour" autocomplete="off" spellcheck="false" aria-label="Code d'autorisation">
        <button class="primary" ${busy["conn-code"] ? "disabled" : ""} onclick="connCode()">${busy["conn-code"] ? "Vérification…" : "Valider"}</button>${close}</div>
      <p class="small muted">La connexion attend ${f.min || 10} min au plus, puis s'arrête seule.</p>` : close}</div>`;
}
function connPanels(pane) {
  histLoad("connections", "/api/connections", j => { conns = j; });
  const remote = !!(S.client && S.client.remote), c = conns;
  const chip = (cls, txt) => `<span class="chip ${cls}">${esc(txt)}</span>`;
  const row = (k, v) => `<div class="sig"><span>${k}</span><b>${v}</b></div>`;
  const lanOnly = `<p class="small muted">Connecter et déconnecter : depuis le LAN seulement (console du desktop).</p>`;
  const reload = `<button class="small" onclick="histAt.connections=0;histSeen.connections=0;render()">Relire</button>`;
  if (!c) return pane("Connexions", `<div class="sp-note">lecture des comptes…</div>`);
  const cl = c.claude || {}, waiting = c.login && !connFlow ? c.login : null;
  const w = (S.quota || {}).week || {};
  const claude = pane("Claude Code", `<p class="small muted" style="margin-top:0">Le compte que lisent la jauge de quota et le pacing (<code>bin/usage</code>), un seul compte à la fois ; les sessions, elles, tournent sous omp (plus bas).</p>
    ${cl.error ? row("État", chip("warn", "inconnu")) + `<p class="small">${esc(cl.error)}</p>`
      : row("État", cl.logged_in ? chip("ok", "connecté") : chip("bad", "déconnecté"))
        + (cl.logged_in ? row("Compte", esc(cl.account) || "—") + row("Méthode", esc([cl.method, cl.provider].filter(Boolean).join(" · ")) || "—")
          + row("Abonnement", esc(cl.subscription) || "—") + row("Jauge Semaine", w.utilization != null ? `${Math.round(w.utilization)} %` : "inconnue") : "")}
    ${waiting && waiting.engine === "claude" ? `<p class="small muted">Une connexion attend son code depuis ${esc(ago(waiting.at))} (lancée ailleurs) ; « Connecter » la remplace.</p>` : ""}
    ${connFlowBox("claude")}
    ${remote ? lanOnly : `<div class="conn-acts">
      <button class="${cl.logged_in ? "small" : "primary"}" ${busy["conn-claude"] ? "disabled" : ""} onclick="connLogin('claude')">${busy["conn-claude"] ? "Lancement…" : cl.logged_in ? "Changer de compte" : "Connecter"}</button>
      ${cl.logged_in ? `<button class="small" ${busy["conn-logout"] ? "disabled" : ""} onclick="connLogout()">${busy["conn-logout"] ? "Déconnexion…" : "Déconnecter"}</button>` : ""}${reload}</div>
      ${cl.logged_in ? `<p class="small muted">Déconnecter : la jauge et le pacing n'ont plus de compte à lire, le quota devient inconnu (le maestro passe en scout) jusqu'à une nouvelle connexion.</p>` : ""}`}`);
  const o = c.omp || {}, accs = o.accounts || [];
  const pct = (v, at, l) => v == null ? "—" : `<span title="${l}${left(at) ? ` : remise à zéro dans ${esc(left(at))}` : ""}">${Math.round(v)} %</span>`;
  const omp = pane("omp", `<p class="small muted" style="margin-top:0">Les comptes Anthropic connectés dans omp, sous lesquels tournent les sessions.</p>
    ${o.error ? `<p class="small">${chip("warn", "inconnu")} ${esc(o.error)}</p>`
      : accs.length ? `<div class="sig"><span class="muted">Compte</span><b class="muted">semaine · 5 h</b></div>`
        + accs.map(a => row(`<code>${esc(a.account) || "?"}</code>`, `${pct(a.week, a.week_resets, "semaine")} · ${pct(a.five_hour, a.five_hour_resets, "fenêtre de 5 h")}`)).join("")
      : `<div class="empty">Aucun compte Anthropic dans omp.</div>`}
    ${waiting && waiting.engine === "omp" ? `<p class="small muted">Une connexion attend son code depuis ${esc(ago(waiting.at))} (lancée ailleurs) ; « Ajouter un compte » la remplace.</p>` : ""}
    ${connFlowBox("omp")}
    ${remote ? lanOnly : `<div class="conn-acts"><button class="${accs.length ? "small" : "primary"}" ${busy["conn-omp"] ? "disabled" : ""} onclick="connLogin('omp')">${busy["conn-omp"] ? "Lancement…" : "Ajouter un compte"}</button>${reload}</div>
      <p class="small muted">Retirer un compte d'omp : <code>/logout</code> dans omp, il n'a pas de commande pour ça.</p>`}`);
  return claude + omp;
}

// Réglages › Routines (proposal 2026-10-04-d52): the auto objectives (operating/routines.json, bin/console
// POST /api/routines), each a goal and its measure, never a procedure: the agent chooses where and how.
// Each auto mail names the active one with the fewest runs over 7 days per weight (haute 3, normale 2,
// basse 1: bin/tick auto_wake). The switch cuts or restores one at once; none is deleted. Its file scope
// (`paths`, Director 2026-10-05, ask 1908e8d7a7 B): what its chantiers may change besides AUTO_PATHS, one
// path per line, refused by the console when protected (bin/lib/auto_scope.py).
// Proposal 2026-10-06-d11: full width; on top « Marche », the auto mode (the `auto` of POST /api/workers,
// autoModeSend), the auto chantiers at once (`auto_max`, autoMaxSend, proposal 2026-10-07-d15) and the open
// auto lots (S.releases, kind auto); then one section per `category` (free text,
// ≤ 30 characters; none: « Sans catégorie »), its objectives as compact tiles, a click unfolds one tile's
// form in place (choice.rtOpen: its id, or "new" for « Nouvel objectif »), filter chips above
// (choice.rtFilter: a category, "on" or "off").
const ROUTINE_PRIO = ["haute", "normale", "basse"], ROUTINE_F = ["title", "goal", "category", "priority", "paths"];
const ROUTINE_NONE = "Sans catégorie", ROUTINE_PRIO_CHIP = {haute: "acc", normale: "", basse: "wait"};
const routineCat = o => String(o.category || "").trim() || ROUTINE_NONE;
function routineLots() {
  if (!S.releases) return `<div class="sp-note">GitHub pas encore lu.</div>`;
  const lots = S.releases.filter(isAuto), pl = (n, w) => `${n} ${w}${n > 1 ? "s" : ""}`;
  const chip = {ok: "ok", bad: "bad", cur: "warn", todo: ""};
  return lots.map(rel => {
    const merged = rel.prs.filter(p => p.state === "MERGED").length, open = rel.prs.filter(p => p.state === "OPEN").length;
    const [cls, txt] = rel.merged_main ? ["ok", `mergé dans main ${dayhm(rel.merged_main.merged)}`] : lotStepStates(rel).ship;
    const main = rel.to_main ? `<a href="${esc(rel.to_main.url)}" target="_blank" rel="noopener">PR vers main #${rel.to_main.number}</a>`
      : rel.merged_main ? `<a href="${esc(rel.merged_main.url)}" target="_blank" rel="noopener">#${rel.merged_main.number}</a>` : "pas de PR vers main";
    return `<div class="sp-row" style="flex-wrap:wrap"><span>Lot <code>${esc(rel.branch)}</code> ${lotClosedChip(rel)}· échéance ${esc(frDay(rel.date))}</span>
      <b>${pl(merged, "PR")} fusionnée${merged > 1 ? "s" : ""} · ${pl(open, "ouverte")} · ${main}
        <span class="chip ${chip[cls] || ""}">${esc(txt)}</span><a href="#releases/${esc(rel.version)}">ouvrir le lot →</a></b></div>`;
  }).join("") || `<div class="sp-row"><span>Lot auto</span><b>aucun lot ouvert</b></div>`;
}
function routinesPanel() {
  const all = S.routines || [], w = S.workers_cfg, open = choice.rtOpen, f = choice.rtFilter;
  const cats = [...new Set(all.map(routineCat))].sort((a, b) => (a === ROUTINE_NONE) - (b === ROUTINE_NONE));   // as in the catalogue, none last
  const prio = k => `<label class="small">Priorité <select data-draft="${k}-priority">${ROUTINE_PRIO.map(v => `<option value="${v}">${v}</option>`).join("")}</select></label>`;
  const fields = (k, b) => `<input type="text" maxlength="80" data-draft="${k}-title" placeholder="L'objectif : « Monter la couverture du backend »">
    <textarea maxlength="600" data-draft="${k}-goal" placeholder="Ce qui compte comme progrès et comment le mesurer : « la couverture pytest --cov d'un module avant/après »"></textarea>
    <textarea rows="2" data-draft="${k}-paths" title="Les fichiers que ses concerts peuvent changer en plus d'AUTO_PATHS : un chemin par ligne depuis la racine d'inklyne, un dossier finit par /. Jamais un chemin protégé (auth, facturation, migrations, infra, prompts IA). Vide : AUTO_PATHS seulement."
      placeholder="Périmètre en plus d'AUTO_PATHS (facultatif), un chemin par ligne : « backend/pyproject.toml », « backend/app/core/ »"></textarea>
    <div><label class="small">Catégorie <input type="text" maxlength="30" list="rt-cats" data-draft="${k}-category" placeholder="${ROUTINE_NONE}" style="width:14rem"></label>${prio(k)}${b}</div>`;
  const cancel = () => `<button class="small" onclick="routineOpen(null)">Annuler</button>`;
  const marche = `<section class="panel" style="padding:1rem;margin-bottom:16px"><h2 class="sec">Marche</h2>
    ${w ? `<div class="sp-row rt-run"><span>Concerts auto</span><b><select aria-label="Concerts auto" ${busy["auto-mode"] ? "disabled" : ""} onchange="autoModeSend(this.value)">${AUTO_MODES.map(([v, l]) =>
      `<option value="${v}" ${w.auto === v ? "selected" : ""}>${esc(l)}</option>`).join("")}</select>
      <label class="small"><input type="number" aria-label="Concerts auto à la fois" min="1" max="${esc(w.pool - w.improve)}" step="1" value="${esc(w.auto_max)}" style="width:4rem"
        ${busy["auto-max"] ? "disabled" : ""} onchange="autoMaxSend(this.value)"> à la fois</label></b></div>` : `<div class="sp-row"><span>Concerts auto</span><b>réglages des concerts pas encore lus</b></div>`}
    ${routineLots()}
    <div class="sp-note">Concerts auto (tests sur auto/&lt;date&gt;, quand la semaine projette du quota perdu) : coupés, même sous « Tout consommer » ;
      ou seulement tant que plus de concerts sont libres que ceux gardés pour la release (AUTO_IDLE_KEEP, 1) ; ou toujours, le quota seul décide.
      Au plus « à la fois » en même temps (de 1 au plafond des concerts${w ? `, ${esc(w.pool - w.improve)}` : ""} ; au moins 3 sous « Tout consommer »), un départ par drive au plus. Ceux déjà lancés finissent.</div></section>`;
  const fchip = (v, label) => `<button class="chip ${f === v ? "acc" : ""}" aria-pressed="${f === v}" onclick="choice.rtFilter=${f === v ? "null" : esc(JSON.stringify(v))};render()">${esc(label)}</button>`;
  const nk = "rt-new";
  if (drafts[nk + "-priority"] == null) drafts[nk + "-priority"] = "normale";
  const head = `<section class="panel" style="padding:1rem;margin-bottom:16px">
    <div class="sp-row" style="padding-top:0;border-bottom:0"><h2 class="sec" style="margin:0">Objectifs</h2>
      ${open === "new" ? "" : `<button class="primary" onclick="routineOpen('new')">＋ Nouvel objectif</button>`}</div>
    <p class="small muted" style="margin-top:0">Les sujets dont la Guildery se saisit seule quand la semaine finirait avec du quota perdu (concerts auto, ci-dessus) :
      des objectifs, pas des recettes ; l'agent qui en traite un choisit où et comment, mesure avant/après. Chaque mail auto prend l'objectif actif
      qui a le moins tourné sur 7 jours au regard de sa priorité (haute ×3, normale ×2, basse ×1). Le périmètre : les tests (AUTO_PATHS), plus celui que tu
      fixes sur l'objectif (hors chemins protégés), toujours fusionné sur auto/&lt;date&gt; puis par toi dans main.</p>
    <div class="rt-filters">${cats.map(c => fchip(c, c)).join("")}<span class="rt-sep"></span>${fchip("on", "Actifs")}${fchip("off", "Coupés")}</div>
    <datalist id="rt-cats">${cats.filter(c => c !== ROUTINE_NONE).map(c => `<option value="${esc(c)}"></option>`).join("")}</datalist>
    ${open === "new" ? `<div class="form" data-key="${nk}">${fields(nk, `<button class="primary" ${busy[nk] ? "disabled" : ""} onclick="routineSave()">Créer</button>${cancel()}`)}</div>` : ""}</section>`;
  const tile = o => { const k = "rt-" + o.id, l = o.last, n = o.runs_7d || 0, tot = o.runs_total || 0, on = open === o.id;
    const lastFull = l ? `dernier ${dayhm(l.at)}${l.target ? ` sur ${l.target}` : ""}${l.pr ? ` · PR #${l.pr}` : l.issue ? ` · #${l.issue}` : ""}` : "";   // the clamped line, whole
    if (on) for (const x of ROUTINE_F) if (drafts[`${k}-${x}`] == null) drafts[`${k}-${x}`] = x === "paths" ? (o.paths || []).join("\n") : o[x] || "";
    return `<div class="rt-tile ${on ? "open" : ""} ${o.enabled ? "" : "off"}" data-key="${k}">
      <div class="rt-sum" role="button" tabindex="0" aria-expanded="${on}" title="${on ? "Replier" : "Modifier l'objectif"}"
        onclick="if(!event.target.closest('a,button'))routineOpen(${on ? "null" : `'${o.id}'`})" onkeydown="if(event.key==='Enter'&&event.target===this)this.click()">
        <div class="rt-top"><b>${esc(o.title)}</b><span class="chip ${ROUTINE_PRIO_CHIP[o.priority] || ""}">${esc(o.priority || "normale")}</span>
          <button class="power" role="switch" aria-checked="${!!o.enabled}" aria-label="Objectif actif" ${busy[k + "-on"] ? "disabled" : ""}
            onclick="routineToggle('${o.id}', ${!o.enabled})" title="${o.enabled ? "Actif : clique pour le couper (plus aucun run auto)" : "Coupé : clique pour le rendre aux runs auto"}"><span class="sw"></span></button></div>
        <div class="small muted">${n} run${n > 1 ? "s" : ""} sur 7 j · ${tot} au total</div>
        <div class="small muted rt-last" title="${esc(lastFull)}">${l ? `dernier ${esc(dayhm(l.at))}${l.target ? ` sur ${esc(l.target)}` : ""}${l.pr ? ` · PR ${ghRef(l.pr)}` : l.issue ? ` · ${ghRef(l.issue)}` : ""}` : "jamais lancé"}</div></div>
      ${on ? `<div class="form">${fields(k, `<button class="primary" ${busy[k] ? "disabled" : ""} onclick="routineSave('${o.id}')">Enregistrer</button>${cancel()}`)}</div>` : ""}</div>`; };
  const shown = all.filter(o => !f || (f === "on" ? o.enabled : f === "off" ? !o.enabled : routineCat(o) === f));
  const sections = cats.map(c => { const mine = shown.filter(o => routineCat(o) === c);
    return mine.length ? `<section class="panel" style="padding:1rem;margin-bottom:16px" data-key="rt-cat-${esc(c)}"><h2 class="sec">${esc(c)} <span class="small muted">· ${mine.length}</span></h2>
      <div class="rt-grid">${mine.map(tile).join("")}</div></section>` : ""; }).join("");
  return marche + head + (sections || `<div class="empty">${all.length ? "Aucun objectif pour ce filtre." : "Aucun objectif."}</div>`);
}
// One form open at a time (an objective's id, or "new"): the one left loses its drafts, so it refills from its
// objective when reopened.
function routineOpen(id) {
  const cur = choice.rtOpen;
  if (cur && cur !== id) ROUTINE_F.forEach(f => delete drafts[`rt-${cur}-${f}`]);
  choice.rtOpen = id;
  render();
}
// The saved objective replaces its tile's until the next state (its runs kept), so the fields refill from it;
// a scope or category emptied is absent from it, so none is kept from before.
function routineKeep(o) {
  const all = S.routines = S.routines || [], i = all.findIndex(x => x.id === o.id);
  if (i < 0) all.push({...o, runs_7d: 0, runs_total: 0, last: null}); else all[i] = {...all[i], paths: [], category: "", ...o};
}
function routineSave(id) {
  const k = id ? "rt-" + id : "rt-new", text = f => String(drafts[`${k}-${f}`] ?? "").trim();
  const body = Object.fromEntries(ROUTINE_F.map(f => [f, f === "paths" ? text(f).split(/[\s,]+/).filter(Boolean) : text(f)]));
  send(k, "/api/routines", id ? {id, ...body} : body, r => {
    routineKeep(r.routine);
    ROUTINE_F.forEach(f => delete drafts[`${k}-${f}`]);
    if (choice.rtOpen === (id || "new")) choice.rtOpen = null;
    if (!id) toast(`Objectif « ${r.routine.title} » créé, actif.`);
  });
}
function routineToggle(id, enabled) {
  send(`rt-${id}-on`, "/api/routines", {id, enabled}, r => routineKeep(r.routine));
}

// ------------------------------------------------------------- clickable cards

const emblem = (id, cls = "") => `<img class="emb ${cls}" src="${esc(imgUrl("departments/" + id))}" alt="" onerror="this.remove()">`;
function findPR(n) { for (const r of S.releases || []) { const p = r.prs.find(x => x.number === n); if (p) return [p, r]; } return [null, null]; }
function findIssue(n) { for (const r of S.releases || []) { const i = r.issues.find(x => x.number === n); if (i) return [i, r]; } return [null, null]; }
// A click on a card opens its detail + private thread, unless it hit a control.
function openCard(ev, t) {
  if (ev.target.closest("a,button,summary,details,textarea,input,label,select")) return;
  openThread(t);
}
const cardClick = t => `onclick="openCard(event, ${esc(JSON.stringify(t))})"`;
function ticketDemos(n, ds = demosOf(n)) {
  return ds.length ? `<div style="margin:.6rem 0"><b class="small">Démos</b> <a class="small" href="#demos/pr-${n}">ouvrir dans Démos →</a>${demoBlock(ds)}</div>` : "";
}
// « Pourquoi ? » (proposal 2026-10-08-d6): why the work is made, from the issues behind a drawer (their `reason`, read by
// attach_proofs from their why:/trace: line, Grill (Director) lines, ## Problem), folded under opened["why"+n]; each issue
// as « #N titre » then its lines, escaped; none written says so rather than inventing one.
function whyBlock(n, issues, none) {
  const k = "why" + n, open = !!opened[k], any = issues.some(i => (i.reason || []).length);
  const body = any ? issues.map(i => `<div style="margin:.2rem 0"><b>#${i.number}</b> ${esc(i.title)}
      ${(i.reason || []).length ? `<ul style="margin:.2rem 0;padding-left:1.2rem">${i.reason.map(l => `<li>${linkify(l, S.repo)}</li>`).join("")}</ul>` : `<div class="muted">Pas de raison écrite.</div>`}</div>`).join("")
    : `<span class="muted">${esc(none)}</span>`;
  return `<div style="margin:.3rem 0"><button type="button" class="small ${open ? "sel" : ""}" aria-expanded="${open}" onclick="opened['${k}']=!opened['${k}'];render()">Pourquoi ?</button>
    ${open ? `<div class="small panel" style="padding:8px 12px;margin-top:.3rem">${body}</div>` : ""}</div>`;
}
function renderDetail(t) {
  const [kind, ref] = [t.id.split("-")[0], t.id.slice(t.id.indexOf("-") + 1)];
  if (kind === "pr") {
    const [pr, rel] = findPR(+ref);
    if (!pr) return "";
    const [st, why] = prStage(pr);
    return `<div class="detail"><div class="t"><a href="${esc(pr.url)}" target="_blank">#${pr.number}</a> ${esc(pr.title)}</div>
      <div class="meta"><span class="chip">${esc(rel.version)}</span><span class="chip">${esc(stageLabel(st))}</span>
        ${diffChip(pr, true)}
        ${pr.ci === "failing" ? `<span class="chip bad">CI rouge : ${esc((pr.ci_failing || []).join(", "))}</span>` : pr.ci === "ok" ? `<span class="chip ok">CI ok</span>` : ""}
        ${(pr.issues || []).map(n => `<a class="chip" href="https://github.com/${S.repo}/issues/${n}" target="_blank">#${n}</a>`).join("")}${proofChip(pr.proof)}</div>
      <div class="small muted">${esc(why)} · branche <button type="button" class="copy" data-copy="${esc(pr.head)}" title="copier le nom de la branche"><code>${esc(pr.head)}</code></button></div>
      ${pr.tldr ? `<p class="small"><b>TL;DR</b> ${esc(pr.tldr)}</p>` : `<p class="small muted">Pas de TL;DR dans la PR.</p>`}
      ${whyBlock(pr.number, (pr.issues || []).map(n => rel.issues.find(i => i.number === n)).filter(Boolean), "Pas de raison écrite dans ses issues")}
      ${pr.size ? `<div class="small muted">${esc(pr.size)}</div>` : ""}
      ${pr.review ? `<p class="small"><a href="${esc(pr.review.url)}" target="_blank">Revue Guildery</a> du ${dayhm(pr.review.at)} · ${esc(pr.review.verdict)}</p>` : ""}
      ${itemSessions(prKeys(pr), pr)}${ticketDemos(pr.number, prDemos(pr))}
      ${st !== "merged" ? verdictBox(pr, rel) : `<div class="small muted">Intégrée ${dayhm(pr.merged)}.</div>`}${proofStatus(pr)}</div>`;
  }
  if (kind === "issue") {
    const [i, rel] = findIssue(+ref);
    if (!i) return "";
    const key = "gest" + i.number, sel = choice[key], pooled = inPool(i, rel);
    const opts = Object.entries(GESTURES).filter(([k]) => k !== "grill" || rel.kind !== "auto").map(([k, G]) => {
      const to = gestTo(k), w = !!to && gestWaits(i, to);
      return `<button class="small ${sel === k ? "sel" : ""}" ${busy[key] || w ? "disabled" : ""} ${w ? `title="Demande envoyée : en attente de ${esc(nameOf(to))}"` : ""} onclick="issuePick(${i.number},'${k}')">${k === "grill" && pooled ? "Retirer du grill" : G.l}</button>`; }).join("");
    // « Bloquée »: what it waits on (blockedWhy) and its group's head, « Débloquer » opening that blocker's thread (pipeline)
    const covered = new Set(rel.prs.flatMap(p => p.issues || []));
    const g = i.state === "OPEN" && !covered.has(i.number) && issueStage(i, rel) === "blocked"
      && blockGroups(rel.issues.filter(x => x.state === "OPEN" && !covered.has(x.number) && issueStage(x, rel) === "blocked")).find(g => g.items.includes(i));
    return `<div class="detail issued"><div class="t"><a href="${esc(i.url)}" target="_blank">#${i.number}</a> ${esc(i.title)}</div>
      <div class="meta"><span class="chip">${esc(rel.version)}</span><span class="chip">${esc(i.state === "OPEN" ? "ouverte" : "fermée")}</span>${(i.labels || []).map(l => `<span class="chip">${esc(l.name)}</span>`).join("")}${proofChip(i.proof)}${i.who ? whoChip(i.who) : ""}${gestChips(i)}</div>
      <div class="small muted">Aucune PR ne la traite encore.</div>${whyBlock(i.number, [i], "Pas de raison écrite dans l'issue")}${issueWhy(g ? {...i, ...blockedWhy(i), reply: ""} : i)}${g ? blockHead(rel, g) : ""}${itemSessions([i.number])}${ticketDemos(i.number)}
      <div class="opts">${opts}</div>
      ${sel ? `<div class="form">${sel === "go" ? proofRow(i.number) : ""}<textarea data-draft="${key}" placeholder="${esc(GESTURES[sel].ph)}"></textarea>
        <div><button class="primary small" ${busy[key] ? "disabled" : ""} onclick="sendGesture(${i.number})">${sel === "grill" ? "Mettre au grill" : "Envoyer"}</button>
        <button class="small" onclick="choice['${key}']=null;render()">annuler</button></div></div>` : ""}</div>`;
  }
  if (kind === "ask") {
    const a = (S.asks.open || []).find(x => x.key === ref);
    if (a) return `<div class="detail">${askCard(a)}${itemSessions([t.id])}</div>`;
    const c = (S.asks.closed || []).find(x => x.key === ref);   // ticked: the conversation goes on
    return c ? `<div class="detail"><div class="meta"><span class="chip ok">ask fermée</span></div><div class="small">${linkify(c.raw, S.repo)}</div></div>` : "";
  }
  if (kind === "proposal") { const i = (S.improvements || []).find(x => x.id === ref); return i ? impDetail(i) : ""; }
  if (kind === "release") {
    const rel = (S.releases || []).find(r => r.version === ref);
    if (!rel) return "";
    const open = rel.prs.filter(p => p.state === "OPEN"), v = rel.version, build = stepRuns(rel, "build");
    const steps = ["release", "scope", "grill", "review", "straighten"].map(p => `${p}-${v}`);
    return `<div class="detail"><div class="t">Release ${esc(v)}</div>
      <div class="small">${rel.prs.length - open.length}/${rel.prs.length} PRs intégrées${issueLine(rel)}${rel.to_main ? ` · <a href="${esc(rel.to_main.url)}" target="_blank">PR vers main #${rel.to_main.number}</a>` : ""}</div>
      <ul class="small">${open.map(p => `<li><a href="#" onclick="event.preventDefault();openThread(${esc(JSON.stringify({id: "pr-" + p.number, to: "governor", title: "PR #" + p.number}))})">#${p.number}</a> ${esc(p.title)} — <span class="muted">${esc(prStage(p)[1])}</span></li>`).join("")}</ul>
      ${itemSessions(steps)}
      ${build.length ? `<div style="margin:.8rem 0"><b class="small">Concerts en cours</b>${build.map(liveSession).join("")}</div>` : ""}</div>`;
  }
  return "";
}

// ------------------------------------------------------------- conversations

// One machinery for every conversation with the Director (bin/converse): the
// governor's main chat, a department, a release, a card. A subject (dept-<id>,
// pr-<n>, release-<x>, …) holds any number of conversations: `<subject>` (the
// first) and `<subject>-<YYYYmmdd-HHMMSS>`. Each turn resumes the previous
// session of its conversation; the header says which model answers, how full
// its context is and what it cost. A new conversation starts blank.
// S.threads carries the 40 most recently active conversations in full; older
// ones are only in S.thread_index and fetched once opened (again if they grew).
const fetched = {};
const threadInfo = id => (S.thread_index || []).find(t => t.id === id);
function threadMsgs(id) {
  const t = threadInfo(id);
  if (!t || t.loaded) return (S.threads || []).filter(m => m.thread === id);
  const f = fetched[id];
  if (!f || f.count !== t.count) {
    fetched[id] = {count: t.count, msgs: f ? f.msgs : []};
    fetch("/api/thread?id=" + encodeURIComponent(id)).then(r => r.json()).then(j => { fetched[id].msgs = j; render(); }).catch(() => {});
  }
  return fetched[id].msgs;
}
const convsOf = subj => (S.thread_index || []).filter(t => t.subject === subj);
const convCur = {};   // subject → the conversation picked (memory only: a reload shows the latest)
function newConv(subj) {
  const p = new Intl.DateTimeFormat("sv-SE", {timeZone: "Europe/Paris", year: "numeric", month: "2-digit", day: "2-digit",
    hour: "2-digit", minute: "2-digit", second: "2-digit"}).format(new Date()).replace(/\D/g, "");   // YYYYmmddHHMMSS
  return convCur[subj] = `${subj}-${p.slice(0, 8)}-${p.slice(8)}`;
}
const liveConvs = subj => convsOf(subj).filter(t => !t.archived);
const curConv = subj => convCur[subj] || (liveConvs(subj)[0] || {}).id || newConv(subj);
// Whether the model answered last in the conversation of `subj` shown (curConv without creating one): its ✓.
const answered = subj => !!((convCur[subj] ? threadInfo(convCur[subj]) : liveConvs(subj)[0]) || {}).answered;
const answeredMark = subj => answered(subj)
  ? `<span class="answered" title="le modèle a répondu" aria-label="le modèle a répondu">✓</span>` : "";
function pickConv(subj, id) { convCur[subj] = id; render(); }
// Who leads which conversation (state.workflows threads: operating/workflows.json, proposal 2026-10-05-d25): the
// thread whose prefix the subject has, the longest (grill-topic- before grill-).
const workflows = () => S.workflows || {};
function threadOf(subj) {
  const th = workflows().threads || {};
  const p = Object.keys(th).filter(x => subj.startsWith(x + "-")).sort((a, b) => b.length - a.length)[0] || "";
  return [p, th[p] || {}];
}
// Its lead; « owner »: the department a dept-<id> names, a topic grill's owner (else the first topic owner).
function agentOf(subj) {
  const [p, k] = threadOf(subj);
  if (k.lead !== "owner") return k.lead || "governor";
  return p === "grill-topic" ? (topicOf(subj.slice(6)) || {}).owner || topicDepts()[0] || "governor" : subj.slice(p.length + 1);
}
// Conversations with several voices: the lead (agentOf) answers by default; he
// picks another voice above the composer or starts with « @<id> ». A cadrage or
// a grill: Product leads, the others give their view (department.md *Cadrage*,
// *Grill*); any other department that spoke in the thread joins the list.
function voicesOf(subj, msgs) {
  const base = threadOf(subj)[1].voices || [];
  if (!base.length) return [];
  const spoke = msgs.flatMap(m => [m.from, m.to]).filter(id => id && id !== "governor" && deptOf(id));
  return [...new Set([...base, ...spoke])];
}
const convTo = {};   // conversation → the voice picked for the next message (memory only)
const roleOf = a => a === "governor" ? "governor" : a === "committee" ? "committee" : "dept-" + a;
const deptOf = id => (S.roster || []).find(d => d.id === id);
const nameOf = id => id === "committee" ? "le comité" : (deptOf(id) || {}).name || id;
const settingsOf = id => (S.conversations || {})[id] || {};
function convPanel(subj, o = {}) {
  const id = curConv(subj), t = threadInfo(id), msgs = threadMsgs(id), list = liveConvs(subj), arch = convsOf(subj).filter(c => c.archived);
  const agent = agentOf(subj), dept = deptOf(agent), k = "th-" + id, main = subj === "dept-governor";
  const voices = voicesOf(subj, msgs), to = convTo[id] || agent;
  // Who has a message waiting for its turn (in a cadrage, possibly several voices at once).
  const pend = [...new Set(msgs.filter(m => m.inbound && !m.handled).map(m => m.to || agent))], waiting = pend.length > 0;
  const working = (t && t.running) || pend.some(a => (S.running_roles || []).includes(roleOf(a)));
  const pct = t && t.context_pct != null ? t.context_pct : null, warn = pct != null && pct >= S.context_warn_pct;
  // What the next reply runs on (bin/converse): the conversation's setting, else
  // the department's default, else guildery.conf's. A card of the board
  // (proposal-*) skips the department's default for slow/high (bin/converse:39-42).
  const st = settingsOf(id), models = S.models || {}, card = subj.startsWith("proposal-");
  const dd = card ? {model: "slow", effort: "high"} : (S.dept_defaults || {})[agent] || {};
  const model = models[st.model || dd.model] || S.default_model, effort = st.effort || dd.effort || "";
  const ddLabel = dd.model || dd.effort ? ` ${card ? "des cartes" : "du département"} (${[dd.model ? models[dd.model] : S.default_model, dd.effort].filter(Boolean).join(" · ")})` : "";
  const byId = Object.fromEntries(msgs.filter(m => m.message_id).map(m => [m.message_id, m]));
  const author = m => m.who === "director" ? "Toi" : m.from && m.from !== "guildery" ? nameOf(m.from) : main || agent === "governor" ? "Maestro" : nameOf(agent);
  const tags = m => [main && m.via && `<span class="chip">${esc(m.via)}</span>`,
    m.model && `<span class="chip" title="modèle de cette réponse">🤖 ${esc(m.model)}${m.effort ? " · " + esc(m.effort) : ""}</span>`,
    m.summary && `<button class="chip acc" style="border:0" onclick="openSummary('${esc(m.summary)}')">📄 résumé</button>`,
    m.to && m.to !== agent && `<span class="chip" title="adressé à">→ ${esc(nameOf(m.to))}</span>`,
    m.inbound && !m.handled && `<span class="chip warn">${working ? "en lecture" : "en file"}</span>`,
    main && !m.inbound && m.who === "guildery" && !m.handled && `<span class="chip">pas encore posté sur Discord</span>`,
    m.ask && `<span class="chip vio">réponse à une ask</span>`, m.pr && `<span class="chip vio">PR #${esc(m.pr)}</span>`,
    m.grill && `<span class="chip vio">grill · ${esc(m.question)}</span>`, m.review && `<span class="chip vio">revue · ${esc(m.finding)}</span>`,
    m.proposal && `<span class="chip vio">proposition ${esc(m.proposal)}</span>`].filter(Boolean).join("");
  const committee = agent === "committee";   // minutes, not a conversation: read only
  const cfg = opened["cfg-" + id], q = s => esc(JSON.stringify(s));
  const row = c => `<div class="sig conv ${c.id === id ? "on" : ""}" onclick="pickConv('${esc(subj)}', '${esc(c.id)}')"><span>${dayhm(c.started)} · ${esc(c.title || "…")}</span>
        <b class="muted">${c.summary ? "📄 " : ""}${c.count} msg${c.context_pct != null ? ` · ${c.context_pct} %` : ""}</b></div>`;
  const sel = (name, cur, opts) => `<select onchange="setConv(${q(id)}, {${name}: this.value})">${opts.map(([v, l]) => `<option value="${esc(v)}" ${v === (cur || "") ? "selected" : ""}>${esc(l)}</option>`).join("")}</select>`;
  return `<div class="convh"><span class="small">${o.back ? `<button class="chip" style="border:0" onclick="${o.back}">← Conversations</button> ` : ""}${t ? `<b>${esc(o.title || t.title || "Conversation")}</b> <span class="muted">· depuis ${dayhm(t.started)}</span>`
        : `<b>Nouvelle conversation</b> <span class="muted">· ${esc(nameOf(agent))} repart de zéro</span>`}</span>
      <span class="chips">${o.tools || ""}${committee ? "" : `<button class="chip" style="border:0" title="Modèle et effort de la prochaine réponse : cliquer pour changer" onclick="opened['cfg-${esc(id)}']=!opened['cfg-${esc(id)}'];render()">🤖 ${esc(model)}${effort ? " · " + esc(effort) : ""} ⚙</button>`}
        <button class="chip" style="border:0" title="Voix de « écouter » : cliquer pour entendre les trois et choisir" onclick="opened.tts=!opened.tts;render()">🔊 ${esc(ttsName(ttsVoice()))}</button>
        ${MIC && !committee ? vmBtn(subj, id) : ""}
        ${pct != null ? `<span class="chip ${warn ? "warn" : ""}" title="${Math.round((t.context_tokens || 0) / 1000)}k / ${Math.round((t.context_window || 0) / 1000)}k tokens relus à chaque réponse">contexte ${pct} %</span>` : ""}
        ${t && t.cost ? `<span class="chip" title="${t.turns} tour${t.turns > 1 ? "s" : ""}">${usd(t.cost)}</span>` : ""}
        ${t && t.summary ? `<button class="chip acc" style="border:0" onclick="openSummary('${esc(t.summary)}')">📄 résumé</button>` : ""}
        ${committee ? "" : `<button class="small" ${t ? "" : "disabled"} onclick="newConv('${esc(subj)}');render()">＋ Nouvelle</button>`}</span></div>
    ${cfg && !committee ? `<div class="convcfg small">
      <label>Modèle ${sel("model", st.model, [["", `par défaut${ddLabel || ` (${S.default_model})`}`], ...Object.entries(models).map(([r, m]) => [r, m])])}</label>
      <label>Effort ${sel("effort", st.effort, [["", `par défaut${card ? ddLabel : dd.effort ? ` (${dd.effort})` : ""}`], ...(S.efforts || []).map(e => [e, e])])}</label>
      <span class="muted">pour les prochaines réponses${t ? " (changer de modèle relit tout l'historique une fois)" : ""}</span>
      ${t ? `<span class="acts"><button class="small" onclick="summarizeConv(${q(id)}, false)">📝 Résumer</button>
        <button class="small" onclick="summarizeConv(${q(id)}, true)">📝 Résumer et archiver</button>
        <button class="small" onclick="setConv(${q(id)}, {archived: ${!t.archived}})">${t.archived ? "Désarchiver" : "🗄 Archiver"}</button>
        <button class="small danger" onclick="deleteConv(${q(subj)}, ${q(id)}, ${t.count})">🗑 Supprimer</button></span>` : ""}</div>` : ""}
    ${opened.tts ? ttsPanel() : ""}
    ${!o.back && (list.length > 1 || (list.length && !t) || arch.length) ? `<details class="convlist" data-open="convs-${esc(subj)}" ${opened["convs-" + subj] ? "open" : ""}><summary class="small muted">Historique · ${list.length} conversation${list.length > 1 ? "s" : ""}${arch.length ? ` · ${arch.length} archivée${arch.length > 1 ? "s" : ""}` : ""}</summary>
      ${list.map(row).join("")}${arch.length ? `<div class="small muted" style="margin-top:.4rem">Archivées</div>${arch.map(row).join("")}` : ""}</details>` : ""}
    ${t && t.archived ? `<div class="banner small" style="margin:.5rem 1rem 0">Archivée le ${dayhm(t.archived)}. Y écrire la désarchive.</div>`
      : t && t.archive_after_summary ? `<div class="banner small" style="margin:.5rem 1rem 0">Résumé demandé : la conversation sera archivée une fois le résumé écrit.</div>` : ""}
    ${warn && !(t && t.archived) ? `<div class="banner warn small" style="margin:.5rem 1rem 0">Cette conversation remplit ${pct} % du contexte de ${esc(model)} : chaque réponse relit tout l'historique, elle devient plus lente et plus chère.
      <button class="small" onclick="summarizeConv(${q(id)}, true)">📝 Résumer et archiver</button> <button class="small" onclick="newConv('${esc(subj)}');render()">＋ Nouvelle conversation</button></div>` : ""}
    <div class="chat" id="${o.chatId || "chat"}" data-conv="${esc(id)}">${msgs.map(m => { const parent = main && m.reply_to && byId[m.reply_to];
      return `<div class="msg ${m.who}"><div class="h">${m.who === "director" ? emblem("director", "av") : dept ? emblem(m.from && deptOf(m.from) ? m.from : dept.id, "av") : ""}<b>${esc(author(m))}</b>${dayhm(m.at)}${tags(m)}${m.who === "guildery" && m.body ? speakBtn({thread: m.thread, message: m.file}, "🔊 écouter") : ""}
        ${parent ? `<span>↳ ${esc(parent.body.slice(0, 60))}…</span>` : ""}</div><div class="md">${md(m.attachments && m.attachments.length ? m.body.replace(/\n*📎 Pièces jointes[^\n]*(\n- .*)*$/, "") : m.body)}</div>${attList(m)}</div>`; }).join("")
      || `<div class="empty">${esc(o.empty || "Pose ta question.")}</div>`}
      ${waiting ? `<div class="msg"><div class="h"><span class="dot live"></span> ${working ? `${esc(pend.map(nameOf).join(", "))} ${pend.length > 1 ? "rédigent" : "rédige"}…` : "reçu : la réponse démarre au prochain battement (moins d'une minute)"}</div></div>` : ""}</div>
    ${committee ? "" : `<div class="composer" data-attach="${k}">${voices.length ? `<div class="voices small"><span class="muted">À :</span>${voices.map(a =>
        `<button class="chip ${a === to ? "acc" : ""}" style="border:0" onclick="convTo['${esc(id)}']='${esc(a)}';render()">${emblem(a, "av")}${esc(nameOf(a))}</button>`).join("")}</div>` : ""}<div class="atts">${(atts[k] || []).map((a, i) =>
        `<span class="att ${a.error ? "err" : ""}" title="${esc(a.error || "")}">${a.kind === "image" ? "🖼" : "📄"} ${esc(a.name)} <span class="muted">${a.up ? "envoi…" : a.error ? "refusé" : fsize(a.size)}</span><button title="retirer" onclick="dropAtt('${k}', ${i})">✕</button></span>`).join("")}</div>
      <textarea data-draft="${k}" placeholder="${esc(o.placeholder || "Écris… (Ctrl+Entrée)")}" onkeydown="if((event.ctrlKey||event.metaKey)&&event.key==='Enter')sendConv('${esc(subj)}')"></textarea>
      <div class="send"><label class="small" style="cursor:pointer" title="Joindre un fichier (images, pdf, md, txt, csv · 5 Mo, 5 fichiers) : ou glisse-le ici"><input type="file" multiple hidden accept="${ATT_ACCEPT}" onchange="addAtts('${k}', this.files); this.value=''">📎</label>
      <button class="primary" ${busy[k] || (atts[k] || []).some(a => a.up) ? "disabled" : ""} onclick="sendConv('${esc(subj)}')">Envoyer</button></div></div>`}`;
}
// Attachments (console only): each file is uploaded on pick or drop to
// /api/upload, which checks its type (extension and content) and size and
// stages it; the message then names the staged ids. The server re-checks all.
const ATT_ACCEPT = ".png,.jpg,.jpeg,.gif,.webp,.pdf,.md,.txt,.csv", ATT_MAX = 5, ATT_BYTES = 5 * 1024 * 1024;
const fsize = n => n >= 1048576 ? (n / 1048576).toFixed(1) + " Mo" : Math.max(1, Math.round(n / 1024)) + " Ko";
function attList(m) {
  if (!m.attachments || !m.attachments.length) return "";
  return `<div class="atts">${m.attachments.map(p => { const name = p.split("/").pop(), url = "/files/" + p.split("/").map(encodeURIComponent).join("/");
    return /\.(png|jpe?g|gif|webp)$/i.test(name) ? `<a href="${esc(url)}" target="_blank" rel="noopener" title="${esc(name)}"><img src="${esc(url)}" alt="${esc(name)}"></a>`
      : `<a class="att" href="${esc(url)}" target="_blank" rel="noopener">📄 ${esc(name)}</a>`; }).join("")}</div>`;
}
function addAtts(k, files) {
  const list = atts[k] = (atts[k] || []).filter(a => !a.error);
  for (const f of files) {
    if (list.length >= ATT_MAX) { alert(`${ATT_MAX} pièces jointes au plus par message.`); break; }
    const a = {name: f.name, size: f.size, kind: /^image\//.test(f.type) ? "image" : "file", up: true};
    if (!ATT_ACCEPT.split(",").some(x => f.name.toLowerCase().endsWith(x))) Object.assign(a, {up: false, error: "type refusé : images, pdf, md, txt, csv"});
    else if (f.size > ATT_BYTES) Object.assign(a, {up: false, error: "trop gros : 5 Mo au plus"});
    list.push(a);
    if (!a.up) continue;
    fetch("/api/upload?name=" + encodeURIComponent(f.name), {method: "POST", headers: {"Content-Type": "application/octet-stream", "X-Guildery": "1"}, body: f})
      .then(async r => { if (r.status === 401) return location.reload(); const j = await r.json().catch(() => ({}));
        if (!r.ok) throw new Error(j.error || r.statusText); Object.assign(a, j, {up: false}); })
      .catch(e => Object.assign(a, {up: false, error: e.message})).finally(render);
  }
  render();
}
function dropAtt(k, i) { (atts[k] || []).splice(i, 1); render(); }
for (const ev of ["dragover", "dragleave", "drop"]) document.addEventListener(ev, e => {
  const c = e.target.closest && e.target.closest(".composer[data-attach]");
  if (!c || !e.dataTransfer || ![...e.dataTransfer.types].includes("Files")) return;
  e.preventDefault();
  c.classList.toggle("drop", ev === "dragover");
  if (ev === "drop") addAtts(c.dataset.attach, e.dataTransfer.files);
});
// Dictation (proposal 2026-10-03-d52): a mic in the corner of every draft
// textarea, only in a secure context (HTTPS, bin/tls; on plain http the browser
// has no microphone). Click = record, click again = stop (3 min at most);
// bin/console /api/transcribe returns the text (Whisper on the host's GPU), put
// in the draft at the caret, never sent on its own. One recording at a time.
// Live (proposal 2026-10-04-d6): every MIC_LIVE_MS, when no pass is in flight,
// the recording so far goes to /api/transcribe?partial=1&from=<s>, a quick pass
// after the end of the last validated segment. Every segment but the last is
// validated (Whisper's VAD cuts at pauses), the last stays provisional; the
// draft shows both, read-only, « en direct… ■ » on the button, until « stop »,
// whose full pass replaces them. A failed pass (an unreadable partial
// recording, no worker) ends the live mode: the draft as it was, and the text at
// « stop » as before.
const MIC = !!(window.isSecureContext && navigator.mediaDevices && navigator.mediaDevices.getUserMedia && window.MediaRecorder);
const MIC_MAX_MS = 180000, MIC_MAX_BYTES = 4 * 1024 * 1024, MIC_LIVE_MS = 1500;
let dict = null;   // {k, rec, busy, live, base, at, done, from, tmp, pass}: the recording under way, then its transcription
function micWrap(t) {   // in a rendered template, before the patch
  const w = document.createElement("span"), b = document.createElement("button"), k = t.dataset.draft;
  const on = dict && dict.k === k, busy = on && dict.busy, live = on && dict.live && !!dict.rec;
  w.className = "dict"; t.replaceWith(w); w.append(t, b);
  if (live) t.setAttribute("readonly", "");   // the live text is the dictation's until « stop »
  b.type = "button"; b.dataset.mic = k; b.className = "mic" + (busy ? " busy" : on ? " rec" + (live ? " live" : "") : "");
  b.title = busy ? "Transcription en cours" : on ? (live ? "En direct : arrêter et finaliser" : "Arrêter et transcrire") : "Dicter : le texte arrive dans le brouillon, à relire";
  b.setAttribute("aria-label", b.title);
  b.disabled = !!dict && (!on || busy);
  b.textContent = busy ? "transcription…" : on ? (live ? "en direct… ■" : "■") : "🎙";
}
document.addEventListener("click", e => { const b = e.target.closest && e.target.closest("button[data-mic]"); if (b) dictate(b.dataset.mic); });
// Proposal 2026-10-04-d20: a branch pill (button[data-copy]) copies its value in one click. navigator.clipboard
// needs a secure context; the console served over plain http falls back to a hidden textarea + execCommand.
async function copyText(s) {
  if (navigator.clipboard && window.isSecureContext) try { await navigator.clipboard.writeText(s); return true; } catch {}
  const t = document.createElement("textarea");
  t.value = s; t.setAttribute("readonly", ""); t.style.cssText = "position:fixed;top:0;left:0;opacity:0";
  document.body.append(t); t.select();
  try { return document.execCommand("copy"); } catch { return false; } finally { t.remove(); }
}
document.addEventListener("click", e => {
  const b = e.target.closest && e.target.closest("button[data-copy]");
  if (!b) return;
  e.preventDefault(); e.stopPropagation();
  const v = b.dataset.copy;
  copyText(v).then(ok => toast(ok ? "Copié : " + v : "Copie impossible"));
});
function micError(msg) { ux({k: "error", tab: uxTab(tab), path: "/api/transcribe", msg}); toast("Dictée : " + msg); }
const draftEl = k => document.querySelector(`textarea[data-draft="${CSS.escape(k)}"]`);
async function dictate(k, vmStream) {   // vmStream: the voice mode's microphone (proposal 2026-10-05-d18), open before and after
  if (dict) { if (dict.k === k && !dict.busy && dict.rec && dict.rec.state === "recording") dict.rec.stop(); return; }
  let stream = vmStream;
  const d = dict = {k, busy: false, live: true, done: [], from: 0, tmp: "", pass: null};   // no second recording while the permission prompt is open
  if (!stream) try { stream = await navigator.mediaDevices.getUserMedia({audio: true}); }
  catch (e) { dict = null; render(); micError(e.name === "NotAllowedError" ? "micro refusé par le navigateur" : "pas de micro (" + e.name + ")"); return; }
  const type = MediaRecorder.isTypeSupported("audio/webm;codecs=opus") ? "audio/webm;codecs=opus" : "";
  const rec = new MediaRecorder(stream, type ? {mimeType: type} : {}), parts = [];
  const btype = () => (rec.mimeType || "audio/webm").split(";")[0];
  const timer = setTimeout(() => rec.state === "recording" && rec.stop(), MIC_MAX_MS);
  const tick = setInterval(() => {
    if (d.live && !d.pass && !d.wait && parts.length && rec.state === "recording") d.pass = dictPass(d, new Blob(parts, {type: btype()})).finally(() => { d.pass = null; });
  }, MIC_LIVE_MS);
  const v = drafts[k] ?? "", el = draftEl(k);
  d.rec = rec; d.base = v; d.at = el && el.value === v ? [el.selectionStart, el.selectionEnd] : [v.length, v.length];
  rec.ondataavailable = e => { if (e.data.size) parts.push(e.data); };
  rec.onstop = async () => {
    clearTimeout(timer); clearInterval(tick); if (!vmStream) stream.getTracks().forEach(t => t.stop());
    if (d.drop) { dict = null; render(); return; }   // the voice mode's noise, never his voice: nothing sent
    d.busy = true; render();
    await d.pass;   // one transcription at a time: the final one would be refused (429)
    try {
      const blob = new Blob(parts.splice(0), {type: btype()});
      if (blob.size > MIC_MAX_BYTES) throw new Error("enregistrement trop gros (4 Mo au plus)");
      const r = await fetch("/api/transcribe", {method: "POST", headers: {"Content-Type": blob.type, "X-Guildery": "1"}, body: blob});
      if (r.status === 401) { location.reload(); return; }
      const j = await r.json().catch(() => ({}));
      if (r.status === 403 && j.remote) { location.reload(); return; }
      if (!r.ok) throw new Error(j.error || r.statusText);
      d.text = j.text || "";
      if (d.live) dictFinal(d, d.text); else dictInsert(k, d.text);
    } catch (e) { micError(e.message + (d.live && (d.done.length || d.tmp) ? " (le texte en direct reste dans le brouillon)" : "")); }
    finally { dict = null; render(); if (d.end) d.end(d); }
  };
  rec.start(1000);   // a piece every second: the recording so far can be sent while it goes on
  render();
}
async function dictPass(d, blob) {   // one partial pass; never throws
  if (blob.size > MIC_MAX_BYTES) return dictLiveOff(d, "enregistrement trop gros");
  try {
    const r = await fetch(`/api/transcribe?partial=1&from=${d.from}`, {method: "POST", headers: {"Content-Type": blob.type, "X-Guildery": "1"}, body: blob});
    if (r.status === 429) return;   // the GPU is busy with another transcription: the next tick
    const j = await r.json().catch(() => ({}));
    if (!r.ok || !Array.isArray(j.segments)) throw new Error(j.error || r.statusText);
    if (!d.live) return;
    const segs = j.segments, last = segs.pop();
    if (segs.length) { d.done.push(...segs.map(s => s.text)); d.from = segs[segs.length - 1].end; }
    d.tmp = last ? last.text : "";
    const [v] = dictCompose(d.base, d.at, [...d.done, d.tmp].filter(Boolean).join(" "));
    drafts[d.k] = v;
    const el = draftEl(d.k);
    if (el) { el.value = v; fit(el); }
  } catch (e) { dictLiveOff(d, e.message); }
}
function dictLiveOff(d, why) {   // back to the plain dictation: the draft as it was, editable, the text at « stop »
  if (!d.live) return;
  d.live = false; drafts[d.k] = d.base;
  toast(`Dictée : pas de texte en direct (${why}) ; il arrivera à « stop ».`);
  render();
}
function dictFinal(d, text) {   // the full pass replaces the live text; nothing heard: the draft as it was
  text = text.trim();
  if (!text) toast("Dictée : rien entendu.");
  const [v, caret] = text ? dictCompose(d.base, d.at, text) : [d.base, d.at[1]];
  dictPut(d.k, v, caret);
}
function dictCompose(v, at, text) {   // v with text at `at`, spaced from its neighbours: [value, caret after text]
  const pre = v.slice(0, at[0]), post = v.slice(at[1]);
  const ins = text ? (pre && !/\s$/.test(pre) ? " " : "") + text + (post && !/^\s/.test(post) ? " " : "") : "";
  return [pre + ins + post, pre.length + ins.length];
}
function dictPut(k, v, caret) {
  drafts[k] = v;
  const el = draftEl(k);
  if (el) { el.value = v; el.focus(); el.setSelectionRange(caret, caret); }
}
function dictInsert(k, text) {   // at the caret (or the end)
  text = text.trim();
  if (!text) { toast("Dictée : rien entendu."); return; }
  const v = drafts[k] ?? "", el = draftEl(k);
  const [nv, caret] = dictCompose(v, el && el.value === v ? [el.selectionStart, el.selectionEnd] : [v.length, v.length], text);
  dictPut(k, nv, caret);
}
// Read-aloud (proposal 2026-10-03-d53): « écouter » on the Guildery's messages
// in the conversations. POST /api/speak {thread, message, voice}: the console
// reads its own copy of the message (Piper, on the host's GPU by default) and
// streams a WAV sentence by sentence; each piece plays as it arrives (Web Audio,
// plain http too), kept nowhere. One reading at a time: « stop », the pill's
// « ■ Arrêter », or « écouter » elsewhere, ends it. The voice, chosen by ear from three one-sentence samples
// (🔊 in a conversation's header), is kept in this browser.
const TTS = [["fr_FR-siwis-medium", "Siwis", 22050], ["fr_FR-upmc-medium", "UPMC", 22050], ["fr_FR-tom-medium", "Tom", 44100]];   // id, name, sample rate (its .onnx.json)
let speech = null;   // {key, ctl, ctx, playing, session?, what, said?}: the reading under way
const ttsVoice = () => store("ttsVoice") || S.voice_tts || TTS[0][0];
const ttsName = v => (TTS.find(x => x[0] === v) || [v, v])[1];
const speechKey = r => r.sample ? "sample:" + r.voice : r.thread + "/" + r.message;
function speakBtn(req, label) {   // req: {thread, message} or {sample: true, voice}
  const on = speech && speech.key === speechKey(req);
  return `<button class="chip ${on ? "acc" : ""}" style="border:0;cursor:pointer" data-speak="${esc(JSON.stringify(req))}" title="${on ? "Arrêter la lecture" : req.sample ? "Entendre cette voix" : `Écouter ce message (voix ${esc(ttsName(ttsVoice()))})`}">${on ? (speech.playing ? "■ stop" : "… stop") : label}</button>`;
}
function ttsPanel() {
  const cur = ttsVoice();
  return `<div class="convcfg small"><span class="muted">Voix de « écouter » :</span>${TTS.map(([v, n]) =>
    `<label><input type="radio" name="ttsv" ${v === cur ? "checked" : ""} onchange="store('ttsVoice', '${v}');warmVoice(true);render()"> ${n}</label>${speakBtn({sample: true, voice: v}, "▶ échantillon")}`).join("")}
    <span class="muted">gardée dans ce navigateur</span></div>`;
}
document.addEventListener("click", e => { const b = e.target.closest && e.target.closest("button[data-speak]"); if (b) listen(JSON.parse(b.dataset.speak)); });
// Proposal 2026-10-04-d10: Piper loaded (bin/voice speak-serve) at the Director's first sign of activity, so
// « écouter » starts in under a second: the page's load, its return to the foreground, a pointerdown or keydown
// more than 5 min after the last call; never the auto-refresh or the pushed state. At most one call every 5 min,
// except a voice chosen in 🔊; the worker lets the GPU go 10 min after the last.
let warmAt = 0;
function warmVoice(now) {
  if (!now && Date.now() - warmAt < 300000) return;
  warmAt = Date.now();
  const v = store("ttsVoice") || (S && S.voice_tts);   // ttsVoice(), before the first state: the console's default
  fetch("/api/voice/warm", {method: "POST", headers: {"Content-Type": "application/json", "X-Guildery": "1"}, body: JSON.stringify(v ? {voice: v} : {})}).catch(() => {});
}
document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible") warmVoice(); });
for (const ev of ["pointerdown", "keydown"]) document.addEventListener(ev, () => warmVoice(), {capture: true, passive: true});
function stopSpeech() {
  const sp = speech; speech = null;
  if (!sp) return;
  sp.ctl.abort();
  if (sp.out) sp.out.disconnect(); else sp.ctx.close().catch(() => {});   // the voice mode's context outlives the reading: only its output is cut
  if (sp.session) try { navigator.audioSession.type = sp.session; } catch (e) { /* stays « playback » */ }   // back to the page's own type: dictation records
  render(); speechPill();
}
// The pill (proposal 2026-10-04-d5), outside the views: what is read, preparing or reading, « ■ Arrêter ».
function speechPill() {
  const el = document.getElementById("speechpill"), sp = speech;
  document.documentElement.classList.toggle("speaking", !!sp);
  el.hidden = !sp;
  el.innerHTML = sp ? `<span class="what" title="${esc(sp.what)}">🔊 ${esc(sp.what)}</span><span class="st">${sp.playing ? "lecture" : "préparation…"}</span>
    <button onclick="stopSpeech()" title="Arrêter la lecture">■ Arrêter</button>` : "";
}
function speechWhat(req) {   // department, conversation, the message's first words; or the voice's sample
  if (req.sample) return "échantillon " + ttsName(req.voice);
  const t = threadInfo(req.thread), m = threadMsgs(req.thread).find(x => x.file === req.message);
  const ag = (m && m.from && m.from !== "guildery" && m.from) || (t && t.agent);
  const words = m ? m.body.replace(/[*#>_`|[\]]/g, " ").split(/\s+/).filter(Boolean).slice(0, 8).join(" ") : "";
  return [!ag || ag === "governor" ? "Maestro" : nameOf(ag), t && t.title, words && `« ${words}… »`].filter(Boolean).join(" · ");
}
const cat = (a, b) => { const c = new Uint8Array(a.length + b.length); c.set(a); c.set(b, a.length); return c; };
async function listen(req, modeCtx) {   // modeCtx: the voice mode's AudioContext (proposal 2026-10-05-d18), unlocked by its click
  const key = speechKey(req), again = speech && speech.key === key;
  stopSpeech();
  if (again) return;
  const AC = window.AudioContext || window.webkitAudioContext;
  if (!AC) { toast("Lecture : ce navigateur ne joue pas l'audio (Web Audio)."); return; }
  // iOS 17+ (navigator.audioSession): a « playback » session sounds even with the silent switch on; absent elsewhere.
  let session = null;
  try { if (navigator.audioSession && navigator.audioSession.type !== "playback") { session = navigator.audioSession.type; navigator.audioSession.type = "playback"; } } catch (e) { session = null; }
  // Proposal 2026-10-04-d11: the context at the voice's own rate, so nothing is resampled slice by slice; the device's rate if the browser refuses.
  const vr = (TTS.find(x => x[0] === (req.sample ? req.voice : ttsVoice())) || [])[2];
  let ctx, out = null;
  if (modeCtx) { ctx = modeCtx; out = ctx.createGain(); out.connect(ctx.destination); }
  else try { ctx = vr ? new AC({sampleRate: vr}) : new AC(); } catch (e) { ctx = new AC(); }
  const sp = speech = {key, ctl: new AbortController(), ctx, out, playing: false, session, what: speechWhat(req)};   // made in the click: allowed to sound
  ctx.resume().catch(() => {});
  // WebKit unlocks a context with a sound started in the click: one silent sample, before the fetch.
  try { const s = ctx.createBufferSource(); s.buffer = ctx.createBuffer(1, 1, ctx.sampleRate); s.connect(ctx.destination); s.start(0); } catch (e) { /* plays as before */ }
  // Proposal 2026-10-04-u1: when nothing sounds, say at which step, numbers and states only (never the text or the audio).
  const n = {bytes: 0, reads: 0, chunks: 0, s0: ctx.state};
  const silent = why => {
    if (sp.said || speech !== sp) return;
    sp.said = true;
    const msg = `aucun son joué, ${why} (${n.bytes} octets en ${n.reads} lectures, ${n.chunks} morceaux, contexte ${n.s0} → ${ctx.state})`;
    ux({k: "error", tab: uxTab(tab), path: "/api/speak", msg}); toast("Lecture : " + msg);
  };
  render(); speechPill();
  try {
    const r = await fetch("/api/speak", {method: "POST", signal: sp.ctl.signal, headers: {"Content-Type": "application/json", "X-Guildery": "1"},
      body: JSON.stringify(req.sample ? req : {...req, voice: ttsVoice()})});
    if (r.status === 401) { location.reload(); return; }
    if (!r.ok) { const j = await r.json().catch(() => ({})); if (r.status === 403 && j.remote) { location.reload(); return; } throw new Error(j.error || r.statusText); }
    const rd = r.body.getReader();
    // Proposal 2026-10-04-d11: the PCM gathered into slices of 1 s at least, each scheduled as soon as it is full (the rest with
    // the stream's end, or earlier if what is scheduled is about to run out), end to end to the sample: no seam per network piece.
    let head = new Uint8Array(0), rate = 0, odd = null, last = null, t0 = 0, off = 0, parts = [], len = 0;
    const flush = () => {
      if (!len) return;
      const buf = ctx.createBuffer(1, len, rate), ch = buf.getChannelData(0);
      let k = 0;
      for (const p of parts) { ch.set(p, k); k += p.length; }
      parts = []; len = 0;
      const src = ctx.createBufferSource();
      src.buffer = buf; src.connect(out || ctx.destination);
      if (!t0 || t0 + off / rate < ctx.currentTime + 0.05) { t0 = Math.ceil((ctx.currentTime + 0.05) * ctx.sampleRate) / ctx.sampleRate; off = 0; }   // first slice, or the stream fell behind
      src.start(t0 + off / rate); off += buf.length; last = src;
      if (++n.chunks === 1 && ctx.state !== "running") silent("contexte audio non démarré");
      if (!sp.playing) { sp.playing = true; render(); speechPill(); }
    };
    for (;;) {
      const {done, value} = await rd.read();
      if (speech !== sp) break;   // stopped: nothing more is scheduled
      if (done) { flush(); break; }
      n.reads++; n.bytes += value.length;
      let b = value;
      if (!rate) {   // bin/voice's WAV header: 44 bytes, the sample rate at 24, then 16-bit mono PCM
        head = cat(head, b);
        if (head.length < 44) continue;
        rate = new DataView(head.buffer).getUint32(24, true); b = head.subarray(44);
      }
      if (odd) { b = cat(odd, b); odd = null; }
      if (b.length % 2) { odd = b.slice(-1); b = b.subarray(0, b.length - 1); }
      if (!b.length) continue;
      const pcm = new Int16Array(b.slice().buffer), f = new Float32Array(pcm.length);
      for (let i = 0; i < pcm.length; i++) f[i] = pcm[i] / 32768;
      parts.push(f); len += f.length;
      if (len >= rate || (t0 && t0 + off / rate - ctx.currentTime < 0.25)) flush();
    }
    if (!n.chunks) silent(!n.bytes ? "réponse vide" : rate ? "aucun échantillon" : "en-tête WAV incomplet");
    if (last && speech === sp) await new Promise(res => { last.onended = res; });   // the button stays « stop » until the end
  } catch (e) {
    if (speech === sp) {   // not a stop
      const msg = e.name === "TypeError" ? "lecture interrompue" : e.message;
      ux({k: "error", tab: uxTab(tab), path: "/api/speak", msg}); toast("Lecture : " + msg);
    }
  } finally { if (speech === sp) stopSpeech(); }
}
// Voice conversation mode (proposal 2026-10-05-d18, a trial): « 🗣 conversation » in a conversation's header opens,
// on the Director's click only, the microphone (echo cancellation, noise suppression) and one AudioContext kept while
// the mode lasts; a second click, leaving the conversation or the page going to the background ends it; never kept
// from one visit to the next. A local meter (AnalyserNode, RMS above the room's noise for VM_VOICE_MS) says he
// speaks: a live dictation of the draft starts on the mode's stream (dictate), its partial passes only once his voice
// is confirmed, a noise dropped unsent. After VM_SILENCE_MS of silence, counted down on the button, the final pass
// then sendConv; a key or a click in the draft during the countdown cancels the send (the draft stays, the mode
// pauses until it is sent or emptied). During a reading nothing is recorded (Whisper would transcribe the Guildery's
// voice): only the level, at a threshold VM_BARGE times higher; his voice stops the reading and starts his turn. A
// message not his arriving in the open conversation after the activation is read on the mode's context, after his
// turn if he is speaking. At the end one ux event of counts and duration, never a word; the audio stays in memory.
const VM_VOICE_MS = 250, VM_SILENCE_MS = 2500, VM_SHOW_MS = 400, VM_MIN_RMS = 0.012, VM_BARGE = 3, VM_TYPED_MS = 1500;
let vm = null;   // {subj, id, k, ctx, stream, an, buf, timer, since, t, floor, voice, quiet, hold, typed, seen, queue, n, label}: the mode on
function vmBtn(subj, id) {
  const v = vm && vm.id === id ? vm : null;
  const [cls, label, title] = v ? vmState(v) : ["", "🗣 conversation", "Conversation vocale (essai) : micro ouvert, envoi après un silence, réponses lues"];
  return `<button class="chip vm ${v ? "on " + cls : ""}" style="border:0" data-vm="${esc(id)}" title="${esc(title)}" onclick="vmToggle(${esc(JSON.stringify(subj))})">${esc(label)}</button>`;
}
function vmState(v) {   // [class, label, title] of the mode's button
  const d = dict && dict.vm === v ? dict : null, stop = " · cliquer pour arrêter le mode";
  if (!v.an) return ["", "🗣 ouverture du micro…", "Autorise le micro" + stop];
  if (v.hold) return ["hold", "🗣 en pause", "Envoi annulé : le brouillon attend ton envoi, l'écoute reprend ensuite" + stop];
  if (d && d.busy) return ["talk", "🗣 transcription…", "Passe finale" + stop];
  if (d && !d.wait && v.quiet >= VM_SHOW_MS) return ["count", `🗣 envoi dans ${Math.ceil((VM_SILENCE_MS - v.quiet) / 1000)} s`, "Silence : envoi automatique ; une touche ou un clic dans le brouillon l'annule"];
  if (d && !d.wait) return ["talk", "🗣 je t'écoute…", "Ton tour : le texte arrive dans le brouillon" + stop];
  if (speech) return ["read", "🗣 lecture · parle pour couper", "Ta voix arrête la lecture et commence ton tour" + stop];
  return ["listen", "🗣 à l'écoute", "Parle : le texte part après 2,5 s de silence, les réponses sont lues" + stop];
}
function vmPaint() {   // the button between two renders (countdown, speaking, reading)
  const v = vm;
  if (!v) return;
  const [cls, label, title] = vmState(v);
  if (cls + label === v.label) return;
  v.label = cls + label;
  document.querySelectorAll(`button[data-vm="${CSS.escape(v.id)}"]`).forEach(b => { b.className = "chip vm on " + cls; b.textContent = label; b.title = title; });
}
async function vmToggle(subj) {
  if (vm) { const same = vm.subj === subj; vmStop(); if (same) return; }
  const AC = window.AudioContext || window.webkitAudioContext;
  if (!AC) { toast("Conversation vocale : ce navigateur ne joue pas l'audio (Web Audio)."); return; }
  const id = curConv(subj), vr = (TTS.find(x => x[0] === ttsVoice()) || [])[2];
  let ctx;
  try { ctx = vr ? new AC({sampleRate: vr}) : new AC(); } catch (e) { ctx = new AC(); }   // made in the click: the readings may sound later
  ctx.resume().catch(() => {});
  const v = vm = {subj, id, k: "th-" + id, ctx, stream: null, an: null, since: Date.now(), t: performance.now(), floor: VM_MIN_RMS / 3,
    voice: 0, quiet: 0, hold: false, typed: 0, seen: new Set(threadMsgs(id).map(m => m.file)), queue: [], n: {sent: 0, cancelled: 0, interrupts: 0, autoread: 0}, label: ""};
  render();
  try {
    const stream = await navigator.mediaDevices.getUserMedia({audio: {echoCancellation: true, noiseSuppression: true}});
    if (vm !== v) { stream.getTracks().forEach(t => t.stop()); return; }   // stopped during the permission prompt
    v.stream = stream;
    let src;
    try { src = ctx.createMediaStreamSource(stream); }
    catch (e) { ctx.close().catch(() => {}); v.ctx = ctx = new AC(); ctx.resume().catch(() => {}); src = ctx.createMediaStreamSource(stream); }   // a browser that will not resample the microphone: the device's rate
    v.an = ctx.createAnalyser(); v.an.fftSize = 1024; v.buf = new Float32Array(v.an.fftSize);
    src.connect(v.an);   // to the meter only, never to the speakers
    v.timer = setInterval(vmLoop, 50);
  } catch (e) {
    if (vm === v) vmStop(true);
    const msg = e.name === "NotAllowedError" ? "micro refusé par le navigateur" : "pas de micro (" + e.name + ")";
    ux({k: "error", tab: uxTab(tab), path: "voice-mode", msg}); toast("Conversation vocale : " + msg);
  }
  render();
}
function vmStop(failed) {
  const v = vm;
  if (!v) return;
  vm = null; clearInterval(v.timer);
  const d = dict && dict.vm === v ? dict : null;
  if (d && d.rec && d.rec.state === "recording") { if (d.wait) d.drop = true; d.rec.stop(); }   // his turn so far: in the draft, not sent
  if (speech && speech.ctx === v.ctx) stopSpeech();
  if (v.stream) v.stream.getTracks().forEach(t => t.stop());
  v.ctx.close().catch(() => {});
  if (!failed) ux({k: "voice-mode", tab: uxTab(tab), ...v.n, s: Math.round((Date.now() - v.since) / 1000)});
  render();
}
function vmTurn(v, sure) {   // his turn: a live dictation on the mode's stream; sure: his voice already heard (an interruption)
  dictate(v.k, v.stream);   // with a stream given, dict is set before it returns
  const d = dict;
  d.vm = v; d.wait = !sure; d.end = vmEnd; v.quiet = 0;
}
function vmEnd(d) {   // after the final pass
  const v = d.vm;
  if (vm !== v || d.cancel) return;
  if ((d.text || "").trim() && (drafts[v.k] || "").trim()) { v.n.sent++; sendConv(v.subj); }
}
function vmLoop() {
  const v = vm;
  if (!v || !v.an) return;
  v.an.getFloatTimeDomainData(v.buf);
  let e = 0;
  for (const x of v.buf) e += x * x;
  const rms = Math.sqrt(e / v.buf.length), now = performance.now(), dt = Math.min(now - v.t, 200);
  v.t = now;
  const d = dict && dict.vm === v ? dict : null, rec = d && !d.busy && d.rec && d.rec.state === "recording" ? d.rec : null;
  const loud = rms > Math.max(VM_MIN_RMS, v.floor * 3) * (speech ? VM_BARGE : 1);
  if (!loud && !speech && !dict) v.floor += (rms - v.floor) * 0.05;   // the room's noise, learnt in silence only
  v.voice = loud ? Math.min(v.voice + dt, 1000) : Math.max(v.voice - dt, 0);
  if (rec) {
    if (d.wait) {   // started at the first loud frame, so his first word is kept: his voice, or a noise dropped unsent
      if (v.voice >= VM_VOICE_MS) d.wait = false;
      else if (!v.voice) { d.drop = true; rec.stop(); }
    } else if (loud) v.quiet = 0;
    else if ((v.quiet += dt) >= VM_SILENCE_MS) rec.stop();   // the final pass, then the send (vmEnd)
  } else if (speech) {
    if (v.voice >= VM_VOICE_MS) {
      v.n.interrupts++; stopSpeech();
      if (!v.hold && !dict && !busy[v.k]) vmTurn(v, true);
    }
  } else if (!dict) {
    if (v.hold && !(drafts[v.k] || "").trim()) v.hold = false;   // the draft he kept was sent or emptied: listening again
    if (v.queue.length && !v.voice) { v.n.autoread++; listen(v.queue.shift(), v.ctx); }
    else if (loud && !v.hold && !busy[v.k] && Date.now() - v.typed > VM_TYPED_MS) vmTurn(v, false);
  }
  vmPaint();
}
function vmWatch() {   // after each render: the conversation still shown, its new messages queued for reading
  const v = vm;
  if (!v) return;
  if (!document.querySelector(`.chat[data-conv="${CSS.escape(v.id)}"]`)) { setTimeout(() => vm === v && vmStop()); return; }
  for (const m of threadMsgs(v.id)) {
    if (v.seen.has(m.file)) continue;
    v.seen.add(m.file);
    if (m.who !== "director" && m.body && Date.parse(m.at) > v.since - 60000) v.queue.push({thread: v.id, message: m.file});
  }
}
for (const ev of ["keydown", "pointerdown"]) document.addEventListener(ev, e => {
  const v = vm;
  if (!v) return;
  if (ev === "keydown") v.typed = Date.now();   // his keyboard is not his voice
  const d = dict && dict.vm === v ? dict : null, t = e.target.closest && e.target.closest("textarea[data-draft]");
  if (!d || d.wait || d.cancel || !d.rec || d.rec.state !== "recording" || v.quiet < VM_SHOW_MS || !t || t.dataset.draft !== v.k) return;
  d.cancel = true; v.hold = true; v.n.cancelled++; d.rec.stop();   // the countdown cancelled: the final pass, no send
}, true);
document.addEventListener("visibilitychange", () => { if (document.hidden && vm) vmStop(); });
// A department's default model and effort (bin/console /api/department).
function deptDefaults(did) {
  const dd = (S.dept_defaults || {})[did] || {}, models = S.models || {};
  const sel = (name, cur, opts) => `<select onchange="send('dd-${esc(did)}', '/api/department', {id: '${esc(did)}', ${name}: this.value})">${opts.map(([v, l]) =>
    `<option value="${esc(v)}" ${v === (cur || "") ? "selected" : ""}>${esc(l)}</option>`).join("")}</select>`;
  return `<label>Modèle ${sel("model", dd.model, [["", `par défaut (${S.default_model})`], ...Object.entries(models)])}</label>
    <label>Effort ${sel("effort", dd.effort, [["", "par défaut"], ...(S.efforts || []).map(e => [e, e])])}</label>`;
}
const deptModelChip = did => { const dd = (S.dept_defaults || {})[did] || {};
  return dd.model || dd.effort ? `<span class="chip" title="réglage par défaut de ses conversations">🤖 ${esc([dd.model ? (S.models || {})[dd.model] : S.default_model, dd.effort].filter(Boolean).join(" · "))}</span>` : ""; };
// Settings and housekeeping (bin/console /api/conversation*): direct controls,
// applied by bin/converse at the next turn.
function setConv(id, patch) {
  const t = threadInfo(id);
  if (patch.model === "scout" && t && (t.context_tokens || 0) > 180000)
    return alert("Trop long pour haiku (fenêtre de 200k tokens) : résume ou démarre une nouvelle conversation.");
  send("cfg-" + id, "/api/conversation", {thread: id, ...patch});
}
function summarizeConv(id, archive) {
  send("sum-" + id, "/api/conversation/summarize", {thread: id, archive});
}
function deleteConv(subj, id, n) {
  if (!confirm(`Supprimer cette conversation et ses ${n} messages ? C'est définitif (un résumé déjà écrit reste dans le journal).`)) return;
  send("del-" + id, "/api/conversation/delete", {thread: id}, () => { delete convCur[subj]; opened["cfg-" + id] = false; });
}
function openSummary(path) { thread = null; go("self/journal"); openDoc(path); }
function sendConv(subj) {
  const id = curConv(subj), k = "th-" + id, text = (drafts[k] || "").trim();
  const files = (atts[k] || []).filter(a => a.id && !a.error).map(a => a.id);
  if ((atts[k] || []).some(a => a.up)) return;
  if (!text && !files.length) return;
  convCur[subj] = id;   // stay on this conversation even when another one moves on
  if ((threadInfo(id) || {}).archived) post("/api/conversation", {thread: id, archived: false});   // writing in it brings it back
  // A card's subject goes with the text, so the governor knows what it is about (a step's sheet: its page's conversation, sent as there).
  const ctx = subj.startsWith("dept-") || !thread || thread.step || thread.id !== subj ? "" : `[${thread.title}] `;
  // A conversation with several voices: « @<id> » first, else the voice picked, else its lead.
  const voices = voicesOf(subj, threadMsgs(id)), at = /^@(\w+)\b/.exec(text), named = at && at[1].toLowerCase();
  const to = named && voices.includes(named) ? named : convTo[id] || agentOf(subj);
  send(k, "/api/message", {text: text ? ctx + text : "", thread: id, to, attachments: files}, () => { delete drafts[k]; delete atts[k]; delete convTo[id]; });
}
function talk(subj, to, title) {
  const convs = convsOf(subj), n = convs.reduce((a, t) => a + t.count, 0), live = convs.some(t => t.running);
  return `<button class="talk ${live ? "live" : ""}" title="${live ? "Discussion privée · réponse en cours" : "Discussion privée"}" aria-label="Discussion privée" onclick="openThread(${esc(JSON.stringify({id: subj, to, title}))})">${live ? `<span class="dot live"></span>` : ""}${ico("chat")}${n ? `<span class="n">${n}</span>` : ""}</button>`;
}
function openThread(t) { thread = t; ux({k: "open", tab: uxTab(tab), what: t.id.split("-")[0]}); render(); }   // t: {id: subject, to, title}
function renderDrawer() {
  if (!thread) return "";
  const agent = agentOf(thread.id), dept = deptOf(agent), main = thread.id === "dept-governor";
  // Sessions running on the opened item (workers and conversation turns), pinned in the header.
  const pr = /^pr-\d+$/.test(thread.id) ? findPR(+itemNum(thread.id))[0] : null;
  const rel = /^release-/.test(thread.id) ? (S.releases || []).find(r => "release-" + r.version === thread.id) : null;
  const runs = thread.id.startsWith("dept-") ? [] : rel ? relRuns(rel) : sessionsOn(pr ? prKeys(pr) : [thread.id, itemNum(thread.id)].filter(Boolean), S.running, pr);
  const pin = runs.length ? ` <span class="chip run" title="${esc(runs.map(s => s.thread ? "réponse" : s.role).join(", "))}"><span class="dot live"></span>${runs.length} session${runs.length > 1 ? "s" : ""} en cours</span>` : "";
  const [sv, sk, kind] = thread.step || [], srel = sv && (S.releases || []).find(r => r.version === sv);
  // A release step from the Boîte (openStep): its page's body over the sheet's full width, its own conversation inside.
  const body = thread.step ? `<div class="db step">${srel ? stepRunsBlock(srel, sk) + (sk === "build" ? buildSheet(srel, kind) : STEP_BODY[sk](srel)) : `<div class="empty">Cette release n'est plus en cours.</div>`}</div>`
    : `<div class="db">${renderDetail(thread)}<div class="dconv">${convPanel(thread.id, {chatId: "tchat", empty: `Pose ta question : la réponse s'appuie sur ${thread.id.startsWith("pr-") ? "la PR, sa revue et son code" : thread.id.startsWith("dept-") ? "ce que le département voit" : "cet élément"}.`})}</div></div>`;
  const page = thread.step ? `<button class="small" onclick="inboxGo(${esc(JSON.stringify(`releases/${sv}/${sk}`))})" title="la page entière de l'étape, dans Releases">Ouvrir l'étape →</button>` : "";
  return `<div class="scrim" onclick="thread=null;render()"></div><aside class="drawer"><div class="dh">${dept ? emblem(dept.id) : ""}<div style="flex:1"><h3>${esc(thread.title)}${answeredMark(thread.id)}${pin}</h3>
      <div class="small muted">${main ? "Ta conversation avec le maestro · aussi sur Discord" : `Discussion privée avec ${esc(nameOf(agent))} · reste dans la console, pas sur Discord`}</div></div>
      ${impNav(thread)}${pinBtn(thread)}${page}<button class="small" onclick="thread=null;render()" aria-label="Fermer" title="fermer (Échap)">✕</button></div>
    ${body}</aside>`;
}
// Construction in the Boîte's sheet: what its line counts (relMine's items), each as its drawer shows it: a PR « pour
// toi » with its verdict, a card the maestro answered without launching with its gestures. Handled, an item leaves.
function buildSheet(rel, kind) {
  const l = relMine(rel).find(x => x.step === "build" && x.kind === kind);
  return (l ? l.items.map(id => renderDetail({id})).join("") : "") || `<div class="empty">Plus rien n'attend ici.</div>`;
}

// ------------------------------------------------------------- departments

// The overview: a card per department. Its sub-band (subNav) leads to each one's page and to Comités.
function renderDepartments() {
  const ro = S.roster || [], sig = S.signals || {}, seen = convSeen();
  return subNav("departments") + `<div class="depts">${ro.map(d => {
      const subj = "dept-" + d.id, list = convsOf(subj), latest = list[0];
      const lm = latest ? threadMsgs(latest.id) : [], last = lm[lm.length - 1];
      const busyDept = list.some(t => t.running), you = deptForYou(d.id, seen);
      const forYou = you.n ? ` <span class="chip acc" title="${esc(you.detail)}">${you.n} pour toi</span>` : "";
      return `<section class="panel dept clickable${you.n ? " attn" : ""}" onclick="if(!event.target.closest('a,button,input,label'))location.hash='dept/${esc(d.id)}'"><h3>${emblem(d.id)}<a href="#dept/${esc(d.id)}">${esc(d.name)}</a>${forYou} ${busyDept ? `<span class="chip run"><span class="dot live"></span>répond</span>` : ""}</h3>
        <div class="small muted">${esc(d.executes)} · veille sur ${esc(d.stewards)}</div>
        <div>${(sig[d.id] || []).map(x => `<div class="sig ${x.level || ""}" title="${esc(x.detail || "")}"><span>${esc(x.label)}${x.detail ? ` <span class="muted small">${linkify(String(x.detail).slice(0, 80), S.repo)}</span>` : ""}</span><b>${esc(x.value)}</b></div>`).join("")
          || `<div class="empty">Pas de signal automatique : demande-lui directement.</div>`}</div>
        ${last ? `<div class="last"><b>${last.who === "director" ? "Toi" : esc(d.name)}</b> · ${dayhm(last.at)} — ${esc(last.body.replace(/[*#>_]/g, "").slice(0, 160))}…</div>` : ""}
        <div class="kpi"><b>KPI</b> ${esc(d.kpi)}</div>
        <div class="dfoot"><button class="small" onclick="openThread(${esc(JSON.stringify({id: subj, to: d.id, title: d.name}))})">${ico("chat")} Discuter</button>
          ${list.length ? `<a class="small" href="#dept/${esc(d.id)}">${list.length} conversation${list.length > 1 ? "s" : ""}</a>` : ""}${deptModelChip(d.id)}</div>
      </section>`; }).join("")}</div>`;
}
// What waits on him in a department: its open decisions [@<id>] he has not answered, its Travaux
// cards framed or delivered, its conversations it answered since he last saw them (convSeen);
// the items themselves for the Boîte (inboxGroups).
function deptForYou(id, seen = convSeen()) {
  const asks = (S.asks.open || []).filter(a => !a.reply && a.raw.toLowerCase().includes("[@" + id + "]"));
  const work = (S.dept_work || []).filter(w => w.dept === id && (w.stage === "framed" || w.stage === "delivered"));
  const replies = liveConvs("dept-" + id).filter(c => c.answered && t(c.last) > t(seen[c.id] || seen["*"]));
  const [na, nw, nr] = [asks.length, work.length, replies.length], s = n => n > 1 ? "s" : "";
  const detail = [na && `${na} décision${s(na)}`, nw && `${nw} travai${nw > 1 ? "ux" : "l"} à voir`,
    nr && `${nr} réponse${s(nr)} non lue${s(nr)}`].filter(Boolean).join(" · ");
  return {n: na + nw + nr, detail, asks, work, replies};
}
// Travaux (#departments/work, proposal 2026-10-04-d19): what he asks the departments outside the
// code, one card per conversation dept-<id>* he opened (bin/console dept_work), its stage the
// department's last `work:` header (department.md § Travaux). The self-improvement board's kanban;
// a card opens its conversation, « Déposer une demande » a new one.
const WORK_STAGES = [
  ["dropped", "Déposées", "Demandées, pas encore qualifiées par le département"],
  ["framed", "Cadrées", "Le département a cadré : livrable, étapes, ce qu'il attend de toi"],
  ["building", "En cours", "Le département la produit"],
  ["delivered", "Livrées", "Livrées (30 derniers jours)"],
];
let workDept = "";   // the department filter ("" all), page memory only
function renderDeptWork() {
  const all = S.dept_work || [], ro = (S.roster || []).filter(d => d.id !== "governor"), depts = [...new Set(all.map(w => w.dept))];
  if (!depts.includes(workDept)) workDept = "";   // its last card gone: all again
  const b = all.filter(w => !workDept || w.dept === workDept), closed = b.filter(w => w.stage === "closed");
  const pick = choice.workDept || (ro[0] || {}).id || "";
  const empty = {dropped: "Aucune demande à qualifier.", framed: "Rien de cadré.", building: "Rien en cours.", delivered: "Rien de livré ces 30 jours."};
  const chip = (id, label) => `<button class="chip ${workDept === id ? "acc" : ""}" style="border:0;min-height:0;white-space:nowrap" aria-pressed="${workDept === id}" onclick="workDept='${esc(id)}';render()">${label}</button>`;
  return subNav("departments") + `<section class="panel" style="padding:1rem;margin-bottom:16px"><h2 class="sec">Déposer une demande</h2>
      <p class="small muted" style="margin-top:0">Une vidéo, une liste de contacts, une étude, une feuille de route : une conversation neuve avec le département. Il la cadre (livrable, étapes, ce qu'il attend de toi), la produit, puis la livre ; sa carte avance ici. Une simple question n'a pas de carte. Pour fermer une demande, archive sa conversation.</p>
      <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center"><select onchange="choice.workDept=this.value" aria-label="Département">${ro.map(d => `<option value="${esc(d.id)}" ${d.id === pick ? "selected" : ""}>${esc(d.name)}</option>`).join("")}</select>
        <button class="primary" onclick="workNew()">Déposer une demande</button></div></section>
    ${depts.length > 1 ? `<div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:12px" role="group" aria-label="Filtrer par département">${chip("", "tous")}${depts.map(id => chip(id, esc(nameOf(id)))).join("")}</div>` : ""}
    <section class="panel kanban">${WORK_STAGES.map(([k, l, sub]) => { const items = b.filter(w => w.stage === k);
      return `<div class="col ${items.length ? "" : "empty-col"}"><h3 title="${esc(sub)}"><span>${l}</span><span>${items.length || ""}</span></h3>
        ${items.map(workCard).join("") || `<div class="empty">${empty[k]}</div>`}</div>`; }).join("")}</section>
    ${closed.length ? `<details data-open="work-closed" ${opened["work-closed"] ? "open" : ""} style="margin-top:1rem"><summary class="muted">Fermées (${closed.length}, 30 derniers jours)</summary>
      ${closed.map(w => `<div class="sig"><span><a href="#" onclick="event.preventDefault();workOpen('${esc(w.id)}')">${esc(nameOf(w.dept))}</a> ${esc(w.title)}</span><b class="small muted">archivée ${esc(dayhm(w.done_at))}</b></div>`).join("")}</details>` : ""}`;
}
function workCard(w) {
  const why = w.stage === "dropped" ? "à qualifier" : w.stage === "delivered" ? w.delivered || "livrée" : `${w.stage === "framed" ? "cadrée" : "en cours"} ${ago(w.stage_at)}`;
  const f = (w.deliverables || [])[0];
  return `<div class="card clickable" onclick="if(!event.target.closest('a,button'))workOpen('${esc(w.id)}')">
    <div class="small muted">${emblem(w.dept, "av")}${esc(nameOf(w.dept))} · ${esc(ago(w.since))}${w.answered ? `<span class="answered" title="le département a répondu" aria-label="le département a répondu">✓</span>` : ""}</div>
    <div class="t">${pinMark(w.id)}${esc(w.title)}</div>
    ${w.running ? `<div class="meta"><span class="chip run"><span class="dot live"></span>répond</span></div>` : ""}
    <div class="why">${esc(why)}</div>
    ${f ? `<div class="small" style="margin-top:.3rem">${delivFile(w, f)}</div>` : ""}</div>`;
}
// Livrables (proposal 2026-10-05-d17): the files a card's `deliverable:` headers named (bin/console
// dept_work, newest first). A video or a capture opens in the gallery with the card's other media, a
// note is read in place (/api/doc), another file opens alone; a path outside bridge/review/ and the
// department's own folder (ok false) is only shown, never fetched.
function delivFile(w, f) {
  const name = f.path.split("/").pop(), when = `<span class="muted">${esc(dayhm(f.at))}</span>`, k = "dn-" + f.path;
  if (!f.ok) return `<code title="hors de bridge/review/ et de departments/${esc(w.dept)}/ : pas ouvert">${esc(f.path)}</code> ${when}`;
  const media = f.kind === "video" || f.kind === "image";
  const open = media ? `<button class="small" data-card="${esc(w.id)}" data-deliv="${esc(f.path)}" onclick="openDeliv(this.dataset.card, this.dataset.deliv)" title="${esc(f.path)}">${f.kind === "video" ? "▶" : "🖼"} ${esc(name)}</button>`
    : f.kind === "md" ? `<button class="small ${opened[k] ? "sel" : ""}" data-deliv="${esc(f.path)}" onclick="toggleDemoNote(this.dataset.deliv)" title="${esc(f.path)}">📝 ${esc(name)}</button>`
    : `<a href="/files/${esc(f.path)}" target="_blank" title="${esc(f.path)}">${esc(name)}</a>`;
  return `${open} ${when}${f.kind === "md" && opened[k] ? `<div class="md small panel" style="max-height:24rem;overflow:auto">${md(demoDocs[f.path])}</div>` : ""}`;
}
function openDeliv(id, path) {
  const w = (S.dept_work || []).find(x => x.id === id);
  if (!w) return;
  const media = (w.deliverables || []).filter(f => f.ok && (f.kind === "video" || f.kind === "image"));
  const extra = Object.fromEntries(media.map(f => [f.path, {path: f.path, name: f.path.split("/").pop(), kind: f.kind, mtime: f.at, nums: []}]));
  gal = {paths: media.map(f => f.path), a: path, b: null, on: "a", mode: "one", full: false, x: 50, extra};
  render();
}
// A Travaux card's title (proposal 2026-10-08-d1), in Livrables and Pour toi: delivered with a file it can open
// (workFile: its newest, ok), the title opens that file as delivFile would and « Discussion » its conversation, as the
// studies' shelf (« Lire » / « Discussion »); delivered without a file (written in its answer) or at another stage,
// the title opens its conversation.
const workFile = w => w.stage === "delivered" && (w.deliverables || []).find(f => f.ok) || null;
function workLink(w) {
  const f = workFile(w), conv = `<a href="#" onclick="event.preventDefault();workOpen('${esc(w.id)}')">`;
  if (!f) return `${conv}${esc(w.title)}</a>`;
  const open = f.kind === "video" || f.kind === "image" ? `<a href="#" data-card="${esc(w.id)}" data-deliv="${esc(f.path)}" onclick="event.preventDefault();openDeliv(this.dataset.card, this.dataset.deliv)" title="${esc(f.path)}">`
    : f.kind === "md" ? `<a href="#" data-deliv="${esc(f.path)}" onclick="event.preventDefault();toggleDemoNote(this.dataset.deliv)" title="${esc(f.path)}" aria-expanded="${!!opened["dn-" + f.path]}">`
    : `<a href="/files/${esc(f.path)}" target="_blank" title="${esc(f.path)}">`;
  return `${open}${esc(w.title)}</a> <span style="white-space:nowrap">· ${conv.replace("<a ", `<a class="small" `)}Discussion</a></span>`;
}
// « Pour toi » (proposal 2026-10-08-d1), at the head of a department's page: what its « N pour toi » counts
// (deptForYou), its decisions answerable in place, a line per Travaux card framed (its conversation) or delivered
// (its file, workLink), a line per unread answer (opened in the right column, as deptConvList). The maestro's: the
// decisions neither a release nor a department holds (the Boîte's Maestro group); not its unread messages (proposal 2026-10-08-d23).
function forYouPanel(id) {
  const line = (what, link, when) => `<div class="sig"><span><span class="small muted">${what}</span> ${link}</span><b class="small muted">${esc(when)}</b></div>`;
  let asks, lines;
  if (id === "governor") {
    const rel = new Set((S.releases || []).flatMap(r => relAsks(r).map(a => a.key)));
    const tags = (S.roster || []).filter(d => d.id !== "governor").map(d => "[@" + d.id + "]");
    asks = (S.asks.open || []).filter(a => !a.reply && !rel.has(a.key) && !tags.some(tg => a.raw.toLowerCase().includes(tg)));
    lines = [];
  } else {
    const you = deptForYou(id), subj = "dept-" + id;
    asks = you.asks;
    lines = [...you.work.map(w => { const f = workFile(w), k = f && "dn-" + f.path;
        return line(w.stage === "framed" ? "Travail cadré" : "Travail livré", workLink(w), w.stage === "framed" ? "cadrée " + ago(w.stage_at) : "livrée " + dayhm(w.done_at))
          + (f && f.kind === "md" && opened[k] ? `<div class="md small panel" style="max-height:24rem;overflow:auto">${md(demoDocs[f.path])}</div>` : ""); }),
      ...you.replies.map(c => line("Réponse non lue", `<a href="#" onclick="event.preventDefault();convCur['${esc(subj)}']='${esc(c.id)}';opened['dc-${esc(id)}']=true;render()">${esc(c.title || "…")}</a>`, ago(c.last)))];
  }
  const n = asks.length + lines.length;
  return `<section class="panel" style="padding:1rem;margin-bottom:16px"><h2 class="sec">Pour toi${n ? ` <span class="chip acc">${n}</span>` : ""}</h2>
    ${asks.map(askCard).join("")}${lines.join("")}${n ? "" : `<div class="empty">Rien ne t'attend ici.</div>`}</section>`;
}
// A department's KPI of the day (S.kpis, its charter § KPI, proposal 2026-10-08-air2): each one's value, its
// detail, source and frequency, dated; « non mesuré » says what it lacks. None for a department without KPI.
function kpiPanel(id) {
  const ks = (S.kpis || {})[id] || [];
  if (!ks.length) return "";
  const at = new Date(ks[0].at).toLocaleString("fr-FR", {day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "Europe/Paris"});
  return `<section class="panel" style="padding:1rem;margin-bottom:16px"><h2 class="sec">KPI <span class="muted small">au ${esc(at)}</span></h2>
    ${ks.map(k => `<div class="sig"><span>${esc(k.label)}<br><span class="muted small">${k.detail ? linkify(String(k.detail), S.repo) + " · " : ""}source : ${esc(k.source || "aucune")} · ${esc(k.freq)}</span></span><b class="${k.measured ? "" : "muted"}">${esc(k.value)}</b></div>`).join("")}</section>`;
}
// At the head of a department's page: its Travaux cards by stage, each with its files, then the landed
// studies whose report is under departments/<id>/ (S.improvements). Folded while empty.
const DELIV_STAGES = [["building", "En cours"], ["framed", "Cadrées"], ["dropped", "À qualifier"], ["delivered", "Livrées · 30 j"]];
function delivPanel(id) {
  const cards = (S.dept_work || []).filter(w => w.dept === id), at = x => t(x.done_at) || 0;
  const studies = (S.improvements || []).filter(i => i.stage === "landed" && (i.report || "").startsWith("departments/" + id + "/")).sort((a, b) => at(b) - at(a));
  const n = cards.filter(w => w.stage !== "closed").length + studies.length, key = "deliv-" + id;
  const card = w => `<div class="sig" style="display:block"><div style="display:flex;justify-content:space-between;gap:.5rem">
      <span>${workLink(w)}${w.running ? ` <span class="chip run"><span class="dot live"></span>répond</span>` : ""}</span>
      <b class="small muted">${esc(w.stage === "delivered" ? "livrée " + dayhm(w.done_at) : w.stage === "dropped" ? "déposée " + ago(w.since) : ago(w.stage_at))}</b></div>
    ${w.delivered ? `<div class="small muted">${esc(w.delivered)}</div>` : ""}
    ${(w.deliverables || []).map(f => `<div class="small" style="margin:.2rem 0 0 .6rem">${delivFile(w, f)}</div>`).join("")}</div>`;
  const groups = DELIV_STAGES.map(([k, l]) => { const g = cards.filter(w => w.stage === k);
    return g.length ? `<div class="small muted" style="margin-top:.5rem">${l} · ${g.length}</div>${g.map(card).join("")}` : ""; }).join("");
  const shelf = studies.length ? `<div class="small muted" style="margin-top:.5rem">Études livrées · ${studies.length}</div>` + studies.map(i => { const k = "dn-" + i.report;
    return `<div class="sig"><span><span class="small muted">${esc(i.id)} · livrée ${esc(dayhm(i.done_at))}</span> ${esc(i.title)}</span>
      <span style="white-space:nowrap"><button class="small ${opened[k] ? "sel" : ""}" data-deliv="${esc(i.report)}" onclick="toggleDemoNote(this.dataset.deliv)" title="${esc(i.report)}">Lire</button>
        <a href="#" onclick="event.preventDefault();openImp('${esc(i.id)}')">Discussion</a></span></div>
      ${opened[k] ? `<div class="md small panel" style="padding:12px 16px">${md(demoDocs[i.report])}</div>` : ""}`; }).join("") : "";
  return `<details class="panel" style="padding:1rem;margin-bottom:16px" data-open="${esc(key)}" ${(opened[key] ?? n > 0) ? "open" : ""}>
    <summary><h2 class="sec" style="display:inline">Livrables</h2> <span class="small muted">${n || "aucun"}</span></summary>
    ${groups + shelf || `<div class="empty">Aucun travail en cours ni livré. Dépose une demande depuis Pupitres › Travaux.</div>`}</details>`;
}
// One card's conversation, in the drawer: pinned in its subject (dept-<id>), as the department page would.
function workOpen(id) {
  const w = (S.dept_work || []).find(x => x.id === id), subj = "dept-" + w.dept;
  convCur[subj] = id;
  openThread({id: subj, to: w.dept, title: w.title});
}
function workNew() {
  const id = choice.workDept || ((S.roster || []).find(d => d.id !== "governor") || {}).id;
  if (!id) return;
  const subj = "dept-" + id;
  newConv(subj);
  openThread({id: subj, to: id, title: nameOf(id) + " · nouvelle demande"});
}
// Interactions (#interactions): who talks to whom (GET /api/dept/graph, bin/console dept_graph),
// loaded when the tab opens, then every 10 min while it stays open. The departments on a circle,
// the governor at the center, one edge per pair: its width follows the count, its color the kind.
let dgraph = {}, dgraphAt = {}, dgraphDays = 7;
function deptGraphLoad(days) {
  if (Date.now() - (dgraphAt[days] || 0) < 600e3) return;
  dgraphAt[days] = Date.now();
  fetch(`/api/dept/graph?days=${days}`).then(r => r.ok ? r.json() : null).then(j => { if (j) { dgraph[days] = j; render(); } }).catch(() => {});
}
function renderDeptGraph() {
  const days = dgraphDays, g = dgraph[days];
  deptGraphLoad(days);
  const pick = `<span class="seg">${[7, 30].map(d => `<button class="small ${days === d ? "sel" : ""}" onclick="dgraphDays=${d};render()">${d} j</button>`).join("")}</span>`;
  const head = `<h2 class="sec" style="display:flex;align-items:center;gap:.6rem;flex-wrap:wrap">Interactions entre départements ${pick}</h2>`;
  if (!g) return subNav("departments") + `<section class="panel" style="padding:1rem">${head}<div class="small muted">chargement des événements…</div></section>`;
  const nodes = g.nodes, ring = nodes.filter(n => n.id !== "governor"), W = 620, H = 500, cx = W / 2, cy = H / 2, R = 180, r = 20, pos = {};
  ring.forEach((n, i) => { const a = -Math.PI / 2 + i * 2 * Math.PI / ring.length; pos[n.id] = {x: cx + R * Math.cos(a), y: cy + R * Math.sin(a), a}; });
  if (nodes.some(n => n.id === "governor")) pos.governor = {x: cx, y: cy, a: Math.PI / 2};
  const pairs = {};
  for (const e of g.edges) if (pos[e.from] && pos[e.to]) (pairs[[e.from, e.to].sort().join(" ")] ||= []).push(e);
  const tot = es => es.reduce((s, e) => s + e.n, 0), max = Math.max(1, ...Object.values(pairs).map(tot));
  const what = e => `${e.n} ${e.kind === "thread" ? `message${e.n > 1 ? "s" : ""} de fil` : `passation${e.n > 1 ? "s" : ""}`}`;
  const edges = Object.values(pairs).sort((a, b) => tot(a) - tot(b)).map(es => {
    const kinds = new Set(es.map(e => e.kind)), k = kinds.size > 1 ? "both" : es[0].kind, [a, b] = [es[0].from, es[0].to].sort(), p = pos[a], q = pos[b];
    // A straight chord, but one passing the governor bows aside so as not to look like two edges through it.
    const mx = (p.x + q.x) / 2, my = (p.y + q.y) / 2, px = q.y - p.y, py = p.x - q.x, gap = Math.hypot(mx - cx, my - cy), clear = 2.5 * r;
    const bend = a === "governor" || b === "governor" || gap >= clear ? 0 : 2 * (clear - gap) / Math.hypot(px, py) * (px * (mx - cx) + py * (my - cy) < 0 ? -1 : 1);
    const cx_ = mx + bend * px, cy_ = my + bend * py;
    const d = `d="M${p.x.toFixed(1)},${p.y.toFixed(1)} Q${cx_.toFixed(1)},${cy_.toFixed(1)} ${q.x.toFixed(1)},${q.y.toFixed(1)}"`;
    const tip = es.map(e => `${nameOf(e.from)} → ${nameOf(e.to)} : ${what(e)}`).join("\n");
    return `<g class="pair"><title>${esc(tip)}</title><path class="e ${k}" ${d} stroke-width="${(1.2 + 6 * Math.sqrt(tot(es) / max)).toFixed(1)}"/><path class="hit" ${d}/></g>`; }).join("");
  const cls = n => !n.sent && !n.received ? "iso" : !n.sent ? "rcv" : "";
  const src = id => imgUrl("departments/" + encodeURIComponent(id));
  const label = (n, p) => { if (n.id === "governor") return `<text x="${p.x + r + 6}" y="${p.y + 4}">${esc(nameOf(n.id))}</text>`;
    const c = Math.cos(p.a), s = Math.sin(p.a), x = p.x + (r + 8) * c, y = p.y + (r + 8) * s + (s > .3 ? 10 : s < -.3 ? -3 : 4);
    return `<text x="${x.toFixed(1)}" y="${y.toFixed(1)}" text-anchor="${c > .3 ? "start" : c < -.3 ? "end" : "middle"}">${esc(nameOf(n.id))}</text>`; };
  const dots = nodes.filter(n => pos[n.id]).map(n => { const p = pos[n.id];
    const tip = `${nameOf(n.id)} · envoyés ${n.sent} · reçus ${n.received} · ${n.last ? `dernier échange ${dayhm(n.last)}` : "aucun échange"}`;
    return `<g class="dn ${cls(n)}"><title>${esc(tip)}</title><circle cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="${r}"/>
      <text class="ini" x="${p.x.toFixed(1)}" y="${(p.y + 4).toFixed(1)}" text-anchor="middle">${esc(nameOf(n.id).slice(0, 1))}</text>
      <image href="${esc(src(n.id))}" x="${(p.x - 14).toFixed(1)}" y="${(p.y - 14).toFixed(1)}" width="28" height="28"/>${label(n, p)}</g>`; }).join("");
  const chips = list => list.length ? list.map(n => `<span class="chip">${emblem(n.id, "av")}${esc(nameOf(n.id))}</span>`).join(" ") : `<span class="small muted">aucun</span>`;
  const iso = nodes.filter(n => cls(n) === "iso"), rcv = nodes.filter(n => cls(n) === "rcv");
  return subNav("departments") + `<section class="panel" style="padding:1rem">${head}
    <div class="dgk"><span><i style="background:var(--accent)"></i>fil (une question ou sa réponse)</span><span><i style="background:var(--violet)"></i>passation au maestro ([@dept])</span><span><i style="background:var(--warn)"></i>les deux</span><span>épaisseur : nombre d'échanges sur ${days} j · survol : le détail</span></div>
    ${g.edges.length ? "" : `<div class="small muted">Aucun échange sur ${days} j.</div>`}
    <svg class="dg" viewBox="0 0 ${W} ${H}" role="img" aria-label="Graphe des échanges entre départements">${edges}${dots}</svg>
    <div class="sp-row" style="margin-top:10px"><span>Isolés (aucun échange sur ${days} j)</span><b style="flex-wrap:wrap;justify-content:flex-end">${chips(iso)}</b></div>
    <div class="sp-row"><span>En réception seulement (reçoit, n'envoie jamais)</span><b style="flex-wrap:wrap;justify-content:flex-end">${chips(rcv)}</b></div>
    <div class="small muted" style="margin-top:8px">Le graphe reflète le protocole plus que l'entente : une seconde voix n'interroge pas un autre département, elle répond dans le fil où on l'interroge (une réponse comptée par question) ; un département isolé ou en réception seulement peut n'avoir aucun canal ouvert. Une passation sans son tag [@dept] n'est pas comptée.</div>
  </section>`;
}
// Comités (#committees): convene one (the departments invited, a topic), then the ones convened.
function renderCommittees() {
  const members = (S.roster || []).filter(d => d.id !== "governor");
  if (!choice.committee) choice.committee = {};
  const sel = choice.committee;
  const committees = (S.thread_index || []).filter(t => t.id.startsWith("committee-")).sort((a, b) => b.id.localeCompare(a.id));
  return subNav("departments") + `<section class="panel" style="padding:1rem;margin-bottom:16px">
      <h2 class="sec">Convoquer un comité de pilotage</h2>
      <p class="small muted" style="margin-top:0">Chaque département invité fait son point (état chiffré, ce qui compte cette semaine, risques, ce qu'il te demande). Le président fait la synthèse : compte rendu dans le Journal, décisions dans Décisions, actions au maestro.</p>
      <div class="opts" style="margin:0 0 .5rem">${members.map(d => `<label class="chk"><input type="checkbox" ${sel[d.id] ? "checked" : ""} onchange="choice.committee['${d.id}']=this.checked;render()">${emblem(d.id, "av")}${esc(d.name)}</label>`).join("")}
        <button class="small" onclick="${members.map(d => `choice.committee['${d.id}']=true`).join(";")};render()">tous</button>
        <button class="small" onclick="choice.committee={};render()">aucun</button></div>
      <div class="form"><textarea data-draft="committee" placeholder="Sujet : « bilan de la semaine et priorités 1.3.13 », « pourquoi les revues tournent en rond sur 1.3.10 »…"></textarea>
        <div><button class="primary" ${busy.committee ? "disabled" : ""} onclick="sendCommittee()">Convoquer</button>
        <span class="small muted">Une session opus et un sous-agent par département : compte quelques dollars.</span></div></div>
    </section>
    <section class="panel" style="padding:1rem"><h2 class="sec">Comités (${committees.length})</h2>
      ${committees.map(t => { const c = t.id;
        return `<div class="sig"><span>${esc(c.replace("committee-", "Comité du "))} · <span class="muted">${esc(t.title)}</span></span>
          <span><span class="chip ${t.replied ? "ok" : "warn"}">${t.replied ? "tenu" : (S.running_roles || []).includes("committee") ? "en séance" : "convoqué"}</span> ${talk(c, "committee", "Comité " + c.slice(10))}</span></div>`; }).join("")
        || `<div class="empty">Aucun comité convoqué.</div>`}</section>`;
}
function sendCommittee() {
  const depts = Object.keys(choice.committee || {}).filter(k => choice.committee[k]);
  const topic = (drafts.committee || "").trim();
  if (!depts.length) return alert("Coche au moins un département.");
  if (!topic) return alert("Donne un sujet au comité.");
  send("committee", "/api/committee", {departments: depts, topic}, () => { delete drafts.committee; choice.committee = {}; });
}

// ------------------------------------------------------------- one department

function renderDeptPage(arg) {
  const [id, sub, name] = arg.split("/"), nav = subNav("departments");
  if (sub === "grill" && name) return nav + renderTopicGrill(id, name);
  const d = deptOf(id);
  if (!d) return nav + `<p>Département inconnu. <a href="#departments">← Pupitres</a></p>`;
  const role = id === "governor" ? "governor" : "dept-" + id;
  const working = convsOf("dept-" + id).some(t => t.running);
  const sess = [...(S.running || []), ...(S.sessions || [])].filter(x => x.role === role).slice(0, 8);
  // Running now: its own (scope or role); the governor also gets those no department claims.
  const live = (S.running || []).filter(s => (s.scope || {}).dept === id || s.role === "dept-" + id
    || id === "governor" && (s.role === "governor" || !(s.scope || {}).dept));
  const committees = (S.thread_index || []).filter(t => t.id.startsWith("committee-") &&
      (t.departments === "all" || (t.departments || "").split(",").includes(id))).map(t => t.id);
  const empty = id === "governor" ? "Pas encore de message." : `Demande-lui ce qui compte pour ${d.name} cette semaine, ou pousse une question précise.`;
  return nav + `<p class="small"><a href="#departments">← Pupitres</a></p>
    <div class="deptpage">
      <div>
        ${forYouPanel(id)}
        <section class="panel" style="padding:1rem;margin-bottom:16px"><h2 class="sec" style="font-size:18px;display:flex;align-items:center;gap:.6rem">${emblem(d.id, "big")}${esc(d.name)} ${working ? `<span class="chip run"><span class="dot live"></span>répond</span>` : ""}</h2>
          <div class="small"><b>Exécute</b> ${esc(d.executes)}</div><div class="small"><b>Veille sur</b> ${esc(d.stewards)}</div>
          ${(S.kpis || {})[id] ? "" : `<div class="small muted" style="margin-bottom:.6rem"><b>KPI</b> ${esc(d.kpi)}</div>`}
          <div class="dnote" style="margin-bottom:.6rem"><button class="small ${opened["dn-departments/" + id + "/charter.md"] ? "sel" : ""}" onclick="toggleDemoNote('departments/${esc(id)}/charter.md', 'Pas encore de charte.')">📜 Lire la charte</button>
            ${opened["dn-departments/" + id + "/charter.md"] ? `<div class="md small panel">${md(demoDocs["departments/" + id + "/charter.md"])}</div>` : ""}</div>
          ${((S.signals || {})[id] || []).map(x => `<div class="sig ${x.level || ""}"><span>${esc(x.label)}${x.detail ? ` <span class="muted small">${linkify(String(x.detail), S.repo)}</span>` : ""}</span><b>${esc(x.value)}</b></div>`).join("")
            || `<div class="empty">Pas de signal automatique : demande-lui directement.</div>`}</section>
        ${kpiPanel(id)}
        ${delivPanel(id)}
        <section class="panel" style="padding:1rem;margin-bottom:16px"><h2 class="sec">En cours</h2>
          ${live.map(s => (id === "governor" && !(s.scope || {}).dept ? `<div class="small"><span class="chip warn">sans département</span></div>` : "") + liveSession(s)).join("")
            || `<div class="empty">Aucune session en cours.</div>`}</section>
        ${mailPanel(id)}
        ${id === "governor" ? "" : roadmapPanel(id)}
        ${topicDepts().includes(id) ? topicGrillsPanel(id) : ""}
        <section class="panel" style="padding:1rem;margin-bottom:16px"><h2 class="sec">Réglages par défaut</h2>
          <div class="convcfg small" style="background:none;border:0;padding:0">${deptDefaults(id)}</div>
          <div class="small muted" style="margin-top:.4rem">Pour toutes ses conversations, sauf celles réglées à part (🤖 ⚙ dans la conversation)${id === "governor" ? ", et ses tours de drive (haiku quand la semaine est en avance)" : id === "ops" ? `, et sauf les cartes d'Auto-amélioration (${esc((S.models || {}).slow || "slow")} · high, réglables une à une via 🤖 ⚙)` : ""}.</div></section>
        ${id === "governor" ? "" : `<section class="panel" style="padding:1rem;margin-bottom:16px"><h2 class="sec">Comités</h2>
          ${committees.map(c => `<div class="sig"><span>${esc(c.replace("committee-", "Comité du "))}</span>${talk(c, "committee", "Comité " + c.slice(10))}</div>`).join("") || `<div class="empty">Pas encore convoqué.</div>`}
          <div style="margin-top:.5rem"><button class="small" onclick="choice.committee={'${esc(id)}':true};go('committees')">Convoquer avec ${esc(d.name)}…</button></div></section>`}
        <section class="panel" style="padding:1rem"><h2 class="sec">Ses sessions</h2>
          ${sess.map(x => `<div class="sig"><span>${dayhm(x.started_at)} · ${esc(x.status)} ${x.thread ? "" : `<span class="chip">ops</span>`} ${x.result ? `<span class="muted small">${esc(x.result.slice(0, 90))}</span>` : ""}${x.status === "running" ? "" : " " + msgToggle(x)}</span><b>${usd(x.cost_usd)}</b></div>
            ${opened["msg-" + x.id] && !x.thread && x.status !== "running" ? sessionMsg(x) : ""}`).join("") || `<div class="empty">Aucune pour l'instant.</div>`}</section>
      </div>
      <section class="panel convo">${opened["dc-" + id] ? convPanel("dept-" + id, {placeholder: `Écris à ${d.name}… (Ctrl+Entrée)`, back: `opened['dc-${esc(id)}']=false;render()`, empty})
        : deptConvList(id, empty)}</section>
    </div>`;
}
// A department page's right column (proposal 2026-10-04-d51): its conversations folded in a list,
// one opened on click (opened['dc-<id>'], page memory: a reload comes back to the list), so none is
// shown, nor marked seen (render: .chat[data-conv^='dept-']), unless he picks it.
const WORK_STAGE1 = {dropped: "déposée", framed: "cadrée", building: "en cours", delivered: "livrée", closed: "fermée"};
function deptConvList(id, empty) {
  const subj = "dept-" + id, list = liveConvs(subj), arch = convsOf(subj).filter(c => c.archived), seen = convSeen();
  const work = Object.fromEntries((S.dept_work || []).filter(w => w.dept === id).map(w => [w.id, w]));
  const row = c => { const w = work[c.id], unseen = c.answered && t(c.last) > t(seen[c.id] || seen["*"]);
    return `<div class="sig conv" role="button" tabindex="0" onclick="convCur['${esc(subj)}']='${esc(c.id)}';opened['dc-${esc(id)}']=true;render()" onkeydown="if(event.key==='Enter')this.click()">
      <span>${dayhm(c.started)} · ${esc(c.title || "…")}</span>
      <b class="muted">${c.running ? `<span class="chip run"><span class="dot live"></span>répond</span> ` : ""}${w ? `<span class="chip" title="Travaux : étape de sa carte">${esc(WORK_STAGE1[w.stage] || w.stage)}</span> ` : ""}${c.count} msg${unseen ? `<span class="answered" title="réponse non vue" aria-label="réponse non vue">✓</span>` : ""}</b></div>`; };
  return `<div class="convh"><span class="small"><b>Conversations</b>${list.length ? ` <span class="muted">· ${list.length}</span>` : ""}</span>
      <span class="chips"><button class="small" onclick="newConv('${esc(subj)}');opened['dc-${esc(id)}']=true;render()">＋ Nouvelle conversation</button></span></div>
    <div class="convlist" style="border-bottom:0">${list.map(row).join("") || `<div class="empty">${esc(empty)}</div>`}
      ${arch.length ? `<details data-open="dca-${esc(id)}" ${opened["dca-" + id] ? "open" : ""} style="margin-top:.4rem"><summary class="small muted">Archivées · ${arch.length}</summary>${arch.map(row).join("")}</details>` : ""}</div>`;
}

// « Courrier »: the mail an agent received, waiting or handled (the governor's
// box, another agent's message in the inbox), the orphans on top (a box nobody
// reads: bin/guildery send without --thread). The whole text on click (/api/mail), escaped.
const mailTexts = {};   // "<agent>/<name>" → its whole text, once fetched
const mailChip = m => m.orphan ? `<span class="chip bad" title="boîte que personne ne lit : ${esc(m.box)}">orphelin</span>`
  : m.pending ? `<span class="chip warn">en attente</span>` : `<span class="chip">traité</span>`;
function mailPanel(id) {
  const L = (S.mail_log || {})[id] || [], waiting = L.filter(m => m.pending).length, lost = L.filter(m => m.orphan).length;
  return `<section class="panel" style="padding:1rem;margin-bottom:16px"><h2 class="sec">Courrier
      ${waiting ? `<span class="chip warn">${waiting} en attente</span>` : ""}${lost ? `<span class="chip bad">${lost} orphelin${lost > 1 ? "s" : ""}</span>` : ""}</h2>
    ${L.map(m => { const k = id + "/" + m.name, open = opened["mail-" + k];
      return `<div class="sig" role="button" tabindex="0" style="cursor:pointer" aria-expanded="${!!open}" title="${esc(m.box + "/" + m.name)}"
          onclick="toggleMail(${esc(JSON.stringify(id))},${esc(JSON.stringify(m.name))})" onkeydown="if(event.key==='Enter')this.click()">
        <span><span class="muted small">${dayhm(m.at)}</span> <span class="chip acc">${esc(m.from)}</span> ${esc(m.text)}</span><b>${mailChip(m)}</b></div>
        ${open ? `<pre class="tick" style="max-height:24rem;overflow:auto;margin:.3rem 0 .6rem">${mailTexts[k] == null ? "chargement…" : esc(mailTexts[k])}</pre>` : ""}`; }).join("")
      || `<div class="empty">Aucun courrier.</div>`}</section>`;
}
function toggleMail(agent, name) {
  const k = agent + "/" + name;
  opened["mail-" + k] = !opened["mail-" + k];
  if (opened["mail-" + k] && mailTexts[k] == null)
    fetch(`/api/mail?agent=${encodeURIComponent(agent)}&name=${encodeURIComponent(name)}`).then(r => r.ok ? r.json() : null)
      .then(j => { mailTexts[k] = j ? j.text : "Introuvable : ce courrier n'est plus dans sa liste."; render(); })
      .catch(() => { mailTexts[k] = "Lecture impossible."; render(); });
  render();
}

// Issues labelled dept:<id> + roadmap (bin/console fetch_roadmap): à venir by
// priority, en cours with its PR, livré (last 10). Two dept:* labels = double claim.
function roadmapPanel(id) {
  const r = ((S.roadmap || {}).depts || {})[id];
  const row = i => `<div class="sig"><span><a href="${esc(i.url)}" target="_blank" rel="noopener">#${i.number}</a> ${esc(i.title)}
      ${i.depts.length > 1 && !i.closed ? `<span class="chip warn" title="claimé par ${esc(i.depts.join(", "))} : le maestro tranche">double claim</span>` : ""}
      ${i.prs.map(p => `<a class="chip" href="${esc(p.url)}" target="_blank" rel="noopener">PR #${p.number}${p.draft ? " (draft)" : ""}</a>`).join(" ")}</span>
    <b>${esc(i.priority || "")}${i.milestone ? ` <span class="muted small">${esc(i.milestone)}</span>` : ""}</b></div>`;
  const part = (t, l) => l.length ? `<div class="small muted" style="margin-top:.5rem">${t} (${l.length})</div>${l.map(row).join("")}` : "";
  const body = !r ? `<div class="empty">${S.roadmap_error ? "GitHub injoignable : " + esc(S.roadmap_error.slice(0, 120)) : "Roadmap pas encore chargée."}</div>`
    : r.todo.length + r.doing.length + r.done.length === 0 ? `<div class="empty">Rien de claimé.</div>`
    : part("En cours", r.doing) + part("À venir", r.todo) + part("Livré", r.done);
  return `<section class="panel" style="padding:1rem;margin-bottom:16px"><h2 class="sec">Roadmap</h2>${body}
    ${r && S.roadmap_error ? `<div class="small muted">Dernière lecture conservée (${esc(S.roadmap_error.slice(0, 80))}).</div>` : ""}</section>`;
}

// ------------------------------------------------------------- render loop

// Every render patches the page in place instead of replacing it (innerHTML):
// what the Director is looking at keeps its scroll (a conversation he is
// reading back, a transcript), focus, text selection, a playing video.
// Siblings pair by position, or by id / data-key when they have one (a list
// whose items come and go). Form state follows the markup, except the field
// being typed in (drafts carry it). An element whose data-memo is the same on
// both sides is kept as is, unvisited (a diff's open file: thousands of rows).
function morph(el, html) {
  const tpl = document.createElement("template");
  tpl.innerHTML = html;
  if (MIC) tpl.content.querySelectorAll("textarea[data-draft]").forEach(micWrap);
  patchChildren(el, tpl.content);
}
const nodeKey = n => n.nodeType === 1 ? n.id || n.getAttribute("data-key") || "" : "";
function patchChildren(from, to) {
  const keyed = new Map();
  for (const c of from.childNodes) { const k = nodeKey(c); if (k) keyed.set(k, c); }
  let cur = from.firstChild;
  for (const n of [...to.childNodes]) {
    const k = nodeKey(n);
    let old = k ? keyed.get(k) : cur && !nodeKey(cur) ? cur : null;
    if (old && old.nodeName !== n.nodeName) old = null;
    if (!old) { from.insertBefore(n, cur); continue; }
    if (k) keyed.delete(k);
    if (old === cur) cur = cur.nextSibling; else from.insertBefore(old, cur);
    patchNode(old, n);
  }
  while (cur) { const next = cur.nextSibling; cur.remove(); cur = next; }
}
function patchNode(a, b) {
  if (a.nodeType !== 1) { if (a.nodeValue !== b.nodeValue) a.nodeValue = b.nodeValue; return; }
  if (a.hasAttribute("data-memo") && a.getAttribute("data-memo") === b.getAttribute("data-memo")) return;
  for (const {name} of [...a.attributes]) if (!b.hasAttribute(name)) a.removeAttribute(name);
  for (const {name, value} of b.attributes) if (a.getAttribute(name) !== value) a.setAttribute(name, value);
  if (a.nodeName === "INPUT" && a.type !== "file") {
    a.checked = b.hasAttribute("checked");
    if (a !== document.activeElement && !a.dataset.draft) a.value = b.getAttribute("value") ?? "";
  } else if (a.nodeName === "OPTION") a.selected = b.hasAttribute("selected");
  if (a.nodeName !== "TEXTAREA") patchChildren(a, b);
}
// A text field grows with its content up to half the screen, then scrolls
// inside. Collapsing it to measure may shorten the page for an instant: the
// scrolled ancestors (the window included) get their position back.
function fit(el) {
  if (!el.offsetParent) { el._fit = null; return; }   // hidden: measured once shown
  const kept = [];
  for (let p = el.parentElement; p; p = p.parentElement) if (p.scrollTop) kept.push([p, p.scrollTop]);
  el.style.height = "auto";
  const cs = getComputedStyle(el), h = el.scrollHeight + parseFloat(cs.borderTopWidth) + parseFloat(cs.borderBottomWidth), cap = innerHeight / 2;
  el.style.height = Math.min(h, cap) + "px";
  el.style.overflowY = h > cap ? "auto" : "hidden";
  for (const [p, t] of kept) p.scrollTop = t;
  el._fit = [el.value, el.style.height, el.style.overflowY, el.clientWidth];
}
// Bound once: rendered elements outlive a render now.
document.addEventListener("input", e => {
  const k = e.target.dataset && e.target.dataset.draft;
  if (k) drafts[k] = e.target.value;
  if (e.target.nodeName === "TEXTAREA") fit(e.target);
});
document.addEventListener("toggle", e => { const k = e.target.dataset && e.target.dataset.open; if (k) opened[k] = e.target.open; }, true);

function render() {
  if (!S) return;
  // Keep what the Director is typing, where the caret is, and what is unfolded.
  const a = document.activeElement, focusKey = a && a.dataset && a.dataset.draft, sel = focusKey ? [a.selectionStart, a.selectionEnd] : null;
  // A conversation sticks to its last message while read at the bottom, and
  // opens at it; scrolled back, it stays where the Director is reading.
  const chats = [...document.querySelectorAll(".chat[id]")].map(c => [c.id, c.dataset.conv, c.scrollHeight - c.scrollTop - c.clientHeight < 40]);
  // On a phone (≤ 600 px) the Boîte › Maestro thread does not scroll, the page does: same rule, measured on the page.
  const pc = tab === "chat" && document.getElementById("chat"), pageAtBottom = !!pc && pc.getBoundingClientRect().bottom - innerHeight < 40;
  renderBar();
  uxSeen(tab);
  const views = {inbox: renderInbox, releases: renderReleases, factory: renderFactory, lab: renderLab, decisions: renderDecisions, self: renderSelf, departments: renderDepartments, "departments/work": renderDeptWork, interactions: renderDeptGraph, committees: renderCommittees, chat: renderChat, demos: renderDemos, settings: renderSettings};
  const h = halt();
  morph(document.getElementById("main"), (h ? `<div class="banner bad"><b>${h.label}.</b> ${esc(h.text)} <button class="small" onclick="togglePause()">Reprendre</button></div>` : "")
    + (beatStopped() != null ? `<div class="banner bad"><b>Le tick ${beatSince(beatStopped())} :</b> la Guildery ne fait rien d'elle-même
      (aucune réponse, aucun atterrissage, aucun lancement). Rien ne le planifie sur cette machine : <code>${esc(S.heartbeat.fix)}</code></div>` : "")
    + (S.build_off.on ? `<div class="banner warn"><b>Orchestre à l'arrêt :</b> aucun concert ne démarre, les sessions en cours finissent.
      <button class="small" onclick="go('dept/ops')">${ico("chat")} Parler à AIOps</button><button class="small" onclick="go('dept/air')">${ico("chat")} Parler à AIR</button>
      <button class="small" onclick="toggleBuild()">Relancer</button></div>` : "")
    + (tab.startsWith("dept/") ? renderDeptPage(tab.slice(5)) : tab.startsWith("demos/") ? renderDemos(tab.slice(6))
      : tab.startsWith("settings/") ? renderSettings(tab.slice(9))
      : tab.startsWith("releases/") ? renderReleases(tab.slice(9))
      : tab.startsWith("self/") ? renderSelf(tab.slice(5))
      : (views[tab] || renderReleases)()) + renderDrawer() + statePanel() + renderGallery() + renderDiff() + renderFab());
  document.querySelectorAll("[data-draft]").forEach(el => {
    const k = el.dataset.draft;
    const v = drafts[k] ?? "";   // a patched field may have held another draft (one conversation's composer reused for the next)
    if (el.value !== v) el.value = v;
    // morph drops the inline height: put back the measured one, measure again only for another text
    if (el.nodeName === "TEXTAREA") { if (el._fit && el._fit[0] === el.value) [, el.style.height, el.style.overflowY] = el._fit; else fit(el); }
    if (k === focusKey && el !== document.activeElement) { el.focus(); if (sel) el.setSelectionRange(sel[0], sel[1]); }
  });
  document.querySelectorAll("textarea[data-draft]").forEach(el => { if (!el._fit || el._fit[3] !== el.clientWidth) fit(el); });   // shown since, or rewrapped by a new width
  const before = new Map(chats.map(([id, conv, atBottom]) => [id, [conv, atBottom]]));
  document.querySelectorAll(".chat[id]").forEach(c => {
    const [conv, atBottom] = before.get(c.id) || [null, true];
    if (atBottom || c.dataset.conv !== conv) c.scrollTop = c.scrollHeight;
  });
  const phone = tab === "chat" && matchMedia("(max-width:600px)").matches && document.getElementById("chat");
  // after go()'s scrollTo(0, 0): to the thread's end, composer in view
  if (phone && (pageAtBottom || phone.dataset.conv !== phoneConv)) requestAnimationFrame(() => { const c = document.getElementById("chat"), end = c && (c.nextElementSibling || c);
    if (end) window.scrollTo(0, scrollY + end.getBoundingClientRect().bottom - innerHeight); });
  phoneConv = phone ? phone.dataset.conv : "";
  if (tab === "chat" || (thread && thread.id === "dept-governor")) markChatSeen();   // the maestro's thread, its tab or the Boîte's sheet
  document.querySelectorAll(".chat[data-conv^='dept-']").forEach(c => markConvSeen(c.dataset.conv));   // opened (drawer or dept/<id>): seen
  document.querySelectorAll(".grill-wide .grill-conv .chat").forEach(c => { if (c.getClientRects().length) markConvSeen(c.dataset.conv); });   // a grill's, unless folded
  document.documentElement.classList.toggle("galopen", !!gal || !!dv);
  // zoom only in the gallery (proposal 2026-10-06-d47); back to the locked viewport, the browser resets the scale to 1
  const vp = document.querySelector('meta[name="viewport"]'), vpWant = gal ? "width=device-width, initial-scale=1" : "width=device-width, initial-scale=1, maximum-scale=1";
  if (vp && vp.content !== vpWant) vp.content = vpWant;
  const cur = document.querySelector(".gal-strip .cur"), seen = gal ? gal.on + gal[gal.on] : "";
  if (cur && seen !== galSeen) cur.scrollIntoView({block: "nearest", inline: "nearest"});
  galSeen = seen;
  impClampFit();
  grillClampFit();
  railWatch();
  grillHeld();
  if (bandAt !== tab) { bandAt = tab; stripKeep(document.querySelector("main nav.compact")); }   // a new view only: he may scroll it
  vmWatch();
}
let bandAt = "", phoneConv = "";   // phoneConv: the conversation Boîte › Maestro showed on a phone at the last render, "" elsewhere

// The page's version (proposal 2026-10-04-d40): the console_rev of the first state it got. A later
// state carrying another means the server serves a newer console: the header offers a reload.
const pageRev = {rev: null, at: new Date().toISOString()};
const consoleStale = () => !!(S && pageRev.rev && S.console_rev && S.console_rev !== pageRev.rev);
function gotState(j) { S = j; if (pageRev.rev == null && S.console_rev) pageRev.rev = S.console_rev; if (!busy.skin) skinApply(S.skin); installLand(); }
// Reload, after a confirm if a draft would be lost (drafts live in memory only). Before it, the
// service worker is updated (a new sw.js takes over at once: skipWaiting, clients.claim) and any
// Cache Storage emptied, so nothing it holds outlives the reload; 3 s at most, then reload anyway.
async function reloadConsole() {
  if (Object.values(drafts).some(v => typeof v === "string" && v.trim()) && !confirm("Un brouillon en cours sera perdu. Recharger la console ?")) return;
  const sw = Promise.all([
    navigator.serviceWorker && navigator.serviceWorker.getRegistration("/").then(reg => reg && reg.update()),
    window.caches && caches.keys().then(ks => Promise.all(ks.map(k => caches.delete(k)))),
  ]).catch(() => {});
  await Promise.race([sw, new Promise(r => setTimeout(r, 3000))]);
  location.reload();
}

// The state stream. bin/console sends a state or a ping at least every 20 s: a stream silent for
// SSE_STALE_MS (a Wi-Fi change, a device asleep, an installed app back from the background: no
// error, just nothing more) or closed for good is reopened, and the page shows itself offline
// meanwhile instead of a frozen state as live (whose heartbeat would then claim the tick stopped).
const SSE_STALE_MS = 50000;
let sse = null, heardAt = 0;
const stateOld = () => !!sse && !live;   // streaming, nothing heard lately: what the page shows is old
function connect() {
  const once = new URLSearchParams(location.search).has("once");
  const load = () => fetch("/api/state").then(r => { if (r.status === 401) location.reload(); return r.json(); }).then(j => { gotState(j); render(); });
  if (once || !window.EventSource) { load(); return; }
  if (sse) sse.close();
  const es = sse = new EventSource("/api/events");
  heardAt = Date.now();
  es.addEventListener("state", e => { heardAt = Date.now(); gotState(JSON.parse(e.data)); live = true; refreshTranscripts(); render(); });
  es.addEventListener("ping", () => { heardAt = Date.now(); });
  // A dropped stream may be a logged-out device (401 → login page) or a remote one whose access closed (403).
  es.onerror = () => { live = false; if (S) render(); fetch("/api/state").then(r => { if (r.status === 401 || r.status === 403) location.reload(); }).catch(() => {}); };
}
function sseCheck() {
  if (!sse || sse.readyState !== EventSource.CLOSED && Date.now() - heardAt < SSE_STALE_MS) return;
  live = false; if (S) render();
  connect();
}
window.addEventListener("hashchange", () => { const h = location.hash.slice(1); if (!h) return; const k = navRoute(h);
  if (k !== tab) { tab = k; thread = null; gal = null; dv = null; navOpen = false; render(); window.scrollTo(0, 0); } });
document.addEventListener("keydown", e => {
  if (e.key !== "Escape") return;
  if (navOpen) navClose(true);
  else if (thread) { thread = null; render(); }
});
document.addEventListener("click", e => { if (navOpen && !e.target.closest(".brandwrap")) navClose(); });
connect();
warmVoice();
pushCheck();
setInterval(render, 30000);   // « il y a 3 min », « depuis 12 min »: the state is only pushed when it changes
setInterval(sseCheck, 10000);
document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible") sseCheck(); });
window.addEventListener("online", sseCheck);
