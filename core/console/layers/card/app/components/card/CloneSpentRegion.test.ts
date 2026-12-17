// The spent region on the fake gateway (card 554, T1): it reads the clone by the key the page reads, draws the branches of `spent` the page's filter keeps.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import CloneSpentRegion from "./CloneSpentRegion.vue";

startEach(import.meta.url);

const branch = (name: string, extra: Record<string, unknown> = {}) => ({ name, side: "spent", stays: "", current: false, commit: "abc1234", subject: `Sujet ${name}`, committed_at: "2026-12-03T10:00:00Z", ahead: 1, behind: 0, upstream: "", gone: false, unpushed: 0, worktree: `/r/.worktrees/${name}`, state: null, card: 545, card_title: "", pull_url: "", sessions: [], own: false, armable: null, ...extra });
const tree = (spent: unknown[], extra: Record<string, unknown> = {}) => ({ board: "flux", board_name: "Flux", repository: "o/r", repositories: ["o/r"], path: "/r", state: "read", read_at: "2026-12-12T10:00:00Z", fetched_at: "", trunk: "next", branches: [], others: [], off: [], spent, pulls_why: "", at_work: 1, at_spent: spent.length, at_rest: 0, detached: [], ...extra });
const CLONE = "GET /api/cards/board/flux/clone";

test("554:C2 the region reads the clone and counts the whole group, whatever the filter", async () => {
  gateway.on(CLONE, tree([branch("card-545-t1"), branch("card-545-t2")]));
  const { find, unmount } = await mount(CloneSpentRegion, { board: "flux", repository: "", query: "t1" });
  await settle();
  assert.equal(find("[data-test=clone-spent-count]")!.textContent!.trim(), "2");
  unmount();
});

test("554:C2 the list the page's filter keeps is the only one drawn", async () => {
  gateway.on(CLONE, tree([branch("card-545-t1"), branch("card-545-t2")]));
  const { find, findAll, unmount } = await mount(CloneSpentRegion, { board: "flux", repository: "", query: "t2" });
  await settle();
  (find("[data-test=clone-spent-toggle]") as HTMLButtonElement).click();
  await settle();
  assert.deepEqual(findAll("[data-test=clone-spent-row]").map((r) => r.querySelector("code")!).map((c) => c.textContent), ["card-545-t2"]);
  unmount();
});

test("554:C2 with nothing to clean the region draws nothing", async () => {
  gateway.on(CLONE, tree([]));
  const { find, unmount } = await mount(CloneSpentRegion, { board: "flux", repository: "", query: "" });
  await settle();
  assert.equal(find("[data-test=clone-spent]"), null);
  unmount();
});
