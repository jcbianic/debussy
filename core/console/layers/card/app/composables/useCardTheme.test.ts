import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, settle, startEach } from "../../../../test/composable.ts";
import { useCardTheme } from "./useCardTheme.ts";

startEach(import.meta.url);

const THEMES = (...names: string[]) => ({ board: "flux", board_name: "Flux", total: 3, themes: names.map((theme) => ({ theme, cards: 1 })), cards: [], parents: [] });

test("the themes of the board's delivered are the suggestions, the empty theme (no theme) not among them, read once, as the field is entered", async () => {
  gateway.on("GET /api/cards/board/flux/delivered", THEMES("La conversation", "Le quota", ""));
  gateway.on("POST /api/cards/1/theme", {});
  const { result, unmount } = await mountComposable(() => useCardTheme(ref("1"), async () => {}, () => "flux"));
  await settle();
  assert.equal(gateway.to("GET /api/cards/board/flux/delivered").length, 0, "a card opened reads no theme");
  await result.suggest();
  assert.deepEqual(result.suggestions.value, ["La conversation", "Le quota"]);
  await result.set("Autre");
  await result.suggest();
  assert.equal(gateway.to("GET /api/cards/board/flux/delivered").length, 1);
  await unmount();
});

test("a card on no board, or a board that does not answer, has no suggestion and no failure", async () => {
  gateway.on("GET /api/cards/board/ghost/delivered", () => { throw gateway.failure(404, "introuvable"); });
  const none = await mountComposable(() => useCardTheme(ref("1"), async () => {}, () => ""));
  await none.result.suggest();
  assert.deepEqual(none.result.suggestions.value, []);
  assert.equal(gateway.to("GET /api/cards/board//delivered").length, 0);
  await none.unmount();
  const lost = await mountComposable(() => useCardTheme(ref("1"), async () => {}, () => "ghost"));
  await lost.result.suggest();
  assert.deepEqual([lost.result.suggestions.value, lost.result.failure.value], [[], ""]);
  await lost.unmount();
});

test("a theme is sent trimmed and the card is read again; an empty one takes the theme away", async () => {
  gateway.on("POST /api/cards/1/theme", {});
  let reads = 0;
  const { result, unmount } = await mountComposable(() => useCardTheme(ref("1"), async () => { reads++; }, () => "flux"));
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
  const { result, unmount } = await mountComposable(() => useCardTheme(ref("1"), async () => { reads++; }, () => "flux"));
  assert.equal(await result.set("Autre"), false);
  assert.match(result.failure.value, /lui seul/);
  assert.equal(reads, 0);
  await settle();
  await unmount();
});
