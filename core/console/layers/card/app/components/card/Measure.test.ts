import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { CardMeasured, CardMeasureRow } from "../../utils/cardRail.ts";
import Measure from "./Measure.vue";

const metrics = ["lines", "concentration", "hotspots", "coverage", "tests", "complexity", "debts", "structure"] as const;
const rows = metrics.map((metric): CardMeasureRow => (metric === "lines"
  ? { metric, card: [{ name: "source_added", value: 37 }], repo: [{ name: "source", value: 124 }], files: [] }
  : metric === "tests" ? { metric, card: null, repo: [{ name: "total", value: 10 }], files: [] } : { metric, card: null, repo: null, files: [] }));
const measured = (more: Partial<CardMeasured> = {}): CardMeasured => ({ commit: "97e8d67", at: "2026-11-30T14:29:00Z", dirty: false, based: true, report: "given", ...more });

test("a measure taken on a committed tree is a green suite on its commit, with the readings it gives and the others named in one line", async () => {
  const { find } = await mount(Measure, { measured: measured(), rows });
  assert.equal(find("[data-test=card-measure]")!.getAttribute("data-tone"), "ok");
  assert.match(find("[data-test=card-measure-verdict]")!.textContent!, /Suite verte sur 97e8d67, arbre commité · /);
  assert.equal(find("[data-test=card-measure-note]"), null);
  const given = find("[data-test=card-measure-given]")!.textContent!;
  assert.match(given, /Lignes · carte\s*source \+37/);
  assert.match(given, /Tests · dépôt\s*au total 10/);
  assert.ok(!/absente/.test(given), "an absent reading is no row");
  assert.match(given, /Non mesuré\s*Concentration, Points chauds, Couverture, Complexité, Dettes, Structure$/);
});

test("a card never measured says so and why, with no figure", async () => {
  const { find } = await mount(Measure, { measured: null, rows: rows.map((r) => ({ ...r, card: null, repo: null })) });
  assert.equal(find("[data-test=card-measure]")!.getAttribute("data-tone"), "none");
  assert.match(find("[data-test=card-measure-verdict]")!.textContent!, /Carte non mesurée/);
  assert.match(find("[data-test=card-measure-note]")!.textContent!, /debussy test/);
  assert.equal(find("[data-test=card-measure-given]"), null);
});

test("a measure that proves less warns: an uncommitted tree, no base, a report that does not read; a board with no report is told how to give one", async () => {
  const { find, set } = await mount(Measure, { measured: measured({ dirty: true, based: false, report: "unreadable" }), rows });
  assert.equal(find("[data-test=card-measure]")!.getAttribute("data-tone"), "warn");
  assert.match(find("[data-test=card-measure-verdict]")!.textContent!, /arbre non commité/);
  assert.equal(find("[data-test=card-measure]")!.querySelectorAll("[data-test=card-measure-note]").length, 3);
  await set({ measured: measured({ report: "none" }) });
  assert.equal(find("[data-test=card-measure]")!.getAttribute("data-tone"), "ok");
  assert.match(find("[data-test=card-measure-note]")!.textContent!, /`report`/);
});
