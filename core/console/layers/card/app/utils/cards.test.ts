import { test } from "node:test";
import assert from "node:assert/strict";
import { cardBoardIcon, cardDemandMark, cardDemandText, cardCrumbs, sessionHomeCrumbs, cardCaptureKeys, cardConfigText, cardProofsPaired, cardArtifactIsDiff, cardFileName, cardArtifactIsImage, cardArtifactIsVideo, cardArtifactIsMarkdown, cardLinkState, cardLinkStates, cardLinkWhere, cardArtifactIsText, cardDefaultTab, cardAnswerAwaited, cardStepText, cardTab, cardArtifactUrl, cardArtifactPath, cardArtifactHasPage, cardDraftsRead, cardArtifactCrumbs, cardAuthorMessage, CARD_COMMANDS, cardActs, cardCanChoose, cardPrimary, cardDayLabel, cardJournalDays, cardJournalQuery, cardLineHour, cardLineIcon, cardLineText, cardHome, cardOutcomeText, cardPath, cardRetypeText, cardsListQuery, cardsShown, cardsShownQuery, cardFrictionChips, cardPhaseLabel, cardPhaseUnfolded, cardPhaseWidth, cardPhaseWindow, cardRowIcon, cardRowText, cardSplitPct, cardTimelineSummary, cardWaitHint, cardPrototypeMessage, cardPrototypeProposal, cardVerdictPieces, cardTalkUnread, CARD_TALK_TAB, cardLineKey, cardLineStore, cardLineQueue, cardLineCommentable, cardPulls, cardRailAction, cardRailCourse, cardRailArtifacts, cardRailCost, cardRailMetrics, cardVersionShown, cardVersionState, cardVersionsFresh, cardSpotRange, cardSpanText, cardReviewQueue } from "./cards.ts";
import { parentPath } from "../../../../app/utils/nav.ts";
import type { CardDiffRow, CardGroup, CardLine, CardPhase, CardRow, CardShelf, CardTimelineView } from "./cards.ts";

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
  assert.equal(cardLineText({ kind: "split", text: "découpée en 2 sous-cartes : 2, 3" }), "a découpé la carte en sous-cartes : 2, 3");
  assert.equal(cardLineText({ kind: "type", text: "analyse" }), "a changé le type de la carte : analyse");
  assert.equal(cardLineText({ kind: "renamed", text: "Un titre précis" }), "a renommé la carte : « Un titre précis »");
  assert.equal(cardLineIcon({ kind: "renamed" }), "i-lucide-pencil-line");
  assert.equal(cardLineText({ kind: "archived", text: "" }), "a archivé la carte");
  assert.equal(cardLineText({ kind: "archived", text: "en double" }), "a archivé la carte : en double");
  assert.equal(cardLineText({ kind: "unarchived", text: "" }), "a désarchivé la carte");
  assert.equal(cardLineText({ kind: "recap", text: "Ce qui a été fait." }), "a écrit le récap : Ce qui a été fait.");
  assert.equal(cardLineIcon({ kind: "recap" }), "i-lucide-scroll-text");
  assert.equal(cardLineText({ kind: "pruned", text: "2 fichiers retirés" }), "a élagué les anciennes versions : 2 fichiers retirés");
  assert.equal(cardLineIcon({ kind: "pruned" }), "i-lucide-scissors");
  assert.equal(cardLineText({ kind: "unarchived", text: "pas en double" }), "a désarchivé la carte : pas en double");
  assert.equal(cardLineText({ kind: "paused", text: "le temps de réfléchir" }), "a mis la carte en pause : le temps de réfléchir");
  assert.equal(cardLineText({ kind: "paused", text: "" }), "a mis la carte en pause");
  assert.equal(cardLineText({ kind: "resumed", text: "" }), "a repris la carte");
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
  state_label: "x", artifact: "", label: "", decision: "", option: "", green: false, note: "", to: 0, ...more,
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
  assert.equal(cardStepText({ visits: [], seconds: 0 }), "—");
  assert.equal(cardStepText({ visits: [{ entered: "", left: null }, { entered: "", left: "" }], seconds: 3600 }), "2 passages · 1 h 00");
  assert.equal(cardStepText({ visits: [{ entered: "", left: null }], seconds: 60 }), "1 passage · 1 min");
});

const shelf = (type: string, ids: number[], more: Partial<CardShelf> = {}): CardShelf => ({
  type, label: type, form: "file", description: "", count: ids.length, awaited: false, open: 0, questions: 0, answered: 0,
  versions: ids.length ? [{ n: 1, validated: 0, proofs: [], decision: null, deposits: ids.map((id) => ({ id, type, label: type, name: "f", at: "", actor: "", actor_name: "", actor_kind: "", questions: [], url: "", plan: false, key: "", config: "", side: "", ref: "", description: "", expect: "", commit: "", commit_at: "", comments: [], pruned: false })), commit: "", commit_at: "" }] : [],
  ...more,
});
const groups = (...types: CardShelf[]): CardGroup[] => [{ label: "", types }];

