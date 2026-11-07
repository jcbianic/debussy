import { test } from "node:test";
import assert from "node:assert/strict";
import { detailToState, rowToRelease } from "./releaseLive.ts";
import { budgetOf, gatesFor, hasBudget, isPlanned, isRunning, LATER, releaseVersions, waitingFor } from "./releases.ts";
import { gateLine, waitingText } from "./releaseText.ts";
import type { ReleaseDetailView, ReleaseRowView } from "../../contract-guildery/releases.ts";

const NOW = new Date("2026-10-30T12:00:00Z");
const row = (o: Partial<ReleaseRowView> = {}): ReleaseRowView => ({
  id: "1.6.0", kind: "release", status: "running", version: "1.6.0", type: "minor", title: "Direction", openedAt: "2026-10-03T00:36:26+02:00", order: 1, pinned: true,
  counts: { issues: 43, issuesClosed: 2, prs: 55, prsMerged: 21 }, waiting: 12, spentUsd: 746.39,
  gates: [{ id: "scope", status: "done", progress: 1, done: 8, total: 43 }, { id: "grill", status: "you", progress: 0.6, done: 18, total: 30, waiting: 12, reason: "q38, q41" }, { id: "build", status: "active", progress: 0.38, done: 21, total: 55 },
    { id: "publish", status: "locked", progress: 0, done: 0, total: 0, reason: "non modélisé" }], ...o,
});

test("une ligne du cœur devient une release en lecture seule, sans budget inventé", () => {
  const r = rowToRelease(row(), NOW);
  assert.equal(r.version, "1.6.0"); assert.equal(r.type, "minor"); assert.equal(r.spent, 746.39);
  assert.ok(isRunning(r) && !isPlanned(r) && r.startedAt === "2026-10-03T00:36:26+02:00");
  assert.deepEqual(r.budget, { usd: 0, days: 0 }); assert.equal(hasBudget(r), false);
  const b = budgetOf(r, NOW); assert.equal(b.pu, 0); assert.equal(b.pd, 0); assert.equal(b.late, false);
  assert.equal(gatesFor(r)[1]!.waiting, 12);
  assert.equal(r.live!.kind, "release");
});

test("les portes du cœur se lisent par leurs compteurs, la raison reste en infobulle", () => {
  const r = rowToRelease(row(), NOW);
  const [scope, grill, build, publish] = gatesFor(r);
  assert.equal(gateLine(scope!, r.state, "1.6.0"), "8/43");
  assert.equal(gateLine(grill!, r.state, "1.6.0"), "18/30 · 12 à toi");
  assert.equal(gateLine(build!, r.state, "1.6.0"), "21/55");
  assert.equal(gateLine(publish!, r.state, "1.6.0"), "pas ouverte");
  assert.equal(grill!.reason, "q38, q41");
});

test("« à toi » vient des portes que le cœur dit à toi, avec sa raison", () => {
  const r = rowToRelease(row(), NOW);
  const w = waitingFor(r);
  assert.deepEqual(w.map((x) => [x.gate, x.kind, x.n]), [["grill", "gate", 12]]);
  assert.equal(waitingText(w[0]!, r), "12 · q38, q41");
});

test("la version d'une release lue au cœur est la sienne ; une planifiée garde son numéro provisoire et ne décale personne", () => {
  const rows = [row({ id: "1.5.1", version: "1.5.1", status: "shipped", type: "patch" }), row({ id: "1.5.2", version: "1.5.2", type: "patch" }), row(),
    row({ id: "p-a", version: "1.7.0", status: "planned", provisional: true, type: "minor", openedAt: undefined })];
  const rs = rows.map((x) => rowToRelease(x, NOW));
  assert.deepEqual(releaseVersions(rs, "1.5.1"), { "1.5.1": "1.5.1", "1.5.2": "1.5.2", "1.6.0": "1.6.0", "p-a": "1.7.0" });
  assert.ok(isPlanned(rs[3]!) && rs[3]!.provisional);
});

