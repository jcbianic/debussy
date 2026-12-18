import { test } from "node:test";
import assert from "node:assert/strict";
import { createApp, defineComponent, h, onMounted, ref, Suspense, watch } from "vue";
import { mountComposable, tick, startEach } from "../../../../test/composable.ts";
import { useCardSeen } from "./useCardSeen.ts";

startEach(import.meta.url);

test("a handler that ran since the talk was last open is unread; opening the talk reads it, and the page's opening stays as it was", async () => {
  localStorage.clear();
  const runs = ref<number | undefined>(undefined);
  const open = ref(false);
  const { result, unmount } = await mountComposable(() => useCardSeen(() => "7", () => runs.value, () => open.value));
  assert.equal(result.opened.value, false, "the card is not read yet");
  runs.value = 2;
  await tick(0);
  assert.equal(result.opened.value, true);
  assert.equal(result.unread.value, true);
  open.value = true;
  await tick(0);
  assert.equal(result.unread.value, false);
  assert.deepEqual(JSON.parse(localStorage.getItem("debussy:card-seen:7")!), { runs: 2, pieces: {} });
  assert.equal(result.opened.value, true, "fixed when the page opened");
  runs.value = 3;
  await tick(0);
  assert.equal(result.unread.value, false, "the talk is open: what comes is read");
  await unmount();
});

test("what was read is remembered by card: a card whose runs are all seen opens on no talk, another one's reading is not its own", async () => {
  localStorage.setItem("debussy:card-seen:8", "4");
  const first = await mountComposable(() => useCardSeen(() => "8", () => 4, () => false));
  assert.equal(first.result.opened.value, false);
  assert.equal(first.result.unread.value, false);
  await first.unmount();
  const other = await mountComposable(() => useCardSeen(() => "9", () => 4, () => false));
  assert.equal(other.result.opened.value, true);
  await other.unmount();
});

test("the value kept today, a number, is read as the runs read: nothing is lost, and the pieces are then all new", async () => {
  localStorage.clear();
  localStorage.setItem("debussy:card-seen:20", "3");
  const { result, unmount } = await mountComposable(() => useCardSeen(() => "20", () => 3, () => false, { pieces: () => [{ type: "plan", version: 1 }], shown: () => null }));
  assert.equal(result.unread.value, false, "the runs read stay read");
  assert.deepEqual(result.newPieces.value, ["plan"]);
  await unmount();
});

test("a piece is read once its version was shown in the reading; a next version is new again; the server, which reads nothing, says nothing is new", async () => {
  localStorage.clear();
  const shown = ref<{ type: string; version: number } | null>(null);
  const pieces = ref([{ type: "plan", version: 1 }, { type: "demo", version: 1 }]);
  const { result, unmount } = await mountComposable(() => useCardSeen(() => "21", () => 0, () => false, { pieces: () => pieces.value, shown: () => shown.value }));
  assert.deepEqual(result.newPieces.value, ["plan", "demo"]);
  assert.deepEqual(result.arrived.value, ["plan", "demo"], "what was new when the page opened, fixed");
  shown.value = { type: "plan", version: 1 };
  await tick(0);
  assert.deepEqual(result.newPieces.value, ["demo"]);
  assert.deepEqual(result.arrived.value, ["plan", "demo"], "the page does not move at a click");
  assert.deepEqual(JSON.parse(localStorage.getItem("debussy:card-seen:21")!).pieces, { plan: 1 });
  pieces.value = [{ type: "plan", version: 2 }, { type: "demo", version: 1 }];
  await tick(0);
  assert.deepEqual(result.newPieces.value, ["plan", "demo"]);
  await unmount();
});

test("the pieces read are kept by card, next to the runs read, and read again by the next visit", async () => {
  localStorage.clear();
  const first = await mountComposable(() => useCardSeen(() => "22", () => 2, () => true, { pieces: () => [{ type: "plan", version: 1 }], shown: () => ({ type: "plan", version: 1 }) }));
  await tick(0);
  assert.deepEqual(JSON.parse(localStorage.getItem("debussy:card-seen:22")!), { runs: 2, pieces: { plan: 1 } });
  await first.unmount();
  const again = await mountComposable(() => useCardSeen(() => "22", () => 2, () => false, { pieces: () => [{ type: "plan", version: 1 }], shown: () => null }));
  assert.deepEqual(again.result.newPieces.value, []);
  assert.equal(again.result.unread.value, false);
  await again.unmount();
  const other = await mountComposable(() => useCardSeen(() => "23", () => 2, () => false, { pieces: () => [{ type: "plan", version: 1 }], shown: () => null }));
  assert.deepEqual(other.result.newPieces.value, ["plan"]);
  await other.unmount();
});

