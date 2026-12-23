import { test, type TestContext } from "node:test";
import assert from "node:assert/strict";
import { createSSRApp, h, nextTick, ref } from "vue";
import { renderToString } from "vue/server-renderer";
import { i18n } from "../../../test/i18n.ts";
import { mount } from "../../../test/mount.ts";
import { TILE_FOLLOW, type PlacedCard } from "../../utils/tile.ts";
import NearTile from "./NearTile.vue";

// Which tile comes near the screen is said by the test. Installed by each test, not by a hook, which would run for every file of the process.
let observed: Element[] = [], cb: (seen: { isIntersecting: boolean; target: Element }[]) => void = () => {};
function watching(t: TestContext) {
  observed = [];
  const before = globalThis.IntersectionObserver;
  t.after(() => { globalThis.IntersectionObserver = before; });
  Object.assign(globalThis, { IntersectionObserver: class {
    constructor(f: typeof cb) { cb = f; }
    observe(el: Element) { observed.push(el); }
    unobserve(el: Element) { observed = observed.filter((x) => x !== el); }
    disconnect() { observed = []; }
  } });
}

const placed = {
  held: [],
  card: { tuning: null, pull: "", pull_url: "", id: 12, title: "Le tableau des sessions", state: "todo", state_at: "", board: "flux", board_name: "Flux", learns: "", theme: "", lot: "", learns_name: "", asked_from: "", asked_from_name: "", requester: "director", director: "", requester_name: "director", created_at: "2026-11-09T09:00:00Z", updated_at: "", archived_at: null, type: "", issue: "", issue_url: "", routine: "", parent: 0 },
  activity: { word: "failed", late: false, stalled: false, handler: "s-1", handler_name: "A", since: "2026-11-09T09:00:00Z", active: 0, cost_usd: 0, deposited: [], jobs: [], progress: "", progress_at: "", turn: 0, paused: false, paused_since: "", paused_reason: "", waits_for: "", waits_on: "", waits_at: "", kept_by: "", failure: "", quota_cut_at: "", missed: [] },
  awaited: [], waiting: [], answered: [], outcome: "", out: 0, follows: [], blockers: [], unblocks: [], arrived: 0, title_provisional: false,
} as unknown as PlacedCard;
const props = (rank: number, o: Record<string, unknown> = {}) => ({ placed, to: "/cards/12", folded: false, rank, state: "À faire", clock: () => Date.parse("2026-11-09T10:00:00Z"), busy: false, cardHandlerTo: "/s/1", ...o });
const whole = (m: Awaited<ReturnType<typeof mount>>) => !!m.find(".cardtile__foot");

test("the first tiles of a list are whole at once, and wait for nothing", async (t) => {
  watching(t);
  const m = await mount(NearTile, props(7));
  assert.deepEqual([whole(m), observed.length], [true, 0]);
  m.unmount();
});

test("a tile further down is its title, a link that is there all along, until it comes near the screen; then it is whole for good", async (t) => {
  watching(t);
  let relaunched = 0;
  const m = await mount(NearTile, props(8, { onRelaunch: () => { relaunched += 1; } }));
  assert.equal(whole(m), false);
  const title = m.find("[data-test=board-card] .cardtile__title")!;
  assert.deepEqual([title.textContent!.trim(), title.getAttribute("href"), (m.find("article") as HTMLElement).dataset.activity], ["Le tableau des sessions", "/cards/12", "failed"]);
  cb([{ isIntersecting: false, target: observed[0]! }]);
  await m.set({});
  assert.equal(whole(m), false);
  cb([{ isIntersecting: true, target: observed[0]! }]);
  await m.set({});
  assert.deepEqual([whole(m), observed.length], [true, 0]);
  (m.find("[data-test=board-relaunch]") as HTMLButtonElement).click();
  assert.equal(relaunched, 1, "what the page listens to of a tile reaches it");
  m.unmount();
});

test("a folded tile is a line: more of them are whole at once", async (t) => {
  watching(t);
  const m = await mount(NearTile, props(29, { folded: true }));
  assert.ok(m.find(".cardtile__row"));
  m.unmount();
  const far = await mount(NearTile, props(30, { folded: true }));
  assert.equal(far.find(".cardtile__row"), null);
  assert.ok("folded" in (far.find("article") as HTMLElement).dataset, "its room is a line's");
  far.unmount();
  assert.equal(observed.length, 0, "gone, it waits for nothing");
});

test("the keyboard's focus stays on the title when its tile is drawn whole", async (t) => {
  watching(t);
  const m = await mount(NearTile, props(8));
  (m.find(".cardtile__title") as HTMLElement).focus();
  cb([{ isIntersecting: true, target: observed[0]! }]);
  await m.set({});
  await m.set({});
  assert.ok(whole(m));
  assert.equal(document.activeElement, m.find(".cardtile__title"));
  m.unmount();
});

test("a « Suit 12 » that lights a tile draws every one whole first: none grows while the page scrolls to it", async (t) => {
  watching(t);
  const lit = ref(0);
  const m = await mount(NearTile, props(50, { placed: { ...placed, card: { ...placed.card, id: 99 } } }), undefined, [[TILE_FOLLOW, { to: () => "", shown: () => true, spot: async () => {}, lit }]]);
  assert.equal(whole(m), false);
  lit.value = 12;
  await m.set({});
  assert.ok(whole(m));
  m.unmount();
});

test("lit before the browser took it over, a tile takes the title the server drew, then is whole: its HTML is never at odds", async (t) => {
  watching(t);
  const page = (lit: number) => {
    const app = createSSRApp({ render: () => h(NearTile, props(50) as never) });
    app.use(i18n);
    app.provide(TILE_FOLLOW, { to: () => "", shown: () => true, spot: async () => {}, lit: ref(lit) });
    return app;
  };
  const el = document.createElement("div");
  el.innerHTML = await renderToString(page(0));
  const said: unknown[] = [], warn = console.warn, error = console.error;
  console.warn = console.error = (...a: unknown[]) => { said.push(a[0]); };
  const app = page(99);
  try { app.mount(el); await nextTick(); } finally { console.warn = warn; console.error = error; }
  assert.deepEqual(said.filter((x) => String(x).includes("ydration")), []);
  assert.ok(el.querySelector(".cardtile__foot"), "the page is about to scroll: it is whole");
  app.unmount();
});
