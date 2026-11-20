import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import type { JournalLine } from "../../utils/journal.ts";
import Journal from "./Journal.vue";

const NOW = Date.parse("2026-11-09T10:17:00Z");
const line = (id: number, at: string, more: Partial<JournalLine> = {}): JournalLine => ({
  id, at, actor: "id-1", actor_name: "card-42", kind: "state", text: "build", card: 42, card_title: "Le tri", board: "self", state: "build",
  state_label: "Construction", artifact: "", label: "", decision: "", option: "", green: false, note: "", to: 0, ...more,
});
const LINES = [
  line(1, "2026-11-08T10:40:00Z", { kind: "artifact", text: "demo.gif", artifact: "demo", label: "La démo" }),
  line(2, "2026-11-08T11:30:00Z", { actor: "director", actor_name: "director", kind: "decision", text: "Validation : Corriger", decision: "validation", option: "fix", note: "La colonne déborde." }),
  line(3, "2026-11-09T09:06:00Z", { text: "validation", state: "validation", state_label: "À valider" }),
];

test("a journal is drawn by day, the newest first, each line with who wrote it, what, and the state it was at", async () => {
  const { findAll } = await mount(Journal, { lines: LINES, now: NOW, fileTo: (l: JournalLine) => `/files/${l.card}/${l.id}` });
  assert.deepEqual(findAll(".journal__day h3").map((h) => h.textContent), ["Aujourd'hui", "Hier"]);
  const items = findAll("li.journal-line");
  assert.deepEqual(items.map((li) => li.getAttribute("data-kind")), ["state", "decision", "artifact"]);
  assert.match(items[0]!.textContent!, /09:06\s*card-42 a passé la carte à À valider.*À valider/);
  assert.equal(items[1]!.getAttribute("data-director"), "true");
  assert.match(items[1]!.textContent!, /a décidé : Validation : Corriger\s*renvoyée à l'orchestrateur/);
  assert.equal(items[1]!.querySelector("blockquote")!.textContent, "La colonne déborde.");   // the Director's note, quoted
  assert.equal(items[2]!.querySelector("a")!.getAttribute("href"), "/files/42/1");   // a deposit opens the file the page names
  assert.equal(findAll("[data-test=card-line-card]").length, 0);   // without `lineTo`, no line names its card nor links to it
});

test("with `lineTo`, each line names its card, which leads where the page says", async () => {
  const { find } = await mount(Journal, { lines: LINES, now: NOW, lineTo: (l: JournalLine) => `/boards/${l.board}/cards/${l.card}` });
  const a = find("[data-test=card-line-card]")!;
  assert.equal(a.textContent, "n° 42 · Le tri");
  assert.equal(a.getAttribute("href"), "/boards/self/cards/42");
});

test("a journal says when nothing is written, asks for older lines while there are, and passes on whose lines to show", async () => {
  const { find, findAll, emitted, set } = await mount(Journal, { lines: [], now: NOW, empty: "Aucune ligne." });
  assert.match(find("[data-test=card-journal]")!.textContent!, /Aucune ligne\./);
  assert.equal(find("[data-test=card-journal-older]"), null);
  await set({ lines: LINES, more: true });
  (find("[data-test=card-journal-older]") as HTMLButtonElement).click();
  assert.equal(emitted.older?.length, 1);
  (findAll("button").find((b) => b.textContent === "Le Directeur") as HTMLButtonElement).click();
  assert.deepEqual(emitted["update:who"]?.at(-1), ["director"]);
  await set({ lines: [], who: "director" });
  assert.match(find("[data-test=card-journal]")!.textContent!, /Le Directeur n'a rien écrit ici\./);
});
