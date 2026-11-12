import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { AgentView } from "../../utils/assignments.ts";
import Constellation from "./Constellation.vue";

const agent = (id: string, o: Partial<AgentView> = {}): AgentView =>
  ({
    id, declared_by: ["instance"], name: "", face: "", personality: "", instructions: "", model: "", effort: "", skills: [], allowed_tools: [],
    disallowed_tools: [], function: "", function_name: "", error: "", assignments: 0, cost_usd: 0, department: "", reports_to: "", reports_to_name: "", conversation: false, reports: [], line_error: "", ...o,
  }) as AgentView;
const agents = [
  agent("ravel", { name: "Maurice Ravel", department: "Tech", reports: [{ id: "satie", name: "satie" }], assignments: 3, cost_usd: 1.5 }),
  agent("satie", { department: "Tech", reports_to: "ravel", reports_to_name: "Maurice Ravel" }),
  agent("lili", { line_error: 'reports_to = "x" : aucun agent de ce nom' }),
];
const departments = [{ department: "Tech", agents: [{ id: "ravel", depth: 0 }, { id: "satie", depth: 1 }] }, { department: "", agents: [{ id: "lili", depth: 0 }] }];
const tree = [{ id: "lili", depth: 0 }, { id: "ravel", depth: 0 }, { id: "satie", depth: 1 }];

test("the constellation: a sector per department, a star per agent leading to its page", async () => {
  const { findAll } = await mount(Constellation, { departments, tree, agents });
  assert.deepEqual(findAll("[data-test=org-sector]").map((s) => s.textContent!.trim()), ["Tech", "Sans département"]);
  assert.deepEqual(findAll("[data-test=org-star]").map((s) => s.getAttribute("href")), ["/organisation/ravel", "/organisation/satie", "/organisation/lili"]);
  assert.equal(findAll(".org-link").length, 1);  // satie to ravel
});

test("a star says the function only on hover and to a screen reader, never written under it", async () => {
  const withFunction = [agent("ravel", { name: "Maurice Ravel", function: "orchestrator", function_name: "Orchestrateur" }), agent("satie")];
  const { findAll } = await mount(Constellation, { departments, tree, agents: withFunction });
  const [ravel, satie] = findAll("[data-test=org-star]");
  assert.equal(ravel!.getAttribute("aria-label"), "Maurice Ravel, Orchestrateur");
  assert.equal(ravel!.querySelector("title")!.textContent, "Maurice Ravel, Orchestrateur");
  assert.doesNotMatch(ravel!.querySelector("text")!.textContent!, /Orchestrateur/);
  assert.equal(satie!.getAttribute("aria-label"), "satie");
});
