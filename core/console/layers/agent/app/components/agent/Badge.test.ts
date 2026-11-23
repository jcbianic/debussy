import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { AgentView } from "../../utils/assignments.ts";
import Badge from "./Badge.vue";

const agent = (id: string, o: Partial<AgentView> = {}): AgentView =>
  ({
    id, declared_by: ["instance"], name: "", face: "", personality: "", instructions: "", model: "", effort: "", skills: [], allowed_tools: [],
    disallowed_tools: [], error: "", assignments: 0, cost_usd: 0, department: "", ...o, shown: o.shown || o.name || id,
  }) as AgentView;

test("a badge: its face or its initial, its name leading to its page, no id", async () => {
  const { find } = await mount(Badge, { agent: agent("ravel", { name: "Maurice Ravel", face: "x.png" }) });
  assert.equal(find("img")!.getAttribute("src"), "/api/agents/ravel/face");
  assert.equal(find("a")!.getAttribute("href"), "/agents/ravel");
  assert.match(find("[data-test=agent-badge]")!.textContent!, /Maurice Ravel/);
  assert.doesNotMatch(find("[data-test=agent-badge]")!.textContent!, /ravel$/);   // its id is not drawn
  assert.equal((await mount(Badge, { agent: agent("satie") })).find(".agent-badge-initial")!.textContent, "S");
});

test("a badge has « Converser » beside its name, apart from the link to its page", async () => {
  const { find, findAll, emitted } = await mount(Badge, { agent: agent("ravel", { name: "Maurice Ravel" }) });
  assert.equal(find("a")!.getAttribute("href"), "/agents/ravel");   // the name keeps leading to the page
  assert.equal(findAll("a").length, 1);
  const talk = find("[data-test=talk-button]") as HTMLButtonElement;
  assert.equal(talk.getAttribute("aria-label"), "Converser avec Maurice Ravel");
  talk.click();
  assert.deepEqual(emitted.talk, [["ravel"]]);
  assert.equal((await mount(Badge, { agent: agent("satie") })).find("[data-test=talk-button]")!.getAttribute("aria-label"), "Converser avec satie");
});

test("a badge shows the role in small, its description as the tooltip; without a role nothing is added; a surface can leave it out", async () => {
  const { find } = await mount(Badge, { agent: agent("ravel", { name: "Ravel", title: "Product Owner", description: "Tient le backlog." }) });
  assert.equal(find("[data-test=role]")!.textContent!.trim(), "Product Owner");
  assert.equal(find("[data-test=role]")!.getAttribute("title"), "Tient le backlog.");
  assert.equal((await mount(Badge, { agent: agent("satie") })).find("[data-test=role]"), null);
  assert.equal((await mount(Badge, { agent: agent("ravel", { title: "PO" }), role: false })).find("[data-test=role]"), null);
});
