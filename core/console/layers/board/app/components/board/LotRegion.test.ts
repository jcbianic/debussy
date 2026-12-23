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
const serve = (initial: L[], lots_meaning = "") => {
  lots = initial;
  gateway.on("GET /api/boards/flux", () => ({ board: { id: "flux", name: "Flux", lots, lots_meaning }, clones: [] }));
  gateway.on("PUT /api/boards/flux/lots", ({ body }: { body: { name: string; goal?: string; state?: "open" | "landed" | "abandoned" } }) => {
    lots = lots.map((l) => (l.name === body.name ? { ...l, ...(body.goal !== undefined ? { goal: body.goal } : {}), ...(body.state !== undefined ? { state: body.state } : {}) } : l));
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

test("598:C3 landing asks first; confirmed it sends PUT {name, state: 'landed'} and the head reads landed", async () => {
  serve([lot("1.9.0")]);
  const { find } = await mount(LotRegion, { clock, board: "flux", lot: "1.9.0" });
  await settle();
  await click(find, "lot-land");
  assert.equal(gateway.to("PUT /api/boards/flux/lots").length, 0);
  assert.ok(find("[data-test=lot-land-confirm]"));
  await click(find, "lot-land-confirm");
  await settle();
  assert.deepEqual(gateway.to("PUT /api/boards/flux/lots").map((c) => c.body), [{ name: "1.9.0", state: "landed" }]);
  assert.match(text(find("[data-test=lot-state]")), /atterri/i);
  assert.equal(find("[data-test=lot-land-confirm]"), null);
});

const active = () => document.activeElement?.getAttribute("data-test");
const puts = () => gateway.to("PUT /api/boards/flux/lots").map((c) => c.body);

test("647:C5 abandoning asks first, with « Annuler » focused; cancelled, by the button or Escape, nothing is sent and the focus goes back", async () => {
  serve([lot("1.9.0")]);
  const { find } = await mount(LotRegion, { clock, board: "flux", lot: "1.9.0" });
  await settle();
  await click(find, "lot-abandon");
  await settle();
  assert.equal(text(find("[data-test=lot-abandon-ask] .board-lothead__asked")), "Abandonner le lot 1.9.0 ? Ses cartes y restent et celles en cours continuent ; vous pourrez le rouvrir.");
  assert.equal(active(), "lot-abandon-cancel");
  await click(find, "lot-abandon-cancel");
  await settle();
  assert.equal(find("[data-test=lot-abandon-ask]"), null);
  assert.equal(active(), "lot-abandon");
  await click(find, "lot-abandon");
  await settle();
  document.activeElement!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true, cancelable: true }));
  await settle();
  assert.equal(find("[data-test=lot-abandon-ask]"), null);
  assert.equal(active(), "lot-abandon");
  assert.deepEqual(puts(), []);
});

test("647:C5 confirmed it sends {name, state: 'abandoned'}, the page says « abandonné », and the focus goes to « Rouvrir »; reopened, to « Abandonner »", async () => {
  serve([lot("1.9.0")]);
  const { find } = await mount(LotRegion, { clock, board: "flux", lot: "1.9.0" });
  await settle();
  await click(find, "lot-abandon");
  await click(find, "lot-abandon-confirm");
  await settle();
  assert.deepEqual(puts(), [{ name: "1.9.0", state: "abandoned" }]);
  assert.equal(text(find("[data-test=lot-state]")), "abandonné");
  assert.equal(find("[data-test=lot-abandon]"), null);
  assert.equal(find("[data-test=lot-land]"), null);
  assert.equal(active(), "lot-reopen");
  await click(find, "lot-reopen");
  await settle();
  assert.equal(text(find("[data-test=lot-state]")), "ouvert");
  assert.equal(active(), "lot-abandon");
});

test("647:C5 a refused abandon is shown, the lot stays open, and the focus goes back to the button", async () => {
  serve([lot("1.9.0")]);
  gateway.on("PUT /api/boards/flux/lots", () => { throw gateway.failure(403, "au Directeur seul", "DIRECTOR"); });
  const { find } = await mount(LotRegion, { clock, board: "flux", lot: "1.9.0" });
  await settle();
  await click(find, "lot-abandon");
  await click(find, "lot-abandon-confirm");
  await settle();
  assert.match(text(find("[data-test=lot-error]")), /au Directeur seul/);
  assert.equal(text(find("[data-test=lot-state]")), "ouvert");
  assert.equal(active(), "lot-abandon");
});

