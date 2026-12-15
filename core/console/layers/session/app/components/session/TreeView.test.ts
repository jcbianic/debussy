import { test } from "node:test";
import assert from "node:assert/strict";
import { h, nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import TreeView from "./TreeView.vue";
import type { Tree } from "../../utils/sessionTree.ts";

const T = (sec: number) => `2026-11-08T10:00:${String(sec).padStart(2, "0")}Z`;
const node = (id: string, o: object = {}) => ({ id, name: id, title: "", role: "", status: "done", archived: false, owner: "director", owner_name: "director", depth: 0, started_at: T(0), ended_at: null, cost_usd: 0, tree_cost_usd: 0, runs: [], link: null, ...o });
const FLAT = { root: "lead", focus: "lead", partial: false, counts: { sessions: 1, runs: 0, running: 0, cost_usd: 0 }, sessions: [node("lead")], messages: [], links: [] } as unknown as Tree;
const FAMILY = {
  ...FLAT, sessions: [node("lead"), node("ia", { owner: "lead", owner_name: "lead", depth: 1, link: 0 })],
  messages: [{ id: 2, sender: "lead", sender_name: "lead", sender_run: 1, session: "ia", body: "partie A", at: T(2), delivered_at: T(2), run: 1, state: "delivered", link: 0 }],
  links: [{ owner: "lead", owner_name: "lead", session: "ia", steps: [{ at: T(2), message: 2, run: null }], down: 1, up: 0, results: 0 }],
} as unknown as Tree;

test("alone in its tree, a session is drawn flat and the view says so", async () => {
  const { find } = await mount(TreeView, { tree: FLAT, clock: () => Date.parse(T(30)) });
  assert.ok(find("[data-test=sequence]"));
  assert.ok(find("[data-test=tree-empty]"));
});

test("a family is drawn, a click on a message opens its link word for word, and Escape closes the sheet", async () => {
  const { find, findAll } = await mount(TreeView, { tree: FAMILY, clock: () => Date.parse(T(30)) });
  assert.equal(find("[data-test=tree-empty]"), null);
  assert.equal(findAll("[data-test=column]").length, 3, "the Director's, the lead's and the sub-session's");
  assert.match(find("[data-test=link-panel]")!.textContent!, /partie A/);
  (find("[data-test=arrow]") as unknown as SVGElement).dispatchEvent(new Event("click", { bubbles: true }));
  await nextTick();
  assert.equal(find("[data-test=tree]")!.getAttribute("data-open"), "true");
  window.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" }));
  await nextTick();
  assert.equal(find("[data-test=tree]")!.getAttribute("data-open"), null);
});

test("drawn inline, the tree says so: its link stays under the sequence, no sheet over the page", async () => {
  const { find } = await mount(TreeView, { tree: FAMILY, clock: () => Date.parse(T(30)), inline: true });
  assert.equal(find("[data-test=tree]")!.getAttribute("data-inline"), "true");
  const page = await mount(TreeView, { tree: FAMILY, clock: () => Date.parse(T(30)) });
  assert.equal(page.find("[data-test=tree]")!.getAttribute("data-inline"), null);
});

test("a click on a sub-session's column asks to inspect it, the Director's column does nothing, and the inspector takes the link's place until Escape", async () => {
  const { find, findAll, emitted } = await mount(TreeView, { tree: FAMILY, clock: () => Date.parse(T(30)), inspected: "ia" }, { inspector: () => h("aside", { "data-test": "inspect-slot" }, "ia") });
  const click = (el: Element) => el.dispatchEvent(new Event("click", { bubbles: true }));
  const columns = findAll("[data-test=column]");
  click(columns[0]!);
  assert.equal((emitted.enter?.length ?? 0), 0, "the Director has no session to enter");
  click(columns[2]!);
  assert.deepEqual(emitted.enter?.[0], ["ia"]);
  assert.ok(find("[data-test=inspect-slot]"));
  assert.equal(find("[data-test=link-panel]"), null);
  window.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" }));
  assert.equal(emitted.leave?.length, 1);
});

const TWO = {
  ...FAMILY, sessions: [node("lead"), node("ia", { owner: "lead", owner_name: "lead", depth: 1, link: 0 }), node("ib", { owner: "lead", owner_name: "lead", depth: 1, link: 1 })],
  messages: [...FAMILY.messages, { id: 3, sender: "lead", sender_name: "lead", sender_run: 1, session: "ib", body: "partie B", at: T(3), delivered_at: T(3), run: 1, state: "delivered", link: 1 }],
  links: [...FAMILY.links, { owner: "lead", owner_name: "lead", session: "ib", steps: [{ at: T(3), message: 3, run: null }], down: 1, up: 0, results: 0 }],
} as unknown as Tree;

test("the pair chosen is the page's to hold: it is shown when given, 0 when not, and a click or a step tells the page", async () => {
  const alone = await mount(TreeView, { tree: TWO, clock: () => Date.parse(T(30)) });
  assert.match(alone.find("[data-test=link-panel]")!.textContent!, /partie A/, "no pair given: the first, as the session's page always showed");
  const given = await mount(TreeView, { tree: TWO, clock: () => Date.parse(T(30)), pair: 1 });
  assert.match(given.find("[data-test=link-panel]")!.textContent!, /partie B/);
  const arrows = given.findAll("[data-test=arrow]");
  arrows[0]!.dispatchEvent(new Event("click", { bubbles: true }));
  await nextTick();
  assert.deepEqual(given.emitted["update:pair"]?.at(-1), [0], "the page is told which pair was clicked");
  const none = await mount(TreeView, { tree: TWO, clock: () => Date.parse(T(30)), pair: null });
  assert.equal(none.find("[data-test=link-panel]"), null, "null: none is chosen");
});
