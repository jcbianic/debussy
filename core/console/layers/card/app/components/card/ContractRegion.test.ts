// The contract's region on the fake gateway: it reads the card by the key the page reads (card-<n>), draws the matrix of the contract the card carries, and nothing without one.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach, tick } from "../../../../../test/composable.ts";
import ContractRegion from "./ContractRegion.vue";
import { useCard } from "../../composables/useCard.ts";
import { mountComposable } from "../../../../../test/composable.ts";
import { ref } from "vue";

startEach(import.meta.url);

const GRID = { type: "framing", criteria: 2, promised: 3, rows: [
  { id: "C1", text: "Un", cells: [{ proof: "test", state: "promised" }, { proof: "capture", state: "promised" }] },
  { id: "C2", text: "Deux", cells: [{ proof: "structure", state: "promised" }] },
] };

test("with a contract the matrix is drawn, a row per criterion", async () => {
  gateway.on("GET /api/cards/7", { card: { id: 7 }, contract: GRID });
  const { findAll, unmount } = await mount(ContractRegion, { card: "7" });
  await settle();
  assert.deepEqual(findAll("[data-test=card-contract-row]").map((r) => r.getAttribute("data-criterion")), ["C1", "C2"]);
  unmount();
});

test("without a contract nothing is drawn", async () => {
  gateway.on("GET /api/cards/7", { card: { id: 7 }, contract: null });
  const { find, unmount } = await mount(ContractRegion, { card: "7" });
  await settle();
  assert.equal(find("[data-test=card-contract]"), null);
  unmount();
});

test("the page and the region read the same key and share its timer: a period brings one read of card-<n>, not two", async () => {
  gateway.on("GET /api/cards/7", { card: { id: 7 }, contract: GRID });
  const page = await mountComposable(() => useCard(ref("7")));
  const { findAll, unmount } = await mount(ContractRegion, { card: "7" });
  await settle();
  assert.equal(findAll("[data-test=card-contract-row]").length, 2);
  assert.equal(gateway.calls.filter((c) => c.path.startsWith("/api/cards") && c.path !== "/api/cards/7").length, 0, "nothing but the card's read");
  const before = gateway.to("GET /api/cards/7").length;
  await tick(2000);
  assert.equal(gateway.to("GET /api/cards/7").length, before + 1);
  unmount();
  await page.unmount();
});
