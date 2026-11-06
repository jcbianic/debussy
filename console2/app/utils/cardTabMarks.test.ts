import { test } from "node:test";
import assert from "node:assert/strict";
import { tabMarks, type MarkFacts } from "./cardTabMarks.ts";
import type { CardDetail } from "../data/types.ts";

const detail = (over: Record<string, unknown> = {}): CardDetail => ({
  task: "t", description: "", steps: [], questions: [], runs: [], evidence: { tests: [], captures: [], journal: [] }, graph: { nodes: [], edges: [] }, journal: [], ...over,
}) as CardDetail;
const facts = (d: CardDetail, over: Partial<MarkFacts> = {}): MarkFacts => ({
  detail: d, openQuestions: 0, openAsks: 0, proto: 0, deliverables: 0, nodeCount: 0, runningCount: 0, drafts: 0,
  design: { conception: { count: 0, state: {} }, echanges: {} }, ...over,
});

test("tabMarks : les nombres viennent du détail et des faits de la page", () => {
  const m = tabMarks(facts(detail({ journal: [{}, {}], runs: [{ state: "pass" }], diff: { files: [{}, {}, {}] } }), { openQuestions: 2, openAsks: 1, nodeCount: 4, proto: 3 }));
  assert.deepEqual([m.counts.questions, m.counts.echanges, m.counts.sessions, m.counts.prototype, m.counts.journal, m.counts.tests, m.counts.diff], [2, 1, 4, 3, 2, 1, 3]);
});

test("tabMarks : Tests s'anime tant qu'un run tourne, et rougit si le dernier a échoué", () => {
  assert.deepEqual(tabMarks(facts(detail({ runs: [{ state: "fail" }, { state: "pass" }] }))).states.tests, { running: false, fail: true });
  assert.equal(tabMarks(facts(detail({ runs: [{ state: "running" }] }))).states.tests?.running, true);
  assert.equal(tabMarks(facts(detail({ runs: [{ state: "pass" }] }), { runningCount: 1 })).states.tests?.running, true);
});

test("tabMarks : Questions porte un point tant qu'une est ouverte ; Pistes tant qu'aucune n'est choisie", () => {
  assert.ok(tabMarks(facts(detail(), { openQuestions: 1 })).states.questions?.dot);
  assert.equal(tabMarks(facts(detail())).states.questions?.dot, undefined);
  assert.ok(tabMarks(facts(detail({ pistes: { pistes: [{}], chosen: undefined } }))).states.pistes?.dot);
  assert.equal(tabMarks(facts(detail({ pistes: { pistes: [{}], chosen: "a" } }))).states.pistes?.dot, undefined);
});

test("tabMarks : Écrans signale des captures périmées (cœur : fraîcheur ; démo : commit ≠ tête)", () => {
  assert.ok(tabMarks(facts(detail({ proofs: { keys: [{ freshness: "stale" }] } }))).states.ecrans?.warn);
  assert.equal(tabMarks(facts(detail({ proofs: { keys: [{ freshness: "fresh" }] } }))).states.ecrans?.warn, undefined);
  assert.ok(tabMarks(facts(detail({ visual: { head: "b", keys: [{ commit: "a" }] } }))).states.ecrans?.warn);
});

test("tabMarks : Métriques ne compte que celles hors de l'état ok ; Diff porte les brouillons", () => {
  const m = tabMarks(facts(detail({ metrics: [{ state: "ok" }, { state: "warn" }, { state: "bad" }] }), { drafts: 3 }));
  assert.equal(m.counts.metriques, 2);
  assert.equal(m.states.diff?.draft, 3);
});

test("tabMarks : les onglets sans contenu sont atténués", () => {
  const m = tabMarks(facts(detail()));
  assert.deepEqual(["pistes", "ecrans", "metriques", "tests", "diff"].map((id) => m.empty(id)), [true, true, true, true, false]);
  const full = tabMarks(facts(detail({ pistes: { pistes: [{}] }, proofs: { keys: [{ freshness: "fresh" }] }, metrics: [{ state: "ok" }], runs: [{ state: "pass" }] })));
  assert.deepEqual(["pistes", "ecrans", "metriques", "tests"].map((id) => full.empty(id)), [false, false, false, false]);
});
