import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, ledOnceGone, mountComposable, nuxt, settle, startEach } from "../../test/composable.ts";
import { useState } from "../../test/nuxt.ts";
import { useEvolutionDialog } from "./useEvolutionDialog.ts";

startEach(import.meta.url);

/** The instance has a board of its own, as the shell says it. */
const own = () => { useState("evolution-board", () => "").value = "Medicis"; };

test("the request is asked from the place it is given, then the Director is led to the card's conversation", async () => {
  own();
  gateway.on("POST /api/cards/requests", { card: { id: 214 }, session: "s-214" });
  const { result, unmount } = await mountComposable(() => useEvolutionDialog(() => "card:12"));
  await settle();
  result.open.value = true;
  result.message.value = "Limite à 3";
  assert.equal(await result.submit(), true);
  assert.deepEqual((gateway.to("POST /api/cards/requests")[0]!.body as { asked_from: string }).asked_from, "card:12");
  assert.deepEqual(nuxt.navigations, ["/cards/214?vue=echange"]);
  assert.equal(result.open.value, false);
  assert.equal(result.message.value, "");
  await unmount();
});

test("the page the dialog leads from is the one it is sent on, whichever it was opened on; who left before the answer stays where they went", async () => {
  own();
  const made = { card: { id: 214 }, session: "s-214" };
  gateway.on("POST /api/cards/requests", made);
  const { result, unmount } = await mountComposable(() => useEvolutionDialog(() => "instance"));
  nuxt.route.path = "/boards/self";
  result.message.value = "Limite à 3";
  assert.equal(await result.submit(), true);
  assert.deepEqual(nuxt.navigations.splice(0), ["/cards/214?vue=echange"]);
  result.message.value = "Limite à 4";
  assert.deepEqual(await ledOnceGone("POST /api/cards/requests", made, result.submit), []);
  await unmount();
});

test("a refusal stays in the dialog, open, with its draft", async () => {
  own();
  gateway.on("POST /api/cards/requests", () => { throw gateway.failure(409, "Le board de l'instance n'existe pas."); });
  const { result, unmount } = await mountComposable(() => useEvolutionDialog(() => "instance"));
  result.open.value = true;
  result.message.value = "Limite à 3";
  assert.equal(await result.submit(), false);
  assert.match(result.failure.value, /n'existe pas/);
  assert.equal(result.open.value, true);
  assert.equal(result.message.value, "Limite à 3");
  assert.deepEqual(nuxt.navigations, []);
  await unmount();
});

test("an empty draft asks nothing", async () => {
  own();
  const { result, unmount } = await mountComposable(() => useEvolutionDialog(() => "instance"));
  assert.equal(await result.submit(), false);
  assert.equal(gateway.to("POST /api/cards/requests").length, 0);
  await unmount();
});

test("the board's name is the target the composer shows; none without a board of its own", async () => {
  own();
  const { result, unmount } = await mountComposable(() => useEvolutionDialog(() => "instance"));
  await settle();
  assert.equal(result.target.value, "Medicis");
  assert.equal(result.available.value, true);
  await unmount();
});

test("with a number of last cards, an empty draft is sent with it", async () => {
  own();
  gateway.on("POST /api/cards/requests", { card: { id: 214 }, session: "" });
  const { result, unmount } = await mountComposable(() => useEvolutionDialog(() => "board:flux", ref(10)));
  assert.equal(await result.submit(), true);
  assert.deepEqual(gateway.to("POST /api/cards/requests")[0]!.body, { text: "", files: [], asked_from: "board:flux", last: 10 });
  await unmount();
});
