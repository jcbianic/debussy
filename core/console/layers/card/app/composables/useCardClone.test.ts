import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, nuxt, mountComposable, tick, startEach } from "../../../../test/composable.ts";
import { useCardClone, useCardCloneAlert } from "./useCardClone.ts";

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

const CLONE = "GET /api/cards/board/flux/clone";

test("476:C4 the alert is said only when the clone asks for a look", async () => {
  gateway.on(CLONE, tree("read"));
  const calm = await mountComposable(() => useCardCloneAlert("flux"));
  assert.equal(calm.result.value, "");
  await calm.unmount();
  nuxt.states.clear();
  gateway.on(CLONE, tree("read", { alert: true }));
  const warned = await mountComposable(() => useCardCloneAlert("flux"));
  assert.equal(warned.result.value, "le clone demande un regard");
  await warned.unmount();
});

test("476:C5 the alert reads the clone once, after the mount, and never again", async () => {
  gateway.on(CLONE, tree("read"));
  const { result, unmount } = await mountComposable(() => useCardCloneAlert("flux"));
  assert.equal(gateway.to(CLONE).length, 1);
  await tick(180_000);
  assert.equal(gateway.to(CLONE).length, 1);
  assert.equal(result.value, "");
  await unmount();
});

test("a reading of the region on the default repository moves the dot, and spares the alert its own", async () => {
  gateway.on(CLONE, tree("read", { alert: true }));
  const both = await mountComposable(() => ({ clone: useCardClone(ref("flux"), ref("")), alert: useCardCloneAlert("flux") }));
  await both.result.clone.ready;
  assert.equal(both.result.alert.value, "le clone demande un regard");
  gateway.on(CLONE, tree("read", { alert: false }));
  await both.result.clone.refresh();
  assert.equal(both.result.alert.value, "", "the region's reading puts the dot out");
  await both.unmount();
  const before = gateway.to(CLONE).length;
  const later = await mountComposable(() => useCardCloneAlert("flux"));
  assert.equal(gateway.to(CLONE).length, before + 1, "mounted again, the page reads again");
  await later.unmount();
});

test("the alert reads nothing while it is not enabled, and reads once it is", async () => {
  gateway.on(CLONE, tree("read", { alert: true }));
  const on = ref(false);
  const { result, unmount } = await mountComposable(() => useCardCloneAlert("flux", on));
  assert.equal(gateway.to(CLONE).length, 0);
  on.value = true;
  await tick(0);
  assert.equal(gateway.to(CLONE).length, 1);
  assert.equal(result.value, "le clone demande un regard");
  await unmount();
});
