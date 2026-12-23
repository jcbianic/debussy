import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { inLanguage } from "../../../../../test/i18n.ts";
import Table from "./Table.vue";

const card = (id: number, over = {}) => ({ id, title: `Carte ${id}`, state: "build", board: "k7m2qx", board_name: "Flux", created_at: "2026-11-19T10:00:00Z", ...over });

test("the table has an Activité column: the card's activity as its tile says it, a dash for a card with none", async () => {
  const { findAll } = await mount(Table, { cards: [card(1), card(2, { board: "", board_name: "" })], activity: { 1: { word: "awaits" } } });
  const rows = findAll("[data-test=card-row]");
  assert.match(rows[0]!.textContent ?? "", /Verdict attendu/);
  assert.ok(rows[0]!.querySelector("[data-icon=i-lucide-hand]"));
  assert.match(rows[1]!.textContent ?? "", /—/);
  assert.ok(findAll("th").some((h) => h.textContent === "Activité"));
});

test("the table names a card's board and does not show its id", async () => {
  const { find } = await mount(Table, { cards: [card(1)] });
  const text = find("[data-test=card-row]")!.textContent ?? "";
  assert.match(text, /Flux/);
  assert.doesNotMatch(text, /k7m2qx/);
});

test("the table lists the cards given, with no activity to say when none was read", async () => {
  const { findAll } = await mount(Table, { cards: [card(1)] });
  assert.equal(findAll("[data-test=card-row]").length, 1);
});

test("a card out of range says what it does and, beside it, a second badge that names the figure; the others carry none", async () => {
  const { findAll } = await mount(Table, { cards: [card(1), card(2), card(3)], activity: { 1: { word: "awaits" }, 2: { word: "idle" } }, outs: { 1: ["lead"] } });
  const rows = findAll("[data-test=card-row]");
  assert.equal(rows[0]!.querySelector(".card-activity")!.textContent, "Verdict attendu");
  const out = rows[0]!.querySelector("[data-test=card-out]")!;
  assert.equal(out.textContent!.trim(), "Délai hors plage");
  assert.ok(out.querySelector("[data-icon=i-lucide-triangle-alert]"));
  assert.equal(out.getAttribute("title"), "Hors plage : Délai");
  assert.equal(out.getAttribute("aria-label"), "Hors plage : Délai");
  assert.equal(rows[1]!.querySelector("[data-test=card-out]"), null);
  assert.equal(rows[2]!.querySelector("[data-test=card-out]"), null);
});

test("several figures out of range are counted on the badge and named in its title, in English too", async () => {
  const props = { cards: [card(1)], activity: { 1: { word: "idle" } }, outs: { 1: ["lead", "lines"] } };
  const badge = async () => (await mount(Table, props)).find("[data-test=card-out]")!;
  assert.deepEqual([(await badge()).textContent!.trim(), (await badge()).getAttribute("title")], ["2 hors plage", "Hors plage : Délai, Lignes nettes"]);
  await inLanguage("en", async () => assert.deepEqual([(await badge()).textContent!.trim(), (await badge()).getAttribute("title")], ["2 out of range", "Out of range: Lead time, Net lines"]));
});
