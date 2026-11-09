import { test } from "node:test";
import assert from "node:assert/strict";
import { cardCaptureKeys, cardConfigText, cardProofsPaired, cardZoomed, cardArtifactIsDiff, cardFileName, cardArtifactIsImage, cardArtifactIsMarkdown, cardLinkState, cardLinkStates, cardLinkWhere, cardArtifactIsText, cardDefaultTab, cardDuration, cardStepText, cardTab, cardArtifactUrl, cardCanChoose, cardDayLabel, cardJournalDays, cardJournalQuery, cardLineHour, cardLineIcon, cardLineText, cardHome, cardMoveText, cardOutcomeText, cardPath, cardRetypeText, cardsListQuery, cardsShown, cardsShownQuery } from "./cards.ts";
import type { CardGroup, CardLine, CardShelf } from "./cards.ts";

test("a card is seen in its board, and among the cards when it has none", () => {
  assert.equal(cardPath({ id: 3, board: "le flux" }), "/boards/le%20flux/cards/3");
  assert.equal(cardHome({ board: "le flux" }), "/boards/le%20flux");
  assert.equal(cardPath({ id: 4, board: "" }), "/cards/4");
  assert.equal(cardHome({ board: "" }), "/observability/cards");
});

test("a journal line says what happened", () => {
  assert.equal(cardLineText({ kind: "created", text: "Le tableau" }), "a créé la carte « Le tableau »");
  assert.equal(cardLineText({ kind: "state", text: "on-hold" }), "a passé la carte à on-hold");
  assert.equal(cardLineText({ kind: "state", text: "build", state_label: "Construction" }), "a passé la carte à Construction");
  assert.equal(cardLineText({ kind: "type", text: "analyse" }), "a changé le type de la carte : analyse");
  assert.equal(cardLineText({ kind: "archived", text: "" }), "a archivé la carte");
  assert.equal(cardLineText({ kind: "archived", text: "en double" }), "a archivé la carte : en double");
  assert.equal(cardLineText({ kind: "unarchived", text: "" }), "a désarchivé la carte");
  assert.equal(cardLineText({ kind: "unarchived", text: "pas en double" }), "a désarchivé la carte : pas en double");
  assert.equal(cardLineText({ kind: "artifact", text: "demo.gif" }), "a déposé « demo.gif »");
  assert.equal(cardLineText({ kind: "decision", text: "Validation : Corriger" }), "a décidé : Validation : Corriger");
  assert.equal(cardLineText({ kind: "reply", text: "Quel tri ? : Activité" }), "a répondu : Quel tri ? : Activité");
  assert.equal(cardLineText({ kind: "question", text: "Une page ?", label: "Question au Directeur" }), "Question au Directeur : Une page ?");   // a kind its type declares
  assert.equal(cardLineText({ kind: "phase", text: "On code." }), "phase : On code.");
  assert.equal(cardLineText({ kind: "progress", text: "Plan validé." }), "a dit où en est la carte : Plan validé.");
});

test("an artifact is served by its line, and shown when it is an image", () => {
  assert.equal(cardArtifactUrl(3, 7), "/api/cards/3/artifacts/7");
  assert.equal(cardArtifactIsImage({ name: "capture.PNG" }), true);
  assert.equal(cardArtifactIsImage({ name: "demo.gif" }), true);
  assert.equal(cardArtifactIsImage({ name: "cadrage.md" }), false);
});

test("an option that asks for a note is chosen once it is written", () => {
  assert.equal(cardCanChoose({ id: "go", label: "Go", green: true, note: false }, ""), true);
  assert.equal(cardCanChoose({ id: "fix", label: "Corriger", green: false, note: true }, "  "), false);
  assert.equal(cardCanChoose({ id: "fix", label: "Corriger", green: false, note: true }, "Trop lent."), true);
});

test("a move on the card's board reads as its label, with the board's reason when it is refused", () => {
  assert.equal(cardMoveText({ state: "doing", label: "En cours", refused: "" }), "En cours");
  assert.equal(cardMoveText({ state: "done", label: "Fait", refused: "pas depuis todo" }), "Fait — pas depuis todo");
});

