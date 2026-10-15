// Répétitions tab (#lab): the verification runs. The run in the queue's slot (bin/verify, make
// ci-fast, one slot) with one chip per check, the queue, then the last answers of
// the three types: ci-fast through the queue, the Director's make ci (read from
// inklyne's CI ledger), the agents' targeted runs (bin/testrun), each with who
// asked and the load it put on the machine. Runs are requested by the agents and the
// Director, never here; the one gesture is « Passer en tête » on a request waiting
// (POST /api/verify/front). Loaded before the page script; uses its globals (S, esc, t,
// dayhm, ago, opened, render, subNav, busy, send) at call time only. Data:
// S.factory.queues.verify (bin/lib/verify_queue.py snapshot()).
"use strict";

const LAB_CHECK = {WAITING: ["en attente", ""], RUNNING: ["en cours", "run"], SUCCESS: ["vert", "ok"], FAIL: ["rouge", "bad"],
  WARN: ["avertissement", "warn"], SKIP: ["sauté", ""]};
const LAB_STATUS = {green: ["vert", "ok"], red: ["rouge", "bad"], error: ["erreur", "bad"], stale: ["périmé", "warn"], refused: ["refusé", "warn"]};
const LAB_MODE = {fast: ["ci-fast", "", "make ci-fast par la file : la porte d'une PR"],
  full: ["make ci", "", "make ci complet, lancé par toi : relevé dans le registre de la CI (logs/ci/runs/<sha>.full)"],
  targeted: ["ciblé", "vio", "test ciblé lancé par un agent (bin/testrun), hors file"]};
let labFilter = "all";

const labSecs = s => s == null ? "-" : s >= 3600 ? `${Math.floor(s / 3600)} h ${String(Math.floor(s % 3600 / 60)).padStart(2, "0")}`
  : s >= 60 ? `${Math.floor(s / 60)} min ${String(s % 60).padStart(2, "0")} s` : `${s} s`;
const labSince = (iso, fallback) => { const d = t(iso); return d ? Math.max(0, Math.round((Date.now() - d) / 1000)) : fallback; };
const labPR = (pr, sha) => `<a href="https://github.com/${esc(S.repo)}/pull/${esc(pr)}" target="_blank"><b>#${esc(pr)}</b></a>
  <code class="small muted">${esc(String(sha || "").slice(0, 8))}</code>`;
// A make ci on main or a targeted run before the draft PR has no PR: its branch then.
const labRef = x => x.pr ? labPR(x.pr, x.sha)
  : `<span class="small">${esc(x.branch || "?")}</span> <code class="small muted">${esc(String(x.sha || "").slice(0, 8))}</code>`;
const labMode = m => { const [l, cls, tip] = LAB_MODE[m || "fast"] || [m, "", ""]; return `<span class="chip ${cls}" title="${esc(tip)}">${esc(l)}</span>`; };
// Who asked: role and department from the server (runtime/sessions/<id>.json, « toi », « à la main »),
// else the governed session the console knows, else the id.
const labWho = r => {
  if (r.requester_role) return `${esc(r.requester_role)}${r.requester_dept ? ` <span class="muted">${esc(r.requester_dept)}</span>` : ""}`;
  const s = [...(S.running || []), ...(S.sessions || [])].find(x => x.id === r.requester);
  return s ? esc(s.role) : `<code class="small" title="${esc(r.requester || "")}">${esc(String(r.requester || "?").slice(0, 8))}</code>`; };
