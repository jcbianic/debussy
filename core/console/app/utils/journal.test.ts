import { test } from "node:test";
import assert from "node:assert/strict";
import { journalDayLabel, journalDays, journalLineHour, journalLineIcon, journalLineText, journalQuery } from "./journal.ts";
import type { JournalLine } from "./journal.ts";

test("a journal line says what happened", () => {
  assert.equal(journalLineText({ kind: "created", text: "Le tableau" }), "a créé la carte « Le tableau »");
  assert.equal(journalLineText({ kind: "state", text: "on-hold" }), "a passé la carte à on-hold");
  assert.equal(journalLineText({ kind: "state", text: "build", state_label: "Construction" }), "a passé la carte à Construction");
  assert.equal(journalLineText({ kind: "split", text: "découpée en 2 sous-cartes : 2, 3" }), "a découpé la carte en sous-cartes : 2, 3");
  assert.equal(journalLineText({ kind: "type", text: "analyse" }), "a changé le type de la carte : analyse");
  assert.equal(journalLineText({ kind: "renamed", text: "Un titre précis" }), "a renommé la carte : « Un titre précis »");
  assert.equal(journalLineIcon({ kind: "renamed" }), "i-lucide-pencil-line");
  assert.equal(journalLineText({ kind: "archived", text: "" }), "a archivé la carte");
  assert.equal(journalLineText({ kind: "archived", text: "en double" }), "a archivé la carte : en double");
  assert.equal(journalLineText({ kind: "unarchived", text: "" }), "a désarchivé la carte");
  assert.equal(journalLineText({ kind: "recap", text: "Ce qui a été fait." }), "a écrit le récap : Ce qui a été fait.");
  assert.equal(journalLineIcon({ kind: "recap" }), "i-lucide-scroll-text");
  assert.equal(journalLineText({ kind: "pruned", text: "2 fichiers retirés" }), "a élagué les anciennes versions : 2 fichiers retirés");
  assert.equal(journalLineIcon({ kind: "pruned" }), "i-lucide-scissors");
  assert.equal(journalLineText({ kind: "unarchived", text: "pas en double" }), "a désarchivé la carte : pas en double");
  assert.equal(journalLineText({ kind: "paused", text: "le temps de réfléchir" }), "a mis la carte en pause : le temps de réfléchir");
  assert.equal(journalLineText({ kind: "paused", text: "" }), "a mis la carte en pause");
  assert.equal(journalLineText({ kind: "resumed", text: "" }), "a repris la carte");
  assert.equal(journalLineText({ kind: "artifact", text: "demo.gif" }), "a déposé « demo.gif »");
  assert.equal(journalLineText({ kind: "decision", text: "Validation : Corriger" }), "a décidé : Validation : Corriger");
  assert.equal(journalLineText({ kind: "reply", text: "Quel tri ? : Activité" }), "a répondu : Quel tri ? : Activité");
  assert.equal(journalLineText({ kind: "question", text: "Une page ?", label: "Question au Directeur" }), "Question au Directeur : Une page ?");   // a kind its type declares
  assert.equal(journalLineText({ kind: "phase", text: "On code." }), "phase : On code.");
  assert.equal(journalLineText({ kind: "progress", text: "Plan validé." }), "a dit où en est la carte : Plan validé.");
});


const line = (id: number, at: string, more: Partial<JournalLine> = {}): JournalLine => ({
  id, at, actor: "director", actor_name: "director", kind: "state", text: "x", card: 1, card_title: "T", board: "", state: "x",
  state_label: "x", artifact: "", label: "", decision: "", option: "", green: false, note: "", to: 0, ...more,
});

test("a journal is read by day, the newest day and the newest line first", () => {
  const now = Date.parse("2026-11-09T10:17:00Z");
  const days = journalDays([line(1, "2026-11-07T14:02:00Z"), line(2, "2026-11-08T10:40:00Z"), line(3, "2026-11-09T09:05:00Z"), line(4, "2026-11-09T09:06:00Z")], now);
  assert.deepEqual(days.map((d) => [d.label, d.lines.map((l) => l.id)]), [["Aujourd'hui", [4, 3]], ["Hier", [2]], ["samedi 7 novembre", [1]]]);
  assert.deepEqual(journalDays([], now), []);
  assert.equal(journalDayLabel("pas une date", now), "pas une date");
  assert.equal(journalLineHour("2026-11-07T14:02:00Z"), "14:02");
  assert.equal(journalLineHour(""), "—");
  assert.equal(journalLineIcon({ kind: "decision" }), "i-lucide-gavel");
});


test("a journal's read names its scope, whose lines and how many", () => {
  assert.deepEqual(journalQuery({ card: 12 }, "all"), { limit: 50, card: "12" });
  assert.deepEqual(journalQuery({ board: "self", state: "build" }, "director", 100), { limit: 100, board: "self", state: "build", actor: "director" });
  assert.deepEqual(journalQuery({ state: "build" }, "all", 900), { limit: 500 });   // a state alone names no board; 500 at most
  assert.deepEqual(journalQuery({ card: 12, state: "build" }, "all"), { limit: 50, card: "12", state: "build" });   // a card's state put forward
});
