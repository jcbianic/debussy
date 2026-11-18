import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { AgentView } from "../../utils/assignments.ts";
import Departments from "./Departments.vue";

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

test("the departments: a column each, its agents under their chief by depth, those without one last, a broken line said", async () => {
  const { findAll } = await mount(Departments, { departments, agents });
  const columns = findAll("[data-test=org-department]");
  assert.deepEqual(columns.map((c) => c.querySelector("b")!.textContent), ["Tech", "Sans département"]);
  assert.deepEqual(findAll("[data-test=org-node]").map((n) => n.getAttribute("data-depth")), ["0", "1", "0"]);
  assert.match(columns[1]!.textContent!, /aucun agent de ce nom/);
});

test("a node says the function of its agent by its label: Ravel, the orchestrator", async () => {
  const withFunction = [agent("ravel", { name: "Maurice Ravel", function: "orchestrator", function_name: "Orchestrateur" }), agent("satie")];
  const { findAll } = await mount(Departments, { departments: [{ department: "Tech", agents: [{ id: "ravel", depth: 0 }, { id: "satie", depth: 0 }] }], agents: withFunction });
  const [ravel, satie] = findAll("[data-test=org-node]");
  assert.match(ravel!.textContent!, /Orchestrateur/);
  assert.equal(satie!.querySelector("[data-test=agent-function]"), null);
});

test("« Converser » on an agent of a department asks for its conversation", async () => {
  const { findAll, emitted } = await mount(Departments, { departments, agents });
  (findAll("[data-test=org-node]")[1]!.querySelector("[data-test=talk-button]") as HTMLElement).click();
  assert.deepEqual(emitted.talk, [["satie"]]);
});
