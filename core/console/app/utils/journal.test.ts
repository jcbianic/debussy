import { test } from "node:test";
import assert from "node:assert/strict";
import { journalDayLabel, journalDays, journalLineHour, journalLineIcon, journalLineText, journalMerge, journalOwner, journalQuery } from "./journal.ts";
import type { JournalLine } from "./journal.ts";

const line = (id: number, at: string, more: Partial<JournalLine> = {}): JournalLine => ({
  id, at, actor: "director", actor_name: "director", owner: "card:1", owner_name: "T", parent: "board:b", kind: "state", text: "x", note: "", to: 0,
  label: "", weight: "fact", role: "moves", tone: "", state: "x", state_label: "x", state_rank: 0, state_ranks: 1, state_end: "", file: null, ...more,
});

test("a card's line says what happened to the card", () => {
  const says = (kind: string, text: string, more: Partial<JournalLine> = {}) => journalLineText({ owner: "card:1", kind, text, ...more });
  assert.equal(says("created", "Le tableau"), "a créé la carte « Le tableau »");
  assert.equal(says("state", "on-hold"), "a passé la carte à on-hold");
  assert.equal(says("state", "build", { state_label: "Construction" }), "a passé la carte à Construction");
  assert.equal(says("split", "découpée en 2 sous-cartes : 2, 3"), "a découpé la carte en sous-cartes : 2, 3");
  assert.equal(says("type", "analyse"), "a changé le type de la carte : analyse");
  assert.equal(says("renamed", "Un titre précis"), "a renommé la carte : « Un titre précis »");
  assert.equal(says("archived", ""), "a archivé la carte");
  assert.equal(says("archived", "en double"), "a archivé la carte : en double");
  assert.equal(says("unarchived", ""), "a désarchivé la carte");
  assert.equal(says("unarchived", "pas en double"), "a désarchivé la carte : pas en double");
  assert.equal(says("paused", "le temps de réfléchir"), "a mis la carte en pause : le temps de réfléchir");
  assert.equal(says("paused", ""), "a mis la carte en pause");
  assert.equal(says("resumed", ""), "a repris la carte");
  assert.equal(says("recap", "Ce qui a été fait."), "a écrit le récap : Ce qui a été fait.");
  assert.equal(says("pruned", "2 fichiers retirés"), "a élagué les anciennes versions : 2 fichiers retirés");
  assert.equal(says("artifact", "demo.gif"), "a déposé « demo.gif »");
  assert.equal(says("decision", "Validation : Corriger"), "a décidé : Validation : Corriger");
  assert.equal(says("reply", "Quel tri ? : Activité"), "a répondu : Quel tri ? : Activité");
  assert.equal(says("progress", "Plan validé."), "a dit où en est la carte : Plan validé.");
  assert.equal(says("closing", "Livré."), "a clos la carte : Livré.");
  assert.equal(says("demand", "Un prototype."), "a demandé : Un prototype.");
  assert.equal(says("comment", "À revoir."), "a commenté : À revoir.");
});

test("a kind a card type declares gives its label, then its text", () => {
  assert.equal(journalLineText({ owner: "card:1", kind: "question", text: "Une page ?", label: "Question au Directeur" }), "Question au Directeur : Une page ?");
  assert.equal(journalLineText({ owner: "card:1", kind: "phase", text: "On code." }), "phase : On code.");
  assert.equal(journalLineText({ kind: "phase", text: "On code." }), "phase : On code.");   // no owner given (a timeline row): a card's
});

test("a board's line says what happened to the board, an empty definition included", () => {
  const says = (kind: string, text: string) => journalLineText({ owner: "board:flux", kind, text });
  assert.equal(says("created", "Flux"), "a enregistré le board « Flux »");
  assert.equal(says("defined", "+review -qa"), "a adopté une définition : états +review -qa");
  assert.equal(says("defined", ""), "a adopté une définition, sans changer ses états");
  assert.equal(says("told", "Où en est-on ?"), "a dit au master : Où en est-on ?");
  assert.equal(says("note", "Deux cartes attendent."), "a noté : Deux cartes attendent.");
  assert.equal(says("handover", "master-flux : Deux cartes attendent."), "a passé la main à sa relève : master-flux : Deux cartes attendent.");
});

