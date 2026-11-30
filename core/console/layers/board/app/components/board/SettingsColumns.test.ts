import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import SettingsColumns from "./SettingsColumns.vue";

const board = { states: [{ id: "todo", label: "À faire" }, { id: "build", label: "Chantier" }, { id: "done", label: "Livrée" }],
  columns: [{ id: "next", label: "Prochain", states: ["todo"], drain: false }, { id: "work", label: "En cours", states: ["build", "done"], drain: true }] };
const text = (el: Element) => el.textContent!.replace(/\s+/g, " ").trim();

test("one row per column: its id, its label, the states it gathers by label, and whether it drains", async () => {
  const { findAll } = await mount(SettingsColumns, { board, places: { "columns[0]": 12, "columns[1]": 16 }, linked: true });
  const rows = findAll("tr[data-test^=board-column-]");
  assert.deepEqual(rows.map((r) => [r.querySelector("[data-key='columns.id']")!.textContent, r.querySelector("[data-key='columns.label']")!.textContent, text(r.querySelector("[data-key='columns.states']")!), text(r.querySelector("[data-key='columns.drain']")!)]),
    [["next", "Prochain", "À faire", "non"], ["work", "En cours", "Chantier, Livrée", "oui"]]);
});

test("the line of a column reveals it while linked", async () => {
  const { find, emitted } = await mount(SettingsColumns, { board, places: { "columns[0]": 12 }, linked: true });
  (find("[data-test=board-column-next] [data-test=board-setting-reveal]") as HTMLElement).click();
  assert.deepEqual(emitted.reveal, [[12]]);
});