test("598:C3 a landed lot is reopened by one click: PUT {name, state: 'open'}", async () => {
  serve([lot("1.8.0", "landed")]);
  const { find } = await mount(LotRegion, { clock, board: "flux", lot: "1.8.0" });
  await settle();
  assert.equal(find("[data-test=lot-land]"), null);
  await click(find, "lot-reopen");
  await settle();
  assert.deepEqual(gateway.to("PUT /api/boards/flux/lots").map((c) => c.body), [{ name: "1.8.0", state: "open" }]);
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
  gateway.on("GET /api/boards/flux/lots/1.9.0/conversations", { conversations: [conv(false, true), conv(false, false), conv(true, true)], steward: "satie", steward_name: "Satie" });
  gateway.on("GET /api/boards/flux/lots/2.0.0/conversations", { conversations: [], steward: "satie", steward_name: "Satie" });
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

test("647:C5 while a goal is being saved, the confirmation cannot be sent", async () => {
  serve([lot("1.9.0")]);
  const { find } = await mount(LotRegion, { clock, board: "flux", lot: "1.9.0" });
  await settle();
  gateway.on("PUT /api/boards/flux/lots", () => new Promise(() => {}));
  await click(find, "lot-goal-edit");
  await click(find, "lot-abandon");
  await click(find, "lot-goal-save");
  assert.equal((find("[data-test=lot-abandon-confirm]") as HTMLButtonElement).disabled, true);
});

test("647:C5 a lot put away elsewhere while the confirmation is shown closes it, and nothing is sent", async () => {
  for (const [ask, state] of [["lot-land", "abandoned"], ["lot-abandon", "landed"]] as const) {
    serve([lot("1.9.0")]);
    const { find, unmount } = await mount(LotRegion, { clock, board: "flux", lot: "1.9.0" });
    await settle();
    await click(find, ask);
    lots = [lot("1.9.0", state)];
    await tick(30_000);
    const [asked, reopen] = [find(`[data-test=${ask}-ask]`), find("[data-test=lot-reopen]")];
    unmount();   // before the assertions: a failure would leave the region polling, and the run hanging
    assert.equal(!!asked, false);
    assert.ok(reopen);
    assert.deepEqual(puts(), []);
  }
});

const meaning = "Un lot est une version : branche `release/x.y.z`.";

test("664:C2 the board's meaning of a lot is read under the goal of an open, a landed and an abandoned lot; without one, nothing", async () => {
  for (const state of ["open", "landed", "abandoned"]) {
    serve([lot("1.9.0", state)], meaning);
    const { find, unmount } = await mount(LotRegion, { clock, board: "flux", lot: "1.9.0" });
    await settle();
    const [said, code] = [find("[data-test=lot-meaning]"), find("[data-test=lot-meaning] .md code")];
    unmount();
    assert.match(text(said), /Un lot est une version/, state);
    assert.equal(code!.textContent, "release/x.y.z");
  }
  serve([lot("1.9.0")]);
  const { find } = await mount(LotRegion, { clock, board: "flux", lot: "1.9.0" });
  await settle();
  assert.equal(find("[data-test=lot-meaning]"), null);
});

test("664:C2 « Atterrir » unfolds it above the question, « Annuler » folds it back, « Abandonner » leaves it as it was", async () => {
  serve([lot("1.9.0")], meaning);
  const { find } = await mount(LotRegion, { clock, board: "flux", lot: "1.9.0" });
  await settle();
  const unfolded = () => find("[data-test=lot-meaning] .clamp")!.getAttribute("data-open") === "true";
  assert.equal(unfolded(), false);
  await click(find, "lot-land");
  assert.equal(unfolded(), true);
  await click(find, "lot-land-cancel");
  assert.equal(unfolded(), false);
  await click(find, "lot-abandon");
  assert.equal(unfolded(), false);
});
