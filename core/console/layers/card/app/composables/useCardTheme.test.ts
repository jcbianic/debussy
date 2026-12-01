import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, settle, startEach } from "../../../../test/composable.ts";
import { useCardTheme } from "./useCardTheme.ts";

startEach(import.meta.url);

test("a theme is sent trimmed and the card is read again; an empty one takes the theme away", async () => {
  gateway.on("POST /api/cards/1/theme", {});
  let reads = 0;
  const { result, unmount } = await mountComposable(() => useCardTheme(ref("1"), async () => { reads++; }));
  assert.equal(await result.set("  La conversation "), true);
  assert.deepEqual(gateway.to("POST /api/cards/1/theme").at(-1)!.body, { to: "La conversation" });
  assert.equal(await result.set(""), true);
  assert.deepEqual(gateway.to("POST /api/cards/1/theme").at(-1)!.body, { to: "" });
  assert.equal(reads, 2);
  await settle();
  await unmount();
});

test("a refusal is its why, and reads nothing again", async () => {
  gateway.on("POST /api/cards/1/theme", () => { throw gateway.failure(409, "le Directeur a donné ce thème : lui seul le change"); });
  let reads = 0;
  const { result, unmount } = await mountComposable(() => useCardTheme(ref("1"), async () => { reads++; }));
  assert.equal(await result.set("Autre"), false);
  assert.match(result.failure.value, /lui seul/);
  assert.equal(reads, 0);
  await settle();
  await unmount();
});