test("a line's icon is its role's, the generic dot never; a row without a role takes its kind's", () => {
  const roles = ["opens", "moves", "edits", "holds", "keeps", "attaches", "reports", "judges", "asks", "answers", "says", "hands", "closes"] as const;
  const icons = roles.map((role) => journalLineIcon({ role, kind: "x" }));
  assert.equal(new Set(icons).size, roles.length, "one icon per role");
  assert.ok(icons.every((i) => i !== "i-lucide-dot"));
  assert.equal(journalLineIcon({ role: "asks", kind: "question" }), journalLineIcon({ role: "asks", kind: "demand" }));   // the role, not the kind
  assert.equal(journalLineIcon({ role: "judges", kind: "decision" }), "i-lucide-gavel");
  assert.equal(journalLineIcon({ kind: "renamed" }), "i-lucide-pencil-line");   // a timeline row
  assert.equal(journalLineIcon({ kind: "recap" }), "i-lucide-scroll-text");
  assert.equal(journalLineIcon({ kind: "whatever" }), "i-lucide-dot");
});

test("a line's owner is read from its place: its kind and its reference", () => {
  assert.deepEqual(journalOwner(line(1, "", { owner: "card:42" })), { kind: "card", ref: "42" });
  assert.deepEqual(journalOwner(line(1, "", { owner: "board:self" })), { kind: "board", ref: "self" });
});

test("a journal is read by day, the newest day and the newest line first", () => {
  const now = Date.parse("2026-11-09T10:17:00Z");
  const days = journalDays([line(1, "2026-11-07T14:02:00Z"), line(2, "2026-11-08T10:40:00Z"), line(3, "2026-11-09T09:05:00Z"), line(4, "2026-11-09T09:06:00Z")], now);
  assert.deepEqual(days.map((d) => [d.label, d.lines.map((l) => l.id)]), [["Aujourd'hui", [4, 3]], ["Hier", [2]], ["samedi 7 novembre", [1]]]);
  assert.deepEqual(journalDays([], now), []);
  assert.equal(journalDayLabel("pas une date", now), "pas une date");
  assert.equal(journalLineHour("2026-11-07T14:02:00Z"), "14:02");
  assert.equal(journalLineHour(""), "—");
});

test("pages merge by place: each line once, in the order of the places", () => {
  const a = { lines: [line(3, "t"), line(4, "t")] };
  const b = { lines: [line(1, "t"), line(2, "t"), line(3, "t")] };   // older ones, one already held
  const c = { lines: [line(4, "t"), line(5, "t")] };               // newer ones, one already held
  assert.deepEqual(journalMerge([b, a, c]).map((l) => l.id), [1, 2, 3, 4, 5]);
  assert.deepEqual(journalMerge([c, a, b]).map((l) => l.id), [1, 2, 3, 4, 5]);
  assert.deepEqual(journalMerge([]), []);
});

test("a journal's read names its scope, whose lines, its state and the cursor", () => {
  assert.deepEqual(journalQuery("card:12", "all"), { scope: "card:12" });
  assert.deepEqual(journalQuery("*", "director"), { scope: "*", actor: "director" });
  assert.deepEqual(journalQuery("board:self", "all", {}, "build"), { scope: "board:self", state: "build" });
  assert.deepEqual(journalQuery("board:self", "director", { before: 40 }, "build"), { scope: "board:self", actor: "director", state: "build", before: 40 });
  assert.deepEqual(journalQuery("*", "all", { after: 7 }), { scope: "*", after: 7 });
});
