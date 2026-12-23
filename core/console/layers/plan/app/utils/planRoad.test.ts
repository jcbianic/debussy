import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { planAfter, planColumnWord, planHorizonWord, planNeeds } from "./planRoad.ts";
import { planFeaturePath, planFeatures, planTileKey, type PlanTile } from "./plan.ts";
import { tongueOf } from "../../../../test/i18n.ts";

const tile = (key: string): PlanTile => ({ kind: "intake", intake: { key } as never, feature: null, row: "" });
const columns = [{ key: "now", live: false, tiles: [tile("intake:1"), tile("intake:2")] }, { key: "next", live: false, tiles: [] }, { key: "", live: false, tiles: [tile("intake:3")] }];

test("an intake dropped on a column goes after its last one, and after the one it is dropped on when it is dropped on one", () => {
  assert.equal(planAfter(columns, "now", "intake:3"), "intake:2");
  assert.equal(planAfter(columns, "next", "intake:3"), "");
  assert.equal(planAfter(columns, "now", "intake:3", "intake:1"), "intake:1");
  assert.equal(planAfter(columns, "now", "intake:2"), "intake:1");
  assert.equal(planAfter(columns, "now", "intake:2", "intake:2"), "intake:1");
});

test("an horizon is named from the catalogue when it is one of the three or the live column, else by its key, and none is « Sans horizon »", () => {
  const fr = tongueOf("fr");
  assert.deepEqual(["now", "next", "later", "live", "", "q3"].map((k) => planHorizonWord(fr, k)), ["Maintenant", "Ensuite", "Plus tard", "Armées depuis le plan", "Sans horizon", "q3"]);
});

const feature = (n: number): PlanTile => ({ kind: "feature", feature: { key: `feature:${n}` } as never, intake: null, row: "" });

test("a feature dragged to a column follows the last feature of it, never an intake, and an intake never follows a feature", () => {
  const mixed = [{ key: "now", live: false, tiles: [feature(1), tile("intake:1"), feature(2)] }, { key: "next", live: false, tiles: [tile("intake:2")] }];
  assert.equal(planAfter(mixed, "now", "feature:3"), "feature:2");
  assert.equal(planAfter(mixed, "now", "feature:3", "intake:1"), "feature:2");
  assert.equal(planAfter(mixed, "now", "feature:3", "feature:1"), "feature:1");
  assert.equal(planAfter(mixed, "next", "feature:3"), "");
  assert.equal(planAfter(mixed, "now", "intake:3"), "intake:1");
  assert.equal(planAfter(mixed, "now", "intake:3", "feature:1"), "intake:1");
});

test("a tile's key is its feature's or its intake's, the features are read from the tiles, and a feature has its own page", () => {
  assert.deepEqual([feature(1), tile("intake:1")].map(planTileKey), ["feature:1", "intake:1"]);
  assert.deepEqual(planFeatures({ columns: [{ key: "now", live: false, tiles: [feature(1)] }, { key: "", live: false, tiles: [tile("intake:1"), feature(2)] }] } as never).map((f) => f.key), ["feature:1", "feature:2"]);
  assert.equal(planFeaturePath("feature:7"), "/plan/features/7");
});

test("on the axis of releases a column is named by its release, the live one and the one for what has none by the catalogue", () => {
  const fr = tongueOf("fr");
  const releases = [{ key: "release:1", name: "1.0" }];
  assert.deepEqual(["live", "release:1", "release:2", ""].map((k) => planColumnWord(fr, "release", k, releases)), ["Armées depuis le plan", "1.0", "release:2", "Sans release"]);
  assert.equal(planColumnWord(fr, "horizon", "now", releases), "Maintenant");
});

test("511:C2 the road asks 150 px a column and its frame, the triage 720 px", () => {
  assert.equal(planNeeds("route", 5), 760);
  assert.equal(planNeeds("route", 6), 910);
  assert.equal(planNeeds("tri", 5), 720);
  assert.equal(planNeeds("tri", 0), 720);
});

test("511:C2 the road's need and plan.css say the same column width", () => {
  const css = readFileSync(new URL("../../../../app/assets/css/components/plan.css", import.meta.url), "utf8");
  assert.match(css, /\.plan-grid \{[^}]*grid-auto-columns: minmax\(150px, 1fr\)/);
});

test("« En cours » is no column nor state of the plan: a release is open, the first column holds what was armed from the plan", () => {
  const said = (language: "fr" | "en") => [planHorizonWord(tongueOf(language), "live"), tongueOf(language).t("plan.release.open")];
  assert.deepEqual([said("fr"), said("en")], [["Armées depuis le plan", "Ouverte"], ["Armed", "Open"]]);
  const words = (o: object): string[] => Object.values(o).flatMap((v) => (typeof v === "string" ? [v] : words(v as object)));
  const catalogue = JSON.parse(readFileSync(new URL("../../i18n/locales/fr.json", import.meta.url), "utf8")) as object;
  assert.deepEqual(words(catalogue).filter((w) => w === "En cours"), []);
});
