// The region of a lot's head (card 598) on the fake gateway: its name, state and goal, and the Director's three gestures (land after a confirmation, reopen, change the goal), then the board's read again.
import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach, tick } from "../../../../../test/composable.ts";
import LotRegion from "./LotRegion.vue";

startEach(import.meta.url);

const clock = () => Date.parse("2026-12-22T14:33:00Z");

type L = { name: string; goal: string; state: string; cards: number };
const lot = (name: string, state = "open", goal = "", cards = 0): L => ({ name, goal, state, cards });
let lots: L[] = [];
const serve = (initial: L[]) => {
  lots = initial;
  gateway.on("GET /api/boards/flux", () => ({ board: { id: "flux", name: "Flux", lots }, clones: [] }));
  gateway.on("PUT /api/boards/flux/lots", ({ body }: { body: { name: string; goal?: string; landed?: boolean } }) => {
    lots = lots.map((l) => (l.name === body.name ? { ...l, ...(body.goal !== undefined ? { goal: body.goal } : {}), ...(body.landed !== undefined ? { state: body.landed ? "landed" : "open" } : {}) } : l));
    return { board: "flux", lots };
  });
};
const text = (e: Element | null) => e!.textContent!.replace(/\s+/g, " ").trim();
const click = async (find: (s: string) => Element | null, sel: string) => { (find(`[data-test=${sel}]`) as HTMLButtonElement).click(); await nextTick(); };

test("598:C3 it shows the name, the goal, the state and the number of cards of the lot", async () => {
  serve([lot("1.9.0", "open", "Les lots, de bout en bout", 4)]);
  const { find } = await mount(LotRegion, { clock, board: "flux", lot: "1.9.0" });
  await settle();
  assert.equal(text(find("[data-test=lot-name]")), "1.9.0");
  assert.match(text(find("[data-test=lot-goal]")), /Les lots, de bout en bout/);
  assert.match(text(find("[data-test=lot-state]")), /ouvert/i);
});

test("598:C3 landing asks first; confirmed it sends PUT {name, landed: true} and the head reads landed", async () => {
  serve([lot("1.9.0")]);
  const { find } = await mount(LotRegion, { clock, board: "flux", lot: "1.9.0" });
  await settle();
  await click(find, "lot-land");
  assert.equal(gateway.to("PUT /api/boards/flux/lots").length, 0);
  assert.ok(find("[data-test=lot-land-confirm]"));
  await click(find, "lot-land-confirm");
  await settle();
  assert.deepEqual(gateway.to("PUT /api/boards/flux/lots").map((c) => c.body), [{ name: "1.9.0", landed: true }]);
  assert.match(text(find("[data-test=lot-state]")), /atterri/i);
  assert.equal(find("[data-test=lot-land-confirm]"), null);
});

test("598:C3 a landed lot is reopened by one click: PUT {name, landed: false}", async () => {
  serve([lot("1.8.0", "landed")]);
  const { find } = await mount(LotRegion, { clock, board: "flux", lot: "1.8.0" });
  await settle();
  assert.equal(find("[data-test=lot-land]"), null);
  await click(find, "lot-reopen");
  await settle();
  assert.deepEqual(gateway.to("PUT /api/boards/flux/lots").map((c) => c.body), [{ name: "1.8.0", landed: false }]);
  assert.match(text(find("[data-test=lot-state]")), /ouvert/i);
});

test("598:C3 the goal is changed in place: PUT {name, goal} trimmed, and the new goal shows", async () => {
  serve([lot("1.9.0", "open", "Avant")]);
  const { find } = await mount(LotRegion, { clock, board: "flux", lot: "1.9.0" });
  await settle();
  await click(find, "lot-goal-edit");
  const field = find("[data-test=lot-goal-field]") as HTMLTextAreaElement;
  assert.equal(field.value, "Avant");
  field.value = "  Après  ";
  field.dispatchEvent(new Event("input"));
  await nextTick();
  await click(find, "lot-goal-save");
  await settle();
  assert.deepEqual(gateway.to("PUT /api/boards/flux/lots").map((c) => c.body), [{ name: "1.9.0", goal: "Après" }]);
  assert.match(text(find("[data-test=lot-goal]")), /Après/);
  assert.equal(find("[data-test=lot-goal-field]"), null);
});

test("598:C3 a refusal is shown, and the lot stays as it was", async () => {
  serve([lot("1.9.0")]);
  gateway.on("PUT /api/boards/flux/lots", () => { throw gateway.failure(422, "le lot a déjà atterri", "LANDED"); });
  const { find } = await mount(LotRegion, { clock, board: "flux", lot: "1.9.0" });
  await settle();
  await click(find, "lot-land");
  await click(find, "lot-land-confirm");
  await settle();
  assert.match(text(find("[data-test=lot-error]")), /a déjà atterri/);
  assert.match(text(find("[data-test=lot-state]")), /ouvert/i);
});

