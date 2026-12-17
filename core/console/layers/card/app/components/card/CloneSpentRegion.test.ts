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

// ---- T2: the gesture ----
const TIDY = "POST /api/cards/board/flux/clone/tidy";
const text = (el: Element | null) => (el?.textContent ?? "").replace(/\s+/g, " ").trim();
const clean = (find: (s: string) => Element | null) => find("[data-test=clone-spent-clean]") as HTMLButtonElement;
const group = () => [branch("card-545-t1"), branch("card-545-t2"), branch("card-546-t1", { stays: "undelivered", card: 546 })];

test("554:C4 the button counts what may go, and opens a confirmation that lists the ones that go and the ones the card keeps", async () => {
  gateway.on(CLONE, tree(group()));
  const { find, findAll, unmount } = await mount(CloneSpentRegion, { board: "flux", repository: "", query: "" });
  await settle();
  assert.equal(text(clean(find)), "Nettoyer 2 worktrees");
  clean(find).click();
  await settle();
  assert.deepEqual(findAll("[data-test=clone-spent-confirm-removed] li").map((li) => li.querySelector("code")!.textContent), ["card-545-t1", "card-545-t2"]);
  assert.deepEqual(findAll("[data-test=clone-spent-confirm-kept] li").map((li) => li.querySelector("code")!.textContent), ["card-546-t1"]);
  assert.equal(gateway.to(TIDY).length, 0);   // nothing is sent before the Director confirms
  unmount();
});

test("554:C4 confirming sends the names the confirmation showed and the report says what was removed, kept and left", async () => {
  gateway.on(CLONE, tree(group()));
  gateway.on(TIDY, { removed: ["card-545-t1"], kept: [{ branch: "card-545-t2", card: 545, worktree: "/r/.worktrees/card-545-t2", why: "modified", said: "" }, { branch: "x", card: 0, worktree: "/r/x", why: "refused", said: "contient des fichiers" }], left: 3 });
  const { find, findAll, unmount } = await mount(CloneSpentRegion, { board: "flux", repository: "", query: "" });
  await settle();
  clean(find).click();
  await settle();
  (find("[data-test=clone-spent-confirm-ok]") as HTMLButtonElement).click();
  await settle();
  assert.deepEqual(gateway.to(TIDY).map((c) => c.body), [{ branches: ["card-545-t1", "card-545-t2"] }]);
  assert.equal(text(find("[data-test=clone-spent-report-sum]")), "1 retiré · 2 gardés · 3 non traités : relancez");
  assert.deepEqual(findAll("[data-test=clone-spent-report-row]").map((r) => text(r.querySelector("code"))), ["card-545-t2", "x"]);
  assert.match(text(find("[data-test=clone-spent-report]")), /contient des fichiers/);
  assert.equal(find("[data-modal]"), null);   // the confirmation is closed
  assert.equal(gateway.to(CLONE).length, 2);   // the clone is read again
  unmount();
});

test("554:C4 the button waits while a tidy runs, and is off when nothing may go or the reading is stale", async () => {
  let release!: (v: unknown) => void;
  gateway.on(CLONE, tree(group()));
  gateway.on(TIDY, () => new Promise((r) => { release = r; }));
  const { find, unmount } = await mount(CloneSpentRegion, { board: "flux", repository: "", query: "" });
  await settle();
  clean(find).click();
  await settle();
  (find("[data-test=clone-spent-confirm-ok]") as HTMLButtonElement).click();
  await settle();
  assert.equal(clean(find).disabled, true);
  assert.equal(text(find("[data-test=clone-spent-live]")), "Nettoyage…");
  release({ removed: [], kept: [], left: 0 });
  await settle();
  unmount();
});

test("554:C4 with nothing that may go the button is off", async () => {
  gateway.on(CLONE, tree([branch("card-546-t1", { stays: "undelivered" })]));
  const { find, unmount } = await mount(CloneSpentRegion, { board: "flux", repository: "", query: "" });
  await settle();
  assert.equal(clean(find).disabled, true);
  unmount();
});

test("554:C4 a second tidy refused (409) says so and reads the clone again", async () => {
  gateway.on(CLONE, tree(group()));
  gateway.on(TIDY, () => { throw gateway.failure(409, "un nettoyage est déjà en cours dans ce clone", "TIDYING"); });
  const { find, unmount } = await mount(CloneSpentRegion, { board: "flux", repository: "", query: "" });
  await settle();
  clean(find).click();
  await settle();
  (find("[data-test=clone-spent-confirm-ok]") as HTMLButtonElement).click();
  await settle();
  assert.match(text(find("[data-test=clone-spent-failed]")), /déjà en cours/);
  assert.equal(gateway.to(CLONE).length, 2);
  unmount();
});

test("554:C4 cancelling sends nothing and the focus goes back to the button", async () => {
  gateway.on(CLONE, tree(group()));
  const { find, unmount } = await mount(CloneSpentRegion, { board: "flux", repository: "", query: "" });
  await settle();
  clean(find).click();
  await settle();
  (find("[data-test=clone-spent-confirm-cancel]") as HTMLButtonElement).click();
  await settle();
  assert.equal(gateway.to(TIDY).length, 0);
  assert.equal(find("[data-modal]"), null);
  assert.equal(document.activeElement, clean(find));
  unmount();
});

test("554:C4 closing the confirmation while the tidy runs changes nothing: the request goes on, the button stays off", async () => {
  let release!: (v: unknown) => void;
  gateway.on(CLONE, tree(group()));
  gateway.on(TIDY, () => new Promise((r) => { release = r; }));
  const { find, unmount } = await mount(CloneSpentRegion, { board: "flux", repository: "", query: "" });
  await settle();
  clean(find).click();
  await settle();
  (find("[data-test=clone-spent-confirm-ok]") as HTMLButtonElement).click();
  await settle();
  (find("[data-test=clone-spent-confirm-cancel]") as HTMLButtonElement).click();   // what Escape does
  await settle();
  assert.equal(clean(find).disabled, true);
  assert.notEqual(find("[data-modal]"), null);
  release({ removed: [], kept: [], left: 0 });
  await settle();
  assert.equal(find("[data-modal]"), null);
  unmount();
});
