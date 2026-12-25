import { test } from "node:test";
import assert from "node:assert/strict";
import { inLanguage } from "../../../../../../../core/console/test/i18n.ts";
import { mount } from "../../../../../../../core/console/test/mount.ts";
import Bars from "./Bars.vue";
import Depth from "./Depth.vue";
import Days from "./Days.vue";
import Section from "./Section.vue";
import Split from "./Split.vue";

const rows = [
  { key: "a", name: "cards-id", label: "2 min · 3 visites", parts: [{ share: 1, fill: "solid" as const }], depth: 9 },
  { key: "b", name: "index", label: "1 min · 1 visite", parts: [{ share: 0.5, fill: "solid" as const }, { share: 0.25, fill: "hatch" as const }], depth: null },
];

test("a list: each row says its name and its figure in text, and its bars are decorative", async () => {
  const { find, findAll } = await mount(Bars, { rows });
  assert.equal(find("[data-test=usage-bars]")!.tagName, "UL");
  const [first] = findAll("[data-test=usage-row]");
  assert.equal(first!.tagName, "LI");
  assert.match(first!.textContent!, /cards-id/);
  assert.match(first!.textContent!, /2 min · 3 visites/);
  assert.equal(first!.querySelector(".usage-bars__track")!.getAttribute("aria-hidden"), "true");
});

test("a part's share is the width the CSS draws, and a split row has a part each", async () => {
  const { findAll } = await mount(Bars, { rows });
  const parts = findAll(".usage-bars__part") as HTMLElement[];
  assert.deepEqual(parts.map((p) => p.style.getPropertyValue("--sk-share")), ["1", "0.5", "0.25"]);
  assert.deepEqual(parts.map((p) => p.dataset.fill), ["solid", "solid", "hatch"]);
});

test("a hatched part says so in data-fill, and the row's text carries the exact figure beside the bar", async () => {
  const { find, findAll } = await mount(Bars, { rows: [rows[1]] });
  assert.equal(findAll(".usage-bars__part[data-fill=hatch]").length, 1);
  assert.match(find("[data-test=usage-row]")!.textContent!, /1 min · 1 visite/);
  assert.equal(find(".usage-bars__track")!.getAttribute("aria-hidden"), "true");
  assert.equal(find("[data-tone]"), null, "no part carries a tone");
});

test("a block never seen is a row with no part, its track dashed and its word said", async () => {
  const { find, findAll } = await mount(Bars, { rows: [{ key: "rail", name: "rail", label: "", parts: [], unseen: true }] });
  assert.equal(findAll(".usage-bars__part").length, 0);
  assert.equal(find("[data-test=usage-row]")!.getAttribute("data-unseen"), "true");
  assert.match(find("[data-test=usage-row]")!.textContent!, /rail.*jamais vu/);
});

test("a row's more is written under it", async () => {
  const { find } = await mount(Bars, { rows: [{ ...rows[0]!, more: "3 min actif · 1 reformulation" }] });
  assert.match(find(".usage-bars__more")!.textContent!, /3 min actif/);
});

test("inline, it is spans, for a row inside a button", async () => {
  const { find } = await mount(Bars, { rows: [rows[0]], inline: true });
  assert.equal(find("[data-test=usage-bars]")!.tagName, "SPAN");
  assert.equal(find("[data-test=usage-row]")!.tagName, "SPAN");
});

test("a row with a depth draws the gauge, a row without draws none", async () => {
  const { findAll } = await mount(Bars, { rows: [{ ...rows[0]! }, { ...rows[1]!, depth: undefined }] });
  assert.equal(findAll("[data-test=usage-depth]").length, 1);
});

test("the gauge draws a page read down to the median, and says it to a screen reader", async () => {
  const { find } = await mount(Depth, { depth: 9 });
  assert.equal(find("[data-test=usage-depth] svg")!.getAttribute("aria-hidden"), "true");
  assert.equal(find(".usage-depth__read")!.getAttribute("height"), "10.80");
  assert.equal(find("[data-test=usage-depth]")!.getAttribute("aria-label"), "Profondeur médiane 9 sur 10");
  assert.match(find(".usage-depth__value")!.textContent!, /9\/10/);
});

