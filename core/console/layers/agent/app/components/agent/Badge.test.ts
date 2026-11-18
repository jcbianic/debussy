import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { AgentView } from "../../utils/assignments.ts";
import Badge from "./Badge.vue";

const agent = (id: string, o: Partial<AgentView> = {}): AgentView =>
  ({
    id, declared_by: ["instance"], name: "", face: "", personality: "", instructions: "", model: "", effort: "", skills: [], allowed_tools: [],
    disallowed_tools: [], function: "", function_name: "", error: "", assignments: 0, cost_usd: 0, department: "", reports_to: "", reports_to_name: "", conversation: false, reports: [], line_error: "", ...o,
  }) as AgentView;

test("a badge: its face or its initial, its name leading to its page, its id beside a name of its own", async () => {
  const { find } = await mount(Badge, { agent: agent("ravel", { name: "Maurice Ravel", face: "x.png" }) });
  assert.equal(find("img")!.getAttribute("src"), "/api/agents/ravel/face");
  assert.equal(find("a")!.getAttribute("href"), "/organisation/ravel");
  assert.match(find("[data-test=agent-badge]")!.textContent!, /Maurice Ravel[\s\S]*ravel/);
  assert.equal((await mount(Badge, { agent: agent("satie") })).find(".agent-badge-initial")!.textContent, "S");
});

test("a badge says the function by its label under the name, and nothing without one", async () => {
  const { find } = await mount(Badge, { agent: agent("ravel", { name: "Maurice Ravel", function: "orchestrator", function_name: "Orchestrateur" }) });
  assert.equal(find("[data-test=agent-function]")!.textContent, "Orchestrateur");
  assert.equal((await mount(Badge, { agent: agent("satie") })).find("[data-test=agent-function]"), null);
});

test("a badge has « Converser » beside its name, apart from the link to its page, whatever its file says", async () => {
  const { find, findAll, emitted } = await mount(Badge, { agent: agent("ravel", { name: "Maurice Ravel", conversation: false }) });
  assert.equal(find("a")!.getAttribute("href"), "/organisation/ravel");   // the name keeps leading to the page
  assert.equal(findAll("a").length, 1);
  const talk = find("[data-test=talk-button]") as HTMLButtonElement;
  assert.equal(talk.getAttribute("aria-label"), "Converser avec Maurice Ravel");
  talk.click();
  assert.deepEqual(emitted.talk, [["ravel"]]);
  assert.equal((await mount(Badge, { agent: agent("satie") })).find("[data-test=talk-button]")!.getAttribute("aria-label"), "Converser avec satie");
});
