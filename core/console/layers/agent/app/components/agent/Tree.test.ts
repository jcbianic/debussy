import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { AgentView } from "../../utils/assignments.ts";
import Tree from "./Tree.vue";

const agent = (id: string, o: Partial<AgentView> = {}): AgentView =>
  ({
    id, declared_by: ["instance"], name: "", face: "", personality: "", instructions: "", model: "", effort: "", skills: [], allowed_tools: [],
    disallowed_tools: [], error: "", assignments: 0, cost_usd: 0, department: "", reports_to: "", reports_to_name: "", reports: [], line_error: "", ...o,
  }) as AgentView;
const agents = [
  agent("ravel", { name: "Maurice Ravel", department: "Tech", reports: [{ id: "satie", name: "satie" }], assignments: 3, cost_usd: 1.5 }),
  agent("satie", { department: "Tech", reports_to: "ravel", reports_to_name: "Maurice Ravel" }),
  agent("lili", { line_error: 'reports_to = "x" : aucun agent de ce nom' }),
];
const tree = [{ id: "lili", depth: 0 }, { id: "ravel", depth: 0 }, { id: "satie", depth: 1 }];

test("the tree: each agent under its chief with its numbers, the first previewed, another when chosen", async () => {
  const { find, findAll } = await mount(Tree, { tree, agents });
  const rows = findAll("[data-test=org-tree-row]");
  assert.deepEqual(rows.map((r) => r.getAttribute("data-depth")), ["0", "0", "1"]);
  assert.match(rows[1]!.textContent!, /Maurice Ravel[\s\S]*Tech[\s\S]*3 aff\.[\s\S]*1[.,]50/);
  assert.match(find("[data-test=org-preview]")!.textContent!, /lili[\s\S]*aucun agent de ce nom/);
  (rows[2] as HTMLElement).click();
  await new Promise((r) => setTimeout(r));
  assert.match(find("[data-test=org-preview]")!.textContent!, /satie[\s\S]*Tech[\s\S]*Maurice Ravel/);
});

test("« Converser » on a row, or on the preview, asks for the agent's conversation, and does not choose the row", async () => {
  const { find, findAll, emitted } = await mount(Tree, { tree, agents });
  (findAll("[data-test=org-tree-row]")[2]!.querySelector("[data-test=talk-button]") as HTMLElement).click();
  assert.deepEqual(emitted.talk, [["satie"]]);
  assert.match(find("[data-test=org-preview]")!.textContent!, /lili/);   // the preview did not move
  (find("[data-test=org-preview] [data-test=talk-button]") as HTMLElement).click();
  assert.deepEqual(emitted.talk, [["satie"], ["lili"]]);
});
