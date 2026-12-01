import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import SettingsTest from "./SettingsTest.vue";

const text = (el: Element) => el.textContent!.replace(/\s+/g, " ").trim();
const board = { tests: [{ id: "lint", argv: ["pnpm", "lint"], cwd: "core/console", heavy: false, report: "report.json" }, { id: "e2e", argv: ["pnpm", "e2e"], cwd: "", heavy: true, report: "" }] };
const mounted = (props = {}) => mount(SettingsTest, { board, places: { "test[0]": 88, "test[1]": 93 }, linked: true, ...props });

test("the steps are numbered in the order they run, each with its command and where it runs", async () => {
  const { findAll } = await mounted();
  const rows = findAll("tbody tr").map((r) => [...r.querySelectorAll("td")].slice(0, 4).map(text));
  assert.deepEqual(rows, [["1 · lint", "pnpm lint", "core/console", "report.json"], ["2 · e2e lourde : par la file", "pnpm e2e", "racine du dépôt", "aucun"]]);
});

test("a heavy step says it goes through the queue", async () => {
  const { find, findAll } = await mounted();
  assert.match(text(findAll("tbody tr")[1]!), /lourde : par la file/);
  assert.equal(text(find("[data-key='test.heavy']")!), "lourde : par la file");
  assert.equal(findAll("[data-key='test.heavy']").length, 1);
});

test("the keys of the grammar are shown, and each step's line reveals it", async () => {
  const { find, findAll, emitted } = await mounted();
  for (const k of ["id", "run", "cwd", "report"]) assert.ok(find(`[data-key='test.${k}']`), k);
  (findAll("[data-test=board-setting-reveal]")[1] as HTMLElement).click();
  assert.deepEqual(emitted.reveal, [[93]]);
});