test("while the card is not read (the server's page), nothing is new and nothing is kept", async () => {
  localStorage.clear();
  const { result, unmount } = await mountComposable(() => useCardSeen(() => "24", () => undefined, () => false, { pieces: () => [{ type: "plan", version: 1 }], shown: () => null }));
  assert.deepEqual(result.newPieces.value, []);
  assert.equal(localStorage.getItem("debussy:card-seen:24"), null);
  await unmount();
});

test("a piece the page shows only while it works out which tab to open on is not read: the reading moves to the talk, the plan was never shown", async () => {
  localStorage.clear();
  const shown = ref<{ type: string; version: number } | null>({ type: "plan", version: 1 });   // the provisional tab, before what was read is known
  const { result, unmount } = await mountComposable(() => {
    const seen = useCardSeen(() => "25", () => 2, () => false, { pieces: () => [{ type: "plan", version: 1 }], shown: () => shown.value });
    watch(seen.taken, () => { shown.value = null; });   // the page settles on the talk, as useCardPage does
    return seen;
  });
  await tick(0);
  assert.deepEqual(result.newPieces.value, ["plan"], "still new");
  assert.deepEqual(JSON.parse(localStorage.getItem("debussy:card-seen:25")!).pieces, {});
  await unmount();
});

test("a piece the page opens on is read: it is shown from the first sight", async () => {
  localStorage.clear();
  const { result, unmount } = await mountComposable(() => useCardSeen(() => "26", () => 0, () => false, { pieces: () => [{ type: "plan", version: 1 }], shown: () => ({ type: "plan", version: 1 }) }));
  await tick(0);
  assert.deepEqual(result.newPieces.value, []);
  await unmount();
});

test("nothing is read from the browser before the page is mounted, even when the card arrives while an async setup waits: the hydrating render is the server's", async () => {
  localStorage.clear();
  const runs = ref<number | undefined>(undefined);
  let seen!: ReturnType<typeof useCardSeen>;
  let takenBeforeMount: string | undefined;
  const Page = defineComponent({
    async setup() {
      onMounted(() => { takenBeforeMount ??= "mounted"; });   // registered first: it runs before the composable's own
      seen = useCardSeen(() => "27", () => runs.value, () => false, { pieces: () => [{ type: "plan", version: 1 }], shown: () => null });
      watch(seen.taken, (t) => { takenBeforeMount ??= t ? "taken" : ""; }, { flush: "sync" });
      await Promise.resolve();
      runs.value = 2;   // the card arrives, as the page's `await ready` ends: the watcher runs before the first render
      await Promise.resolve(); await Promise.resolve();
      return () => h("p", String(seen.newPieces.value.length));
    },
  });
  const el = document.createElement("div");
  document.body.append(el);
  const app = createApp({ render: () => h(Suspense, null, { default: () => h(Page) }) });
  app.mount(el);
  await tick(10);
  assert.equal(takenBeforeMount, "mounted", "the mount takes the card first: no watcher did before it");
  assert.equal(el.textContent, "1", "and the pieces are new once mounted");
  app.unmount();
  el.remove();
});

test("566 a card reached from the console (`early`) takes its news at setup, before its first draw: the tab it opens on is not provisional; one that is hydrating waits for the mount", async () => {
  localStorage.clear();
  const at = { early: null as null | { taken: string; opened: boolean }, late: null as null | { taken: string; opened: boolean } };
  const first = await mountComposable(() => { const s = useCardSeen(() => "31", () => 2, () => false, undefined, true); at.early = { taken: s.taken.value, opened: s.opened.value }; return s; });
  assert.deepEqual(at.early, { taken: "31", opened: true }, "the handler said something not read: known before the first draw");
  await first.unmount();
  const second = await mountComposable(() => { const s = useCardSeen(() => "32", () => 2, () => false); at.late = { taken: s.taken.value, opened: s.opened.value }; return s; });
  assert.deepEqual(at.late, { taken: "", opened: false }, "hydrating: the browser's store is read from the mount on");
  assert.equal(second.result.taken.value, "32");
  await second.unmount();
});
