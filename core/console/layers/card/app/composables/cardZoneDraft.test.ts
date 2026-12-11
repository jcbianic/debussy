import { test } from "node:test";
import assert from "node:assert/strict";
import { mountComposable, startEach } from "../../../../test/composable.ts";
import { cardZoneDraft } from "./cardZoneDraft.ts";
import type { CardFeedbackItem, CardZoneEntry } from "../utils/cardFeedback.ts";

startEach(import.meta.url);

const ZONE = { x: 0.1, y: 0.2, w: 0.3, h: 0.1 };
const TARGET = { artifact: 7, type: "prototype", version: 2, quote: "maquette.html" };
const SENT: CardZoneEntry = { artifact: 7, n: 1, state: "sent", zone: ZONE, text: "déjà envoyée" };
const KEPT: CardFeedbackItem = { ...TARGET, text: "au tampon", zone: ZONE };

/** The composable as a page holds it: what it emits is recorded, the buffer and the entries are the page's. */
async function open(entries: CardZoneEntry[] = [SENT], pending: CardFeedbackItem[] = []) {
  const said: { buffer: CardFeedbackItem[]; amend: [number, string][]; added: number } = { buffer: [], amend: [], added: 0 };
  const m = await mountComposable(() => cardZoneDraft({
    entries: () => entries, pending: () => pending,
    buffer: (item) => said.buffer.push(item), amend: (i, text) => said.amend.push([i, text]), added: () => { said.added++; },
  }));
  return { ...m, said };
}

test("a trace opens a draft numbered after the zones listed", async () => {
  const { result, unmount } = await open();
  result.trace(TARGET, ZONE);
  assert.deepEqual(result.draftOf(7), { n: 2, zone: ZONE, text: "" });
  assert.deepEqual(result.zonesOn(7).map((z) => z.n), [1]);   // the draft is not a zone of the list yet
  assert.equal(result.listed.value.at(-1)?.state, "draft");
  await unmount();
});

test("Enter on an empty note says to write first and emits nothing", async () => {
  const { result, said, unmount } = await open();
  result.trace(TARGET, ZONE);
  result.commit();
  assert.equal(result.emptyHit.value, true);
  assert.equal(said.buffer.length, 0);
  assert.notEqual(result.draftOf(7), null);   // the draft stays open
  await unmount();
});

test("Enter on a note puts the zone in the buffer with its target", async () => {
  const { result, said, unmount } = await open();
  result.trace({ ...TARGET, side: "before" as const }, ZONE);
  result.write("  Ce bouton.  ");
  result.commit();
  assert.deepEqual(said.buffer, [{ ...TARGET, side: "before", text: "Ce bouton.", zone: ZONE }]);
  assert.equal(result.draftOf(7), null);
  assert.equal(result.zoned.value, 2);
  assert.equal(said.added, 1);
  await unmount();
});

test("a reopened zone amends only when its note changed", async () => {
  const { result, said, unmount } = await open([SENT, { artifact: 7, n: 2, state: "pending", zone: ZONE, text: "au tampon", index: 0 }], [KEPT]);
  result.reopen(0);
  assert.deepEqual(result.draftOf(7), { n: 2, zone: ZONE, text: "au tampon" });   // it keeps its own number
  result.commit();
  assert.deepEqual([said.buffer, said.amend], [[], []]);
  result.reopen(0);
  result.write("autre note");
  result.commit();
  assert.deepEqual(said.amend, [[0, "autre note"]]);
  assert.equal(said.buffer.length, 0);
  await unmount();
});

test("settling sends a written note and drops an empty one", async () => {
  const { result, said, unmount } = await open();
  result.trace(TARGET, ZONE);
  result.settle();
  assert.equal(said.buffer.length, 0);
  assert.equal(result.draftOf(7), null);
  result.trace(TARGET, ZONE);
  result.write("à garder");
  result.settle();
  assert.deepEqual(said.buffer.map((i) => i.text), ["à garder"]);
  await unmount();
});

test("dropping abandons the draft and the hint", async () => {
  const { result, said, unmount } = await open();
  result.trace(TARGET, ZONE);
  result.commit();
  result.drop();
  assert.equal(result.draftOf(7), null);
  assert.equal(result.emptyHit.value, false);
  assert.equal(said.buffer.length, 0);
  await unmount();
});
