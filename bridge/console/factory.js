// Orchestre (factory) tab: what runs, what waits, and why nothing else moves.
// Loaded before the page script; uses its globals (S, esc, md, dur, ago, hm,
// dayhm, usd, opened, drafts, busy, send, prStage, liveVerdict, sessionsFor, sessionsOn, prKeys, hostOf, itemNum, findPR, findIssue,
// deptOf, emblem, subjectOf, REL_STEPS, reviewBlockers, reviewRun, straightRun, isLot, relLabel, issueStage, blockedWhy, openThread, render, subNav)
// at call time only.
"use strict";

const WHO = {director: ["Directeur", "warn"], governor: ["maestro", "acc"], builder: ["musicien", ""], reviewer: ["critique", ""],
  ci: ["CI", "bad"], budget: ["budget", "bad"], external: ["extérieur", ""], guildery: ["en cours", "ok"], ops: ["AIOps", "vio"]};
// The Guildery working on itself (Auto-amélioration): applying an improvement,
// AIOps framing one in its card, the nightly review and the weekly retro.
const selfWork = h => /^(improve|compact)-/.test(h.role || "") || ((h.scope || {}).items || []).some(k => k.startsWith("proposal-"));
// A chantier of an auto lot (bin/build --release auto/<date>, norms/L5-quality.md § « Branches auto/<date> »).
const autoWork = h => /^auto\//.test(String((h.scope || {}).release || ""));
const AUTO_CHIP = `<span class="chip vio" title="concert auto : AUTO_PATHS (les tests) et le périmètre de son objectif (Réglages › Routines), sur une branche auto/&lt;date&gt; que tu merges dans main au reset">auto</span>`;
const TICK = {paused: ["En pause", "bad"], "hard-stop": ["Quota de la semaine atteint", "bad"], hold: ["Fenêtre de 5 h pleine", "bad"],
  idle: ["Rien à faire pour le maestro", ""], busy: ["Maestro déjà au travail", "run"], wake: ["Maestro réveillé", "ok"]};
const transcripts = {}, trAt = {}, told = {};   // told: record id → what became of the Director's last message

const whoChip = w => { const [l, c] = WHO[w] || [w, ""]; return `<span class="chip ${c}">${esc(l)}</span>`; };

// Where one open PR is stuck, and who has to act. Same stages as the release
// board (prStage), plus what the board doesn't show: conflicts, red CI, and
// the Director's feedback or verdict still in the governor's queue.
function prBlock(pr, lot = false) {
  const [stage, why] = prStage(pr);
  const runs = sessionsFor(prKeys(pr), pr);
  if (runs.length) return {who: "guildery", why};
  const mail = ((S.factory || {}).queues || {}).governor || [];
  if (mail.some(m => m.name.includes(`pr${pr.number}-`))) return {who: "governor", why: "ton retour GitHub attend le maestro (dans sa boîte)"};
  const v = liveVerdict(pr);   // a « changes » / « question » the PR has moved past no longer waits on the governor
  if (v && !v.handled) return {who: "governor", why: `ton verdict « ${v.verdict} » attend le maestro`};
  if (pr.mergeable === "CONFLICTING") return {who: "governor", why: "conflits avec la branche release : rebase à lancer"};
  if (pr.ci === "failing") return {who: "governor", why: "CI rouge : " + (pr.ci_failing || []).join(", ")};
  if (pr.draft) return {who: "governor", why: "brouillon, aucun musicien au travail"};
  if (stage === "review") return {who: "governor", why: why + " : revue à lancer"};
  if (stage === "fixes") return {who: "governor", why: why + ", aucun musicien au travail"};
  if (lot) return {who: "governor", why: why + " : bin/auto-merge la fusionne si chaque règle tient"};
  return {who: "director", why: why + " : à toi de merger ou de commenter"};
}

// What stands in a release besides its issues without a PR (those are in the waiting list, waitList): its open PRs,
// and once every issue has one and none is open, the end of the release.
function releaseBlocks(rel) {
  const out = [];
  const open = rel.prs.filter(p => p.state === "OPEN");
  const covered = new Set(rel.prs.flatMap(p => p.issues || []));
  const free = (rel.issues || []).filter(i => i.state === "OPEN" && !covered.has(i.number));
  if (!open.length && !free.length) {
    const X = rel.straight || {}, n = reviewBlockers(rel), busyX = straightRun(rel.version) || X.requested != null;
    out.push(!rel.prs.length ? {item: rel.version, who: "director", why: "rien à construire : priorités ? (onglet Cadrage)"}
      : n ? {item: rel.version, who: "director", why: `la revue garde ${n} bloquant${n > 1 ? "s" : ""} : à trancher (onglet Revue)`}
      : X.open ? {item: rel.version, who: busyX ? "guildery" : "director", why: busyX ? `mise au carré en cours (${X.open} point${X.open > 1 ? "s" : ""})`
        : `mise au carré à lancer : ${X.open} point${X.open > 1 ? "s" : ""} (rebase, étiquettes, PR vers main)`}
      : {item: rel.version, who: "director", why: rel.to_main ? `tout est en ordre : merger la release (#${rel.to_main.number})` : "tout est intégré : la PR vers main manque"});
  }
  open.forEach(p => out.push({item: "#" + p.number, url: p.url, title: p.title, ...prBlock(p)}));
  return out;
}

