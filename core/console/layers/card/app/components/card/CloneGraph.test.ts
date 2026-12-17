import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { CloneBranch, CloneTree } from "../../utils/cardClone.ts";
import { cloneLayout } from "../../utils/cardCloneLayout.ts";
import CloneGraph from "./CloneGraph.vue";

const branch = (name: string, extra: Partial<CloneBranch> = {}): CloneBranch => ({ name, side: "rest", stays: "", current: false, commit: "abc1234", subject: "x", committed_at: "", ahead: 2, behind: 3, upstream: `origin/${name}`, gone: false, unpushed: 0, worktree: "", state: null, card: 0, card_title: "", pull_url: "", sessions: [], own: true, armable: null, ...extra });
const state = { path: "/w/a", answered: true, missing: false, modified: 2, conflict: false, operation: "" as const };
const tree = (branches: CloneBranch[], extra: Partial<CloneTree> = {}) => ({ board: "b", state: "read", trunk: "next", head: "25b9a7d", branches, others: [], detached: [], at_work: 1, at_rest: 1, root: null, ...extra }) as unknown as CloneTree;
const props = (t: CloneTree, extra = {}) => ({ tree: t, narrow: false, width: 1000, ...extra });
const bs = [branch("work-a", { side: "work", worktree: "/w/a", state, unpushed: 1 }), branch("rest-b", { unpushed: 0 })];

test("no stroke is written in the markup: the colours are the CSS's", async () => {
  const { find } = await mount(CloneGraph, props(tree(bs)));
  assert.doesNotMatch(find("svg")!.outerHTML, /\sstroke=|\sfill=/);
});

test("the two headers take the counts of their whole side, drawn or not", async () => {
  const { find } = await mount(CloneGraph, props(tree(bs, { at_work: 190, at_rest: 57 })));
  assert.equal(find("[data-test=clone-count-work]")!.textContent, "190");
  assert.equal(find("[data-test=clone-count-rest]")!.textContent, "57");
});

test("a leaf says its name, its distances, its unpushed commits and its worktree with its state", async () => {
  const { findAll } = await mount(CloneGraph, props(tree(bs)));
  const [a, b] = findAll("[data-test=clone-leaf]");
  assert.match(a!.textContent!, /work-a/);
  assert.equal(a!.querySelector("[data-test=clone-ahead]")!.textContent, "↑2");
  assert.equal(a!.querySelector("[data-test=clone-behind]")!.textContent, "↓3");
  assert.equal(a!.querySelector("[data-test=clone-unpushed]")!.textContent, "⇡1");
  assert.match(a!.querySelector("[data-test=clone-leaf-worktree]")!.textContent!, /●.*a/s);
  assert.equal(b!.querySelector("[data-test=clone-leaf-worktree]"), null);
});

test("a deleted upstream and a missing one are marked apart", async () => {
  const { findAll } = await mount(CloneGraph, props(tree([branch("g", { gone: true }), branch("n", { upstream: "" })])));
  const [g, n] = findAll("[data-test=clone-leaf]");
  assert.ok(g!.querySelector("[data-test=clone-gone]"));
  assert.ok(n!.querySelector("[data-test=clone-noupstream]"));
});

test("the others stand at the foot, each side with its count", async () => {
  const o = [branch("o1"), branch("o2", { side: "work" }), branch("o3")];
  const { find } = await mount(CloneGraph, props(tree(bs, { others: o })));
  assert.match(find("[data-test=clone-foot-rest]")!.textContent!, /2 autres/);
  assert.match(find("[data-test=clone-foot-work]")!.textContent!, /1 autres/);
});

test("clicking a leaf selects its branch and asks for its panel", async () => {
  const { find, emitted } = await mount(CloneGraph, props(tree(bs)));
  (find("[data-test=clone-leaf]") as HTMLElement).click();
  assert.deepEqual(emitted.select, [["work-a"]]);
  assert.deepEqual(emitted.open, [["work-a"]]);
});

test("a long run of commits is « +k » and a far fork is elided", async () => {
  const { find, findAll } = await mount(CloneGraph, props(tree([branch("long", { side: "work", ahead: 9, behind: 1305 })])));
  assert.equal(find("[data-test=clone-more]")!.textContent, "+4");
  assert.equal(findAll("[data-test=clone-dot]").length, 5);
  assert.match(find("[data-test=clone-elision]")!.textContent!, /…/);
});

const session = (id: string, status: string, label = id) => ({ id, name: id, label, status, archived: false });

