import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { AgentView } from "../../utils/assignments.ts";
import Departments from "./Departments.vue";

const agent = (id: string, o: Partial<AgentView> = {}): AgentView =>
  ({
    id, declared_by: ["instance"], name: "", face: "", personality: "", instructions: "", model: "", effort: "", skills: [], allowed_tools: [],
    disallowed_tools: [], error: "", assignments: 0, cost_usd: 0, department: "", ...o, shown: o.shown || o.name || id,
  }) as AgentView;
const agents = [
  agent("ravel", { name: "Maurice Ravel", department: "Tech", assignments: 3, cost_usd: 1.5 }),
  agent("satie", { department: "Tech" }),
  agent("lili"),
];
const departments = [{ department: "Tech", agents: ["ravel", "satie"] }, { department: "", agents: ["lili"] }];

test("the departments: a column each with its name and its number of agents, those without one last", async () => {
  const { findAll } = await mount(Departments, { departments, agents });
  const columns = findAll("[data-test=org-department]");
  assert.deepEqual(columns.map((c) => c.querySelector("b")!.textContent), ["Tech", "Sans département"]);
  assert.deepEqual(columns.map((c) => c.querySelector("header span")!.textContent), ["2", "1"]);
  assert.deepEqual(columns.map((c) => c.querySelectorAll("[data-test=org-agent]").length), [2, 1]);
});

test("an agent of a department is a row: its badge, its assignments and its cost", async () => {
  const { findAll } = await mount(Departments, { departments, agents });
  const [ravel, satie] = findAll("[data-test=org-agent]");
  assert.match(ravel!.querySelector("[data-test=agent-badge]")!.textContent!, /Maurice Ravel/);
  assert.equal(ravel!.querySelector("[data-test=org-agent-assignments]")!.textContent, "3 aff.");
  assert.equal(ravel!.querySelector("[data-test=org-agent-cost]")!.textContent, "$1.50");
  assert.equal(satie!.querySelector("[data-test=org-agent-assignments]")!.textContent, "0 aff.");
});

test("« Converser » on an agent of a department asks for its conversation", async () => {
  const { findAll, emitted } = await mount(Departments, { departments, agents });
  (findAll("[data-test=org-agent]")[1]!.querySelector("[data-test=talk-button]") as HTMLElement).click();
  assert.deepEqual(emitted.talk, [["satie"]]);
});
