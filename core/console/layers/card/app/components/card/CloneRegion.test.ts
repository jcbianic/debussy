import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { mount } from "../../../../../test/mount.ts";
import { gateway, nuxt, settle, startEach } from "../../../../../test/composable.ts";
import type { CloneBranch } from "../../utils/cardClone.ts";
import CloneRegion from "./CloneRegion.vue";

startEach(import.meta.url);

const state = { path: "/w/a", answered: true, missing: false, modified: 2, conflict: false, operation: "" as const };
const branch = (name: string, extra: Partial<CloneBranch> = {}): CloneBranch => ({ name, side: "rest", stays: "", current: false, commit: "abc1234", subject: "x", committed_at: "", ahead: 1, behind: 0, upstream: `origin/${name}`, gone: false, unpushed: 0, worktree: "", state: null, card: 0, card_title: "", pull_url: "", sessions: [], armable: null, own: false, ...extra });
const tree = (extra: Record<string, unknown> = {}) => ({
  board: "flux", board_name: "Flux", repository: "app", repositories: ["app", "api"], path: "/w/app", state: "read", trunk: "next", head: "25b9a7d",
  fetched_at: "2026-12-01T10:00:00Z", read_at: "2026-12-01T12:00:00Z", branches: [branch("work-a", { side: "work", worktree: "/w/a", state }), branch("rest-b")], others: [], off: [], spent: [], pulls_why: "", detached: [], at_work: 1, at_spent: 0, at_rest: 1, root: null, ...extra,
});
const acts = () => Object.assign({}, ...(nuxt.states.get("page-acts")!.value as (() => Record<string, (() => void) | undefined>)[]).map((a) => a()));

test("476:C1 the region draws the clone's head line: its path, when it was read, Relire and the local mention", async () => {
  gateway.on("GET /api/cards/board/flux/clone", tree());
  const { find, unmount } = await mount(CloneRegion, { board: "flux" });
  await settle();
  assert.equal(find("[data-test=clone-path]")!.textContent, "/w/app");
  assert.match(find("[data-test=clone-read]")!.textContent!, /Lu à/);
  assert.ok(find("[data-test=clone-reread]"));
  assert.match(find("[data-test=clone]")!.textContent!, /clone local de cet hôte/i);
  assert.ok(find("[data-test=clone-counts]") && find("[data-test=clone-legend]"));
  assert.equal(find("[data-test=clone-filter]"), null, "the board's own search filters: the clone has no field of its own");
  unmount();
});

test("while git answers the region keeps the clone's place, and measures the tree's once it is drawn", async (t) => {
  const was = globalThis.ResizeObserver;
  t.after(() => { globalThis.ResizeObserver = was; });
  const measured: (string | null)[] = [];
  globalThis.ResizeObserver = class { observe(el: Element) { measured.push(el.getAttribute("data-test")); } disconnect() {} } as never;
  const git = Promise.withResolvers<unknown>();
  gateway.on("GET /api/cards/board/flux/clone", () => git.promise);
  const { find, unmount } = await mount(CloneRegion, { board: "flux" });
  await settle();
  assert.deepEqual([!!find("[data-test=clone-loading]"), !!find("[data-test=clone]"), measured], [true, false, []]);
  git.resolve(tree());
  await settle();
  assert.deepEqual([!!find("[data-test=clone-loading]"), !!find("[data-test=clone]"), measured], [false, true, ["clone-tree-box"]]);
  unmount();
});

test("the tree is drawn for the window the browser last said, beside the rail as it stands, before its box is measured", async () => {
  gateway.on("GET /api/cards/board/flux/clone", tree());
  const drawn = async (window: number | null, railFolded: boolean) => {
    nuxt.states.set("window-width", ref(window));
    nuxt.states.set("aside-folded", ref(railFolded));
    const { find, unmount } = await mount(CloneRegion, { board: "flux" });
    await settle();
    const graph = find("[data-test=clone-graph]") as HTMLElement;
    unmount();
    return [graph.hasAttribute("data-narrow"), graph.style.width];
  };
  assert.deepEqual(await drawn(390, false), [true, "332px"]);
  assert.deepEqual(await drawn(1440, true), [false, "1006px"]);
  assert.deepEqual(await drawn(null, false), [false, "1000px"], "a browser's first view says nothing of it");
});

test("476:C2 the repository is read from the address, and the selector changes it and keeps the view and the search", async () => {
  nuxt.route.query = { view: "clone", repository: "api", q: "work" };
  gateway.on("GET /api/cards/board/flux/clone", (call: { query?: Record<string, unknown> }) => tree({ repository: call.query?.repository ?? "app", path: `/w/${call.query?.repository ?? "app"}` }));
  const { find, unmount } = await mount(CloneRegion, { board: "flux" });
  await settle();
  assert.equal(gateway.to("GET /api/cards/board/flux/clone")[0]!.query?.repository, "api");
  const select = find("[data-test=clone-repository]") as HTMLSelectElement;
  select.value = "app";
  select.dispatchEvent(new Event("change"));
  await settle();
  assert.deepEqual(nuxt.route.query, { view: "clone", repository: "app", q: "work" });
  unmount();
});

test("the repository selector stays when the default repository's clone is missing or mute", async () => {
  gateway.on("GET /api/cards/board/flux/clone", tree({ state: "missing", branches: [], others: [] }));
  const { find, unmount } = await mount(CloneRegion, { board: "flux" });
  await settle();
  assert.equal(find("[data-test=clone]"), null);
  assert.ok(find("[data-test=clone-repository]"), "the second repository stays reachable");
  unmount();
});

test("476:C7 the board's search (?q=) dims the branches that do not answer, and says none when none does", async () => {
  nuxt.route.query = { view: "clone", q: "work" };
  gateway.on("GET /api/cards/board/flux/clone", tree());
  const first = await mount(CloneRegion, { board: "flux" });
  await settle();
  assert.deepEqual(first.findAll("[data-test=clone-leaf]").map((l) => l.hasAttribute("data-dim")), [false, true]);
  assert.equal(first.find("[data-test=clone-nomatch]"), null);
  first.unmount();
  nuxt.route.query = { view: "clone", q: "zzz" };
  const second = await mount(CloneRegion, { board: "flux" });
  await settle();
  assert.match(second.find("[data-test=clone-nomatch]")!.textContent!, /Aucune branche ne répond à « zzz »/);
  second.unmount();
});

test("476:C7 mounted, the region gives the clone's commands; unmounted, they are gone", async () => {
  gateway.on("GET /api/cards/board/flux/clone", tree());
  const { unmount } = await mount(CloneRegion, { board: "flux" });
  await settle();
  const given = acts();
  assert.ok(given["card.clone.next"] && given["card.clone.filter"], "move and filter");
  assert.equal(given["card.clone.close"], undefined, "no panel open: Échap is left to the page");
  unmount();
  assert.deepEqual(Object.keys(nuxt.states.get("page-acts")!.value as unknown[]), []);
});

test("554:C1 the header counts the worktrees to clean apart from those at work, and the region lists them", async () => {
  const spent = branch("card-545-t2", { side: "spent", worktree: "/w/s", card: 545 });
  gateway.on("GET /api/cards/board/flux/clone", tree({ spent: [spent], at_spent: 1 }));
  const { find, unmount } = await mount(CloneRegion, { board: "flux" });
  await settle();
  const counts = find("[data-test=clone-counts]")!.textContent!;
  assert.match(counts, /En travail\s*1/);
  assert.match(counts, /À nettoyer\s*1/);
  assert.ok(find("[data-test=clone-spent]"));
  unmount();
});
