import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, tick, startEach } from "../../../../test/composable.ts";
import { useCardClone } from "./useCardClone.ts";

startEach(import.meta.url);

const tree = (state: string, extra: Record<string, unknown> = {}) => ({ board: "flux", board_name: "Flux", repository: "app", repositories: ["app", "api"], path: "/w/app", state, branches: [], others: [], at_work: 0, at_rest: 0, detached: [], ...extra });
const hide = (hidden: boolean) => {
  Object.defineProperty(document, "hidden", { configurable: true, get: () => hidden });
  document.dispatchEvent(new Event("visibilitychange"));
};

test("it reads the board's default clone, then the repository asked, under a key of its own", async () => {
  gateway.on("GET /api/cards/board/flux/clone", tree("read"));
  const repository = ref("");
  const { result, unmount } = await mountComposable(() => useCardClone(ref("flux"), repository));
  await result.ready;
  assert.equal(result.tree.value?.repository, "app");
  assert.equal(gateway.to("GET /api/cards/board/flux/clone")[0]?.query?.repository, undefined, "the default repository is no query");
  gateway.on("GET /api/cards/board/flux/clone", tree("read", { repository: "api", path: "/w/api" }));
  repository.value = "api";
  await tick(0);
  assert.equal(result.tree.value?.repository, "api");
  assert.equal(gateway.to("GET /api/cards/board/flux/clone").at(-1)?.query?.repository, "api");
  await unmount();
});

test("it reads again every minute, and not at all while the tab is hidden", async () => {
  gateway.on("GET /api/cards/board/flux/clone", tree("read"));
  const { result, unmount } = await mountComposable(() => useCardClone(ref("flux"), ref("")));
  await result.ready;
  const first = gateway.to("GET /api/cards/board/flux/clone").length;
  await tick(30_000);
  assert.equal(gateway.to("GET /api/cards/board/flux/clone").length, first, "not before a minute");
  await tick(30_000);
  assert.equal(gateway.to("GET /api/cards/board/flux/clone").length, first + 1);
  hide(true);
  await tick(180_000);
  assert.equal(gateway.to("GET /api/cards/board/flux/clone").length, first + 1, "hidden: nothing is asked of the gateway");
  hide(false);
  await unmount();
});

test("when git goes mute the last reading stays, marked stale; when it answers again the new one is shown", async () => {
  gateway.on("GET /api/cards/board/flux/clone", tree("read", { at_work: 2 }));
  const { result, unmount } = await mountComposable(() => useCardClone(ref("flux"), ref("")));
  await result.ready;
  assert.equal(result.stale.value, false);
  gateway.on("GET /api/cards/board/flux/clone", tree("mute"));
  await result.refresh();
  assert.equal(result.state.value, "mute", "the reading says what it is");
  assert.equal(result.tree.value?.at_work, 2, "the last reading that said `read` is what is drawn");
  assert.equal(result.stale.value, true);
  gateway.on("GET /api/cards/board/flux/clone", tree("read", { at_work: 3 }));
  await result.refresh();
  assert.deepEqual([result.tree.value?.at_work, result.stale.value], [3, false]);
  await unmount();
});

test("a mute first reading has nothing to keep and is not marked stale", async () => {
  gateway.on("GET /api/cards/board/flux/clone", tree("mute"));
  const { result, unmount } = await mountComposable(() => useCardClone(ref("flux"), ref("")));
  await result.ready;
  assert.deepEqual([result.state.value, result.stale.value], ["mute", false]);
  await unmount();
});
