import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, ledOnceGone, mountComposable, nuxt, startEach } from "../../../../test/composable.ts";
import { useInstanceSetup } from "./useInstanceSetup.ts";

startEach(import.meta.url);

const steps = ["product", "library", "steward", "proposal", "board", "agents", "card"].map((id, i) => ({ id, done: i < 3, detail: id === "product" ? "acme/app" : "", session: "" }));
const setup = { steps, next: "proposal", open: true, count: 3 };

test("421:C4 the setup is read when the page opens; bare, there is none", async () => {
  gateway.on("GET /api/instance/setup", setup);
  const first = await mountComposable(() => useInstanceSetup());
  assert.deepEqual(first.result.setup.value, setup);
  assert.equal(gateway.to("GET /api/instance/setup").length, 1);
  await first.unmount();
  gateway.on("GET /api/instance/setup", () => { throw gateway.failure(404, "Debussy tourne nu"); });
  const bare = await mountComposable(() => useInstanceSetup());
  assert.equal(bare.result.setup.value, null);
  await bare.unmount();
});

test("421:C4 opening the composer prepares a request that names the Product, and sends nothing", async () => {
  gateway.on("GET /api/instance/setup", setup);
  const { result, unmount } = await mountComposable(() => useInstanceSetup());
  assert.equal(result.composing.value, false);
  result.open();
  assert.deepEqual([result.composing.value, result.draft.value], [true, "Analyse le dépôt acme/app et propose-moi un board et une équipe adaptés."]);
  assert.equal(gateway.to("POST /api/instance/setup/sessions").length, 0, "nothing is launched by opening");
  result.close();
  assert.equal(result.composing.value, false);
  await unmount();
});

test("421:C4 sending asks the proposal, reads the setup again and opens the subject's page", async () => {
  gateway.on("GET /api/instance/setup", setup);
  gateway.on("POST /api/instance/setup/sessions", { session: "s 9" });
  const { result, unmount } = await mountComposable(() => useInstanceSetup());
  result.open();
  result.draft.value += " Je travaille seul.";
  assert.equal(await result.ask(), true);
  assert.deepEqual(gateway.to("POST /api/instance/setup/sessions")[0]!.body, { text: "Analyse le dépôt acme/app et propose-moi un board et une équipe adaptés. Je travaille seul." });
  assert.equal(gateway.to("GET /api/instance/setup").length, 2);
  assert.deepEqual(nuxt.navigations, ["/observability/sessions/s%209"]);
  assert.deepEqual([result.composing.value, result.draft.value], [false, ""]);
  await unmount();
});

test("who left while the proposal was asked stays where they went", async () => {
  gateway.on("GET /api/instance/setup", setup);
  const { result, unmount } = await mountComposable(() => useInstanceSetup());
  assert.deepEqual(await ledOnceGone("POST /api/instance/setup/sessions", { session: "s 9" }, result.ask), []);
  await unmount();
});

test("421:C4 a refusal is said and keeps the composer and the text", async () => {
  gateway.on("GET /api/instance/setup", setup);
  gateway.on("POST /api/instance/setup/sessions", () => { throw gateway.failure(404, "Debussy tourne nu"); });
  const { result, unmount } = await mountComposable(() => useInstanceSetup());
  result.open();
  assert.equal(await result.ask(), false);
  assert.equal(result.askFailure.value, "Debussy tourne nu");
  assert.equal(result.composing.value, true);
  assert.deepEqual(nuxt.navigations, []);
  await unmount();
});
