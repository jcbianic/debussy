// The off-circuit region on the fake gateway (472): it reads the clone by the key the page reads, draws exactly the branches of `off`,
// arms a card from a branch's pull request, and reads the clone again.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, nuxt, settle, startEach, tick } from "../../../../../test/composable.ts";
import CloneOffRegion from "./CloneOffRegion.vue";

startEach(import.meta.url);

const pull = (n: number, extra: Record<string, unknown> = {}) => ({ ref: `o/r#${n}`, number: n, title: "t", url: `https://github.com/o/r/pull/${n}`, refusal: "", why: "", card: null, ...extra });
const branch = (name: string, extra: Record<string, unknown> = {}) => ({ name, side: "work", current: false, commit: "abc1234", subject: `Sujet ${name}`, committed_at: "2026-12-03T10:00:00Z", ahead: 1, behind: 2, upstream: `origin/${name}`, gone: false, unpushed: 0, worktree: `/r/.worktrees/${name}`, state: null, card: 0, card_title: "", pull_url: "", sessions: [], own: true, armable: null, ...extra });
const tree = (off: unknown[], extra: Record<string, unknown> = {}) => ({ board: "flux", board_name: "Flux", repository: "o/r", repositories: ["o/r"], path: "/r", state: "read", read_at: "2026-12-12T10:00:00Z", fetched_at: "", trunk: "next", branches: [], others: [], off, pulls_why: "", at_work: 3, at_rest: 4, detached: [], ...extra });
const OFF = [branch("agents", { armable: pull(1199), unpushed: 1 }), branch("demo", { armable: pull(5) }), branch("loose")];
const CLONE = "GET /api/cards/board/flux/clone";
const names = (findAll: (s: string) => Element[]) => findAll("[data-test=clone-off-row]").map((r) => r.getAttribute("data-name"));

test("472:C4 the region draws exactly the branches the brick put off circuit, which the CLI prints from the same view", async () => {
  gateway.on(CLONE, tree(OFF));
  const { findAll, find, unmount } = await mount(CloneOffRegion, { board: "flux", repository: "", query: "" });
  await settle();
  assert.deepEqual(names(findAll), ["agents", "demo", "loose"]);
  assert.equal(find("[data-test=clone-off-count]")!.textContent!.trim(), "3");
  unmount();
});

test("the page's filter applies to the group, and its count stays the whole group's", async () => {
  gateway.on(CLONE, tree(OFF));
  const { findAll, find, unmount } = await mount(CloneOffRegion, { board: "flux", repository: "", query: "dem" });
  await settle();
  assert.deepEqual(names(findAll), ["demo"]);
  assert.equal(find("[data-test=clone-off-count]")!.textContent!.trim(), "3");
  unmount();
});

test("472:C5 one click sends one arm with the pull request's ref, then the toast, the clone read again, the row gone and the focus on the next button", async () => {
  let left = OFF;
  gateway.on(CLONE, () => tree(left));
  gateway.on("POST /api/cards/arm", () => { left = OFF.slice(1); return { id: 473 }; });
  const { findAll, find, unmount } = await mount(CloneOffRegion, { board: "flux", repository: "", query: "" });
  await settle();
  const reads = gateway.to(CLONE).length;
  (find("[data-test=clone-off-row][data-name=agents] [data-test=clone-off-arm]") as HTMLButtonElement).click();
  await settle();
  const posts = gateway.to("POST /api/cards/arm");
  assert.equal(posts.length, 1);
  assert.deepEqual(posts[0]!.body, { board: "flux", pull: "o/r#1199" }, "no type: the card `card arm --pull` makes");
  assert.equal(gateway.to(CLONE).length, reads + 1, "the clone is read again");
  assert.deepEqual(names(findAll), ["demo", "loose"]);
  assert.equal(nuxt.toasts.length, 1);
  assert.match(nuxt.toasts[0]!.title, /Carte #473 armée · PR #1199/);
  assert.match(nuxt.toasts[0]!.description!, /⚠ worktree .*\.worktrees\/agents.*à libérer/);
  assert.equal(document.activeElement, find("[data-test=clone-off-row][data-name=demo] [data-test=clone-off-arm]"), "the focus does not fall into the void");
  assert.match(find("[data-test=clone-off-live]")!.textContent!, /agents quitte « hors circuit » : liée à la carte #473\. 2 restent hors circuit\./);
  unmount();
});

test("the last row to leave hands the focus to the group's title", async () => {
  let left = [OFF[0]];
  gateway.on(CLONE, () => tree(left));
  gateway.on("POST /api/cards/arm", () => { left = []; return { id: 473 }; });
  const { find, unmount } = await mount(CloneOffRegion, { board: "flux", repository: "", query: "" });
  await settle();
  (find("[data-test=clone-off-arm]") as HTMLButtonElement).click();
  await settle();
  assert.equal(document.activeElement, find("[data-test=clone-off-title]"));
  assert.ok(find("[data-test=clone-off-empty]"));
  unmount();
});

test("a refusal (409) says why in the row, reads the clone again and gives the button back; a 500 too, without the read", async () => {
  gateway.on(CLONE, tree(OFF));
  gateway.on("POST /api/cards/arm", () => { throw gateway.failure(409, "La PR #1199 est déjà armée."); });
  const { find, unmount } = await mount(CloneOffRegion, { board: "flux", repository: "", query: "" });
  await settle();
  const reads = gateway.to(CLONE).length;
  const click = () => (find("[data-test=clone-off-row][data-name=agents] [data-test=clone-off-arm]") as HTMLButtonElement).click();
  click();
  await settle();
  const err = find("[data-test=clone-off-error]")!;
  assert.equal(err.getAttribute("role"), "alert");
  assert.match(err.textContent!, /Carte pas créée : La PR #1199 est déjà armée\./);
  assert.equal(gateway.to(CLONE).length, reads + 1, "a 409 reads the page again");
  assert.equal((find("[data-test=clone-off-arm]") as HTMLButtonElement).disabled, false);
  gateway.on("POST /api/cards/arm", () => { throw gateway.failure(500, "gh a planté"); });
  click();
  await settle();
  assert.match(find("[data-test=clone-off-error]")!.textContent!, /gh a planté/);
  assert.equal(gateway.to(CLONE).length, reads + 1, "a 500 does not");
  unmount();
});

test("a reading kept while git is mute is old: the button is disabled", async () => {
  gateway.on(CLONE, tree(OFF));
  const { find, unmount } = await mount(CloneOffRegion, { board: "flux", repository: "", query: "" });
  await settle();
  gateway.on(CLONE, tree([], { state: "mute" }));
  await tick(60_000);
  assert.equal((find("[data-test=clone-off-arm]") as HTMLButtonElement).disabled, true);
  unmount();
});
