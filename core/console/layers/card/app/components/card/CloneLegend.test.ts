import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { CLONE_LEGEND } from "../../utils/cardClone.ts";
import CloneLegend from "./CloneLegend.vue";

test("the legend is folded, and says each mark of the graph and each indicator of a leaf", async () => {
  const { find, findAll } = await mount(CloneLegend);
  assert.equal(find("details")!.hasAttribute("open"), false);
  assert.match(find("summary")!.textContent!, /Légende/);
  assert.equal(findAll("[data-test=legend-graph] li").length, CLONE_LEGEND.graph.length);
  assert.equal(findAll("[data-test=legend-marks] li").length, CLONE_LEGEND.marks.length + 1, "and the house of the root's branch");
  assert.match(find("[data-test=legend-graph]")!.textContent!, /À gauche, en travail/);
  assert.match(find("[data-test=legend-marks]")!.textContent!, /↑.*commits en avance sur le tronc/s);
});

test("a mark of the graph is drawn by its swatch's class, never by a colour of its own", async () => {
  const { find } = await mount(CloneLegend);
  assert.ok(find("[data-test=legend-graph] .clone-swatch--delay"));
  assert.doesNotMatch(find("details")!.outerHTML, /\sstyle=|\sstroke=|\sfill=/);
});

test("472:C6 the legend gives the four icons of the off-circuit group", async () => {
  const { find, findAll } = await mount(CloneLegend);
  assert.equal(findAll("[data-test=legend-off] li").length, 4);
  assert.match(find("[data-test=legend-off]")!.textContent!, /hors circuit.*carte.*pousser.*brouillon/is);
});