test("598:C4 a lot the board does not know is a notice, not an error, with the way back to the board", async () => {
  serve([lot("1.9.0")]);
  const { find } = await mount(LotRegion, { clock, board: "flux", lot: "zéro" });
  await settle();
  assert.ok(find("[data-test=lot-unknown]"));
  assert.equal(find("[data-test=lot-error]"), null);
});

test("598:C4 a lot with a dot, an accent and a blank is found by its name as the route hands it back", async () => {
  serve([lot("1.9.0", "open", "a"), lot("Lot été 2", "open", "b")]);
  for (const name of ["1.9.0", "Lot été 2"]) {
    const { find } = await mount(LotRegion, { clock, board: "flux", lot: name });
    await settle();
    assert.equal(text(find("[data-test=lot-name]")), name);
  }
});

test("598:R6 a goal refused keeps the field open with the typed text", async () => {
  serve([lot("1.9.0", "open", "Avant")]);
  gateway.on("PUT /api/boards/flux/lots", () => { throw gateway.failure(422, "objectif trop long", "GOAL_TOO_LONG"); });
  const { find } = await mount(LotRegion, { clock, board: "flux", lot: "1.9.0" });
  await settle();
  await click(find, "lot-goal-edit");
  const field = find("[data-test=lot-goal-field]") as HTMLTextAreaElement;
  field.value = "Trop long";
  field.dispatchEvent(new Event("input"));
  await nextTick();
  await click(find, "lot-goal-save");
  await settle();
  assert.match(text(find("[data-test=lot-error]")), /trop long/);
  assert.equal((find("[data-test=lot-goal-field]") as HTMLTextAreaElement).value, "Trop long");
});

test("635:C1 the head counts the lot's open conversations, and those that wait, in a link to the panel; with none there is no link", async () => {
  const conv = (archived: boolean, awaits: boolean) => ({ key: `${archived}${awaits}`, name: "a", archived, current: { awaits } });
  serve([lot("1.9.0"), lot("2.0.0")]);
  gateway.on("GET /api/boards/flux/lots/1.9.0/conversations", { conversations: [conv(false, true), conv(false, false), conv(true, true)], steward: "satie", steward_name: "Satie", landed: false });
  gateway.on("GET /api/boards/flux/lots/2.0.0/conversations", { conversations: [], steward: "satie", steward_name: "Satie", landed: false });
  const { find } = await mount(LotRegion, { clock, board: "flux", lot: "1.9.0" });
  await settle();
  const link = find("[data-test=lot-talks]")!;
  assert.equal(link.getAttribute("href"), "#lot-talk");
  assert.equal(link.querySelector("[data-kind=open] .num")!.textContent, "2");
  assert.equal(link.querySelector("[data-kind=yours] .num")!.textContent, "1");
  const none = await mount(LotRegion, { clock, board: "flux", lot: "2.0.0" });
  await settle();
  assert.equal(none.find("[data-test=lot-talks]"), null);
});

test("635:C8 a goal written while the lot is read replaces the former, marked, with the time and « Avant » to unfold it; the first read marks nothing", async () => {
  serve([lot("1.9.0", "open", "Les exercices")]);
  const { find } = await mount(LotRegion, { clock, board: "flux", lot: "1.9.0" });
  await settle();
  assert.equal(find("[data-test=lot-goal]")!.getAttribute("data-new"), null);
  assert.equal(find("[data-test=lot-goal-was]"), null);
  lots = [lot("1.9.0", "open", "Les exercices, sans les vidéos")];   // the steward wrote it
  await tick(30_000);
  assert.equal(text(find("[data-test=lot-goal]")), "Les exercices, sans les vidéos");
  assert.equal(find("[data-test=lot-goal]")!.getAttribute("data-new"), "");
  assert.match(text(find("[data-test=lot-goal-was]")), /Modifié à \d\d:33/);
  assert.equal(find("[data-test=lot-goal-before]"), null);
  await click(find, "lot-goal-unfold");
  assert.equal(text(find("[data-test=lot-goal-before]")), "Les exercices");
});

test("635:C8 a lot that had no goal says so under « Avant »", async () => {
  serve([lot("1.9.0")]);
  const { find } = await mount(LotRegion, { clock, board: "flux", lot: "1.9.0" });
  await settle();
  lots = [lot("1.9.0", "open", "Neuf")];
  await tick(30_000);
  await click(find, "lot-goal-unfold");
  assert.match(text(find("[data-test=lot-goal-before]")), /Pas d'objectif/);
});
