import { test } from "node:test";
import assert from "node:assert/strict";
import { h } from "vue";
import { mount } from "../../../../../test/mount.ts";
import LinkPanel from "./LinkPanel.vue";
import type { PairView } from "../../utils/sessionTree.ts";

const item = (id: string, o: object = {}) => ({ id, kind: "msg", dir: "↓", time: "10:01", route: "a → b", wait: "", pending: false, hue: "1", body: `text ${id}`, ...o });
const view = (items: object[]) => ({ index: 0, total: 2, kind: "link", title: "a ⇄ b", what: "délégation", summary: "délégation · ↓1 ↑0", items }) as unknown as PairView;

test("the panel says the pair, its place among the pairs, and each item word for word; ◀ ▶ and × ask the page", async () => {
  const { find, findAll, emitted } = await mount(LinkPanel, { view: view([item("m1"), item("m2")]), item: "m2" });
  assert.equal(find("[data-test=link-title]")!.textContent, "a ⇄ b");
  assert.deepEqual(findAll("[data-test=link-body]").map((e) => e.textContent), ["text m1", "text m2"]);
  assert.equal(find("[data-item=m2]")!.getAttribute("data-selected"), "true");
  for (const t of ["prev", "next", "close"]) (find(`[data-test=${t}]`) as HTMLElement).click();
  assert.deepEqual([emitted.step, emitted.close].map((e) => e?.map((a) => a[0])), [[-1, 1], [undefined]]);
});

test("an item's brief is drawn apart from what was written, and only when there is one", async () => {
  const { find, findAll } = await mount(LinkPanel, { view: view([item("m1", { brief: { label: "brief de naissance", text: "You are d1" } }), item("m2")]), item: null });
  const briefs = findAll("[data-test=link-brief]");
  assert.equal(briefs.length, 1);
  assert.match(briefs[0]!.textContent!, /brief de naissance/);
  assert.match(briefs[0]!.textContent!, /You are d1/);
  assert.equal(find("[data-item=m1] [data-test=link-body]")!.textContent, "text m1", "the body does not repeat the brief");
});

test("an item reduced to its brief draws no empty body", async () => {
  const { find } = await mount(LinkPanel, { view: view([item("m1", { body: "", brief: { label: "brief de naissance", text: "You are d1" } })]), item: null });
  assert.ok(find("[data-item=m1] [data-test=link-brief]"));
  assert.equal(find("[data-item=m1] [data-test=link-body]"), null);
});

test("the page may put its own buttons under the header, in the actions slot", async () => {
  const { find } = await mount(LinkPanel, { view: view([item("m1")]), item: null }, { actions: () => h("button", { "data-test": "mine" }, "Centrer") });
  assert.ok(find(".linkpanel__head + [data-test=link-actions] [data-test=mine]"));
  const bare = await mount(LinkPanel, { view: view([item("m1")]), item: null });
  assert.equal(bare.find("[data-test=link-actions]"), null);
});
