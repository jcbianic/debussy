import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, nuxt, settle, shallowRef, startEach, tick } from "../../../../test/composable.ts";
import { readAnswered } from "../../../../app/composables/useRead.ts";
import { useBoard } from "./useBoard.ts";
import { useBoardDrains } from "./useBoardDrains.ts";
import { useBoardRecruits } from "./useBoardRecruits.ts";
import { useBoardStats } from "./useBoardStats.ts";
import { useBoardStewards } from "./useBoardStewards.ts";

startEach(import.meta.url);

const DRAIN = { column: "build", cards: 12, exits: 30, places: 2, median: 10_800, seconds: 64_800 };
const STAYS = { board: "flux", board_name: "Flux", since: "2026-10-23T00:00:00Z", until: "2026-11-22T00:00:00Z", states: [], drains: [DRAIN] };

test("a board with no column that drains reads nothing: no call to the stays", async () => {
  gateway.on("GET /api/cards/board/flux/stays", STAYS);
  const { result, unmount } = await mountComposable(() => useBoardDrains(shallowRef("flux"), () => false, Promise.resolve()));
  await settle();
  assert.equal(gateway.to("GET /api/cards/board/flux/stays").length, 0);
  assert.deepEqual(result.drains.value, []);
  await unmount();
});

test("the drains are read once when a column asks, and never again: not on a change of the ledger, not at the tick", async () => {
  gateway.on("GET /api/cards/board/flux/stays", STAYS);
  const wanted = shallowRef(false);
  const { result, unmount } = await mountComposable(() => useBoardDrains(shallowRef("flux"), () => wanted.value, Promise.resolve()));
  await settle();
  wanted.value = true;
  await settle();
  assert.deepEqual(result.drains.value, [DRAIN]);
  await tick(600_000);
  wanted.value = false;
  wanted.value = true;
  await settle();
  assert.equal(gateway.to("GET /api/cards/board/flux/stays").length, 1);
  await unmount();
});

test("another board is read again; a failed read says why and keeps no drain", async () => {
  gateway.on("GET /api/cards/board/flux/stays", STAYS);
  const id = shallowRef("flux");
  const { result, unmount } = await mountComposable(() => useBoardDrains(id, () => true, Promise.resolve()));
  await settle();
  gateway.on("GET /api/cards/board/ghost/stays", () => { throw gateway.failure(404, "introuvable"); });
  id.value = "ghost";
  await settle();
  assert.deepEqual(result.drains.value, []);
  assert.ok(result.reading.failure.value);
  await unmount();
});

test("638:C3 nothing is asked until what the page reads has answered, then once", async () => {
  gateway.on("GET /api/cards/board/flux/stays", STAYS);
  let answered!: () => void;
  const after = new Promise<void>((ok) => { answered = ok; });
  const { result, unmount } = await mountComposable(() => useBoardDrains(shallowRef("flux"), () => true, after));
  await settle();
  assert.equal(gateway.to("GET /api/cards/board/flux/stays").length, 0);
  answered();
  await settle();
  assert.equal(gateway.to("GET /api/cards/board/flux/stays").length, 1);
  assert.deepEqual(result.drains.value, [DRAIN]);
  await unmount();
});

test("638:C3 a page left before its reads answered asks for nothing", async () => {
  gateway.on("GET /api/cards/board/flux/stays", STAYS);
  let answered!: () => void;
  const after = new Promise<void>((ok) => { answered = ok; });
  const { unmount } = await mountComposable(() => useBoardDrains(shallowRef("flux"), () => true, after));
  await unmount();
  answered();
  await settle();
  assert.equal(gateway.to("GET /api/cards/board/flux/stays").length, 0);
});

test("638:C3 a board left before the reads answered is not asked for", async () => {
  gateway.on("GET /api/cards/board/flux/stays", STAYS);
  gateway.on("GET /api/cards/board/other/stays", STAYS);
  let answered!: () => void;
  const after = new Promise<void>((ok) => { answered = ok; });
  const id = shallowRef("flux");
  const { unmount } = await mountComposable(() => useBoardDrains(id, () => true, after));
  id.value = "other";
  await settle();
  answered();
  await settle();
  assert.equal(gateway.to("GET /api/cards/board/flux/stays").length, 0);
  assert.equal(gateway.to("GET /api/cards/board/other/stays").length, 1);
  await unmount();
});

/** The board page's reads, its figures' as their section begins it, and its drains, wired as the page wires them. */
const page = () => {
  const id = shallowRef("flux");
  const b = useBoard(id);
  b.asked(useBoardStats(() => id.value).ready);
  const veille = useBoardStewards(id, () => false);
  const recruited = useBoardRecruits(id, () => "");
  return useBoardDrains(id, () => true, Promise.all([b.whole, readAnswered(recruited.ready), readAnswered(veille.ready)]));
};
const READS: Record<string, unknown> = {
  "boards/flux": { board: { id: "flux", routines: [{ id: "r" }] }, definition: "" },
  "boards/flux/recruits": [],
  "boards/flux/stewards": { board: "flux", stewards: [], at_work: [] },
  "boards/flux/routines": { routines: [] },
  "cards/board/flux": { board: "flux", columns: [], strays: [], splits: [], total: 0, open: 0 },
  "cards/board/flux/waiting": { board: "flux", cards: [], paused: false },
  "cards/board/flux/stats": { board: "flux", running: 0 },
  "cards/awaiting": { cards: [], boards: {} },
};

for (const held of Object.keys(READS)) test(`638:C3 a board seen again asks for its drains only once ${held}, read again behind its kept answer, has answered`, async () => {
  nuxt.kept = true;
  for (const [path, answer] of Object.entries(READS)) gateway.on(`GET /api/${path}`, answer);
  gateway.on("GET /api/boards", { boards: [], total: 0, unloaded: [], pending: [] });
  gateway.on("GET /api/cards/board/flux/stays", STAYS);
  const first = await mountComposable(page);
  await first.unmount();
  const asked = gateway.to("GET /api/cards/board/flux/stays").length;
  let answer!: (v: unknown) => void;
  gateway.on(`GET /api/${held}`, () => new Promise((ok) => { answer = ok; }));
  const again = await mountComposable(page);
  assert.equal(gateway.to("GET /api/cards/board/flux/stays").length, asked);
  answer(READS[held]);
  await settle();
  assert.equal(gateway.to("GET /api/cards/board/flux/stays").length, asked + 1);
  await again.unmount();
});