const detail = (): ReleaseDetailView => ({
  rev: "r", at: "t", row: row(), unavailable: [],
  scope: { direction: "dir", agreedAt: "2026-10-03T02:05:32+02:00", agreed: [1], tickets: [{ n: 1, title: "Issue un", state: "open", dept: "tech", type: "bug" }, { n: 2, title: "Issue deux", state: "closed" }] },
  grill: { open: false, unanswered: ["q2"], questions: [
    { id: "q1", round: 1, high: true, question: "Q1 ?", context: "ctx", owner: "product", options: [{ key: "A", label: "Oui", effect: "e1" }, { key: "B", label: "Non", effect: "e2" }], recommendation: { key: "A", text: "parce que" }, refs: [1, 9],
      answer: { key: "A", at: "t" }, thread: [{ from: "product", at: "t", text: "appliqué" }], settled: true },
    { id: "q2", round: 1, high: true, question: "Q2 ?", options: [{ key: "A", label: "Peut-être", effect: "" }], answer: { key: "later", at: "t" }, thread: [], settled: false }] },
  build: { pulls: [{ n: 11, title: "a", state: "merged", labels: ["dept:design"] }, { n: 12, title: "b", state: "draft" }, { n: 13, title: "c", state: "open" }, { n: 14, title: "d", state: "closed" }], integrated: false, todo: [] },
  review: { stale: false, preview: false, dimensions: [], findings: [{ id: "f1", round: 1, dimension: "direction", severity: "blocker", title: "T", detail: "D", evidence: ["e1"], refs: [], proposal: "Faire X", effort: "S", recommendation: "R", answer: { verdict: "fix", at: "t" } }, { id: "f2", round: 1, dimension: "debt", severity: "minor", title: "T2", detail: "D2", evidence: [], refs: [] }] },
  straighten: { level: "bad", checks: [{ id: "rebase", level: "bad", label: "à rebaser", detail: "3 commits" }, { id: "x", level: "info", label: "info" }] },
  ci: { runs: [{ sha: "abcdef1234", state: "fail" }, { state: "pending" }, { sha: "1234567890", state: "pass" }], requested: false },
  notes: [{ id: "notes", level: "bad", label: "Notes absentes" }],
});

test("le détail du cœur remplit le modèle local sans rien inventer", () => {
  const s = detailToState(detail());
  assert.equal(s.scope.frozen, true); assert.equal(s.scope.frozenAt, "2026-10-03"); assert.equal(s.scope.direction, "dir");
  assert.deepEqual(s.scope.tickets.map((t) => [t.n, t.dept, t.src]), [[1, "tech", "bug"], [2, "—", "issue"]]);
  const [q1, q2] = s.grill;
  assert.equal(q1!.answer, "Oui"); assert.equal(q1!.rec!.label, "Oui"); assert.equal(q1!.rec!.by, "product");
  assert.deepEqual(q1!.tickets, [{ n: 1, title: "Issue un" }, { n: 9, title: "#9" }]);   // un renvoi hors du jalon garde son numéro
  assert.deepEqual(q1!.thread, [{ text: "product : appliqué" }]); assert.deepEqual(q1!.pool, []);
  assert.equal(q2!.answer, LATER); assert.equal(q2!.rec, undefined);
  assert.deepEqual(q1!.options.map((o) => o.key), ["A", "B"]); assert.equal(q1!.rec!.key, "A"); assert.equal(q1!.answerKey, "A"); assert.equal(q2!.answerKey, "later");   // les clés d'option sont gardées : grill-answer les envoie
  const [f1, f2] = s.findings;
  assert.equal(f1!.verdict, "fix"); assert.deepEqual(f1!.context, ["D", "Recommandation : R"]); assert.deepEqual(f1!.evidence, ["e1"]); assert.deepEqual(f1!.diff, []); assert.equal(f1!.proof, undefined);
  assert.equal(f1!.suggestions[0]!.label, "Faire X"); assert.equal(f1!.suggestions[0]!.effect, "Effort : S"); assert.equal(f2!.verdict, null); assert.deepEqual(f2!.suggestions, []);
  assert.deepEqual(s.cards.map((c) => [c.id, c.step, c.dept]), [["11", "delivered", "design"], ["12", "building", ""], ["13", "review", ""]]);   // la PR fermée n'est pas une carte
  assert.deepEqual(s.checks.map((c) => c.ok), [false, true]);
  assert.deepEqual(s.ci.rounds, [{ result: "green", head: "1234567", duration: "" }, { result: "red", head: "abcdef1", duration: "" }]);   // la plus ancienne d'abord, le tour en cours ignoré
  assert.equal(s.bullets[0]!.verdict, null);
});