test("the list shows the cards not archived, or the archived ones alone, as the URL says", () => {
  assert.equal(cardsShown({}), "current");
  assert.equal(cardsShown({ archived: "1" }), "archived");
  assert.equal(cardsShown({ archived: ["true"] }), "archived");
  assert.equal(cardsShown({ archived: "non" }), "current");
  assert.deepEqual(cardsShownQuery("current"), {});
  assert.deepEqual(cardsShownQuery("archived"), { archived: "1" });
  assert.deepEqual(cardsListQuery("current"), { limit: 200 });
  assert.deepEqual(cardsListQuery("archived"), { limit: 200, archived: "true" });
});

const line = (id: number, at: string, more: Partial<CardLine> = {}): CardLine => ({
  id, at, actor: "director", actor_name: "director", kind: "state", text: "x", card: 1, card_title: "T", board: "", state: "x",
  state_label: "x", artifact: "", label: "", decision: "", option: "", green: false, note: "", ...more,
});

test("a journal is read by day, the newest day and the newest line first", () => {
  const now = Date.parse("2026-11-09T10:17:00Z");
  const days = cardJournalDays([line(1, "2026-11-07T14:02:00Z"), line(2, "2026-11-08T10:40:00Z"), line(3, "2026-11-09T09:05:00Z"), line(4, "2026-11-09T09:06:00Z")], now);
  assert.deepEqual(days.map((d) => [d.label, d.lines.map((l) => l.id)]), [["Aujourd'hui", [4, 3]], ["Hier", [2]], ["samedi 7 novembre", [1]]]);
  assert.deepEqual(cardJournalDays([], now), []);
  assert.equal(cardDayLabel("pas une date", now), "pas une date");
  assert.equal(cardLineHour("2026-11-07T14:02:00Z"), "14:02");
  assert.equal(cardLineHour(""), "—");
  assert.equal(cardLineIcon({ kind: "decision" }), "i-lucide-gavel");
});

test("a journal's read names its scope, whose lines and how many", () => {
  assert.deepEqual(cardJournalQuery({ card: 12 }, "all"), { limit: 50, card: "12" });
  assert.deepEqual(cardJournalQuery({ board: "self", state: "build" }, "director", 100), { limit: 100, board: "self", state: "build", actor: "director" });
  assert.deepEqual(cardJournalQuery({ state: "build" }, "all", 900), { limit: 500 });   // a state alone names no board; 500 at most
  assert.deepEqual(cardJournalQuery({ card: 12, state: "build" }, "all"), { limit: 50, card: "12", state: "build" });   // a card's state put forward
});

test("a time spent is said short", () => {
  assert.deepEqual([0, 30, 3060, 14_940, 136_800, 86_400].map(cardDuration), ["—", "1 min", "51 min", "4 h 09", "1 j 14 h", "1 j"]);
  assert.equal(cardStepText({ visits: [], seconds: 0 }), "—");
  assert.equal(cardStepText({ visits: [{ entered: "", left: null }, { entered: "", left: "" }], seconds: 3600 }), "2 passages · 1 h 00");
  assert.equal(cardStepText({ visits: [{ entered: "", left: null }], seconds: 60 }), "1 passage · 1 min");
});

const shelf = (type: string, ids: number[], more: Partial<CardShelf> = {}): CardShelf => ({
  type, label: type, form: "file", count: ids.length, awaited: false, open: 0,
  versions: ids.length ? [{ n: 1, proofs: [], decision: null, deposits: ids.map((id) => ({ id, type, label: type, name: "f", at: "", actor: "", actor_name: "", questions: [], url: "", plan: false, key: "", config: "", side: "", ref: "", comments: [] })) }] : [],
  ...more,
});
const groups = (...types: CardShelf[]): CardGroup[] => [{ label: "", types }];

