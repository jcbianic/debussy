import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { AgentView } from "../../utils/assignments.ts";
import Posts from "./Posts.vue";

const agent = (id: string, o: Partial<AgentView> = {}): AgentView =>
  ({
    id, declared_by: ["instance"], name: "", face: "", personality: "", instructions: "", model: "", effort: "", skills: [], allowed_tools: [],
    disallowed_tools: [], error: "", assignments: 0, cost_usd: 0, department: "", ...o, shown: o.shown || o.name || id,
  }) as AgentView;

test("a box per post, where it is and its function, its agents each with its weight and its share, the one on duty said", async () => {
  const posts = [{
    scope: "ticket:7", scope_name: "Le ticket 7", post: "Chef", function: "chief", function_name: "Chef de poste",
    agents: [{ id: "ravel", name: "Maurice Ravel", weight: 2, share: 67, on_duty: true, template: "" }, { id: "ghost", name: "ghost", weight: 1, share: 33, on_duty: false, template: "" }], requests: "",
  }];
  const { find, findAll } = await mount(Posts, { posts, agents: [agent("ravel", { name: "Maurice Ravel" })] });
  assert.match(find("[data-test=org-post]")!.textContent!, /Chef[\s\S]*Le ticket 7[\s\S]*Chef de poste/);
  const held = findAll("[data-test=org-post-agent]");
  assert.match(held[0]!.textContent!, /Maurice Ravel[\s\S]*de garde[\s\S]*poids 2 · 67 %/);
  assert.equal(held[1]!.querySelector("[data-test=org-post-duty]"), null);
  assert.equal(held[1]!.querySelector("a")!.getAttribute("href"), "/organisation/ghost");   // an agent no listing knows still leads to its page
});

test("no post says so", async () => {
  const { find } = await mount(Posts, { posts: [], agents: [] });
  assert.equal(find("[data-test=org-posts]"), null);
  assert.match(find("*")!.textContent!, /Aucun poste/);
});

test("a post that holds requests leads to them from its box, and one that has none does not", async () => {
  const box = { scope: "flux:1", scope_name: "Flux", post: "Steward", function: "steward", function_name: "Steward", agents: [], requests: "poste-master-flux" };
  const { findAll } = await mount(Posts, { posts: [box, { ...box, post: "Task Steward", requests: "" }], agents: [] });
  const boxes = findAll("[data-test=org-post]");
  assert.equal(boxes[0]!.querySelector("[data-test=org-post-requests]")!.getAttribute("href")!.endsWith("/poste-master-flux"), true);
  assert.equal(boxes[1]!.querySelector("[data-test=org-post-requests]"), null);
});

test("« Converser » on an agent that holds a post asks for its conversation", async () => {
  const posts = [{ scope: "ticket:7", scope_name: "Le ticket 7", post: "Chef", function: "chief", function_name: "Chef", agents: [{ id: "ravel", name: "Ravel", weight: 1, share: 100, on_duty: false, template: "" }], requests: "" }];
  const { find, emitted } = await mount(Posts, { posts, agents: [agent("ravel", { name: "Ravel" })] });
  (find("[data-test=org-post-agent] [data-test=talk-button]") as HTMLElement).click();
  assert.deepEqual(emitted.talk, [["ravel"]]);
});

test("an agent the post names by its template's word shows that word beside it, one named by its id none", async () => {
  const posts = [{
    scope: "ticket:7", scope_name: "Le ticket 7", post: "Archiviste", function: "keeper", function_name: "Gardien", requests: "",
    agents: [{ id: "qmh90p", name: "qmh90p", weight: 1, share: 50, on_duty: false, template: "archivist" }, { id: "ravel", name: "Ravel", weight: 1, share: 50, on_duty: false, template: "" }],
  }];
  const { findAll } = await mount(Posts, { posts, agents: [agent("qmh90p")] });
  const held = findAll("[data-test=org-post-agent]");
  assert.equal(held[0]!.querySelector("[data-test=org-post-template]")!.textContent, "archivist");
  assert.equal(held[1]!.querySelector("[data-test=org-post-template]"), null);
});