test("a branch's card is a pill that leads to its page, and each live session a link of its own", async () => {
  const tied = branch("card-7-x", { side: "work", card: 7, card_title: "Faire x", sessions: [session("s1", "running", "Ravel"), session("s2", "held", "Bach")] as never });
  const { findAll } = await mount(CloneGraph, props(tree([tied, branch("plain")])));
  const [leaf, plain] = findAll("[data-test=clone-leaf]");
  assert.equal(leaf!.querySelector("[data-test=clone-card]")!.getAttribute("href"), "/cards/7");
  assert.equal(leaf!.querySelector("[data-test=clone-card]")!.textContent, "#7");
  assert.deepEqual([...leaf!.querySelectorAll("[data-test=clone-session] a")].map((a) => a.getAttribute("href")), ["/observability/sessions/s1", "/observability/sessions/s2"]);
  assert.equal(plain!.querySelector("[data-test=clone-leaf-card]"), null);
  assert.deepEqual(findAll("[data-test=clone-lane]").map((l) => l.classList.contains("clone-lane--live")).sort(), [false, true]);
});

test("a branch whose sessions are all held is amber, and a click on the card does not select the branch", async () => {
  const tied = branch("h", { side: "work", card: 3, sessions: [session("s1", "held")] as never });
  const { find, emitted } = await mount(CloneGraph, props(tree([tied])));
  assert.ok(find("[data-test=clone-lane]")!.classList.contains("clone-lane--held"));
  (find("[data-test=clone-card]") as HTMLElement).click();
  assert.deepEqual(emitted.select ?? [], []);
});

const press = (el: Element, key: string) => el.dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true, cancelable: true }));

test("the graph is a tree of treeitems, and aria-activedescendant follows the selection", async () => {
  const { find, findAll, set } = await mount(CloneGraph, props(tree(bs)));
  const root = find("[data-test=clone-graph]")!;
  assert.equal(root.getAttribute("role"), "tree");
  assert.equal(root.getAttribute("tabindex"), "0");
  assert.equal(root.hasAttribute("aria-activedescendant"), false, "nothing selected yet");
  const items = findAll("[role=treeitem]");
  assert.equal(items.length, 2);
  assert.equal(new Set(items.map((i) => i.id)).size, 2, "each item has an id of its own");
  await set({ selected: "rest-b" });
  const chosen = items.find((i) => i.getAttribute("aria-label") === "rest-b")!;
  assert.equal(root.getAttribute("aria-activedescendant"), chosen.id);
  assert.deepEqual(items.map((i) => i.getAttribute("aria-selected")), ["false", "true"]);
});

test("Enter on the tree asks for the panel of the selected branch, and does nothing without one", async () => {
  const { find, emitted, set } = await mount(CloneGraph, props(tree(bs)));
  press(find("[data-test=clone-graph]")!, "Enter");
  assert.equal(emitted.open, undefined);
  await set({ selected: "rest-b" });
  press(find("[data-test=clone-graph]")!, "Enter");
  assert.deepEqual(emitted.open, [["rest-b"]]);
});

test("the selected branch's lag is drawn on the trunk, from its fork to the head", async () => {
  const lagging = tree([branch("far", { side: "work", behind: 5, ahead: 1, worktree: "/w/far", state }), branch("near", { behind: 0 })]);
  const { find, set } = await mount(CloneGraph, props(lagging));
  assert.equal(find("[data-test=clone-delay]"), null, "no selection, no lag");
  await set({ selected: "far" });
  const layout = cloneLayout(lagging, false, 1000);
  const far = layout.lanes.find((l) => l.branch.name === "far")!;
  assert.equal(find("[data-test=clone-delay]")!.getAttribute("d"), `M${layout.tx} ${layout.headY} V${far.fy}`);
  await set({ selected: "near" });
  assert.equal(find("[data-test=clone-delay]"), null, "a branch forked at the head lags by nothing");
});

test("the branches the filter leaves out are dimmed, in the wood and in the leaves", async () => {
  const { findAll } = await mount(CloneGraph, props(tree(bs), { dim: ["rest-b"] }));
  assert.deepEqual(findAll("[data-test=clone-leaf]").map((l) => l.hasAttribute("data-dim")), [false, true]);
  assert.deepEqual(findAll("[data-test=clone-lane]").map((l) => l.hasAttribute("data-dim")).sort(), [false, true]);
});

test("the foot's « N autres » is a button that asks to show them, and says whether they are shown", async () => {
  const o = [branch("o1"), branch("o2")];
  const { find, set, emitted } = await mount(CloneGraph, props(tree(bs, { others: o })));
  const foot = find("[data-test=clone-foot-rest] button") as HTMLElement;
  assert.equal(foot.getAttribute("aria-expanded"), "false");
  foot.click();
  assert.equal(emitted.others?.length, 1);
  await set({ othersShown: true });
  assert.equal(find("[data-test=clone-foot-rest] button")!.getAttribute("aria-expanded"), "true");
});
