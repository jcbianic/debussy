import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { relationsFixture } from "../../../../../test/relations.ts";
import Relations from "./Relations.vue";

const { card, T } = relationsFixture;
const click = (el: Element | null) => el!.dispatchEvent(new Event("click", { bubbles: true }));
const nodes = (find: (s: string) => Element | null, key: string) => find(`[data-test=relations-node][data-key="${key}"]`);

test("the orchestrator is at the centre, the Director on top and a bubble per delegation, numbered in the order they came in", async () => {
  const { find, findAll } = await mount(Relations, { relations: card(3), centre: "assignment:1", selected: null });
  assert.equal(findAll("[data-test=relations-node]").length, 5);
  assert.equal(nodes(find, "assignment:1")!.getAttribute("data-center"), "true");
  assert.equal(nodes(find, "director")!.getAttribute("data-hue"), "director");
  assert.deepEqual(findAll("[data-slot=right] [data-test=relations-entered]").map((e) => e.textContent), ["1", "2", "3"]);
  assert.equal(find("[data-key=director][data-test=relations-node] [data-test=relations-entered]"), null, "only the delegations are numbered");
});

test("each state is drawn its own way: active, paused, done with a tick, failed, archived", async () => {
  const r = card(4);
  const states = ["running", "idle", "done", "failed"];
  r.parties.slice(2).forEach((p, i) => { p.states = [{ at: T(0), state: states[i] }] as never; });
  r.parties[1]!.states = [{ at: T(0), state: "archived" }] as never;
  const { find, findAll } = await mount(Relations, { relations: r, centre: "assignment:1", selected: null });
  assert.deepEqual(["assignment:2", "assignment:3", "assignment:4", "assignment:5", "assignment:1"].map((k) => nodes(find, k)!.getAttribute("data-state")), ["running", "idle", "done", "failed", "archived"]);
  assert.equal(findAll("[data-test=relations-breath]").length, 1, "only the active one rings");
  assert.equal(findAll("[data-test=relations-done]").length, 1);
  assert.equal(findAll("[data-test=relations-edge][data-live]").length, 1, "its line is dashed");
});

test("a party with two sessions says so; one with a face of the instance draws it, the others a glyph", async () => {
  const r = card(2);
  Object.assign(r.parties[2]!, { sessions: 2, agent: "architect", has_face: true });
  const { find } = await mount(Relations, { relations: r, centre: "assignment:1", selected: null });
  assert.equal(find("[data-test=relations-node][data-key='assignment:2'] [data-test=relations-sessions]")!.textContent, "2 sessions");
  assert.equal(find("[data-test=relations-node][data-key='assignment:3'] [data-test=relations-sessions]"), null);
  assert.equal(find("[data-test=relations-node][data-key='assignment:2'] image")!.getAttribute("href"), "/api/agents/architect/face");
  assert.equal(find("[data-test=relations-node][data-key='assignment:3'] image"), null);
  assert.ok(find("[data-test=relations-node][data-key='assignment:3'] [data-test=relations-glyph]"));
});

test("a bubble or a line asks for its exchange; the centre is named too; Escape lets go", async () => {
  const { find, emitted } = await mount(Relations, { relations: card(2), centre: "assignment:1", selected: null });
  click(nodes(find, "assignment:2"));
  click(find("[data-test=relations-edge][data-key='assignment:3']"));
  click(nodes(find, "assignment:1"));
  assert.deepEqual(emitted.select!.map((a) => a[0]), ["assignment:2", "assignment:3", "assignment:1"]);
  nodes(find, "assignment:2")!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
  assert.equal(emitted.select!.at(-1)![0], null);
});

test("the keyboard walks the bubbles with Tab, and Space opens the exchange", async () => {
  const { find, emitted } = await mount(Relations, { relations: card(1), centre: "assignment:1", selected: null });
  const bubble = nodes(find, "assignment:2")!;
  assert.equal(bubble.getAttribute("tabindex"), "0");
  assert.equal(bubble.getAttribute("role"), "button");
  bubble.dispatchEvent(new KeyboardEvent("keydown", { key: " ", bubbles: true }));
  assert.equal(emitted.select!.at(-1)![0], "assignment:2");
});

test("a bubble has a tooltip and a full aria-label", async () => {
  const { find } = await mount(Relations, { relations: card(2), centre: "assignment:1", selected: null });
  const bubble = nodes(find, "assignment:3")!;
  assert.match(bubble.querySelector("title")!.textContent!, /d2/);
  assert.match(bubble.getAttribute("aria-label")!, /d2, reviewer, entré n° 2, fait, ↓1 ↑0\. Espace : l'échange/);
});

test("the chosen exchange stands out and the others fall back", async () => {
  const { find, set } = await mount(Relations, { relations: card(3), centre: "assignment:1", selected: null });
  assert.equal(find("[data-dim]"), null);
  await set({ selected: "assignment:3" });
  assert.equal(nodes(find, "assignment:3")!.getAttribute("data-dim"), null);
  assert.equal(nodes(find, "assignment:1")!.getAttribute("data-dim"), null, "the centre stays");
  assert.equal(nodes(find, "assignment:2")!.getAttribute("data-dim"), "true");
  assert.equal(find("[data-test=relations-edge][data-key='assignment:3']")!.getAttribute("data-selected"), "true");
});

test("a card that has asked no one says so, and draws only the Director and itself", async () => {
  const r = card(0);
  const { find, findAll } = await mount(Relations, { relations: r, centre: "assignment:1", selected: null });
  assert.match(find("[data-test=relations-note]")!.textContent!, /card-42 n'a encore sollicité personne : les relations apparaîtront à sa première délégation/);
  assert.equal(findAll("[data-test=relations-node]").length, 2);
});
