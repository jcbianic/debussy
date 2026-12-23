import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import SettingsTargets from "./SettingsTargets.vue";

const text = (el: Element) => el.textContent!.replace(/\s+/g, " ").trim();
const board = {
  types: [{ id: "feature", label: "Fonctionnalité" }, { id: "bug", label: "Bug" }], states: [{ id: "landing", label: "Atterrissage" }, { id: "review", label: "Revue" }],
  targets: [{ measure: "cost", on: "feature", value: 8 }, { measure: "cost", on: "bug", value: 2.5 }, { measure: "lead", on: "feature", value: 2 * 86400 }, { measure: "stay", on: "landing", value: 900 }, { measure: "stay", on: "review", value: 5400 }],
};
const mounted = (props = {}) => mount(SettingsTargets, { board, places: { targets: 54 }, linked: true, ...props });

test("a row per target: its measure, what it is set on (a type or a state, by label) and its value in its own unit", async () => {
  const { findAll } = await mounted();
  const rows = findAll("tbody tr").map((r) => [...r.querySelectorAll("td")].slice(0, 3).map(text));
  assert.deepEqual(rows, [
    ["Coût", "Fonctionnalité", "8,00 $US"], ["Coût", "Bug", "2,50 $US"], ["Délai", "Fonctionnalité", "2 j"], ["Séjour", "Atterrissage", "15 min"], ["Séjour", "Revue", "1 h 30 min"],
  ]);
});

test("the measures are the keys of the grammar, shown once each", async () => {
  const { find } = await mounted();
  for (const k of ["cost", "lead", "stay"]) assert.ok(find(`[data-key='targets.${k}']`), k);
});

test("the table says the targets are indicative, and leads to the table of the file", async () => {
  const { find, emitted } = await mounted();
  assert.match(text(find("[data-test=board-targets-hint]")!), /Indicatives : rien n'est refusé/);
  (find("[data-test=board-setting-reveal]") as HTMLElement).click();
  assert.deepEqual(emitted.reveal, [[54]]);
});
