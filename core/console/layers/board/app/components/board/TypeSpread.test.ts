import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { boardTypeCells, type BoardStats } from "../../utils/boardStats.ts";
import { tongueOf } from "../../../../../test/i18n.ts";
import TypeSpread from "./TypeSpread.vue";

const figure: BoardStats["by_type"][number]["cost"] = { median: 1.8, low: null, high: 2, n: 0, kind: "target" as const, short: false, need: 8, count: 2, points: [{ card: 3, title: "Carte 3", value: 1.2, side: "below" as const, out: false, latest: false }, { card: 9, title: "Carte 9", value: 2.6, side: "above" as const, out: true, latest: true }] };
const cells = (cost = figure) => boardTypeCells([{ type: "m", label: "Moyenne", cards: 2, cost, lead: { median: null, low: null, high: null, n: 0, kind: "", short: false, need: 8, count: 0, points: [] } }], tongueOf("fr"))[0]!.cells;

test("a cell says its median and its range, and itself in a sentence for a screen reader", async () => {
  const { find } = await mount(TypeSpread, { cell: cells()[0], targetsTo: "/instance/boards/flux#targets" });
  assert.equal(find("[data-test=type-median]")!.textContent, "1,80\u00a0$US");
  assert.equal(find("[data-test=type-range]")!.textContent, "cible ≤ 2,00\u00a0$US");
  assert.equal(find("[role=img]")!.getAttribute("aria-label"), "Moyenne : Coût médian 1,80\u00a0$US, cible ≤ 2,00\u00a0$US, 2 cartes");
});

test("the points are a list a screen reader reads, oldest first, the marked one with its side in words", async () => {
  const { find, findAll } = await mount(TypeSpread, { cell: cells()[0], targetsTo: "/instance/boards/flux#targets" });
  assert.equal(find("[data-test=type-points]")!.getAttribute("aria-label"), "Cartes terminées, de la plus ancienne à la plus récente");
  assert.deepEqual(findAll("[data-test=type-points] li").map((li) => li.textContent), ["Carte 3, 1,20\u00a0$US", "Carte 9, 2,60\u00a0$US, au-dessus"]);
});

test("a point names its card and its value in its bubble, opens its card, and the latest is ringed; the brick's mark is the diamond", async () => {
  const { findAll } = await mount(TypeSpread, { cell: cells()[0], targetsTo: "/instance/boards/flux#targets" });
  const links = findAll("[data-test=type-points] a");
  assert.deepEqual(links.map((a) => a.getAttribute("title")), ["Carte 3 · 1,20\u00a0$US", "Carte 9 · 2,60\u00a0$US"]);
  assert.deepEqual(links.map((a) => a.getAttribute("href") ?? a.getAttribute("to")), ["/cards/3", "/cards/9"]);
  assert.deepEqual(links.map((a) => a.hasAttribute("data-recent")), [false, true]);
  assert.deepEqual(links.map((a) => a.hasAttribute("data-flag")), [false, true]);
});

test("the band and the median's tick are drawn when there is a range; no `data-miss` anywhere", async () => {
  const { find } = await mount(TypeSpread, { cell: cells()[0], targetsTo: "/instance/boards/flux#targets" });
  assert.ok(find("[data-test=type-band]") && find("[data-test=type-tick]"));
  assert.equal(find("[data-miss]"), null);
});

test("a type with no finished card keeps a message, never an empty chart", async () => {
  const { find } = await mount(TypeSpread, { cell: cells()[1], targetsTo: "/instance/boards/flux#targets" });
  assert.equal(find("[data-test=type-none]")!.textContent, "Aucune carte terminée");
  assert.equal(find("[data-test=type-points]"), null);
  assert.equal(find("[data-test=type-median]")!.textContent, "—");
});

const usual = { median: 1.5, low: 1, high: 2, n: 9, kind: "usual" as const, short: false, need: 8, count: 2, points: [{ card: 3, title: "Carte 3", value: 1.2, side: "" as const, out: false, latest: false }, { card: 9, title: "Carte 9", value: 9, side: "above" as const, out: true, latest: true }] };

test("a learned range is told as the usual range, with its band, and the point beyond it keeps its side", async () => {
  const { find, findAll } = await mount(TypeSpread, { cell: cells(usual)[0], targetsTo: "/instance/boards/flux#targets" });
  assert.equal(find("[data-test=type-range]")!.textContent, "plage habituelle 1,00\u00a0$US – 2,00\u00a0$US");
  assert.ok(find("[data-test=type-band]"));
  assert.deepEqual(findAll("[data-test=type-points] li").map((li) => li.textContent), ["Carte 3, 1,20\u00a0$US", "Carte 9, 9,00\u00a0$US, au-dessus"]);
});

test("a range not learned yet says how much history it has, and draws no band", async () => {
  const short = { ...usual, low: null, high: null, n: 5, short: true, count: 1, points: [{ card: 3, title: "Carte 3", value: 1.2, side: "" as const, out: false, latest: true }] };
  const { find } = await mount(TypeSpread, { cell: cells(short)[0], targetsTo: "/instance/boards/flux#targets" });
  assert.equal(find("[data-test=type-range]")!.textContent, "histoire insuffisante (5/8)");
  assert.equal(find("[data-test=type-band]"), null);
  assert.ok(find("[data-test=type-median]"));
});

test("the marks keep their own size wherever the cells are drawn: no rule sizes every `li` under `.board-types` (it stretched the points to 200 px)", async () => {
  const { readFileSync } = await import("node:fs");
  const css = readFileSync(new URL("../../../../../app/assets/css/components/board.css", import.meta.url), "utf8");
  const sizing = css.split("\n").filter((l) => /\.board-types\s+li\b/.test(l) && /(min-)?width|height/.test(l));
  assert.deepEqual(sizing, []);
  assert.match(css, /\.type-spread__track li \{[^}]*width: 10px; height: 10px/);
});
