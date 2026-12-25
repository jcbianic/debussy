import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, nuxt, settle, startEach, tick } from "../../../../test/composable.ts";
import { useCardRecap } from "./useCardRecap.ts";

startEach(import.meta.url);

const recap = (text: string) => ({ card: 1, text, at: "2026-11-09T10:00:00Z", by: "id-1", by_name: "archiviste" });

test("the recap is read once the card says it has one, and again when it says a new one was written, never on a tick", async () => {
  gateway.on("GET /api/cards/1/recap", recap("Le premier."));
  const recapped = ref("");
  const { result, unmount } = await mountComposable(() => useCardRecap(ref("1"), () => recapped.value, Promise.resolve()));
  await settle();
  assert.equal(gateway.to("GET /api/cards/1/recap").length, 0, "no recap: nothing is read");
  assert.equal(result.data.value ?? null, null);
  recapped.value = "2026-11-09T10:00:00Z";
  await settle();
  assert.equal(result.data.value?.text, "Le premier.");
  assert.equal(gateway.to("GET /api/cards/1/recap").length, 1);
  gateway.on("GET /api/cards/1/recap", recap("Le second."));
  recapped.value = "2026-11-09T11:00:00Z";
  await settle();
  assert.equal(result.data.value?.text, "Le second.");
  await settle();
  assert.equal(gateway.to("GET /api/cards/1/recap").length, 2, "no tick");
  await unmount();
});

test("the page waits for the recap a moment, once the card is read, to be drawn with it, by the server too; a recap that is late comes after it", async () => {
  let answer!: (r: unknown) => void;
  gateway.on("GET /api/cards/1/recap", () => new Promise((r) => { answer = r; }));
  let card!: () => void;
  const read = new Promise<void>((r) => { card = r; });
  const { result, unmount } = await mountComposable(() => useCardRecap(ref("1"), () => "2026-11-09T10:00:00Z", read));
  assert.notEqual(nuxt.options.get("card-recap-1")?.server, false);
  let drawn = false;
  void result.ready.then(() => { drawn = true; });
  await tick(1_000);
  assert.equal(drawn, false, "the card first");
  card();
  await settle();
  await tick(79);
  assert.equal(drawn, false);
  await tick(1);
  assert.equal(drawn, true);
  answer(recap("Tard."));
  await settle();
  assert.equal(result.data.value?.text, "Tard.");
  await unmount();
});
