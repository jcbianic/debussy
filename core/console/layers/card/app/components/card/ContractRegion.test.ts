import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { inLanguage } from "../../../../../test/i18n.ts";
import { gateway, mountComposable, settle, startEach, tick } from "../../../../../test/composable.ts";
import ContractRegion from "./ContractRegion.vue";
import { useCard } from "../../composables/useCard.ts";
import { ref } from "vue";

startEach(import.meta.url);

const S = { found: [], missing: [], why: "", tests: [], shots: [] };
const GRID = { type: "framing", criteria: 2, promised: 3, tickets: 0, promise: null, commit: "", off: [], outside: [], tally: {}, judged: false, rows: [
  { id: "C1", text: "Un", cells: [{ proof: "test", state: "promised", ...S }, { proof: "capture", state: "promised", ...S }], tickets: [], findings: [], state: "promised" },
  { id: "C2", text: "Deux", cells: [{ proof: "structure", state: "promised", ...S }], tickets: [], findings: [], state: "promised" },
] };

test("with a contract the matrix is drawn, a row per criterion", async () => {
  gateway.on("GET /api/cards/7", { card: { id: 7 }, contract: GRID });
  const { findAll, unmount } = await mount(ContractRegion, { card: "7" });
  await settle();
  assert.deepEqual(findAll("[data-test=card-contract-row]").map((r) => r.getAttribute("data-criterion")), ["C1", "C2"]);
  unmount();
});

test("without a contract the view says that the framing declares no criteria, in both languages, and nothing before the read (UX 52)", async () => {
  gateway.on("GET /api/cards/7", { card: { id: 7 }, contract: null });
  const said = async () => {
    const { find, unmount } = await mount(ContractRegion, { card: "7" });
    await settle();
    assert.equal(find("[data-test=card-contract]"), null);
    const text = find("[data-test=card-no-contract]")?.textContent!.trim();
    unmount();
    return text;
  };
  assert.equal(await said(), "Le cadrage de cette carte ne déclare pas de critères.");
  await inLanguage("en", async () => { assert.equal(await said(), "This card's framing declares no criteria."); });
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

test("a plan on the card's read gives the Ticket column and the size of the promise, drawn as the view says, nothing computed", async () => {
  const planned = { ...GRID, tickets: 2, promise: { bricks: 3, edges: 0, interfaces: 0 }, rows: GRID.rows.map((r, i) => ({ ...r, tickets: i === 0 ? ["T1"] : ["T1", "T2"] })) };
  gateway.on("GET /api/cards/7", { card: { id: 7 }, contract: planned });
  const { findAll, find, unmount } = await mount(ContractRegion, { card: "7" });
  await settle();
  assert.deepEqual(findAll("[data-test=card-contract-tickets]").map((c) => c.textContent?.trim()), ["T1", "T1, T2"]);
  assert.match(find("[data-test=card-contract-promise]")!.textContent ?? "", /2 tickets · promesse : 3 briques, 0 arête, 0 interface/);
  unmount();
});
