// Labo tab: the verification queue (bin/verify, make ci-fast, one slot). The run
// in the slot with one chip per check, the queue, the last answers with their
// red checks and errors. Read only: runs are requested by the builders, never here.
// Loaded before the page script; uses its globals (S, esc, t, dayhm, ago, opened,
// render) at call time only. Data: S.factory.queues.verify (bin/lib/verify_queue.py
// snapshot()).
"use strict";

const LAB_CHECK = {WAITING: ["en attente", ""], RUNNING: ["en cours", "acc"], SUCCESS: ["vert", "ok"], FAIL: ["rouge", "bad"],
  WARN: ["avertissement", "warn"], SKIP: ["sauté", ""]};
const LAB_STATUS = {green: ["vert", "ok"], red: ["rouge", "bad"], error: ["erreur", "bad"], stale: ["périmé", "warn"], refused: ["refusé", "warn"]};

const labSecs = s => s == null ? "-" : s >= 3600 ? `${Math.floor(s / 3600)} h ${String(Math.floor(s % 3600 / 60)).padStart(2, "0")}`
  : s >= 60 ? `${Math.floor(s / 60)} min ${String(s % 60).padStart(2, "0")} s` : `${s} s`;
const labSince = (iso, fallback) => { const d = t(iso); return d ? Math.max(0, Math.round((Date.now() - d) / 1000)) : fallback; };
const labPR = (pr, sha) => `<a href="https://github.com/${esc(S.repo)}/pull/${esc(pr)}" target="_blank"><b>#${esc(pr)}</b></a>
  <code class="small muted">${esc(String(sha || "").slice(0, 8))}</code>`;
// Who asked: the governed session's role when the console knows it.
const labWho = id => { const s = [...(S.running || []), ...(S.sessions || [])].find(x => x.id === id);
  return s ? esc(s.role) : id === "manual" ? "à la main" : `<code class="small">${esc(String(id || "?").slice(0, 8))}</code>`; };