test("a card's page opens on what waits for the Director, else on what was deposited last, else on its journal", () => {
  assert.equal(cardDefaultTab(groups(shelf("framing", [3]), shelf("demo", [7]))), "demo");   // deposited last
  assert.equal(cardDefaultTab(groups(shelf("framing", [3], { awaited: true }), shelf("demo", [7]))), "framing");
  assert.equal(cardDefaultTab(groups(shelf("framing", [3]), shelf("questions", [5], { form: "questionnaire", open: 2 }))), "questions");
  assert.equal(cardDefaultTab(groups(shelf("framing", [], { awaited: true }))), "journal");   // nothing deposited yet
  assert.equal(cardDefaultTab([]), "journal");
  assert.equal(cardTab("framing", groups(shelf("framing", []), shelf("demo", [7]))), "framing");
  assert.equal(cardTab("ailleurs", groups(shelf("demo", [7]))), "demo");
  assert.equal(cardTab("diff", groups(shelf("demo", [7]))), "diff");   // the card's own tab, whatever its board declares
  assert.equal(cardTab("journal", groups(shelf("demo", [7]))), "journal");
});

test("an artifact is drawn as text by its name", () => {
  assert.deepEqual(["cadrage.md", "q.toml", "x.patch", "demo.png", "rapport.pdf"].map((name) => cardArtifactIsText({ name })), [true, true, true, false, false]);
  assert.deepEqual(["cadrage.md", "NOTES.MARKDOWN", "q.toml", "x.patch"].map((name) => cardArtifactIsMarkdown({ name })), [true, true, false, false]);
  assert.deepEqual(["x.patch", "CHANGES.DIFF", "cadrage.md", "q.toml"].map((name) => cardArtifactIsDiff({ name })), [true, true, false, false]);
});

test("a type the board refuses says why, and where a card stands is said in words", () => {
  assert.equal(cardRetypeText({ type: "vite", label: "Vite", refused: "" }), "Vite");
  assert.equal(cardRetypeText({ type: "vite", label: "Vite", refused: "pas par doing" }), "Vite — pas par doing");
  assert.deepEqual(["success", "failure", ""].map(cardOutcomeText), ["finie, réussie", "finie, échouée", "en cours"]);
});

test("a version's proofs are grouped by key in the plan's order, a config is read as words, and the zoom steps stop at its ends", () => {
  const p = (key: string, config: string, both: boolean) => ({ key, label: key, expect: "e", config, before: both ? ({ id: 1 } as never) : null, after: both ? ({ id: 2 } as never) : null });
  const proofs = [p("a", "d=m,t=dark", true), p("b", "", false), p("a", "d=x,t=light", false)];
  const keys = cardCaptureKeys(proofs);
  assert.deepEqual(keys.map((k) => [k.key, k.proofs.length]), [["a", 2], ["b", 1]]);
  assert.equal(cardProofsPaired(proofs), 1);
  assert.equal(cardConfigText("device=mobile,theme=dark"), "mobile · dark");
  assert.equal(cardConfigText(""), "sans axe");
  assert.deepEqual([cardZoomed(100, -1), cardZoomed(100, 1), cardZoomed(400, 1), cardZoomed(300, 0)], [100, 150, 400, 100]);
});

test("a pull request's state is said and tinted; a state GitHub did not give is not", () => {
  assert.deepEqual(["open", "merged", "closed"].map((s) => cardLinkState(s)), [{ label: "Ouverte", tone: "ok" }, { label: "Fusionnée", tone: "active" }, { label: "Fermée", tone: "bad" }]);
  assert.equal(cardLinkState(""), null);
  assert.equal(cardLinkState("toString"), null);
});

test("the states of the links are told by their line of the journal, and a link's address is shown short", () => {
  assert.deepEqual(cardLinkStates([{ id: 3, pull: true, state: "open", title: "A" }, { id: 8, pull: false, state: "", title: "" }]), { 3: { id: 3, pull: true, state: "open", title: "A" }, 8: { id: 8, pull: false, state: "", title: "" } });
  assert.equal(cardLinkWhere("https://github.com/acme/produit/pull/12/"), "github.com/acme/produit/pull/12");
});

test("a changed file is drawn by its name and the folder it is in", () => {
  assert.deepEqual(cardFileName("/w/core/a.py"), { name: "a.py", dir: "/w/core" });
  assert.deepEqual(cardFileName("a.py"), { name: "a.py", dir: "" });
});
