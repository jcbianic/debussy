import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardView } from "../../utils/boards.ts";
import Table from "./Table.vue";

const board = (id: string, name: string): BoardView => ({
  id, name, description: "", created_at: "", updated_at: "2026-11-08T10:00:00Z", requester: "director", start: "todo",
  states: [{ id: "todo", label: "À faire", start: true, sources: null, when: "", end: false }, { id: "done", label: "Fait", start: false, sources: ["todo"], when: "", end: true }],
  columns: [], artifacts: [], decisions: [], orchestrator: null, master: { model: "", instructions: "" }, activity: { first: "awaits", late: 0 }, repository: "acme/p", product: true,
});

test("a board's row shows its states in order, its id links to its configuration, and a click on the row selects it", async () => {
  const { findAll, emitted } = await mount(Table, { boards: [board("le flux", "Le flux"), board("self", "Soi")] });
  const [first, second] = findAll("[data-test=board-row]");
  assert.equal(first!.querySelector("a")!.getAttribute("href"), "/instance/boards/le%20flux");
  assert.match(first!.textContent!, /Le flux\s*À faire → Fait/);
  (second!.querySelector(".board-states") as HTMLElement).click();
  assert.deepEqual(emitted.select, [["self"]]);
});