test("a card's page opens on what waits for the Director, else on what was deposited last, else on its journal", () => {
  assert.equal(cardDefaultTab(groups(shelf("framing", [3]), shelf("demo", [7]))), "demo");   // deposited last
  assert.equal(cardDefaultTab(groups(shelf("framing", [3], { awaited: true }), shelf("demo", [7]))), "framing");
  assert.equal(cardDefaultTab(groups(shelf("framing", [3]), shelf("questions", [5], { form: "questionnaire", open: 2 }))), "questions");
  assert.equal(cardDefaultTab(groups(shelf("framing", [3]), shelf("prototype", [4], { form: "prototype" }), shelf("demo", [7], { awaited: true }))), "demo");   // a verdict on the demo, not the framing or the prototype
  assert.equal(cardDefaultTab(groups(shelf("framing", [3]), shelf("prototype", [4], { form: "prototype" }), shelf("demo", [7]))), "demo");   // a prototype is not asked for once something came after it
  assert.equal(cardDefaultTab(groups(shelf("framing", [3]), shelf("prototype", [4], { form: "prototype" }))), "prototype");
  assert.equal(cardDefaultTab(groups(shelf("framing", [], { awaited: true }))), "journal");   // nothing deposited yet
  assert.equal(cardDefaultTab([]), "journal");
  assert.equal(cardTab("framing", groups(shelf("framing", []), shelf("demo", [7]))), "framing");
  assert.equal(cardTab("ailleurs", groups(shelf("demo", [7]))), "demo");
  assert.equal(cardTab("echange", groups(shelf("demo", [7]))), "echange");   // so is the talk with its orchestrator
  assert.equal(cardTab("diff", groups(shelf("demo", [7]))), "diff");   // the card's own tab, whatever its board declares
  assert.equal(cardTab("journal", groups(shelf("demo", [7]))), "journal");
  assert.equal(cardTab("timeline", groups(shelf("demo", [7]))), "timeline");   // the journal told as time, a tab every card has
});

test("a prototype with no answer opens the page on the prototype, and an answer awaited puts it before a verdict awaited", () => {
  const proto = (decision: boolean) => shelf("proto", [4], { form: "prototype", versions: [{ n: 1, validated: 0, proofs: [], commit: "", commit_at: "", decision: decision ? ({} as never) : null, deposits: shelf("proto", [4]).versions[0]!.deposits }] });
  assert.equal(cardDefaultTab(groups(shelf("framing", [3]), proto(false))), "proto");
  assert.equal(cardDefaultTab(groups(shelf("framing", [3]), proto(true))), "proto");   // deposited last, as before
  assert.equal(cardDefaultTab(groups(shelf("demo", [7]), shelf("framing", [3], { awaited: true }), proto(false))), "proto");
  assert.equal(cardDefaultTab(groups(shelf("framing", [3], { awaited: true }), proto(true), shelf("demo", [9]))), "framing");   // a prototype already answered has no priority
  assert.equal(cardDefaultTab(groups(shelf("framing", [3], { awaited: true }), shelf("questions", [5], { form: "questionnaire", open: 1 }))), "questions");   // the answer first
});

test("an answer is awaited while a questionnaire has open questions: the shelves that wait and their open questions", () => {
  assert.deepEqual(cardAnswerAwaited(groups(shelf("framing", [3]))), []);
  const q = shelf("questions", [5], { form: "questionnaire", open: 2 });
  assert.deepEqual(cardAnswerAwaited(groups(shelf("framing", [3]), q)), [q]);
  assert.deepEqual(cardAnswerAwaited(groups(shelf("questions", [5], { form: "questionnaire", open: 0 }))), []);
});


