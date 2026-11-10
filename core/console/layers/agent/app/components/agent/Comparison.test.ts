import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { ComparedAgent, PostComparison } from "../../utils/assignments.ts";
import Comparison from "./Comparison.vue";

const tally = { assignments: 3, finished: 2, outcomes: { success: 1, failure: 1 }, cost_usd: 2, work_s: 900, interventions: 1.5 };
const compared = (o: Partial<ComparedAgent>): ComparedAgent => ({ agent: "satie", name: "", weight: 1, share: 50, versions: [], ...tally, ...o });
const post: PostComparison = {
  scope: "board:dev", scope_name: "Dév", post: "Orchestrateur des cartes « Travail »", function: "orchestrator",
  agents: [
    compared({ name: "Satie", versions: [{ number: 1, ...tally }] }),
    compared({ agent: "poulenc", assignments: 1, finished: 0, outcomes: {}, cost_usd: 0, work_s: 0, interventions: 0 }),
  ],
};

test("each post shows its agents, each mean beside the number it is taken on, the agent of the page put forward", async () => {
  const { find, findAll } = await mount(Comparison, { comparisons: [post], agent: "satie" });
  assert.match(find("[data-test=agent-comparison] h2")!.textContent!, /Orchestrateur des cartes « Travail »[\s\S]*Dév/);
  const [satie, v1, poulenc] = findAll("[data-test=agent-compared]");
  assert.match(satie!.textContent!, /Satie[\s\S]*cet agent[\s\S]*50 %[\s\S]*3 dont 2 finie\(s\)[\s\S]*1 réussie · 1 échouée/);
  assert.match(satie!.textContent!, /\$2\.00 sur 2[\s\S]*15 min sur 2[\s\S]*1\.5 sur 2/);
  assert.equal(v1!.getAttribute("data-version"), "1");
  assert.match(v1!.textContent!, /v1/);
  assert.doesNotMatch(v1!.textContent!, /cet agent|%/);
  assert.match(poulenc!.textContent!, /poulenc[\s\S]*1 dont 0 finie\(s\)[\s\S]*—[\s\S]*—[\s\S]*—/);
  assert.doesNotMatch(poulenc!.textContent!, /cet agent|sur/);
});