test("with no depth the page is drawn empty and the gauge says a dash", async () => {
  const { find } = await mount(Depth, { depth: null });
  assert.equal(find(".usage-depth__read"), null);
  assert.equal(find("[data-test=usage-depth]")!.getAttribute("data-none"), "true");
  assert.match(find(".usage-depth__value")!.textContent!, /—/);
});

const split = { key: "Largeur", name: "Largeur", label: "wide 3 · narrow 1", parts: [
  { share: 0.75, fill: "solid" as const, step: 1 as const, name: "wide", n: 3 }, { share: 0.25, fill: "solid" as const, step: 2 as const, name: "narrow", n: 1 }] };

test("a context bar names each part with its count in a legend, and says the whole to a screen reader", async () => {
  const { find, findAll } = await mount(Split, { row: split });
  assert.equal(find("[role=img]")!.getAttribute("aria-label"), "Largeur : wide 3, narrow 1");
  assert.deepEqual(findAll(".usage-split__part").map((p) => (p as HTMLElement).dataset.step), ["1", "2"]);
  assert.deepEqual(findAll(".usage-split__legend li").map((l) => [l.querySelector(".usage-split__word")!.textContent, l.querySelector("b")!.textContent]), [["wide", "3"], ["narrow", "1"]]);
});

const by_day = [{ day: "2026-11-01", events: 0, active_ms: 0 }, { day: "2026-11-02", events: 4, active_ms: 600_000 }, { day: "2026-11-03", events: 2, active_ms: 300_000 }];

test("the days are columns on the scale of the greatest; a day with no activity keeps its base line; a day before the trace is hatched and says so", async () => {
  const { find, findAll } = await mount(Days, { days: by_day, since: "2026-11-02", from: "1 nov.", to: "3 nov. (UTC)", label: "Temps actif par jour" });
  const cols = findAll("[data-test=usage-day]") as HTMLElement[];
  assert.deepEqual(cols.map((c) => c.dataset.kind), ["before", "full", "col"]);
  assert.equal(cols[1]!.style.getPropertyValue("--sk-bar"), "1");
  assert.equal(cols[2]!.style.getPropertyValue("--sk-bar"), "0.5");
  assert.match(cols[0]!.getAttribute("title")!, /pas encore de trace/);
  assert.equal(find("[role=img]")!.getAttribute("aria-label"), "Temps actif par jour");
  assert.equal(find(".usage-days__top")!.textContent!.trim(), "10 min", "the greatest day is written over its column");
  assert.match(find(".usage-days__axis")!.textContent!, /1 nov\..*3 nov\. \(UTC\)/);
  assert.equal(findAll(".usage-days__sr li").length, 3, "a list for a screen reader doubles the drawing");
});

test("a day with no activity inside the trace is a base line, not a column", async () => {
  const { findAll } = await mount(Days, { days: by_day, since: "2026-11-01", from: "a", to: "b", label: "l" });
  assert.deepEqual((findAll("[data-test=usage-day]") as HTMLElement[]).map((c) => c.dataset.kind), ["zero", "full", "col"]);
});

test("a day is said by its UTC date, wherever its reader is, and in the language they turn to", async (t) => {
  const { TZ } = process.env;
  t.after(() => { if (TZ) process.env.TZ = TZ; else delete process.env.TZ; });
  process.env.TZ = "America/New_York";   // where midnight UTC is still the day before
  const { findAll, set } = await mount(Days, { days: by_day, since: null, from: "a", to: "b", label: "l" });
  const said = () => [findAll("[data-test=usage-day]")[1]!.getAttribute("title")!, findAll(".usage-days__sr li")[1]!.textContent!];
  for (const day of said()) assert.match(day, /^lundi 2 novembre /);
  await inLanguage("en", async () => { await set({ label: "m" }); for (const day of said()) assert.match(day, /^Monday, November 2 /); });
});

test("a section has its title, its figure beside it, its drawing and its legend", async () => {
  const { find } = await mount(Section, { title: "Pages" }, { figure: () => "6 visites", default: () => "dessin", legend: () => "légende" });
  assert.equal(find("h2")!.textContent, "Pages");
  assert.match(find(".usage-sec__fig")!.textContent!, /6 visites/);
  assert.match(find(".usage-legend")!.textContent!, /légende/);
});

test("a section with no legend draws none", async () => {
  const { find } = await mount(Section, { title: "Pages" }, { default: () => "dessin" });
  assert.equal(find(".usage-legend"), null);
});
