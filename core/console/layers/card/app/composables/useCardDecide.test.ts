import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, settle, startEach } from "../../../../test/composable.ts";
import { useCardDecide } from "./useCardDecide.ts";
import type { CardDetail } from "../utils/cards.ts";

startEach(import.meta.url);

const line = (id: number, kind = "decision") => ({ id, at: "2026-11-28T10:42:00Z", actor: "director:alice", actor_name: "alice", kind, text: "Verdict : Vert", card: 1, card_title: "T", state: "", state_label: "", artifact: "", label: "", decision: "", option: "", green: false, note: "", to: 0, files: [], tone: "", role: "", weight: "", owner: "card:1" });
const detail = (seen: number, gate: number, journal = [line(seen)]) => ({ seen, gate, journal }) as unknown as CardDetail;
const CHOICE = { decision: "validation", option: "ok", note: "Bien." };

test("a decision carries the place the Director read, which a refresh does not move: only catching up does", async () => {
  gateway.on("POST /api/cards/1/decisions", {});
  const data = ref<CardDetail | null>(detail(5, 5));
  const { result, unmount } = await mountComposable(() => useCardDecide(() => "1", () => data.value, async () => {}));
  result.catchUp();
  data.value = detail(9, 9);   // read again by the polled read: a peer wrote meanwhile
  assert.equal(await result.decide(CHOICE), true);
  assert.deepEqual(gateway.to("POST /api/cards/1/decisions").at(-1)!.body, { ...CHOICE, seen: 5 });
  result.catchUp();
  await result.decide(CHOICE);
  assert.equal((gateway.to("POST /api/cards/1/decisions").at(-1)!.body as { seen: number }).seen, 9);
  await settle();
  await unmount();
});

test("a STALE refusal reads the card again, shows the line that passed, moves seen on and sends nothing by itself", async () => {
  const data = ref<CardDetail | null>(detail(5, 5));
  gateway.on("POST /api/cards/1/decisions", () => { throw gateway.failure(409, "alice a décidé", "STALE"); });
  let reads = 0;
  const { result, unmount } = await mountComposable(() => useCardDecide(() => "1", () => data.value, async () => { reads++; data.value = detail(9, 8, [line(8), line(9, "progress")]); }));
  result.catchUp();
  assert.equal(await result.decide(CHOICE), false, "not decided: the page must not go on to another card");
  assert.equal(reads, 1);
  assert.equal(result.stale.value?.line.id, 8, "the line at the gate, not the last one");
  assert.deepEqual([result.stale.value?.from, result.stale.value?.to], [5, 9]);
  assert.deepEqual(result.stale.value?.choice, CHOICE, "what he wrote is kept with the line");
  assert.equal(result.deciding.failure.value, "", "the line says it, not a failure text");
  assert.equal(gateway.to("POST /api/cards/1/decisions").length, 1, "nothing sent again");
  gateway.on("POST /api/cards/1/decisions", {});
  assert.equal(await result.decide(CHOICE), true);
  assert.equal((gateway.to("POST /api/cards/1/decisions").at(-1)!.body as { seen: number }).seen, 9, "the second try is on the new reading");
  assert.equal(result.stale.value, null, "the line is let go of once the decision is taken");
  await settle();
  await unmount();
});

test("any other refusal is the core's why, and shows no line", async () => {
  gateway.on("POST /api/cards/1/decisions", () => { throw gateway.failure(409, "carte 1 archivée", "ARCHIVED"); });
  const { result, unmount } = await mountComposable(() => useCardDecide(() => "1", () => detail(5, 5), async () => {}));
  assert.equal(await result.decide(CHOICE), false);
  assert.match(result.deciding.failure.value, /archivée/);
  assert.equal(result.stale.value, null);
  await settle();
  await unmount();
});

test("560:C1 two deciders on one card share seen and stale: a catch-up on one is sent by the other, and a STALE shows on both", async () => {
  const data = ref<CardDetail | null>(detail(5, 5));
  const refresh = async () => { data.value = detail(9, 8, [line(8), line(9, "progress")]); };
  const first = await mountComposable(() => useCardDecide(() => "1", () => data.value, refresh));
  const second = await mountComposable(() => useCardDecide(() => "1", () => data.value, refresh));
  first.result.catchUp();
  gateway.on("POST /api/cards/1/decisions", () => { throw gateway.failure(409, "alice a décidé", "STALE"); });
  assert.equal(await second.result.decide(CHOICE), false);
  assert.equal((gateway.to("POST /api/cards/1/decisions").at(-1)!.body as { seen: number }).seen, 5, "the catch-up of the first is what the second sends");
  assert.equal(first.result.stale.value?.line.id, 8, "the refusal is seen from both");
  gateway.on("POST /api/cards/1/decisions", {});
  assert.equal(await first.result.decide(CHOICE), true);
  assert.equal((gateway.to("POST /api/cards/1/decisions").at(-1)!.body as { seen: number }).seen, 9, "and so is the place it moved on to");
  await settle();
  await second.unmount();
  await first.unmount();
});

test("560:C1 a refusal STALE is let go of when the Director leaves the card: back on it, no old notice", async () => {
  const id = ref("1");
  const data = ref<CardDetail | null>(detail(5, 5));
  gateway.on("POST /api/cards/1/decisions", () => { throw gateway.failure(409, "alice a décidé", "STALE"); });
  const { result, unmount } = await mountComposable(() => useCardDecide(() => id.value, () => data.value, async () => { data.value = detail(9, 8, [line(8), line(9, "progress")]); }));
  result.catchUp();
  assert.equal(await result.decide(CHOICE), false);
  assert.ok(result.stale.value);
  id.value = "2";
  await settle();
  id.value = "1";
  await settle();
  assert.equal(result.stale.value, null);
  await unmount();
});

test("560:C1 a refusal STALE does not outlive the page that met it: unmounted, the next mount of the card has none", async () => {
  const data = ref<CardDetail | null>(detail(5, 5));
  gateway.on("POST /api/cards/1/decisions", () => { throw gateway.failure(409, "alice a décidé", "STALE"); });
  const first = await mountComposable(() => useCardDecide(() => "1", () => data.value, async () => { data.value = detail(9, 8, [line(8), line(9, "progress")]); }));
  first.result.catchUp();
  await first.result.decide(CHOICE);
  assert.ok(first.result.stale.value);
  await first.unmount();
  const again = await mountComposable(() => useCardDecide(() => "1", () => data.value, async () => {}));
  assert.equal(again.result.stale.value, null);
  await again.unmount();
});
