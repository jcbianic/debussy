import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardLine } from "../../utils/boards.ts";
import Journal from "./Journal.vue";

const line = (id: number, kind: BoardLine["kind"], text: string, actor_name = "director"): BoardLine =>
  ({ id, at: "2026-11-09T10:00:00Z", actor: actor_name, actor_name, kind, text });

test("a board's journal draws its lines in order, each signed by who wrote it, and sends a note", async () => {
  const journal = [line(1, "created", "Flux", "engine:sweep"), line(2, "told", "Où en est-on ?"), line(3, "note", "Deux cartes\nattendent.", "master-flux")];
  const { find, findAll, emitted } = await mount(Journal, { journal, busy: false, failure: "", note: "Vu." });
  const lines = findAll("[data-test=board-line]");
  assert.deepEqual(lines.map((l) => l.getAttribute("data-kind")), ["created", "told", "note"]);
  assert.equal(lines[0]!.querySelector("p")!.textContent, "engine:sweep a enregistré le board « Flux »");
  assert.equal(lines[2]!.querySelector("p")!.textContent, "master-flux a noté : Deux cartes\nattendent.");
  find("[data-test=board-journal] form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.note, [[]]);
});

test("an empty journal says so, and the note's refusal is shown", async () => {
  const { find, findAll } = await mount(Journal, { journal: [], busy: false, failure: "une note dit quelque chose", note: "" });
  assert.equal(findAll("[data-test=board-line]").length, 0);
  assert.match(find("[data-test=board-journal]")!.textContent!, /Rien n'est encore arrivé au board\./);
  assert.match(find("[data-test=board-journal]")!.textContent!, /une note dit quelque chose/);
});