test("an optional type the page does not carry has no tab: asking for it lands on the default tab, and it is never the default", () => {
  const hidden = groups(shelf("demo", [7]));   // « screens » is optional and has no deposit: the page does not send it
  assert.equal(cardTab("screens", hidden), "demo");
  assert.equal(cardDefaultTab(hidden), "demo");
  assert.equal(cardTab("screens", groups(shelf("demo", [7]), shelf("screens", [9]))), "screens");   // once deposited, it is there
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
  const p = (key: string, config: string, both: boolean) => ({ key, label: key, expect: "e", config, reference: false, validated: false, before: both ? ({ id: 1 } as never) : null, after: both ? ({ id: 2 } as never) : null });
  const proofs = [p("a", "d=m,t=dark", true), p("b", "", false), p("a", "d=x,t=light", false)];
  const keys = cardCaptureKeys(proofs);
  assert.deepEqual(keys.map((k) => [k.key, k.proofs.length]), [["a", 2], ["b", 1]]);
  assert.equal(cardProofsPaired(proofs), 1);
  assert.equal(cardConfigText("device=mobile,theme=dark"), "mobile · dark");
  assert.equal(cardConfigText(""), "sans axe");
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

// ---- the timeline

const row = (o: Partial<CardRow>): CardRow => ({
  at: "2026-11-09T10:00:00Z", kind: "note", text: "", label: "", actor: "", actor_name: "", session: "", session_name: "", run: 0, status: "", seconds: 0,
  cost_usd: null, open: false, friction: false, ...o,
});
const phase = (o: Partial<CardPhase>): CardPhase => ({
  state: "build", label: "Construction", start: "2026-11-09T10:00:00Z", end: "2026-11-09T10:41:00Z", open: false, by: "director", by_name: "director",
  total_s: 2460, split: { work_s: 600, wait_s: 1800, system_s: 60 }, cost_usd: 1.2, rows: [], ...o,
});
const timeline = (o: Partial<CardTimelineView>): CardTimelineView => ({
  card: 1, start: "", end: "", live: true, runs: 0, sessions: 0, interventions: 0, total_s: 3600, split: { work_s: 1500, wait_s: 1800, system_s: 300 }, cost_usd: 1.7, waiting_s: 0,
  friction: [], phases: [], ...o,
});

test("the three parts in whole percents add up to 100, the largest remainders rounding up; none without time", () => {
  assert.deepEqual(cardSplitPct({ work_s: 1, wait_s: 1, system_s: 1 }), { work_s: 34, wait_s: 33, system_s: 33 });
  assert.deepEqual(cardSplitPct({ work_s: 1500, wait_s: 1800, system_s: 300 }), { work_s: 42, wait_s: 50, system_s: 8 });
  assert.deepEqual(cardSplitPct({ work_s: 0, wait_s: 0, system_s: 0 }), { work_s: 0, wait_s: 0, system_s: 0 });
});

test("a phase's bar reads in time, never under 2 % so as to be seen", () => {
  assert.deepEqual([cardPhaseWidth(2460, 2460), cardPhaseWidth(1140, 2460), cardPhaseWidth(1, 2460), cardPhaseWidth(0, 2460), cardPhaseWidth(5, 0)], [100, 46, 2, 0, 0]);
});

test("the first sentence says how long, what it cost, and how long the Director has been awaited", () => {
  const said = (t: CardTimelineView, outcome = "") => cardTimelineSummary(t, outcome).map((p) => (p.bold ? `*${p.text}*` : p.text)).join("");
  assert.equal(said(timeline({})), "En cours depuis *1 h 00*, *$1.70*.");
  assert.equal(said(timeline({ waiting_s: 720, cost_usd: 0 })), "En cours depuis *1 h 00*. Elle t'attend depuis *12 min*.");
  assert.equal(said(timeline({ live: false, split: { work_s: 0, wait_s: 0, system_s: 0 } })), "Archivée après *1 h 00*, *$1.70*.");
});

test("a card that is over says how it ended and how its time was shared, leaving out the parts at zero", () => {
  const said = (t: CardTimelineView, outcome = "") => cardTimelineSummary(t, outcome).map((p) => (p.bold ? `*${p.text}*` : p.text)).join("");
  assert.equal(said(timeline({}), "success"), "Livrée en *1 h 00*, *$1.70*. Elle a attendu ta réponse *30 min* (50 %), travaillé *25 min* (42 %) et attendu le système *5 min* (8 %).");
  assert.equal(said(timeline({ split: { work_s: 600, wait_s: 0, system_s: 600 } }), "failure"), "Fermée après *1 h 00*, *$1.70*. Elle a travaillé *10 min* (50 %) et attendu le système *10 min* (50 %).");
  assert.equal(said(timeline({ live: false })).startsWith("Archivée après"), true);
});

test("the Director's wait hint counts the waits of the rows and names the longest; none when he was never awaited", () => {
  assert.equal(cardWaitHint(timeline({})), "");
  const waits = [phase({ rows: [row({ kind: "wait", seconds: 1800 }), row({ kind: "wait", seconds: 120 })] }), phase({ rows: [row({ kind: "run", seconds: 9000 })] })];
  assert.equal(cardWaitHint(timeline({ phases: waits })), "2 attentes, la plus longue 30 min");
  assert.equal(cardWaitHint(timeline({ phases: [phase({ rows: [row({ kind: "wait", seconds: 60 })] })] })), "1 attente, la plus longue 1 min");
});

test("friction is a chip per kind, toned and counted", () => {
  const chips = cardFrictionChips(timeline({ friction: [{ kind: "failed", count: 2 }, { kind: "long_wait", count: 1 }, { kind: "not_green", count: 3 }] }));
  assert.deepEqual(chips.map((c) => [c.text, c.tone]), [["2 runs en échec", "bad"], ["Attente du Directeur > 20 min", "warn"], ["3 décisions pas vertes", "warn"]]);
});

test("a phase says its state, its window, and unfolds when it is the card's last or it met friction", () => {
  assert.equal(cardPhaseLabel(phase({})), "Construction");
  assert.equal(cardPhaseLabel(phase({ state: "", label: "" })), "Avant son premier état");
  assert.equal(cardPhaseWindow(phase({})), "09/11 10:00 → 10:41");
  assert.equal(cardPhaseWindow(phase({ end: "2026-11-10T09:00:00Z" })), "09/11 10:00 → 10/11 09:00");
  assert.equal(cardPhaseWindow(phase({ open: true })), "09/11 10:00 → maintenant");
  assert.equal(cardPhaseUnfolded(phase({}), false), false);
  assert.equal(cardPhaseUnfolded(phase({}), true), true);
  assert.equal(cardPhaseUnfolded(phase({ rows: [row({ friction: true })] }), false), true);
});

test("a row says a line after who signed it, a run of a session, or a Director's wait, with its icon", () => {
  assert.equal(cardRowText(row({ kind: "decision", actor_name: "director", text: "Verdict : Go" })), "director a décidé : Verdict : Go");
  assert.equal(cardRowText(row({ kind: "question", label: "Question", actor_name: "card-1", text: "Quel tri ?" })), "card-1 Question : Quel tri ?");
  assert.equal(cardRowText(row({ kind: "run", session_name: "card-1", run: 2, status: "running" })), "card-1 · run 2 en cours");
  assert.equal(cardRowText(row({ kind: "run", session_name: "sub", run: 1, status: "odd" })), "sub · run 1 odd");
  assert.equal(cardRowText(row({ kind: "wait", text: "Validation", open: true })), "Attente du Directeur : Validation (en cours)");
  assert.equal(cardRowText(row({ kind: "wait", text: "Validation" })), "Attente du Directeur : Validation");
  assert.deepEqual(
    [row({ kind: "run" }), row({ kind: "run", friction: true }), row({ kind: "wait" }), row({ kind: "decision" }), row({ kind: "question" })].map(cardRowIcon),
    ["i-lucide-terminal", "i-lucide-circle-x", "i-lucide-hourglass", "i-lucide-gavel", "i-lucide-dot"],   // a kind its type declares has the journal's dot
  );
});

test("the main option is the green one, or the first that asks for a note once a note is written", () => {
  const ok = { id: "ok", label: "Go", green: true, note: false }, fix = { id: "fix", label: "Corriger", green: false, note: true }, drop = { ...fix, id: "drop" };
  assert.equal(cardPrimary([ok, fix, drop], ""), "ok");
  assert.equal(cardPrimary([ok, fix, drop], "  "), "ok");
  assert.equal(cardPrimary([ok, fix, drop], "non"), "fix");
  assert.equal(cardPrimary([ok], "non"), "ok");
});

test("a card's trail is its board by its name, itself by its title, and the tab open", () => {
  const card = { id: 3, title: "Le flux", board: "le flux" };
  const groups = [{ label: "Revue", types: [{ type: "demo", label: "La démo" }] }] as unknown as CardGroup[];
  assert.deepEqual(cardCrumbs(card, "Le Flux", "diff", groups), [
    { label: "Le Flux", to: "/boards/le%20flux" },
    { label: "Le flux", to: "/boards/le%20flux/cards/3" },
    { label: "Diff" },
  ]);
  assert.equal(cardCrumbs(card, "", "demo", groups)[0]?.label, "le flux");
  assert.equal(cardCrumbs(card, "x", "demo", groups)[2]?.label, "La démo");
  assert.deepEqual(["journal", "timeline", "echange", "inconnu"].map((t) => cardCrumbs(card, "x", t, [])[2]?.label), ["Journal", "Chronologie", "Échange", "inconnu"]);
});

test("a session of a card is drawn under its card, under its board; a board's master under its board; a free one by its page's crumbs", () => {
  const home = { card: 39, card_title: "Fil d'Ariane", board: "self", board_name: "Self Amélioration" };
  assert.deepEqual(sessionHomeCrumbs(home, "card-39"), [
    { label: "Self Amélioration", to: "/boards/self" },
    { label: "Fil d'Ariane", to: "/boards/self/cards/39" },
    { label: "card-39" },
  ]);
  assert.deepEqual(sessionHomeCrumbs({ card: 0, card_title: "", board: "self", board_name: "" }, "maitre"), [{ label: "self", to: "/boards/self" }, { label: "maitre" }]);
  assert.equal(sessionHomeCrumbs({ card: 0, card_title: "", board: "", board_name: "" }, "libre"), undefined);
  assert.equal(sessionHomeCrumbs(null, "libre"), undefined);
});

const demand = (type: string, more = {}) => ({ state: "validation", state_label: "À valider", type, type_label: type, required: true, deposited: false, missing: true, always: false, description: "", ...more });

test("a type of artifact asked for says how, and whether it is deposited, on its tab; a type nobody asked for says nothing", () => {
  const demands = [demand("shots"), demand("proto", { required: false, missing: false }), demand("plan", { deposited: true, missing: false })];
  assert.equal(cardDemandMark(demands, "shots"), "demandé · obligatoire · manquant");
  assert.equal(cardDemandMark(demands, "proto"), "demandé · facultatif · manquant");
  assert.equal(cardDemandMark(demands, "plan"), "demandé · obligatoire · déposé");
  assert.equal(cardDemandMark(demands, "demo"), "");
});

test("when a type is asked for several steps, the one still missing is the one said", () => {
  const demands = [demand("shots", { deposited: true, missing: false }), demand("shots", { state: "landing" })];
  assert.equal(cardDemandMark(demands, "shots"), "demandé · obligatoire · manquant");
});

test("a demand is told with its step, and that the board asks for the type too (a deposit after the demand is still needed)", () => {
  assert.equal(cardDemandText(demand("shots", { type_label: "Les captures" })), "Les captures · obligatoire · manquant · pour À valider");
  assert.equal(cardDemandText(demand("shots", { type_label: "Le cadrage", deposited: true, missing: false, always: true })), "Le cadrage · obligatoire · déposé · pour À valider · dépôt après la demande exigé aussi par le board");
});

test("a board's icon is drawn as Lucide's", () => {
  assert.equal(cardBoardIcon("rocket"), "i-lucide-rocket");
});

test("a prototype says a choice (with a note, or not) or a note, and nothing else: what is not one is none", () => {
  const choice = { type: "choice", artifact: 12, question: "tri", option: "a" };
  assert.deepEqual(cardPrototypeMessage(choice), choice);
  assert.deepEqual(cardPrototypeMessage({ ...choice, note: "Plutôt celle-ci" }), { ...choice, note: "Plutôt celle-ci" });
  assert.deepEqual(cardPrototypeMessage({ type: "note", text: "Trop dense" }), { type: "note", text: "Trop dense" });
  const none = [
    null, "choice", 3, [], {}, { type: "other" }, { type: "note" }, { type: "note", text: "  " }, { type: "note", text: 3 }, { type: "note", text: "x", extra: 1 },
    { ...choice, extra: 1 }, { ...choice, artifact: "12" }, { ...choice, artifact: 0 }, { ...choice, artifact: 1.5 }, { ...choice, question: "" }, { ...choice, option: 7 },
    { ...choice, note: 4 }, { ...choice, option: "x".repeat(201) }, { ...choice, note: "x".repeat(4001) }, { type: "note", text: "x".repeat(4001) },
  ];
  for (const m of none) assert.equal(cardPrototypeMessage(m), null, JSON.stringify(m)?.slice(0, 60));
});

test("a proposal of a prototype is said with the questionnaire's own words, by the ids when it is not found, and a note as a note", () => {
  const shelf = { versions: [{ deposits: [{ id: 12, questions: [{ id: "tri", text: "Quel tri ?", options: [{ id: "a", label: "Activité" }, { id: "c", label: "Création" }] }] }] }] };
  const groups = [{ label: "Cadrage", types: [shelf] }] as unknown as CardGroup[];
  assert.equal(cardPrototypeProposal({ type: "choice", artifact: 12, question: "tri", option: "c" }, groups), "Le prototype propose : réponse « Création » à « Quel tri ? »");
  assert.equal(cardPrototypeProposal({ type: "choice", artifact: 12, question: "tri", option: "a", note: "Plus clair" }, groups), "Le prototype propose : réponse « Activité » à « Quel tri ? », avec la note « Plus clair »");
  assert.equal(cardPrototypeProposal({ type: "choice", artifact: 99, question: "tri", option: "c" }, groups), "Le prototype propose : réponse « c » à « tri »");
  assert.equal(cardPrototypeProposal({ type: "note", text: "Trop dense" }, groups), "Le prototype propose d'écrire cette note au journal : « Trop dense »");
});

test("a message of the orchestrator not read opens the talk, unless an answer or a verdict awaits, which come first; a `?vue=` is always obeyed", () => {
  const verdict = groups(shelf("framing", [3], { awaited: true }), shelf("demo", [7]));
  assert.equal(cardDefaultTab(groups(shelf("demo", [7])), true), CARD_TALK_TAB);
  assert.equal(cardDefaultTab(groups(shelf("demo", [7])), false), "demo");
  assert.equal(cardDefaultTab(verdict, true), "framing");
  assert.equal(cardDefaultTab(groups(shelf("q", [5], { form: "questionnaire", open: 1 })), true), "q");   // an answer asked comes first
  assert.equal(cardDefaultTab([], true), CARD_TALK_TAB);
  assert.equal(cardTab(undefined, groups(shelf("demo", [7])), CARD_TALK_TAB), CARD_TALK_TAB);   // the fallback the page froze when it opened
  assert.equal(cardTab("demo", groups(shelf("demo", [7])), CARD_TALK_TAB), "demo");
});

test("the pieces of a verdict are the types it is taken on, once each, as the board names them", () => {
  const g = groups(shelf("framing", [3]), shelf("prototype", [4]), shelf("demo", [7]));
  const on = (...types: string[]) => ({ deposits: types.map((type) => ({ type })) }) as never;
  assert.deepEqual(cardVerdictPieces([on("framing", "prototype"), on("framing")], g).map((p) => p.type), ["framing", "prototype"]);
  assert.deepEqual(cardVerdictPieces([on("ailleurs")], g), []);
  assert.deepEqual(cardVerdictPieces([], g), []);
  assert.equal(cardTalkUnread(3, 2), true);
  assert.equal(cardTalkUnread(2, 2), false);
  assert.equal(cardTalkUnread(undefined, 0), false);
});

test("cardArtifactPath builds both addresses: on its board, and with none", () => {
  assert.equal(cardArtifactPath({ id: 3, board: "le flux" }, "framing", 2), "/boards/le%20flux/cards/3/artifacts/framing/2");
  assert.equal(cardArtifactPath({ id: 3, board: "" }, "framing", 2), "/cards/3/artifacts/framing/2");
  assert.equal(cardArtifactPath({ id: 3, board: "x" }, "la démo", 1), "/boards/x/cards/3/artifacts/la%20d%C3%A9mo/1");
});

test("cardArtifactCrumbs ends on the card with the tab, so that up keeps ?vue=", () => {
  const card = { id: 3, title: "Le flux", board: "le flux" };
  const crumbs = cardArtifactCrumbs(card, "Le Flux", "framing", "Le cadrage", 2);
  assert.deepEqual(crumbs, [
    { label: "Le Flux", to: "/boards/le%20flux" },
    { label: "Le flux", to: "/boards/le%20flux/cards/3" },
    { label: "Le cadrage", to: "/boards/le%20flux/cards/3?vue=framing" },
    { label: "version 2" },
  ]);
  assert.equal(parentPath(crumbs), "/boards/le%20flux/cards/3?vue=framing");
  const free = cardArtifactCrumbs({ ...card, board: "" }, "", "framing", "Le cadrage", 1);
  assert.deepEqual(free.map((c) => c.label), ["Observabilité", "Cartes", "Le flux", "Le cadrage", "version 1"]);
  assert.equal(parentPath(free), "/cards/3?vue=framing");
});

test("card commands declare card.artifact.open with f, given only with an act", () => {
  assert.deepEqual(CARD_COMMANDS.list.find((c) => c.id === "card.artifact.open")?.keys, ["f"]);
  assert.equal(cardActs()["card.artifact.open"], undefined);
  const open = () => {};
  assert.equal(cardActs(undefined, open)["card.artifact.open"], open);
});

test("every form has a page of its own but a link, which only points elsewhere", () => {
  assert.deepEqual(["file", "captures", "link", "prototype", "questionnaire"].map((form) => cardArtifactHasPage({ form })), [true, true, false, true, true]);
});

test("drafts are read back whole or not at all: what is not sound is left out", () => {
  const ok = { answers: { 7: { mobile: { option: "keep", other: false, note: "" }, bad: { option: 1 } } }, captures: { "board|mobile": { artifact: 4, validated: true, text: "" }, nope: { artifact: "4" } } };
  assert.deepEqual(cardDraftsRead(JSON.stringify(ok)), { answers: { 7: { mobile: ok.answers[7].mobile } }, captures: { "board|mobile": ok.captures["board|mobile"] } });
  for (const raw of [null, "not json", "[]", "3", JSON.stringify({ answers: 1, captures: [] })]) assert.deepEqual(cardDraftsRead(raw), { answers: {}, captures: {} });
});

test("author message cites type, version and name", () => {
  assert.equal(cardAuthorMessage({ id: 77 }, "framing", 2, "cadrage.md"), "À propos de ton artefact « cadrage.md » (framing, version 2, carte 77) : ");
});

test("a line comment key tells line from line, and artifact from artifact", () => {
  assert.notEqual(cardLineKey({ artifact: 5, line: 12 }), cardLineKey({ artifact: 5, line: 13 }));
  assert.notEqual(cardLineKey({ artifact: 5, line: 12 }), cardLineKey({ artifact: 6, line: 12 }));
  assert.equal(cardLineKey({ artifact: 5, line: 12 }), "5:12");
  assert.notEqual(cardLineStore("42", 5), cardLineStore("42", 6));
  assert.notEqual(cardLineStore("42", 5), cardLineStore("43", 5));
});

test("a line queue is read back whole or not at all, and only a file has a margin", () => {
  assert.deepEqual(cardLineQueue(JSON.stringify([{ artifact: 5, line: 12, text: "Pourquoi ?" }, { artifact: 5, line: 0, text: "entier" }, { line: 3, text: "sans artefact" }, 7])), [{ artifact: 5, line: 12, text: "Pourquoi ?" }]);
  assert.deepEqual(cardLineQueue("pas du json"), []);
  assert.deepEqual(cardLineQueue(null), []);
  assert.ok(cardLineCommentable("file"));
  for (const form of ["captures", "prototype", "questionnaire", "link"]) assert.ok(!cardLineCommentable(form), form);
});

// ---- the rail

const linkType = { type: "pr", label: "La PR", form: "link", count: 1, versions: [{ n: 1, deposits: [{ id: 7, type: "pr", name: "https://x/pull/7", url: "https://x/pull/7", at: "" }] }] };
const fileType = { type: "framing", label: "Le cadrage", form: "file", count: 2, versions: [{ n: 1, deposits: [{ id: 3, at: "2026-11-14T10:00:00Z" }] }, { n: 2, deposits: [{ id: 5, at: "2026-11-14T11:00:00Z" }] }] };
const railGroups = [{ label: "", types: [fileType, linkType] }] as unknown as CardGroup[];

test("a pull request is a link the board says is one, with its title from GitHub", () => {
  assert.deepEqual(cardPulls(railGroups, {}), []);
  assert.deepEqual(cardPulls(railGroups, { 7: { id: 7, pull: true, state: "open", title: "Le rail" } }), [{ id: 7, title: "Le rail", url: "https://x/pull/7", state: "open" }]);
  assert.deepEqual(cardPulls(railGroups, { 7: { id: 7, pull: false, state: "", title: "" } }), []);   // a link that is no pull request
});

test("the rail offers the gesture that is waited for: answer, decide, else open the pull request; none for an archived card", () => {
  const open = { 7: { id: 7, pull: true, state: "open", title: "" } };
  const card = (word: string, archived_at: string | null = null) => ({ card: { archived_at }, activity: { word }, awaited: [], groups: railGroups }) as Record<string, unknown> as never;
  assert.equal(cardRailAction(card("running"), {}), null);
  assert.deepEqual(cardRailAction(card("running"), open), { label: "Ouvrir la PR", href: "https://x/pull/7" });
  assert.equal(cardRailAction(card("running", "2026-11-14T10:00:00Z"), open), null);
  const asked = [{ label: "", types: [{ ...fileType, open: 2 }] }] as unknown as CardGroup[];
  assert.deepEqual(cardRailAction({ ...(card("asks") as Record<string, unknown>), groups: asked } as never, open), { label: "Répondre", tab: "framing" });
  assert.equal(cardRailAction(card("asks"), open), null);   // nothing to open: no gesture
  const verdict = { ...(card("awaits") as Record<string, unknown>), awaited: [{ deposits: [{ type: "framing" }] }] };
  assert.deepEqual(cardRailAction(verdict as never, open), { label: "Décider", tab: "framing" });
});

test("the course says where the card is among its states", () => {
  const stage = (statuses: string[]) => ({ steps: statuses.map((status, i) => ({ state: `s${i}`, label: `S${i}`, status })) }) as never;
  assert.deepEqual(cardRailCourse([stage(["visited", "current"]), stage(["never", "never", "never"])]), { at: 2, of: 5, label: "S1" });
  assert.equal(cardRailCourse([stage(["never"])]), null);
});

test("what it holds is each type's last version and when; the links are the pull requests'", () => {
  assert.deepEqual(cardRailArtifacts(railGroups), [{ type: "framing", label: "Le cadrage", version: 2, at: "2026-11-14T11:00:00Z" }]);
});

test("the cost splits in a bar by part, the models in a line", () => {
  const cost = { total_usd: 10, parts: [{ part: "orchestrator", agent: "o", count: 1, cost_usd: 6 }, { part: "delegation", agent: "a", count: 1, cost_usd: 1 }, { part: "delegation", agent: "b", count: 1, cost_usd: 3 }],
    families: [{ family: "sonnet", cost_usd: 8, estimated: false }, { family: "opus", cost_usd: 2, estimated: true }] } as unknown as Parameters<typeof cardRailCost>[0];
  const r = cardRailCost(cost);
  assert.deepEqual(r.parts.map((p) => [p.part, p.cost_usd, p.pct]), [["orchestrator", 6, 60], ["delegation", 4, 40]]);
  assert.equal(r.models, "Sonnet 80 % · Opus (estimé) 20 %");
  assert.deepEqual(cardRailCost({ total_usd: 0, parts: [], families: [] } as never), { parts: [], models: "" });
});

test("the metrics are the timeline's figures", () => {
  const m = cardRailMetrics({ split: { work_s: 3600, wait_s: 120, system_s: 0 }, runs: 9, sessions: 3, interventions: 4 } as never);
  assert.deepEqual(m.map((x) => x.label), ["Temps de travail", "Attente du Directeur", "Runs", "Sessions", "Interventions du Directeur"]);
  assert.deepEqual(m.slice(2).map((x) => x.value), ["9", "3", "4"]);
});

test("an artifact is a video by its name, never an image or a text", () => {
  assert.equal(cardArtifactIsVideo({ name: "parcours.MP4" }), true);
  assert.equal(cardArtifactIsVideo({ name: "parcours.webm" }), true);
  assert.equal(cardArtifactIsVideo({ name: "demo.gif" }), false);
  assert.equal(cardArtifactIsVideo({ name: "cadrage.md" }), false);
});

test("the version shown is the one asked for when the type has it, else the newest, with no error", () => {
  const versions = [{ n: 1 }, { n: 2 }, { n: 3 }];
  assert.equal(cardVersionShown(undefined, versions), 3);
  assert.equal(cardVersionShown("1", versions), 1);
  assert.equal(cardVersionShown(["2", "1"], versions), 3, "an array is not a version");
  for (const bad of ["9", "0", "x", "", "1.5", null]) assert.equal(cardVersionShown(bad, versions), 3, String(bad));
  assert.equal(cardVersionShown(2, versions), 2, "a number, as the page gives it");
  assert.equal(cardVersionShown(9, versions), 3);
  assert.equal(cardVersionShown("1", []), 0, "nothing deposited");
});

test("the version shown is pinned to the newest known when the page opened, so that a version that arrives moves nothing", () => {
  const versions = [{ n: 1 }, { n: 2 }, { n: 3 }];
  assert.equal(cardVersionShown(undefined, versions, 2), 2);
  assert.equal(cardVersionShown("x", versions, 2), 2, "an unreadable ask falls back to the pinned one");
  assert.equal(cardVersionShown("1", versions, 2), 1, "what is asked wins");
  assert.equal(cardVersionShown("3", versions, 2), 3);
  assert.equal(cardVersionShown(undefined, versions, 9), 3, "a known version the type does not have is the newest");
  assert.equal(cardVersionShown(undefined, versions, 0), 3);
});

test("the fresh versions are those numbered above the newest known", () => {
  const versions = [{ n: 1 }, { n: 2 }, { n: 3 }];
  assert.deepEqual(cardVersionsFresh(versions, 1), [2, 3]);
  assert.deepEqual(cardVersionsFresh(versions, 3), []);
  assert.deepEqual(cardVersionsFresh(versions, 0), [], "nothing is known yet, nothing is new");
});

test("a version is ok when its decision is green, bad when it is not, awaited when it is the current one and a decision awaits", () => {
  const decided = (green: boolean) => ({ n: 1, decision: { green } }) as never;
  const open = { n: 2, decision: null } as never;
  assert.equal(cardVersionState({ awaited: false, versions: [] }, decided(true)), "ok");
  assert.equal(cardVersionState({ awaited: true, versions: [] }, decided(false)), "bad");
  assert.equal(cardVersionState({ awaited: true, versions: [{ n: 1 }, { n: 2 }] }, open), "awaited");
  assert.equal(cardVersionState({ awaited: true, versions: [{ n: 1 }, { n: 2 }] }, { n: 1, decision: null } as never), undefined, "an older version awaits nothing");
  assert.equal(cardVersionState({ awaited: false, versions: [{ n: 2 }] }, open), undefined);
});

const R =(kind: CardDiffRow["kind"], old: number | null, nw: number | null): CardDiffRow => ({ kind, old, new: nw, text: `t${old}/${nw}` });
const DIFF_ROWS = [R("hunk", null, null), R("ctx", 4, 4), R("del", 5, null), R("del", 6, null), R("add", null, 5), R("add", null, 6), R("add", null, 7), R("ctx", 8, 9), R("add", null, 11)];

test("a range of lines is the two ends put in order, on one side, with no line missing between them", () => {
  const n = (line: number) => ({ line, side: "new" as const });
  const o = (line: number) => ({ line, side: "old" as const });
  assert.deepEqual(cardSpotRange(DIFF_ROWS, n(5), n(7)), { line: 5, end_line: 7, side: "new" });
  assert.deepEqual(cardSpotRange(DIFF_ROWS, n(7), n(5)), { line: 5, end_line: 7, side: "new" }, "upwards is accepted");
  assert.deepEqual(cardSpotRange(DIFF_ROWS, n(6), n(6)), { line: 6, end_line: 6, side: "new" }, "one line is a range of one");
  assert.deepEqual(cardSpotRange(DIFF_ROWS, n(4), n(7)), { line: 4, end_line: 7, side: "new" }, "removed lines between are not in it");
  assert.deepEqual(cardSpotRange(DIFF_ROWS, o(5), o(6)), { line: 5, end_line: 6, side: "old" });
  assert.equal(cardSpotRange(DIFF_ROWS, n(5), o(6)), null, "two sides");
  assert.equal(cardSpotRange(DIFF_ROWS, n(9), n(11)), null, "a hole in the numbering (10)");
  assert.equal(cardSpotRange(DIFF_ROWS, n(5), n(30)), null, "an end outside the diff");
  assert.deepEqual(cardSpotRange(DIFF_ROWS, o(4), o(6)), { line: 4, end_line: 6, side: "old" }, "a context row has both numbers");
  assert.equal(cardSpotRange(DIFF_ROWS, o(6), o(8)), null, "old 7 is not in the diff");
});

test("a range is written as its first line alone, or as first–last", () => {
  assert.equal(cardSpanText({ line: 10 }), "10");
  assert.equal(cardSpanText({ line: 10, end_line: 10 }), "10");
  assert.equal(cardSpanText({ line: 10, end_line: 14 }), "10–14");
  assert.equal(cardSpanText({ line: 10, end_line: 14 }, "-"), "10-14");
});

test("a queue kept before ranges is read back, and a range that cannot be one is dropped", () => {
  const c = { path: "a.py", line: 3, side: "new", text: "x" };
  const kept = cardReviewQueue(JSON.stringify([c, { ...c, end_line: 5 }, { ...c, end_line: 3 }, { ...c, end_line: 2 }, { ...c, end_line: "5" }, { ...c, end_line: 5.5 }, { ...c, end_line: null }]));
  assert.deepEqual(kept.map((x) => x.end_line), [undefined, 5, 3, null], "an end before the start, or not a whole number, leaves the comment out");
});