// An auto lot (kind auto): its open PRs (bin/auto-merge merges them, never
// him), then what stands between the lot and his merge into main.
function lotBlocks(rel) {
  const out = [], open = rel.prs.filter(p => p.state === "OPEN"), item = relLabel(rel);
  const R = rel.review || {}, Sh = rel.ship || {}, n = reviewBlockers(rel), busyR = reviewRun(rel.version) || R.requested != null;
  if (!open.length) out.push(!rel.to_main ? {item, who: "governor", why: `PR ${rel.branch} → main à ouvrir le ${rel.date}, le lot rebasé sur main`}
    : n ? {item, who: "director", why: `l'audit garde ${n} bloquant${n > 1 ? "s" : ""} : à trancher (onglet Revue)`}
    : busyR ? {item, who: "guildery", why: "audit du lot en cours"}
    : !R.doc ? {item, who: "governor", why: "audit du lot pas encore fait (onglet Revue)"}
    : Sh.ready ? {item, who: "director", why: `tout est vert : merger le lot (#${rel.to_main.number})`}
    : {item, who: "governor", why: (Sh.checks || []).filter(c => c.level !== "ok").map(c => c.label).join(" ; ")});
  open.forEach(p => out.push({item: "#" + p.number, url: p.url, title: p.title, ...prBlock(p, true)}));
  return out;
}

