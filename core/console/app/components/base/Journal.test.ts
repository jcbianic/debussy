import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import type { JournalLine } from "../../utils/journal.ts";
import Journal from "./Journal.vue";

const NOW = Date.parse("2026-11-09T10:17:00Z");
const line = (id: number, at: string, more: Partial<JournalLine> = {}): JournalLine => ({
  id, at, actor: "id-1", actor_name: "card-42", owner: "card:42", owner_name: "Le tri", parent: "board:self", kind: "state", text: "build", note: "", to: 0,
  label: "", weight: "fact", role: "moves", tone: "", state: "build", state_label: "Construction", state_rank: 1, state_ranks: 3, state_end: "", file: null, ...more,
});
const LINES = [
  line(1, "2026-11-08T10:40:00Z", { kind: "artifact", role: "attaches", weight: "trace", text: "demo.gif", file: { name: "demo.gif", label: "La démo", image: true } }),
  line(2, "2026-11-08T11:30:00Z", { actor: "director", actor_name: "director", kind: "decision", role: "judges", tone: "not_green", text: "Validation : Corriger", note: "La colonne déborde." }),
  line(3, "2026-11-09T09:06:00Z", { text: "validation", state: "validation", state_label: "À valider" }),
];
const BOARD_LINE = line(4, "2026-11-09T09:30:00Z", { actor: "director", actor_name: "director", owner: "board:flux", owner_name: "Le flux", parent: "", kind: "told", role: "says", text: "Où en est le flux ?", state: "", state_label: "", state_rank: -1, state_ranks: 0 });
const DECLARED = line(5, "2026-11-09T09:40:00Z", { kind: "question", role: "asks", label: "Question au Directeur", text: "Une page ?", state: "", state_label: "" });

test("a journal is drawn by day, the newest first, each line with who wrote it, what, and the state it was at", async () => {
  const { findAll } = await mount(Journal, { lines: LINES, now: NOW, scope: "card:42", fileTo: (l: JournalLine) => `/files/42/${l.id}` });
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

test("on another scope, a card's line names its card and a board's its board; each leads where the page says, or nowhere", async () => {
  const { find, findAll } = await mount(Journal, { lines: [LINES[2]!, BOARD_LINE], now: NOW, scope: "board:self", lineTo: (l: JournalLine) => (l.owner.startsWith("card:") ? `/boards/self/cards/42` : "") });
  const names = findAll("[data-test=card-line-card]");
  assert.deepEqual(names.map((n) => n.textContent), ["Le flux", "n° 42 · Le tri"]);   // the newest first
  assert.equal(names[0]!.getAttribute("href"), null);   // no link for a board here
  assert.equal(names[1]!.getAttribute("href"), "/boards/self/cards/42");
  assert.match(find("[data-test=card-journal]")!.textContent!, /director a dit au master : Où en est le flux \?/);
});

test("a line of the scope's own owner does not name it", async () => {
  const { findAll } = await mount(Journal, { lines: [BOARD_LINE], now: NOW, scope: "board:flux" });
  assert.equal(findAll("[data-test=card-line-card]").length, 0);
});

test("a line has the icon of its role, and a kind its card type declares shows its label", async () => {
  const { findAll } = await mount(Journal, { lines: [LINES[1]!, BOARD_LINE, DECLARED], now: NOW, scope: "*" });
  const items = findAll("li.journal-line");
  assert.deepEqual(items.map((li) => li.getAttribute("data-role")), ["asks", "says", "judges"]);
  assert.match(items[0]!.textContent!, /card-42 Question au Directeur : Une page \?/);
  assert.ok(items.every((li) => !li.innerHTML.includes("i-lucide-dot")));
});

test("a journal says when nothing is written, asks for older lines while there are, and passes on whose lines to show", async () => {
  const { find, findAll, emitted, set } = await mount(Journal, { lines: [], now: NOW, scope: "*", empty: "Aucune ligne." });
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
