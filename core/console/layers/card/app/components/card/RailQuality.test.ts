import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { CardMeasureRow } from "../../utils/cardRail.ts";
import RailQuality from "./RailQuality.vue";

const metrics = ["lines", "concentration", "hotspots", "coverage", "tests", "complexity", "debts", "structure"] as const;
const rows = metrics.map((metric): CardMeasureRow => (metric === "lines"
  ? { metric, card: [{ name: "source_added", value: 120 }, { name: "source_removed", value: 30 }], repo: [{ name: "source", value: 4000 }, { name: "ratio", value: 1.15 }], files: [] }
  : { metric, card: null, repo: null, files: [] }));

test("the eight metrics, the card's reading and the repository's, in words", async () => {
  const { find } = await mount(RailQuality, { rows });
  const text = find("[data-test=rail-quality]")!.textContent!;
  assert.match(text, /Lignes · carte\s*source \+120 · source −30/);
  assert.match(text, /Lignes · dépôt\s*source 4000 · ratio 1,15/);
  for (const label of ["Concentration", "Points chauds", "Couverture", "Tests", "Complexité", "Dettes", "Structure"]) assert.match(text, new RegExp(label));
});

test("a reading the measure does not give is « absente », never 0", async () => {
  const { find } = await mount(RailQuality, { rows });
  const text = find("[data-test=rail-quality]")!.textContent!;
  assert.match(text, /Dettes · carte\s*absente/);
  assert.match(text, /Dettes · dépôt\s*absente/);
  assert.ok(!/Dettes · carte\s*0/.test(text));
});