// The chantiers' waiting list, in the drive's order (governor.md § Drive): each release's milestone issues without a PR
// (releaseBlocks' free ones) by their board stage (issueStage), the launchable ones first, those behind a grill not
// passed folded to one line per release; a launchable one the last verdict leaves (verdict.left, read by issue numbers,
// « #1900 #1915 » names both) is « sautée par le drive », with the verdict's why and waiting_on. Then the auto and deps
// lanes: their mail waiting in the governor's box, else the tick's « no auto: » / « no deps: » note (bin/tick
// auto_wake, deps_wake), only written on a drive beat. kind: issue | grill | lane.
const WAIT_STAGE = ["queued", "building", "blocked", "framing"];
const LANE_WHO = [[/coupé|routine/, "director"], [/quota|pace|lost at the reset/, "budget"], [/GiB free/, "ops"], [/running/, "guildery"], [/gh unavailable|Dependabot/, "external"]];
function waitList() {
  const f = S.factory || {}, v = f.verdict || {}, k = f.tick || {}, mail = (f.queues || {}).governor || [], out = [];
  const left = new Map((v.left || []).flatMap(l => (String(l.item || "").match(/#\d+/g) || []).map(n => [+n.slice(1), l])));
  (S.releases || []).filter(r => !isLot(r)).forEach(rel => {
    const covered = new Set(rel.prs.flatMap(p => p.issues || []));
    const free = (rel.issues || []).filter(i => i.state === "OPEN" && !covered.has(i.number)).map(i => [i, issueStage(i, rel)]);
    WAIT_STAGE.forEach(st => free.filter(([, s]) => s === st).forEach(([i]) => {
      const row = {kind: "issue", stage: st, item: "#" + i.number, url: i.url, title: `${rel.version} · ${i.title || ""}`};
      const l = st === "queued" && left.get(i.number), b = st === "blocked" && blockedWhy(i);
      out.push(l ? {...row, skipped: true, why: l.why || "", who: l.waiting_on || "governor", at: v.at}
        : st === "queued" ? {...row, why: "lançable : le prochain drive la lance", who: "governor"}
        : b ? {...row, why: "bloquée : " + b.why, who: "guildery", at: b.at}
        : st === "framing" ? {...row, why: "à cadrer (ta demande à Product, QA ou Design)", who: "guildery"}
        : {...row, why: "sur scène, sans PR encore", who: "guildery"});
    }));
    const g = free.filter(([, s]) => s === "grilling").length;
    if (g) out.push({kind: "grill", item: rel.version, href: `#releases/${rel.version}/grill`, who: "director",
      why: `${g} issue${g > 1 ? "s" : ""} attend${g > 1 ? "ent" : ""} le grill de ${rel.version}`});
  });
  const notes = String(k.drive || "").split("; ");
  [["auto", "voie auto"], ["deps", "voie deps"]].forEach(([lane, item]) => {
    const m = mail.find(x => (x.name || "").endsWith(`-${lane}.md`));
    const note = notes.find(s => s.startsWith(`no ${lane}: `) || s.startsWith(`${lane} mail sent`));
    // the deps lot open (fetch_deps, proposal 2026-10-08-d8): the row leads to its card in Releases
    const lot = lane === "deps" && (S.releases || []).find(isDeps), row = {kind: "lane", item, ...(lot ? {href: `#releases/${lot.version}`} : {})};
    out.push(m ? {...row, who: "governor", at: m.at, why: `mail ${lane} en attente dans la boîte du maestro : ${m.text}`}
      : note && note.startsWith("no ") ? {...row, why: "pas lancée : " + note.slice(`no ${lane}: `.length),
        who: (LANE_WHO.find(([re]) => re.test(note)) || [0, "governor"])[1]}
      : note ? {...row, who: "governor", why: note}
      : {...row, who: "governor", why: `décidée au prochain drive (${dayhm(k.next_drive) || "au prochain battement"}) : le dernier battement n'en était pas un`});
  });
  return out;
}
function waitPanel(list) {
  const f = S.factory || {}, k = f.tick || {}, mail = (f.queues || {}).governor || [];
  const n = list.filter(x => x.stage === "queued").length, free = k.cap == null ? "?" : Math.max(0, k.cap - k.workers), s = x => x > 1 ? "s" : "";
  return `<p class="small muted" style="margin-top:0">${n} lançable${s(n)} · ${free} concert${s(free)} libre${s(free)} · prochain drive ${dayhm(k.next_drive) || "au prochain battement"}
      · boîte du maestro : ${mail.length} mail${s(mail.length)}${mail.length ? `, le plus ancien ${hm(mail[0].at)}` : ""}</p>
    <table class="list">${list.map(x => `<tr><td style="white-space:nowrap">${x.url ? `<a href="${esc(x.url)}" target="_blank">${esc(x.item)}</a>`
      : x.href ? `<a href="${esc(x.href)}">${esc(x.item)}</a>` : `<b>${esc(x.item)}</b>`}</td>
      <td class="small">${x.title ? `<span class="muted">${esc(x.title.slice(0, 70))}</span><br>` : ""}${x.skipped ? `<span class="chip warn">sautée par le drive</span> ` : ""}${esc(x.why)}</td>
      <td>${whoChip(x.who)}</td><td class="small muted" style="white-space:nowrap">${ago(x.at)}</td></tr>`).join("")}</table>`;
}

function tickPanel() {
  const f = S.factory || {}, k = f.tick;
  if (!k) return `<div class="empty">Pas encore de décision enregistrée (le prochain battement l'écrit).</div>`;
  const [label, cls] = TICK[k.decision] || [k.decision, ""];
  const b = k.budget || {};
  const rows = [
    ["Décision", `<span class="chip ${cls}">${esc(label)}</span> <span class="small muted">${esc(k.reason)} · ${ago(k.at)}</span>`],
    ["Drive", esc(k.drive || "—")],
    ["Concerts", `${k.workers}/${k.cap}` + (k.workers >= k.cap ? ` <span class="chip warn">plafond</span>` : "")],
    ["Rythme", esc(k.pace || "—")],
    ["Budget", BUDGET_KEYS.map(lk => { const lv = b[lk] || {}, sv = S.budget && S.budget[lk];
      return `${BLV[lk]} : ` + (lv.mode && lv.mode !== "normal" ? `${esc(budgetTitle(lk, lv.mode))} jusqu'à ${dayhm(lv.until)}`
        : "normal" + (sv && !sv.active ? ` <span class="small muted">(consigne ${esc(budgetTitle(lk, sv.mode))} expirée ${dayhm(sv.until)})</span>` : "")); }).join("<br>")],
    ["Cadence", `toutes les ${k.drive_every_min} min · dernier ${dayhm(k.last_drive) || "jamais"} · prochain ${dayhm(k.next_drive) || "au prochain battement"}`],
  ];
  return `<table class="list">${rows.map(([a, v]) => `<tr><th style="width:7rem">${a}</th><td>${v}</td></tr>`).join("")}</table>`;
}

function verdictPanel() {
  const v = (S.factory || {}).verdict;
  if (!v) return `<div class="empty">Le maestro n'a pas encore écrit de verdict (runtime/drive/verdict.json, après chaque drive).</div>`;
  return `<p class="small muted">${esc(v.wake || "")} · ${dayhm(v.at)} (${ago(v.at)})</p>
    ${(v.started || []).length ? `<h3 class="small">Lancé</h3><ul>${v.started.map(s => `<li><b>${esc(s.role)}</b> ${esc(s.what)}</li>`).join("")}</ul>` : ""}
    ${(v.left || []).length ? `<h3 class="small">Laissé</h3><table class="list">${v.left.map(l =>
      `<tr><td><b>${linkify(l.item, S.repo)}</b></td><td>${esc(l.why)}</td><td>${whoChip(l.waiting_on)}</td></tr>`).join("")}</table>` : ""}`;
}

function sessionCard(h) {
  const k = "tr-" + h.session_id, last = h.last;
  const rec = h.governed && h.gid && (S.running || []).find(s => s.id === h.gid);
  const quiet = h.headless && h.quiet;
  const tr = transcripts[h.session_id];
  return `<div class="panel" data-key="s-${esc(h.pid)}" style="padding:.7rem;margin-bottom:.6rem">
    <div><b>${esc(h.role || h.title || "session interactive")}</b>${selfWork(h) ? ` <span class="chip vio" title="la Guildery travaille sur elle-même">auto-amélioration</span>` : ""}${autoWork(h) ? ` ${AUTO_CHIP}` : ""}${rec ? alertChip(rec) : ""}
      ${h.busy ? `<span class="chip run" title="le modèle travaille : sa dernière étape n'est pas une réponse"><span class="dot live"></span>au travail</span>`
        : h.headless ? "" : `<span class="chip" title="a répondu, attend son utilisateur"><span class="dot"></span>en attente</span>`}
      ${h.governed ? "" : `<span class="chip warn" title="lancée hors de bin/guildery : ni budget ni registre">hors gouvernance</span>`}
      <span class="small muted">${esc(h.model || "")} · ${h.agent === "omp" ? "omp · " : ""}${h.headless ? "sans tête" : esc(h.entrypoint || "interactive")} · pid ${h.pid} · depuis ${dur(h.started_at)}</span>
      ${quiet ? `<span class="chip bad">silencieuse depuis ${ago(h.active_at).replace("il y a ", "")}</span>` : ""}</div>
    ${ownerLine(h.scope, h.role, rec && rec.thread)}
    <div class="small muted">${esc(h.cwd.replace(/^.*\/Projets\//, ""))}</div>
    ${last ? `<div class="small" style="margin-top:.3rem">${last.kind === "tool" ? "🔧" : last.kind === "error" ? "⚠️" : last.kind === "say" ? "💬" : "↩"} ${esc(last.text)} <span class="muted">${ago(h.active_at)}</span></div>` : ""}
    <div class="acts" style="margin-top:.4rem">${h.session_id ? `<button class="small ${opened[k] ? "sel" : ""}" onclick="toggleTranscript('${esc(h.session_id)}')">${opened[k] ? "masquer" : "voir le fil"}</button>
      <code class="small" style="user-select:all" title="${h.agent === "omp" ? "reprendre dans un terminal (la même session, pas une copie)" : "reprendre dans un terminal (une copie : --resume fork la session)"}">${esc(h.resume)}</code>` : `<span class="small muted">sans fichier de session</span>`}</div>
    ${rec ? sessionMsg(rec) : ""}
    ${transcriptBlock(h.session_id)}
  </div>`;
}
// The Director's word to a governed session (bin/guildery tell): it resumes
// with it, right away or at the end of its running turn. A conversation turn
// is answered in its conversation.
function queuedChip(rec) {
  const n = rec.queued || 0;
  return n ? `<span class="chip warn" title="remis à la session à la fin de son tour">${n} message${n > 1 ? "s" : ""} en attente</span>` : "";
}
function sessionMsg(rec) {
  if (rec.thread) return `<div class="small muted" style="margin-top:.3rem">réponds dans sa conversation</div>`;
  const k = "msg-" + rec.id;
  return `<div class="form" style="margin-top:.4rem">${queuedChip(rec)}
    <textarea data-draft="${k}" rows="2" placeholder="Écris à cette session : elle reprend avec ton message (à la fin de son tour si elle tourne)"></textarea>
    <div><button class="primary small" ${busy[k] ? "disabled" : ""} onclick="sendSessionMsg('${esc(rec.id)}')">Envoyer</button></div>
    ${told[rec.id] ? `<div class="sent">→ ${esc(told[rec.id])}</div>` : ""}</div>`;
}
// A finished session's row: its box on demand.
function msgToggle(rec) {
  if (rec.thread) return `<span class="small muted">réponds dans sa conversation</span>`;
  const k = "msg-" + rec.id;
  return `${queuedChip(rec)}<button class="small ${opened[k] ? "sel" : ""}" onclick="opened['${k}']=!opened['${k}'];render()">écrire</button>`;
}
function sendSessionMsg(id) {
  const k = "msg-" + id, text = (drafts[k] || "").trim();
  if (!text) return;
  send(k, "/api/session/message", {id, text}, r => {
    delete drafts[k];
    told[id] = r.status === "queued" ? "message en attente : la session le reçoit à la fin de son tour" : "session relancée avec ton message";
  });
}
// A running record: its card, or a line while its process is not seen yet.
function liveSession(s) {
  const h = hostOf(s.id);
  return h ? sessionCard(h) : `<div class="small"><span class="chip run"><span class="dot live"></span>${esc(s.role)}</span>${autoWork(s) ? ` ${AUTO_CHIP}` : ""}${alertChip(s)} démarre… ${dur(s.started_at)}${ownerLine(s.scope, s.role, s.thread)}${sessionMsg(s)}</div>`;
}
// A builder past its budget alert (bin/guildery's watcher): it goes on, the
// governor was told; only the safety stop (budget_usd), if any, ends it.
const alertChip = rec => rec.budget_alert == null ? "" : ` <span class="chip warn" title="a passé l'alerte de ${usd(rec.alert_usd)} (${usd(rec.budget_alert)} au relevé) : il continue, le maestro est prévenu${rec.budget_usd ? ` ; arrêt de sécurité à ${usd(rec.budget_usd)}` : ""}">⚠ au-delà de l'alerte</span>`;
function transcriptBlock(id) {
  if (!opened["tr-" + id]) return "";
  const tr = transcripts[id];
  return `<div class="small" style="max-height:24rem;overflow:auto;margin-top:.4rem">${tr == null ? "chargement…" : tr.length ? tr.map(e =>
      `<div class="ev"><span class="muted">${hm(e.at)}</span><span class="k">${STEP[e.kind] || "·"}</span><span class="d">${esc(e.text)}</span></div>`).join("") : "Pas de fil."}</div>`;
}
function fetchTranscript(id) {
  fetch("/api/session?id=" + encodeURIComponent(id)).then(r => r.ok ? r.json() : [])
    .then(j => { transcripts[id] = j; render(); }).catch(() => { transcripts[id] = []; render(); });
}
function toggleTranscript(id) {
  const k = "tr-" + id;
  opened[k] = !opened[k];
  if (opened[k]) fetchTranscript(id);
  render();
}
// An open thread follows its session: refetched when its transcript moved
// (each push carries the live sessions' last activity).
function refreshTranscripts() {
  for (const k in opened) {
    if (!k.startsWith("tr-") || !opened[k]) continue;
    const id = k.slice(3), h = hostOf(id);
    if (h && h.active_at && h.active_at !== trAt[id]) { if (trAt[id] !== undefined) fetchTranscript(id); trAt[id] = h.active_at; }
  }
}

// What a session works for, from the ledger: the item (opens its card), the
// release and its step (opens that tab), the department.
const STEP_ITEM = {scope: "scope", grill: "grill", review: "review", straighten: "straight"};   // item prefix → step tab
function itemLabel(k) {
  const n = itemNum(k);
  if (n) { const [p] = findPR(+n), [i] = p ? [null] : findIssue(+n), x = p || i;
    return [p ? "PR #" + n : "#" + n, x && x.title, p ? "pr-" + n : "issue-" + n]; }
  const [kind, ref] = [k.split("-")[0], k.slice(k.indexOf("-") + 1)];
  const step = STEP_ITEM[kind] && (REL_STEPS.find(([s]) => s === STEP_ITEM[kind]) || [])[1];
  const pre = {release: "Release ", ask: "Décision ", proposal: "Amélioration "}[kind];
  const imp = kind === "proposal" && (S.improvements || []).find(i => i.id === ref);
  return [step ? `${step} ${ref}` : pre ? pre + ref : k, imp ? imp.title : "", k];
}
function openItem(k) {
  const kind = k.split("-")[0], ref = k.slice(k.indexOf("-") + 1);
  if (STEP_ITEM[kind]) { location.hash = `releases/${ref}/${STEP_ITEM[kind]}`; return; }
  const [label, , key] = itemLabel(k);
  openThread({id: key, to: key.startsWith("proposal-") ? "ops" : "governor", title: label});
}
// The step of a release a session works on, from its conversation or its role.
function stepOf(role, th) {
  const subj = th ? subjectOf(th) : "", r = role || "";
  const m = /^(scope|grill|review|straighten)-\d/.exec(subj) || (/^release-review-/.test(r) ? [0, "review"] : /^(grill|straighten)-/.exec(r));
  if (m) return STEP_ITEM[m[1]];
  return /^(build|fix|demo|shots)-|^review-\d+$/.test(r) ? "build" : "";
}
// Whose chantier it is: its department, its release and step, its item.
function ownerLine(sc, role, th) {
  sc = sc || {};
  const stepItem = (sc.items || []).find(k => STEP_ITEM[k.split("-")[0]] && /^[a-z]+-\d/.test(k));
  const v = String(sc.release || "").replace(/^release\//, "").replace(/^auto\//, "auto-").replace(/^v/, "") || (stepItem ? stepItem.slice(stepItem.indexOf("-") + 1) : "");
  const lot = /^auto-\d{4}-\d{2}-\d{2}$/.test(v);
  const step = stepOf(role, th), stepName = (REL_STEPS.find(([k]) => k === step) || [])[1];
  const d = sc.dept && deptOf(sc.dept);
  const items = (sc.items || []).filter(k => k !== stepItem).map(k => { const [label, title] = itemLabel(k);
    return `<a class="chip vio" href="#" title="${esc(title || "")}" onclick="event.preventDefault();openItem('${esc(k)}')">${esc(label)}</a>${title ? ` <span class="small">${esc(title.slice(0, 70))}</span>` : ""}`; });
  if (!items.length && !sc.dept && !v) return "";
  return `<div class="own">
    ${sc.dept ? `<span class="k">département</span> ${d ? emblem(d.id) : ""}<b>${esc(d ? d.name : sc.dept)}</b>` : ""}
    ${v ? `<span class="k">${lot ? "lot" : "release"}</span> <a href="#releases/${esc(v)}${step ? "/" + step : ""}"><b>${esc(lot ? v.replace("auto-", "auto ") : v)}</b></a>` : ""}
    ${stepName ? `<span class="k">étape</span> <b>${esc(stepName)}</b>` : ""}
    ${items.length ? `<span class="k">sur</span> ${items.join(" ")}` : ""}</div>`;
}

// A card's drawer: its sessions, live (whole card, thread on demand) then the
// finished ones the ledger keeps for it.
const ledgerKey = k => { const n = itemNum(k) || (/^\d+$/.test(String(k)) ? String(k) : null); return n ? "#" + n : String(k); };
function itemSessions(keys, pr) {
  const live = sessionsOn(keys, S.running, pr);
  const seen = new Set(live.map(s => s.id));
  const turns = sessionsOn(keys, keys.flatMap(k => (S.ledger || {})[ledgerKey(k)] || []), pr).filter(s => !seen.has(s.id) && seen.add(s.id))
    .sort((a, b) => (b.started_at || "").localeCompare(a.started_at || ""));
  // A conversation's turns resume one omp session: one row, its last turn's
  // model, status and thread, the first turn's date, the summed cost.
  const past = [], conv = {};
  for (const s of turns) {
    const g = s.thread && s.session && conv[s.session];
    if (!g) { past.push(s.thread && s.session ? conv[s.session] = {...s, n: 1, first_at: s.started_at} : s); continue; }
    g.n++; g.first_at = s.started_at; g.cost_usd = (g.cost_usd || 0) + (s.cost_usd || 0);
  }
  if (!live.length && !past.length) return "";
  const st = {done: "ok", failed: "bad", lost: "bad", stopped: "warn"};
  return `<div style="margin:.8rem 0"><b class="small">Sessions</b>
    ${live.map(liveSession).join("")}
    ${past.length ? `<table class="list">${past.map(s => `<tr><td class="small" style="white-space:nowrap">${s.n > 1 ? `${dayhm(s.first_at)} → ${dayhm(s.started_at)}` : dayhm(s.started_at)}</td>
      <td class="small"><b>${esc(s.thread ? "conversation" + (s.n > 1 ? ` · ${s.n} tours` : "") : s.role)}</b> · ${esc(s.model || "")}${s.ended_at && !(s.n > 1) ? ` · ${esc(dur(s.started_at, s.ended_at))}` : ""}${s.cost_usd ? ` · ${usd(s.cost_usd)}` : ""}</td>
      <td><span class="chip ${st[s.status] || ""}">${esc(s.status)}</span></td>
      <td><button class="small ${opened["tr-" + s.id] ? "sel" : ""}" onclick="toggleTranscript('${esc(s.id)}')">${opened["tr-" + s.id] ? "masquer" : "fil"}</button> ${msgToggle(s)}</td></tr>
      ${opened["tr-" + s.id] ? `<tr><td colspan="4">${transcriptBlock(s.id)}</td></tr>` : ""}
      ${opened["msg-" + s.id] && !s.thread ? `<tr><td colspan="4">${sessionMsg(s)}</td></tr>` : ""}`).join("")}</table>` : ""}</div>`;
}

function verifyQueue(v) {
  if (!v.depth) return "";
  const t = s => s == null ? "-" : s >= 60 ? `${Math.floor(s / 60)} min ${String(s % 60).padStart(2, "0")} s` : `${s} s`;
  const c = v.current;
  return `<h3 class="small">Vérification (make ci-fast, un seul créneau) : ${v.depth}
      <span class="muted">· attente moyenne avant un lancement ${t(v.avg_wait_s)} · checks et erreurs : <a href="#lab">les Répétitions</a></span></h3>
    <table class="list">${c ? `<tr><td class="small"><b>PR #${esc(c.pr)}</b> ${esc(c.sha.slice(0, 8))}</td><td class="small">en cours depuis ${t(c.running_s)}</td></tr>` : ""}
      ${(v.queued || []).map(r => `<tr><td class="small">PR #${esc(r.pr)} ${esc(r.sha.slice(0, 8))}</td><td class="small">attend depuis ${t(r.waiting_s)}</td></tr>`).join("")}</table>`;
}

function queuePanel() {
  const q = (S.factory || {}).queues || {};
  const gov = q.governor || [], boxes = q.inbox || [], vq = q.verify || {};
  if (!gov.length && !boxes.length && !vq.depth) return `<div class="empty">Aucune file d'attente.</div>`;
  return verifyQueue(vq) + (gov.length ? `<h3 class="small">Boîte du maestro (${gov.length})</h3><table class="list">${gov.map(m =>
      `<tr><td class="small muted" style="white-space:nowrap">${hm(m.at)}</td><td><b>${esc(m.from)}</b> <span class="small">${linkify(m.text, S.repo)}</span></td></tr>`).join("")}</table>` : "")
    + boxes.map(b => `<h3 class="small">Pour ${esc(b.agent)} (${b.count}, la plus ancienne ${ago(b.oldest)})
        ${b.stuck ? `<span class="chip bad" title="un tour a tourné sans les classer : seul un nouveau message le relance">${b.stuck} sans suite</span>` : ""}</h3>
      <table class="list">${b.items.map(m => `<tr><td class="small muted">${hm(m.at)}</td><td class="small">${esc(m.text)}</td></tr>`).join("")}</table>`).join("");
}

// Réglages des concerts, shown in Réglages › Concerts (bin/console /api/workers → operating/workers.json,
// read by guildery.conf): the global pool (sessions at once, concerts and improve-*) and its improve-*
// share (proposal 2026-10-06-d24), the drive's period, and the builders' model, effort, budget alert,
// safety stop and where they build (`where`, local|cloud, bin/build, proposal 2026-10-26-d2), for the
// next sessions. Whether auto chantiers start (`auto`, off|idle|on) and how many at
// once (`auto_max`, proposal 2026-10-07-d15) are set from Réglages › Routines (proposal 2026-10-06-d11,
// autoModeSend, autoMaxSend); /api/workers takes every field each time, so each page sends the other's as
// they are in force (workersBody).
const WK = ["pool", "improve", "drive_every_min", "model", "effort", "alert_usd", "hard_usd", "where"];
const BUILD_WHERE = [["local", "sur la machine"], ["cloud", "dans Claude Code Cloud"]];
const AUTO_MODES = [["off", "coupés"], ["idle", "si des concerts sont libres (1 gardé)"], ["on", "toujours"]];
const autoModeLabel = m => (AUTO_MODES.find(([v]) => v === m) || [m, m || "?"])[1];
const workersCur = w => { const b = w.build || {};
  return {pool: w.pool, improve: w.improve, drive_every_min: w.drive_every_min, auto: w.auto, auto_max: w.auto_max, model: b.model, effort: b.effort, alert_usd: b.alert_usd, hard_usd: b.hard_usd, where: b.where || "local"}; };
const workersBody = (w, over) => Object.fromEntries(Object.entries({...workersCur(w), ...over}).map(([k, v]) => [k, String(v ?? "").trim()]));
function workersPanel() {
  const w = S.workers_cfg;
  if (!w) return "";
  const cur = workersCur(w);
  for (const k of WK) if (drafts["wk-" + k] == null) drafts["wk-" + k] = cur[k] == null ? "" : String(cur[k]);
  const sel = (k, opts) => `<select data-draft="wk-${k}">${opts.map(([v, l]) => `<option value="${esc(v)}">${esc(l)}</option>`).join("")}</select>`;
  const P = S.pool || {}, burn = P.pool != null && String(P.pool) !== String(w.pool);
  const every = Number(S.drive_every_min), driveForced = String(S.drive_every_min) !== String(w.drive_every_min);
  return `<section class="panel budget"><h2 class="sec">Réglages des concerts</h2>
    <div class="row">
      <label>Pool global (selon la machine)<input type="number" min="1" max="24" step="1" data-draft="wk-pool" style="width:6rem"></label>
      <label>dont réservé à l'auto-amélioration<input type="number" min="0" max="23" step="1" data-draft="wk-improve" style="width:6rem"></label>
      <label>Drive toutes les<input type="number" min="1" max="120" step="1" data-draft="wk-drive_every_min" style="width:5rem"> min</label>
      <label>Modèle des musiciens${sel("model", Object.entries(S.models || {}))}</label>
      <label>Effort${sel("effort", (S.efforts || []).map(e => [e, e]))}</label>
      <label>Alerte budget ($)<input type="number" min="0" step="any" data-draft="wk-alert_usd" style="width:6rem"></label>
      <label>Arrêt de sécurité ($)<input type="number" min="0" step="any" data-draft="wk-hard_usd" placeholder="jamais" style="width:7rem"></label>
      <label>Les musiciens construisent<select data-draft="wk-where" onchange="drafts['wk-where']=this.value;render()">${BUILD_WHERE.map(([v, l]) => `<option value="${v}">${esc(l)}</option>`).join("")}</select></label>
      <button class="primary" ${busy.workers ? "disabled" : ""} onclick="sendWorkers()">Appliquer</button>
    </div>
    ${drafts["wk-where"] === "cloud" ? `<p class="small muted" style="margin:.25rem 0 0">Dans le cloud, deux gestes uniques sur <a href="https://claude.ai/code" target="_blank" rel="noopener">claude.ai/code</a> d'abord :
      l'environnement <code>inklyne-build</code> avec <code>operating/cloud-env-setup.sh</code>, puis <code>/remote-env</code>.
      Revenir à « sur la machine » suffit pour le défaire.</p>` : ""}
    <p class="small muted" style="margin:.25rem 0 0">Soit ${esc(w.pool - w.improve)} concerts + ${esc(w.improve)} améliorations ; les concerts prennent les places d'amélioration libres tant qu'aucun Go n'attend.</p>
    <p class="small muted" style="margin:.25rem 0 0">Au-delà, le drive attend que la machine suive (file de vérif ≤ 4, charge ≤ 3/cœur).</p>
    <p class="small muted" style="margin:.25rem 0 0">Concerts auto : <b>${esc(autoModeLabel(w.auto))}, ${esc(w.auto_max)} à la fois</b> — <a href="#settings/routines">Réglages › Routines</a>.</p>
    <p class="small muted" style="margin-bottom:0">S'applique aux prochains concerts. Un musicien planifie puis exécute avec ce modèle ;
      au-delà de l'alerte il continue et le maestro est prévenu, l'arrêt de sécurité le coupe (vide : jamais).
      ${burn ? `Une consigne « Tout consommer » fixe le pool global à ${esc(P.pool)} jusqu'à son échéance.` : ""}
      ${!driveForced ? "" : every >= 100000 ? "Une semaine « Économe » coupe le drive jusqu'à son échéance."
        : `Une consigne « Tout consommer » réveille le maestro toutes les ${esc(every)} min jusqu'à son échéance.`}
      ${w.at ? `Réglé ${dayhm(w.at)}.` : "Réglages par défaut (guildery.conf)."}</p>
  </section>`;
}
function sendWorkers() {
  const body = workersBody(S.workers_cfg, Object.fromEntries(WK.map(k => [k, drafts["wk-" + k]])));
  send("workers", "/api/workers", body, r => { S.workers_cfg = r.workers; WK.forEach(k => delete drafts["wk-" + k]); });
}
// The auto mode alone (Réglages › Routines): the other settings as they are in force.
function autoModeSend(mode) {
  if (!S.workers_cfg || mode === S.workers_cfg.auto) return;
  send("auto-mode", "/api/workers", workersBody(S.workers_cfg, {auto: mode}), r => { S.workers_cfg = r.workers; });
}
// The auto chantiers at once alone (Réglages › Routines): 1 to the chantiers' cap (pool − improve).
function autoMaxSend(n) {
  if (!S.workers_cfg || String(n) === String(S.workers_cfg.auto_max)) return;
  send("auto-max", "/api/workers", workersBody(S.workers_cfg, {auto_max: n}), r => { S.workers_cfg = r.workers; });
}

function renderFactory() {
  const f = S.factory || {}, host = f.host || [];
  const workers = host.filter(h => h.worker);
  const selfs = host.filter(h => !h.worker && selfWork(h));
  const others = host.filter(h => !h.worker && !selfWork(h));
  const board = S.improvements || [], nb = f => board.filter(f).length, pool = S.pool || {};
  const blocks = (S.releases || []).map(r => [r, isLot(r) ? lotBlocks(r) : releaseBlocks(r)]);
  const all = blocks.flatMap(([, b]) => b), wait = waitList(), waitIssues = wait.filter(x => x.kind !== "lane");
  const n = w => all.filter(b => b.who === w).length, nDir = n("director") + waitIssues.filter(x => x.who === "director").length;
  const k = f.tick || {};
  const why = [];
  if (S.paused.on) why.push(["bad", "La Guildery est en pause."]);
  if (["hold", "hard-stop"].includes(k.decision)) why.push(["bad", k.reason]);
  if (k.workers < k.cap && /no drive wake/.test(k.drive || "")) why.push(["", k.drive.replace("no drive wake: ", "Pas de drive : ")]);
  const queued = waitIssues.filter(x => x.stage === "queued" && !x.skipped).length, free = k.cap - k.workers;
  if (queued && free > 0) why.push(["warn", `${queued} issue${queued > 1 ? "s" : ""} en coulisses et ${free} concert${free > 1 ? "s" : ""} libre${free > 1 ? "s" : ""} : le prochain drive doit ${queued > 1 ? "les" : "la"} lancer.`]);
  if (n("governor")) why.push(["acc", `${n("governor")} élément${n("governor") > 1 ? "s" : ""} attendent le maestro (rebase, revue, corrections, ton retour).`]);
  if (nDir) why.push(["warn", `${nDir} élément${nDir > 1 ? "s" : ""} attendent ta décision.`]);
  if (nb(i => i.who === "director")) why.push(["warn", `${nb(i => i.who === "director")} amélioration${nb(i => i.who === "director") > 1 ? "s" : ""} de la Guildery attendent ton Go ou ton commit (Auto-amélioration).`]);
  return subNav("releases") + `<p class="small muted" style="margin:0 0 12px">Réglages des concerts : <a href="#settings/factory">Réglages › Concerts</a></p>
    <section class="panel" style="padding:1rem;margin-bottom:16px"><h2 class="sec">Pourquoi ça n'avance pas</h2>
      ${why.length ? `<ul>${why.map(([c, s]) => `<li><span class="chip ${c}">●</span> ${esc(s)}</li>`).join("")}</ul>` : `<div class="empty">Rien ne bloque.</div>`}</section>
    <div class="grid2"><div>
      <p class="small muted" style="margin:0 0 .5rem" title="${esc(poolTitle())}">En tout : <b>${poolUsed()}/${esc(pool.pool ?? "?")}</b> (pool global : concerts et auto-amélioration)</p>
      <section class="panel" style="padding:1rem;margin-bottom:16px"><h2 class="sec">Concerts (${esc(pool.w ?? workers.length)}/${esc(pool.chantiers ?? S.max_workers)}${pool.borrowed ? `, dont ${esc(pool.borrowed)} empruntés` : ""})</h2>
        ${workers.map(sessionCard).join("") || `<div class="empty">Aucun concert en cours.</div>`}</section>
      <section class="panel" style="padding:1rem;margin-bottom:16px"><h2 class="sec">Auto-amélioration (${esc(pool.m ?? 0)}/${esc(pool.improve ?? "?")} en cours, ${esc(pool.q ?? 0)} en file)</h2>
        <div class="small muted" style="margin-bottom:.5rem">La Guildery sur elle-même : ${nb(i => i.stage === "dropped")} idée(s) à cadrer par AIOps ·
          ${nb(i => i.who === "director")} pour toi · ${nb(i => i.stage === "building")} en cours · <a href="#self/board">le tableau</a></div>
        ${selfs.map(sessionCard).join("") || `<div class="empty">Aucune session sur la Guildery elle-même.</div>`}</section>
      <section class="panel" style="padding:1rem;margin-bottom:16px"><h2 class="sec">Autres sessions sur la machine (Claude Code, omp) (${others.length})</h2>
        ${others.map(sessionCard).join("") || `<div class="empty">Aucune.</div>`}</section>
      <section class="panel" style="padding:1rem"><h2 class="sec">Files d'attente</h2>${queuePanel()}</section>
    </div><div>
      <section class="panel" style="padding:1rem;margin-bottom:16px"><h2 class="sec">Liste d'attente des concerts</h2>${waitPanel(wait)}</section>
      <section class="panel" style="padding:1rem;margin-bottom:16px"><h2 class="sec">Dernier battement</h2>${tickPanel()}</section>
      <section class="panel" style="padding:1rem;margin-bottom:16px"><h2 class="sec">Bloqué, et par qui</h2>
        ${blocks.filter(([, b]) => b.length).map(([r, b]) => `<h3 class="small">${esc(relLabel(r))}${isLot(r) ? ` <span class="chip vio">auto</span>` : ""}</h3><table class="list">${b.map(x =>
          `<tr><td style="white-space:nowrap">${x.url ? `<a href="${esc(x.url)}" target="_blank">${esc(x.item)}</a>` : `<b>${esc(x.item)}</b>`}</td>
            <td class="small">${x.title ? `<span class="muted">${esc(x.title.slice(0, 70))}</span><br>` : ""}${esc(x.why)}</td><td>${whoChip(x.who)}</td></tr>`).join("")}</table>`).join("")
          || `<div class="empty">${(S.releases || []).length ? "Ni PR ouverte ni fin de release : les issues sans PR sont dans la liste d'attente." : "GitHub pas encore lu."}</div>`}</section>
      <section class="panel" style="padding:1rem"><h2 class="sec">Dernier verdict du maestro</h2>${verdictPanel()}</section>
    </div></div>`;
}