const labTail = s => String(s || "").replace(/\x1b\[[0-9;]*[A-Za-z]/g, "");
const labNum = (x, unit = "") => x == null ? "?" : `${Number(x).toLocaleString("fr-FR", {maximumFractionDigits: 1})}${unit}`;
// The run's own load in the cell; the whole machine's (other work included) in the title.
function labLoad(p) {
  if (!p) return `<span class="muted">-</span>`;
  const tip = `Le run : ${labNum(p.cpu_s, " s")} de CPU, ${labNum(p.cores_avg)} cœurs en moyenne, ${labNum(p.rss_peak_gib, " Gio")} de mémoire au pic (RSS de ses processus additionnés).\n`
    + `Toute la machine pendant le run, autres travaux compris : load max ${labNum(p.load_peak)}, attente CPU max ${labNum(p.cpu_wait_peak_pct, " %")}, `
    + `blocage mémoire max ${labNum(p.mem_stall_peak_pct, " %")}, mémoire disponible min ${labNum(p.mem_avail_min_gib, " Gio")}.`;
  return `<div title="${esc(tip)}">${labNum(p.cores_avg)} cœurs · ${labNum(p.rss_peak_gib, " Gio")}<div class="muted">machine : load ${labNum(p.load_peak)}</div></div>`;
}

function labCurrent(c) {
  if (!c) return `<div class="empty">Aucun run en cours.</div>`;
  const checks = c.checks || [], n = st => checks.filter(x => x.state === st).length;
  const done = checks.length - n("WAITING") - n("RUNNING");
  return `<p><span class="chip run"><span class="dot live"></span>en cours</span> ${labMode(c.mode)} ${labPR(c.pr, c.sha)}
      <span class="small muted">${esc(c.branch || "")} · depuis ${labSecs(labSince(c.started_at, c.running_s))} · demandé par ${labWho(c)}</span></p>
    ${checks.length ? `<p class="small muted" style="margin:.2rem 0 .4rem">${done}/${checks.length} checks terminés${n("FAIL") ? ` · <b style="color:var(--bad)">${n("FAIL")} rouge${n("FAIL") > 1 ? "s" : ""}</b>` : ""}</p>
      <div style="display:flex;flex-wrap:wrap;gap:6px">${checks.map(x => { const [l, cls] = LAB_CHECK[x.state] || [x.state, ""];
        return `<span class="chip ${cls}" title="${esc(x.check)} : ${esc(l)}">${x.state === "RUNNING" ? `<span class="dot live"></span>` : ""}${esc(x.name)}</span>`; }).join("")}</div>`
      : `<div class="empty">Aucun check lu dans son log pour l'instant (préparation, ou le format des lignes [ÉTAT] de scripts/ci.sh a changé).</div>`}`;
}

// The queue in the worker's order (verify_queue.priority()). « Passer en tête » on every row but the first: the
// request (its whole --repeat series) runs next, the run in the slot is never cut; one taken meanwhile answers 404.
function labFront(id) { send("lab-front-" + id, "/api/verify/front", {id}); }
function labQueue(q) {
  if (!q.length) return `<div class="empty">Personne n'attend.</div>`;
  return `<table class="list">${q.map((r, i) => `<tr><td class="small muted">${i + 1}</td><td>${labMode(r.mode)}${r.front_at
      ? ` <span class="chip acc" title="passée en tête par toi : elle part au prochain run libre">en tête (toi)</span>` : ""}</td><td>${labPR(r.pr, r.sha)}</td>
    <td class="small">demandé par ${labWho(r)}</td><td class="small">attend depuis ${labSecs(labSince(r.requested_at, r.waiting_s))}</td>
    <td>${i ? `<button class="small" ${busy["lab-front-" + r.id] ? "disabled" : ""} onclick="labFront('${esc(r.id)}')"
      title="La faire partir au prochain run libre (avec le reste de sa série --repeat) ; le run en cours n'est pas coupé">Passer en tête</button>` : ""}</td></tr>`).join("")}</table>`;
}

function labSummary(v) {
  const rc = v.recent || {}, top = rc.top_failing, fast = (rc.results || []).filter(x => x.mode === "fast");
  const ledger = fast.filter(x => x.source === "ledger").length;
  if (!rc.fast) return "";
  return `<p class="small" style="margin-top:0">Sur les ${rc.fast} derniers ci-fast :
    <b ${rc.red ? 'style="color:var(--bad)"' : ""}>${rc.red}/${rc.runs} runs rouges${rc.red_rate != null ? ` (${Math.round(rc.red_rate * 100)} %)` : ""}</b>
    · check le plus en échec : ${top ? `<b>${esc(top.check)}</b> (${top.count})` : "aucun"}
    · attente médiane avant lancement ${labSecs(v.median_wait_s)} <span class="muted">(${v.runs_counted} derniers runs, max ${labSecs(v.max_wait_s)})</span>
    ${ledger ? `· ${ledger} réponse${ledger > 1 ? "s" : ""} du registre sans run` : ""}</p>`;
}

function labToggle(id) { opened["lab-" + id] = !opened["lab-" + id]; render(); }
function labSetFilter(m) { labFilter = m; render(); }

function labFilters(rows) {
  const n = m => rows.filter(x => x.mode === m).length;
  return `<p style="margin:0 0 .6rem"><span class="seg" role="group" aria-label="Type de run">${[["all", "tous"], ["fast", "ci-fast"], ["full", "make ci"], ["targeted", "ciblés"]]
    .map(([m, l]) => `<button class="small ${labFilter === m ? "sel" : ""}" onclick="labSetFilter('${m}')">${l}${m === "all" ? "" : ` <span class="muted">${n(m)}</span>`}</button>`).join("")}</span></p>`;
}

function labHistory(rows, max) {
  if (!rows.length) return `<div class="empty">Aucun résultat pour l'instant.</div>`;
  const shown = (labFilter === "all" ? rows : rows.filter(x => x.mode === labFilter)).slice(0, max);
  if (!shown.length) return `${labFilters(rows)}<div class="empty">Aucun résultat de ce type.</div>`;
  return `${labFilters(rows)}<table class="list"><tr><th>Fin</th><th>Type</th><th>PR</th><th>Statut</th><th>Demandé par</th><th>Attente</th><th>Durée</th>
      <th title="le run : cœurs en moyenne · mémoire au pic ; la machine entière (autres travaux compris) : load max. Détail au survol.">Charge</th><th>En échec</th><th></th></tr>
    ${shown.map(x => {
      const [l, cls] = LAB_STATUS[x.status] || [x.status, ""], k = "lab-" + x.id, open = opened[k];
      const facts = Object.entries(x.facts || {}).filter(([c]) => /-(pytest|vitest)$/.test(c));
      return `<tr data-key="${esc(k)}"><td class="small muted" style="white-space:nowrap" title="${esc(x.finished_at || "")}">${dayhm(x.finished_at)}</td>
        <td>${labMode(x.mode)}</td>
        <td style="white-space:nowrap">${labRef(x)}${x.command ? `<div><code class="small muted" title="${esc(x.command)}">${esc(x.command.length > 60 ? x.command.slice(0, 59) + "…" : x.command)}</code></div>` : ""}</td>
        <td><span class="chip ${cls}">${esc(l)}</span>${x.source === "ledger" && x.mode === "fast" ? ` <span class="small muted" title="commit déjà vert au registre de la CI : pas de run">registre</span>` : ""}</td>
        <td class="small">${labWho(x)}</td>
        <td class="small" style="white-space:nowrap" ${x.mode === "targeted" ? `title="attente du verrou Postgres partagé"` : ""}>${labSecs(x.wait_s)}</td>
        <td class="small" style="white-space:nowrap">${x.source === "run" || x.mode === "full" ? labSecs(x.duration_s) : "-"}</td>
        <td class="small" style="white-space:nowrap">${labLoad(x.profile)}</td>
        <td class="small">${(x.failed || []).map(f => `<span class="chip bad">${esc(f.check)}${f.seconds != null ? ` · ${labSecs(f.seconds)}` : ""}</span>`).join(" ")}
          ${x.reason ? `<div class="muted">${esc(x.reason)}</div>` : ""}
          ${facts.map(([c, s]) => `<div class="muted">${esc(c.split("-").pop())} : ${esc(s)}</div>`).join("")}</td>
        <td>${x.failures_tail ? `<button class="small ${open ? "sel" : ""}" onclick="labToggle('${esc(x.id)}')">${open ? "masquer" : "erreur"}</button>` : ""}</td></tr>
      ${open && x.failures_tail ? `<tr data-key="${esc(k)}-tail"><td colspan="10"><pre class="tick" style="max-height:28rem;overflow:auto">${esc(labTail(x.failures_tail))}</pre></td></tr>` : ""}`;
    }).join("")}</table>`;
}

// Répétitions à l'arrêt (operating/NO_VERIFY): a banner on top, with the switch (app.js verifySwitch).
function labOff(v) {
  if (!S.verify_off.on) return "";
  const q = (v.queued || []).length;
  return `<div class="banner warn" style="display:flex;align-items:center;gap:12px;flex-wrap:wrap"><span style="flex:1"><b>Répétitions à l'arrêt :</b>
    la file ne prend aucune demande${v.current ? ", le run en cours finit" : ""}${q ? ` ; ${q} demande${q > 1 ? "s" : ""} attend${q > 1 ? "ent" : ""}` : ""}.
    Les builders qui attendent un résultat restent bloqués, les PR approuvées ne mergent pas.
    ${S.verify_off.text ? `<span class="small muted">(${esc(S.verify_off.text)})</span>` : ""}</span>${verifySwitch()}</div>`;
}

function renderLab() {
  const v = ((S.factory || {}).queues || {}).verify || {}, rc = v.recent || {}, rows = rc.results || [];
  return subNav("releases") + labOff(v) + `<section class="panel" style="padding:1rem;margin-bottom:16px"><h2 class="sec">Run en cours <span class="small muted">make ci-fast, un seul créneau${v.worker_pid ? ` · worker pid ${esc(v.worker_pid)}` : ""}</span></h2>
      ${labCurrent(v.current)}</section>
    <section class="panel" style="padding:1rem;margin-bottom:16px"><h2 class="sec">File (${(v.queued || []).length})</h2>${labQueue(v.queued || [])}</section>
    <section class="panel" style="padding:1rem"><h2 class="sec">Derniers résultats <span class="small muted">ci-fast de la file, make ci, runs ciblés</span></h2>${labSummary(v)}${labHistory(rows, rc.history || 50)}</section>`;
}
