import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardView } from "../../utils/boards.ts";
import Recipes from "./Recipes.vue";

type Recipe = BoardView["recipes"][number];
const recipe = (more: Partial<Recipe> = {}): Recipe => ({ id: "parcours", label: "Parcours réel", argv: ["env", "E2E_SHOTS={out}", "pnpm", "e2e"], cwd: "core/console", repository: "", ready: 0, skill: "", cited_by: [{ type: "work", type_label: "Travail", artifact: "demo", artifact_label: "Démo" }], ...more });

test("each recipe says its label, its command, its folder and who cites it", async () => {
  const { find, findAll } = await mount(Recipes, { recipes: [recipe(), recipe({ id: "autre", label: "Autre", cwd: "" })] });
  const first = findAll("[data-test=board-recipe]")[0]!;
  assert.equal(findAll("[data-test=board-recipe]").length, 2);
  assert.match(first.textContent!, /Parcours réel/);
  assert.equal(first.querySelector("[data-test=board-recipe-run]")!.textContent, "env E2E_SHOTS={out} pnpm e2e");
  assert.equal(first.querySelector("[data-test=board-recipe-run]")!.classList.contains("mono"), true);
  assert.match(first.textContent!, /core\/console/);
  assert.match(first.querySelector("[data-test=board-recipe-cited]")!.textContent!, /Démo \(Travail\)/);
  assert.equal(findAll("[data-test=board-recipe]")[1]!.querySelector("[data-test=board-recipe-cwd]"), null);
  assert.ok(find("[data-test=board-recipe-ready]") === null);
});

test("the delay of a server alone is said", async () => {
  const { findAll } = await mount(Recipes, { recipes: [recipe({ id: "apercu", ready: 180 })] });
  assert.match(findAll("[data-test=board-recipe-ready]")[0]!.textContent!, /180/);
});