const labTail = s => String(s || "").replace(/\x1b\[[0-9;]*[A-Za-z]/g, "");

function labCurrent(c) {
  if (!c) return `<div class="empty">Aucun run en cours.</div>`;
  const checks = c.checks || [], n = st => checks.filter(x => x.state === st).length;
  const done = checks.length - n("WAITING") - n("RUNNING");
  return `<p><span class="chip acc"><span class="dot live"></span>en cours</span> ${labPR(c.pr, c.sha)}
      <span class="small muted">${esc(c.branch || "")} · depuis ${labSecs(labSince(c.started_at, c.running_s))} · demandé par ${labWho(c.requester)}</span></p>
    ${checks.length ? `<p class="small muted" style="margin:.2rem 0 .4rem">${done}/${checks.length} checks terminés${n("FAIL") ? ` · <b style="color:var(--bad)">${n("FAIL")} rouge${n("FAIL") > 1 ? "s" : ""}</b>` : ""}</p>
      <div style="display:flex;flex-wrap:wrap;gap:6px">${checks.map(x => { const [l, cls] = LAB_CHECK[x.state] || [x.state, ""];
        return `<span class="chip ${cls}" title="${esc(x.check)} : ${esc(l)}">${x.state === "RUNNING" ? `<span class="dot live"></span>` : ""}${esc(x.name)}</span>`; }).join("")}</div>`
      : `<div class="empty">Aucun check lu dans son log pour l'instant (préparation, ou le format des lignes [ÉTAT] de scripts/ci.sh a changé).</div>`}`;
}

function labQueue(q) {
  if (!q.length) return `<div class="empty">Personne n'attend.</div>`;
  return `<table class="list">${q.map((r, i) => `<tr><td class="small muted">${i + 1}</td><td>${labPR(r.pr, r.sha)}</td>
    <td class="small">demandé par ${labWho(r.requester)}</td><td class="small">attend depuis ${labSecs(labSince(r.requested_at, r.waiting_s))}</td></tr>`).join("")}</table>`;
}

function labSummary(v) {
  const rc = v.recent || {}, rows = rc.results || [], top = rc.top_failing, ledger = rows.filter(x => x.source === "ledger").length;
  if (!rows.length) return "";
  return `<p class="small" style="margin-top:0">Sur les ${rows.length} derniers résultats :
    <b ${rc.red ? 'style="color:var(--bad)"' : ""}>${rc.red}/${rc.runs} runs rouges${rc.red_rate != null ? ` (${Math.round(rc.red_rate * 100)} %)` : ""}</b>
    · check le plus en échec : ${top ? `<b>${esc(top.check)}</b> (${top.count})` : "aucun"}
    · attente médiane avant lancement ${labSecs(v.median_wait_s)} <span class="muted">(${v.runs_counted} derniers runs, max ${labSecs(v.max_wait_s)})</span>
    ${ledger ? `· ${ledger} réponse${ledger > 1 ? "s" : ""} du registre sans run` : ""}</p>`;
}

function labToggle(id) { opened["lab-" + id] = !opened["lab-" + id]; render(); }

function labHistory(rows) {
  if (!rows.length) return `<div class="empty">Aucun résultat pour l'instant.</div>`;
  return `<table class="list"><tr><th>Fin</th><th>PR</th><th>Statut</th><th>Attente</th><th>Durée</th><th>En échec</th><th></th></tr>
    ${rows.map(x => {
      const [l, cls] = LAB_STATUS[x.status] || [x.status, ""], k = "lab-" + x.id, open = opened[k];
      const facts = Object.entries(x.facts || {}).filter(([c]) => /-(pytest|vitest)$/.test(c));
      return `<tr data-key="${esc(k)}"><td class="small muted" style="white-space:nowrap" title="${esc(x.finished_at || "")}">${dayhm(x.finished_at)}</td>
        <td style="white-space:nowrap">${labPR(x.pr, x.sha)}</td>
        <td><span class="chip ${cls}">${esc(l)}</span>${x.source === "ledger" ? ` <span class="small muted" title="commit déjà vert au registre de la CI : pas de run">registre</span>` : ""}</td>
        <td class="small" style="white-space:nowrap">${labSecs(x.wait_s)}</td><td class="small" style="white-space:nowrap">${x.source === "run" ? labSecs(x.duration_s) : "-"}</td>
        <td class="small">${(x.failed || []).map(f => `<span class="chip bad">${esc(f.check)}${f.seconds != null ? ` · ${labSecs(f.seconds)}` : ""}</span>`).join(" ")}
          ${x.reason ? `<div class="muted">${esc(x.reason)}</div>` : ""}
          ${facts.map(([c, s]) => `<div class="muted">${esc(c.split("-").pop())} : ${esc(s)}</div>`).join("")}</td>
        <td>${x.failures_tail ? `<button class="small ${open ? "sel" : ""}" onclick="labToggle('${esc(x.id)}')">${open ? "masquer" : "erreur"}</button>` : ""}</td></tr>
      ${open && x.failures_tail ? `<tr data-key="${esc(k)}-tail"><td colspan="7"><pre class="tick" style="max-height:28rem;overflow:auto">${esc(labTail(x.failures_tail))}</pre></td></tr>` : ""}`;
    }).join("")}</table>`;
}

function renderLab() {
  const v = ((S.factory || {}).queues || {}).verify || {}, rows = (v.recent || {}).results || [];
  return `<section class="panel" style="padding:1rem;margin-bottom:16px"><h2 class="sec">Run en cours <span class="small muted">make ci-fast, un seul créneau${v.worker_pid ? ` · worker pid ${esc(v.worker_pid)}` : ""}</span></h2>
      ${labCurrent(v.current)}</section>
    <section class="panel" style="padding:1rem;margin-bottom:16px"><h2 class="sec">File (${(v.queued || []).length})</h2>${labQueue(v.queued || [])}</section>
    <section class="panel" style="padding:1rem"><h2 class="sec">Derniers résultats</h2>${labSummary(v)}${labHistory(rows)}</section>`;
}
