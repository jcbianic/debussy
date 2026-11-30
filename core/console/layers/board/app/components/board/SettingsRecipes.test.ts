import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardView } from "../../utils/boards.ts";
import SettingsRecipes from "./SettingsRecipes.vue";

type Recipe = BoardView["recipes"][number];
const text = (el: Element) => el.textContent!.replace(/\s+/g, " ").trim();
const recipe = (more: Partial<Recipe> = {}): Recipe => ({ id: "parcours", label: "Parcours réel", argv: ["env", "E2E_SHOTS={out}", "pnpm", "e2e"], cwd: "core/console", repository: "", ready: 0, skill: "", cited_by: [{ type: "work", type_label: "Travail", artifact: "demo", artifact_label: "Démo" }], ...more });
const PLACES = { "recipes[0]": 72, "recipes[0].id": 73, "recipes[0].label": 74, "recipes[0].run": 75, "recipes[0].cwd": 76, "recipes[1]": 80, "recipes[1].id": 81, "recipes[1].run": 82 };
const mounted = (props = {}) => mount(SettingsRecipes, { recipes: [recipe(), recipe({ id: "autre", label: "Autre", cwd: "" })], places: PLACES, linked: true, ...props });
const item = (find: (s: string) => Element | null, id: string) => find(`[data-test=board-settings-recipe-${id}]`)!;
const cell = (r: Element, key: string) => text(r.querySelector(`[data-key='recipes.${key}']`)!);

test("each recipe says its label, its command, its folder and who cites it, as the view says them", async () => {
  const { find } = await mounted();
  const r = item(find, "parcours");
  assert.match(cell(r, "label"), /Parcours réel/);
  assert.equal(r.querySelector("[data-key='recipes.run'] code")!.textContent, "env E2E_SHOTS={out} pnpm e2e");
  assert.match(cell(r, "cwd"), /core\/console/);
  assert.match(cell(r, "id"), /parcours/);
  assert.match(text(r.querySelector("[data-test=board-recipe-cited]")!), /Démo \(Travail\)/);
});

test("a key the file does not write says its default: no folder, no repository, no delay, no skill", async () => {
  const { find } = await mounted();
  const r = item(find, "autre");
  for (const key of ["cwd", "repository", "ready", "skill"]) assert.match(cell(r, key), /défaut/, key);
  assert.match(r.querySelector("[data-key='recipes.ready'] [data-test=board-setting-default]")!.getAttribute("title")!, /Chantier/);
  assert.doesNotMatch(cell(r, "ready"), /\d+ s/);
});

test("the delay of a server alone is said, in seconds, on its own line", async () => {
  const { find } = await mounted({ recipes: [recipe({ id: "apercu", ready: 180 })], places: { "recipes[0].ready": 77 } });
  assert.match(cell(item(find, "apercu"), "ready"), /180 s/);
  assert.doesNotMatch(cell(item(find, "apercu"), "ready"), /défaut/);
});

test("the line of a key reveals it while the editor shows this file, and only then", async () => {
  const { find, set, emitted } = await mounted();
  (item(find, "parcours").querySelector("[data-key='recipes.cwd'] [data-test=board-setting-reveal]") as HTMLElement).click();
  (item(find, "autre").querySelector("[data-key='recipes.run'] [data-test=board-setting-reveal]") as HTMLElement).click();
  assert.deepEqual(emitted.reveal, [[76], [82]]);
  await set({ linked: false });
  assert.equal(find("[data-test=board-setting-reveal]"), null);
});
