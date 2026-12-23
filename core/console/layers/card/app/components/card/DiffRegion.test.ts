import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, nuxt, settle, startEach, tick } from "../../../../../test/composable.ts";
import { CHANGES, SOURCE } from "../../../test/fixtures.ts";
import { cardDiffIsSeen } from "../../utils/cardDiffSeen.ts";
import DiffRegion from "./DiffRegion.vue";

startEach(import.meta.url);

const card = (over: Record<string, unknown> = {}) => ({ card: { id: 42 }, awaited: [], groups: [], activity: { word: "run", active: true, cost_usd: 1, paused_since: null }, journal: [], ...over });
const serve = (now: () => unknown = () => card()) => {
  gateway.on("GET /api/cards/42", now);
  gateway.on("GET /api/cards/42/diff", { card: 42, branch: "card-42", files: CHANGES, sources: [SOURCE] });
};
const diffReads = () => gateway.to("GET /api/cards/42/diff").length;
const acts = () => Object.assign({}, ...(nuxt.states.get("page-acts")!.value as (() => Record<string, (() => void) | undefined>)[]).map((a) => a()));
const keep = (store: Map<string, string>) => Object.defineProperty(globalThis, "sessionStorage", { configurable: true, value: {
  getItem: (k: string) => store.get(k) ?? null, setItem: (k: string, v: string) => { store.set(k, v); }, removeItem: (k: string) => { store.delete(k); },
} });

test("mounted, it reads the diff once and draws the files; a card that moves while it is mounted is read again, one that does not is not", async () => {
  let now = card();
  serve(() => now);
  const { findAll, unmount } = await mount(DiffRegion, { card: "42" });
  await settle();
  assert.equal(diffReads(), 1);
  assert.equal(findAll("[data-test=card-change]").length, 2);
  await tick(2000);
  assert.equal(diffReads(), 1, "nothing moved");
  now = card({ journal: [{}] });
  await tick(2000);
  assert.equal(diffReads(), 2, "the journal grew");
  unmount();
});

test("a card that touches no code says so at the diff's own address, with no git ref, and git is not asked (UX 50)", async () => {
  serve(() => card({ codes: false }));
  const { find, unmount } = await mount(DiffRegion, { card: "42" });
  await settle();
  assert.equal(find("[data-test=card-changes-codeless]")!.textContent, "Cette carte ne touche pas de code.");
  assert.equal(!!find("[data-test=card-changes]"), false);
  assert.equal(diffReads(), 0);
  unmount();
});

test("the review's queue lives in the browser's session: a comment kept there is back when the region is mounted again", async () => {
  keep(new Map());
  serve();
  const first = await mount(DiffRegion, { card: "42" });
  await settle();
  assert.equal(!!first.find("[data-test=card-queued]"), false);
  first.unmount();
  globalThis.sessionStorage.setItem("debussy:card:42:review", JSON.stringify([{ path: "core/tri.py", line: 5, side: "new", text: "un" }]));
  const second = await mount(DiffRegion, { card: "42" });
  await settle();
  assert.match(second.find("[data-test=card-queued]")!.textContent!, /un/);
  second.unmount();
});

test("sending posts the whole review and empties the queue", async () => {
  const store = new Map<string, string>();
  keep(store);
  store.set("debussy:card:42:review", JSON.stringify([{ path: "core/tri.py", line: 5, side: "new", text: "un" }]));
  serve();
  gateway.on("POST /api/cards/42/review", { count: 1, told: "ok", why: "" });
  const { find, unmount } = await mount(DiffRegion, { card: "42" });
  await settle();
  (find("[data-test=card-queue-send]") as HTMLButtonElement).click();
  await settle();
  assert.deepEqual(gateway.to("POST /api/cards/42/review").map((c) => c.body), [[{ path: "core/tri.py", line: 5, side: "new", text: "un", pull: 0 }]]);
  assert.equal(!!find("[data-test=card-queued]"), false);
  unmount();
});

test("`v` marks the open file seen, through the commands the region gives while it is mounted", async () => {
  globalThis.localStorage.removeItem("debussy:card:42:diff-seen");
  serve();
  const { unmount } = await mount(DiffRegion, { card: "42" });
  await settle();
  acts()["card.diff.seen"]!();
  await settle();
  const seen = JSON.parse(globalThis.localStorage.getItem("debussy:card:42:diff-seen")!);
  assert.deepEqual(Object.keys(seen), ["core/tri.py"]);
  assert.equal(cardDiffIsSeen(seen, CHANGES[0]!), true);
  unmount();
  assert.equal(acts()["card.diff.seen"], undefined, "no command once the tab is shut");
  globalThis.localStorage.removeItem("debussy:card:42:diff-seen");
});

test("560:C5 where a verdict awaits, the queue leads to it instead of sending; where none does, it sends", async () => {
  const store = new Map<string, string>();
  keep(store);
  store.set("debussy:card:42:review", JSON.stringify([{ path: "core/tri.py", line: 5, side: "new", text: "un" }]));
  serve(() => card({ awaited: [{ decision: "validation", label: "Validation", since: "2026-11-09T09:06:00Z", options: [] }] }));
  const { find, unmount } = await mount(DiffRegion, { card: "42" });
  await settle();
  assert.equal(find("[data-test=card-queue-send]"), null);
  assert.match(find("[data-test=verdict-link]")!.textContent!, /Conclure au verdict \(1\)/);
  unmount();
});
