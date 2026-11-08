import { test } from "node:test";
import assert from "node:assert/strict";
import { reducedDetail } from "./cardGuard.ts";

const FLOW = ["framing", "awaiting-verdict", "building", "review", "delivering", "delivered", "rejected"];
const statuses = (step: string) => reducedDetail({ task: "t", step }, FLOW).steps.map((s) => `${s.step}:${s.status}`).join(" ");

test("étapes faites, en cours, à venir d'après l'étape courante ; « rejected » n'est pas une étape", () => {
  assert.equal(statuses("building"), "framing:done awaiting-verdict:done building:now review:planned delivering:planned delivered:planned");
  assert.equal(statuses("delivered"), "framing:done awaiting-verdict:done building:done review:done delivering:done delivered:done");
});
test("une carte rejetée est au verdict", () => {
  assert.match(statuses("rejected"), /awaiting-verdict:now building:planned/);
});
test("rien d'inventé : ni durée, ni tokens, ni coût, ni question, ni journal, ni graphe", () => {
  const d = reducedDetail({ task: "t", step: "review", description: "Pourquoi" }, FLOW);
  assert.equal(d.reduced, true);
  assert.equal(d.description, "Pourquoi");
  assert.ok(d.steps.every((s) => s.min === 0 && s.cost === 0 && s.tokens.in + s.tokens.out + s.tokens.cache === 0));
  assert.deepEqual([d.questions, d.journal, d.runs, d.graph.nodes, d.evidence.tests], [[], [], [], [], []]);
  assert.equal(d.diff, undefined);
  assert.equal(d.postmortem, undefined);
});
test("description absente : chaîne vide ; étape inconnue : tout est à venir", () => {
  assert.equal(reducedDetail({ task: "t", step: "framing" }, FLOW).description, "");
  assert.ok(reducedDetail({ task: "t", step: "???" }, FLOW).steps.every((s) => s.status === "planned"));
});
