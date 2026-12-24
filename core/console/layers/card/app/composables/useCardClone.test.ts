import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, nuxt, mountComposable, shallowRef, tick, startEach } from "../../../../test/composable.ts";
import { useCardClone, useCardCloneAlert } from "./useCardClone.ts";

startEach(import.meta.url);

const tree = (state: string, extra: Record<string, unknown> = {}) => ({ board: "flux", board_name: "Flux", repository: "app", repositories: ["app", "api"], path: "/w/app", state, branches: [], others: [], at_work: 0, at_rest: 0, detached: [], ...extra });
const hide = (hidden: boolean) => {
  Object.defineProperty(document, "hidden", { configurable: true, get: () => hidden });
  document.dispatchEvent(new Event("visibilitychange"));
};

test("the board's default clone is read, then the repository asked, under a key of its own", async () => {
  gateway.on("GET /api/cards/board/flux/clone", tree("read"));
  const repository = ref("");
  const { result, unmount } = await mountComposable(() => useCardClone(ref("flux"), repository));
  assert.notEqual(nuxt.options.get("card-clone:flux:")?.server, false, "the server draws the tab with it, when git says it in a moment");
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
  const { unmount } = await mountComposable(() => useCardClone(ref("flux"), ref("")));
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

test("drawn by the server, a reading counts from when the page is there, by the reader's clock, and stays while git is mute", async () => {
  nuxt.hydrating = true;
  nuxt.data.set("card-clone:flux:", { data: shallowRef(tree("read", { at_work: 2 })), error: shallowRef(undefined) });
  nuxt.states.set("card-clone-read:flux", ref(Date.now() + 3_600_000));   // the server's clock, an hour ahead
  gateway.on("GET /api/cards/board/flux/clone", tree("mute"));
  const { result, unmount } = await mountComposable(() => ({ clone: useCardClone(ref("flux"), ref("")), alert: useCardCloneAlert(ref("flux")) }));
  assert.equal(gateway.calls.length, 0, "neither the tab nor its dot asks git again");
  assert.equal(nuxt.states.get("card-clone-read:flux")!.value, Date.now());
  await result.clone.refresh();
  assert.deepEqual([result.clone.tree.value?.at_work, result.clone.stale.value], [2, true]);
  await unmount();
});

test("drawn by the server, the reading of another repository than the default stays too while git is mute", async () => {
  nuxt.hydrating = true;
  nuxt.data.set("card-clone:flux:api", { data: shallowRef(tree("read", { repository: "api", at_work: 2 })), error: shallowRef(undefined) });
  gateway.on("GET /api/cards/board/flux/clone", tree("mute", { repository: "api" }));
  const { result, unmount } = await mountComposable(() => useCardClone(ref("flux"), ref("api")));
  await result.refresh();
  assert.deepEqual([result.tree.value?.at_work, result.stale.value], [2, true]);
  await unmount();
});

test("when git goes mute the last reading stays, marked stale; when it answers again the new one is shown", async () => {
  gateway.on("GET /api/cards/board/flux/clone", tree("read", { at_work: 2 }));
  const { result, unmount } = await mountComposable(() => useCardClone(ref("flux"), ref("")));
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

test("the server draws the board's tabs before the region that reads the clone: the page hydrates on tabs without the dot, though that reading says it", async () => {
  nuxt.hydrating = true;
  nuxt.states.set("card-clone-alert:flux", ref(true));
  nuxt.states.set("card-clone-read:flux", ref(Date.now()));
  let drawn: string | undefined;
  const { result, unmount } = await mountComposable(() => { const alert = useCardCloneAlert("flux"); drawn = alert.value; return alert; });
  assert.deepEqual([drawn, result.value], ["", "le clone demande un regard"]);
  await unmount();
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

test("the alert waits for the reading the region has begun rather than ask git the same", async () => {
  const git = Promise.withResolvers<unknown>();
  gateway.on(CLONE, () => git.promise);
  const { result, unmount } = await mountComposable(() => ({ clone: useCardClone(ref("flux"), ref("")), alert: useCardCloneAlert("flux") }));
  git.resolve(tree("read", { alert: true }));
  await tick(0);
  assert.deepEqual([gateway.to(CLONE).length, result.alert.value], [1, "le clone demande un regard"]);
  await unmount();
});

test("a reading of the region on the default repository moves the dot, and spares the alert its own", async () => {
  gateway.on(CLONE, tree("read", { alert: true }));
  const both = await mountComposable(() => ({ clone: useCardClone(ref("flux"), ref("")), alert: useCardCloneAlert("flux") }));
  assert.equal(both.result.alert.value, "le clone demande un regard");
  gateway.on(CLONE, tree("read", { alert: false }));
  await both.result.clone.refresh();
  assert.equal(both.result.alert.value, "", "the region's reading puts the dot out");
  await both.unmount();
  await tick(60_000);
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

test("656:C4 the alert asks nothing until what the page reads has answered, then reads once", async () => {
  gateway.on(CLONE, tree("read", { alert: true }));
  const page = Promise.withResolvers<undefined>();
  const on = ref(true);
  const { result, unmount } = await mountComposable(() => useCardCloneAlert("flux", on, page.promise));
  on.value = false;
  await tick(0);
  on.value = true;
  await tick(0);
  assert.equal(gateway.to(CLONE).length, 0);
  page.resolve(undefined);
  await tick(0);
  assert.equal(gateway.to(CLONE).length, 1);
  assert.equal(result.value, "le clone demande un regard");
  await unmount();
});

test("656:C4 a page left, or disabled, before its reads answered asks nothing", async () => {
  gateway.on(CLONE, tree("read"));
  const page = Promise.withResolvers<undefined>();
  const left = await mountComposable(() => useCardCloneAlert("flux", true, page.promise));
  await left.unmount();
  const on = ref(true);
  const disabled = await mountComposable(() => useCardCloneAlert("flux", on, page.promise));
  on.value = false;
  page.resolve(undefined);
  await tick(0);
  assert.equal(gateway.to(CLONE).length, 0);
  await disabled.unmount();
});

test("656:C4 back on a board within the minute, the dot stays and nothing is read; after it, the clone is read again", async () => {
  gateway.on(CLONE, tree("read", { alert: true }));
  await (await mountComposable(() => useCardCloneAlert("flux"))).unmount();
  await tick(59_000);
  const soon = await mountComposable(() => useCardCloneAlert("flux"));
  assert.equal(gateway.to(CLONE).length, 1);
  assert.equal(soon.result.value, "le clone demande un regard");
  await soon.unmount();
  await tick(1000);
  await (await mountComposable(() => useCardCloneAlert("flux"))).unmount();
  assert.equal(gateway.to(CLONE).length, 2);
});

test("656:C4 each board has its own minute", async () => {
  const other = "GET /api/cards/board/autre/clone";
  gateway.on(CLONE, tree("read"));
  gateway.on(other, tree("read", { board: "autre" }));
  await (await mountComposable(() => useCardCloneAlert("flux"))).unmount();
  await (await mountComposable(() => useCardCloneAlert("autre"))).unmount();
  assert.deepEqual([gateway.to(CLONE).length, gateway.to(other).length], [1, 1]);
});
