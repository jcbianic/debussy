import { test } from "node:test";
import assert from "node:assert/strict";
import { CONSOLE_COMMANDS } from "../../../../app/utils/keys.ts";
import { cardBoardIcon, cardDemandMark, cardDemandText, cardCrumbs, sessionHomeCrumbs, cardCaptureKeys, cardCaptureSteps, cardStepState, cardStepsTally, cardStepSaid, cardCaptureKeyRows, cardCaptureKeyMatches, cardCaptureKeyJump, cardConfigIcons, cardConfigsShown, cardSweepAt, cardConfigText, cardProofsPaired, cardArtifactIsDiff, cardFileName, cardArtifactIsImage, cardArtifactIsVideo, cardArtifactIsMarkdown, cardLinkState, cardLinkStates, cardLinkWhere, cardArtifactIsText, cardDefaultTab, cardAnswerAwaited, cardTab, cardArtifactUrl, cardFileUrl, cardArtifactPath, cardArtifactHasPage, cardDraftsRead, cardArtifactCrumbs, cardTabPath, cardAuthorMessage, CARD_COMMANDS, cardActs, cardCanChoose, cardMainOption, cardOptionQuiet, cardConsequences, cardDecisionOn, cardHome, cardOutcomeText, cardPath, cardRedirectPath, cardRetypeText, cardsListQuery, cardsShown, cardsShownQuery, cardFrictionChips, cardJobCells, cardPhaseLabel, cardPhaseUnfolded, cardPhaseWidth, cardPhaseWindow, cardRowIcon, cardRowText, cardSplitPct, cardTimelineSummary, cardWaitHint, cardPrototypeMessage, cardPrototypeProposal, cardVerdictPieces, cardTalkUnread, CARD_TALK_TAB, cardFeedbackRead, cardFeedbackStore, cardFeedbackAdded, cardFeedbackGroups, cardFeedbackTo, cardFeedbackPath, cardLineCommentable, cardPulls, cardRailAction, cardRailCourse, cardRailCost, cardCostPartLabel, cardRailTargets, cardRailMetrics, cardVersionShown, cardVersionState, cardVersionsFresh, cardQualityRows, CARD_ARTIFACT_COMMANDS, cardContextKey, cardContextKeys, cardContextsToggled, cardContextDeposit, cardArtifactIsSvg, cardArtifactViewed, cardReviewQueue, cardSpanText, cardSpotRange, cardAheadText, cardCourseRows, cardOpensStages, cardLandings, cardCourseStep, CARD_METRICS_TAB, cardForYou, cardForYouTidy, cardForYouDone, cardForYouNext, cardLinkSource, cardTextUnits, cardUnitAt, cardUnitRange, cardUnitStep, cardNotesByUnit, cardWholeCommentable, cardVideoAt, cardStateList, cardStateListQuery, cardsFrozen, cardZoneOf, cardZones, cardZoneText, cardZoneValid, cardZoneFrame, cardZoneZoom, cardDiffWarned, cardDraftTyped } from "./cards.ts";
import { parentPath } from "../../../../app/utils/nav.ts";
import { AWAITED, WAITING, DAG, DEMO, FRAMING, PR, QUESTIONS, QUESTIONS_WIDE } from "../../test/fixtures.ts";
import type { CardCourseRow, CardDetail, CardDiffRow, CardGroup, CardPhase, CardRow, CardShelf, CardTimelineView } from "./cards.ts";
import { tongueOf } from "../../../../test/i18n.ts";
const FR_TONGUE = tongueOf("fr");

test("a card's address is /cards/<n>, with a board or none; its home is where the board shows it", () => {
  assert.equal(cardPath({ id: 3 }), "/cards/3");
  assert.equal(cardPath({ id: 4 }), "/cards/4");
  assert.equal(cardHome({ board: "le flux" }), "/boards/le%20flux");
  assert.equal(cardHome({ board: "" }), "/observability/cards");
});

test("the old address leads to /cards/<n>, artifacts included, whatever the board", () => {
  assert.equal(cardRedirectPath({ id: "5" }), "/cards/5");
  assert.equal(cardRedirectPath({ id: "5", type: "framing", n: "2" }), "/cards/5/artifacts/framing/2");
  assert.equal(cardRedirectPath({ id: "5", type: "la démo", n: "1" }), "/cards/5/artifacts/la%20d%C3%A9mo/1");
});

test("an artifact is served by its line, and shown when it is an image", () => {
  assert.equal(cardArtifactUrl(3, 7), "/api/cards/3/artifacts/7");
  assert.equal(cardFileUrl(3, "a1b2-photo 1.png"), "/api/cards/3/files/a1b2-photo%201.png");   // a file of the card's brief, by its name
  assert.equal(cardArtifactIsImage({ name: "capture.PNG" }), true);
  assert.equal(cardArtifactIsImage({ name: "demo.gif" }), true);
  assert.equal(cardArtifactIsImage({ name: "cadrage.md" }), false);
});

test("an option that asks for a note is chosen once it is written", () => {
  assert.equal(cardCanChoose({ id: "go", label: "Go", green: true, note: false }, ""), true);
  assert.equal(cardCanChoose({ id: "fix", label: "Corriger", green: false, note: true }, "  "), false);
  assert.equal(cardCanChoose({ id: "fix", label: "Corriger", green: false, note: true }, "Trop lent."), true);
});

test("the main option is the green one while the note is empty, the first that asks for a note once one is written", () => {
  const go = { id: "go", label: "Go", green: true, note: false };
  const revise = { id: "revise", label: "Réviser", green: false, note: true };
  const drop = { id: "drop", label: "Abandonner", green: false, note: true };
  assert.equal(cardMainOption([go, revise, drop], "")?.id, "go");
  assert.equal(cardMainOption([go, revise, drop], "  \n ")?.id, "go");
  assert.equal(cardMainOption([go, revise, drop], "Trop lent.")?.id, "revise");   // never « Abandonner », declared after
  assert.equal(cardMainOption([go], "Trop lent.")?.id, "go");   // no option that asks for a note
  assert.equal(cardMainOption([revise], ""), undefined);   // no green one, nothing written
});

test("an option is quiet when it is neither the green one nor the first that asks for a note", () => {
  const go = { id: "go", label: "Go", green: true, note: false };
  const revise = { id: "revise", label: "Réviser", green: false, note: true };
  const drop = { id: "drop", label: "Abandonner", green: false, note: true };
  const ok = { id: "ok", label: "Validé", green: true, note: false };
  const fix = { id: "fix", label: "Corriger", green: false, note: true };
  const quiet = (options: typeof go[]) => options.filter((o) => cardOptionQuiet(options, o.id)).map((o) => o.id);
  assert.deepEqual(quiet([go, revise, drop]), ["drop"]);
  assert.deepEqual(quiet([ok, fix]), []);
  assert.deepEqual(quiet([go, drop, revise]), ["revise"]);   // the second one that asks for a note
  assert.equal(cardOptionQuiet([go, revise, drop], "nothing"), false);   // unknown: not quiet
});

test("the list shows the cards not archived, or the archived ones alone, as the URL says", () => {
  assert.equal(cardsShown({}), "current");
  assert.equal(cardsShown({ archived: "1" }), "archived");
  assert.equal(cardsShown({ archived: ["true"] }), "archived");
  assert.equal(cardsShown({ archived: "non" }), "current");
  assert.equal(cardsShown({ mine: "1" }), "mine");   // « À vous »: the cards that await the Director
  assert.equal(cardsShown({ mine: "1", archived: "1" }), "archived");
  assert.deepEqual(cardsShownQuery("mine"), { mine: "1" });
  assert.deepEqual(cardsListQuery("mine"), { limit: 200 });
  assert.deepEqual(cardsShownQuery("current"), {});
  assert.deepEqual(cardsShownQuery("archived"), { archived: "1" });
  assert.deepEqual(cardsListQuery("current"), { limit: 200 });
  assert.deepEqual(cardsListQuery("archived"), { limit: 200, archived: "true" });
});

test("« Gelées » is the cards put aside, read from the same word of activity as the pill; the archive wins over it", () => {
  assert.equal(cardsShown({ frozen: "1" }), "frozen");
  assert.equal(cardsShown({ frozen: "1", archived: "1" }), "archived");
  assert.equal(cardsShown({ frozen: "1", mine: "1" }), "mine");
  assert.deepEqual(cardsShownQuery("frozen"), { frozen: "1" });
  assert.deepEqual(cardsListQuery("frozen"), { limit: 200 });   // frozen cards are not archived: the same list, filtered by activity
  const cards = [{ id: 1 }, { id: 2 }, { id: 3 }] as { id: number }[];
  assert.deepEqual(cardsFrozen(cards, { 1: { word: "paused" }, 2: { word: "working" } }).map((c) => c.id), [1]);
});

const shelf = (type: string, ids: number[], more: Partial<CardShelf> = {}): CardShelf => ({
  type, label: type, form: "file", description: "", count: ids.length, awaited: false, open: 0, questions: 0, answered: 0,
  versions: ids.length ? [{ n: 1, conform: 0, adjust: 0, proofs: [], decision: null, deposits: ids.map((id) => ({ id, type, label: type, name: "f", at: "", actor: "", actor_name: "", actor_kind: "", questions: [], url: "", plan: false, key: "", config: "", side: "", ref: "", description: "", expect: "", commit: "", commit_at: "", path: "", comments: [], nodes: [], tally: {}, pruned: false, recipe: "", recipe_label: "", job: 0 })), commit: "", commit_at: "" }] : [],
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
  assert.equal(cardTab("echange", groups(shelf("demo", [7]))), "echange");   // so is the talk with its handler
  assert.equal(cardTab("diff", groups(shelf("demo", [7]))), "diff");   // the card's own tab, whatever its board declares
  assert.equal(cardTab("journal", groups(shelf("demo", [7]))), "journal");
  assert.equal(cardTab("timeline", groups(shelf("demo", [7]))), "timeline");   // the journal told as time, a tab every card has
});

test("a prototype with no answer opens the page on the prototype, and an answer awaited puts it before a verdict awaited", () => {
  const proto = (decision: boolean) => shelf("proto", [4], { form: "prototype", versions: [{ n: 1, conform: 0, adjust: 0, proofs: [], commit: "", commit_at: "", decision: decision ? ({} as never) : null, deposits: shelf("proto", [4]).versions[0]!.deposits }] });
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

test("a Mermaid source is text and no image; an SVG is an image and no text", () => {
  assert.equal(cardArtifactIsText({ name: "archi.mmd" }), true);
  assert.equal(cardArtifactIsImage({ name: "archi.mmd" }), false);
  assert.equal(cardArtifactIsImage({ name: "archi.svg" }), true);
  assert.equal(cardArtifactIsText({ name: "archi.svg" }), false);
});

test("a type the board refuses says why, and where a card stands is said in words", () => {
  assert.equal(cardRetypeText({ type: "vite", label: "Vite", refused: "" }), "Vite");
  assert.equal(cardRetypeText({ type: "vite", label: "Vite", refused: "pas par doing" }), "Vite — pas par doing");
  assert.deepEqual(["success", "failure", ""].map((o) => cardOutcomeText(o, FR_TONGUE)), ["finie, réussie", "finie, échouée", "en cours"]);
});

test("a version's proofs are grouped by key in the plan's order, a config is read as words, and the zoom steps stop at its ends", () => {
  const p = (key: string, config: string, both: boolean) => ({ key, label: key, expect: "e", config, reference: false, mark: null, before: both ? ({ id: 1 } as never) : null, after: both ? ({ id: 2 } as never) : null });
  const proofs = [p("a", "d=m,t=dark", true), p("b", "", false), p("a", "d=x,t=light", false)];
  const keys = cardCaptureKeys(proofs);
  assert.deepEqual(keys.map((k) => [k.key, k.proofs.length]), [["a", 2], ["b", 1]]);
  assert.equal(cardProofsPaired(proofs), 1);
  assert.equal(cardConfigText("device=mobile,theme=dark", FR_TONGUE), "mobile · dark");
  assert.equal(cardConfigText("", FR_TONGUE), "sans axe");
});

test("the curtain is placed as a rounded per cent of the frame, kept between 0 and 100, and 50 when the frame has no width", () => {
  const rect = { left: 100, width: 200 };
  assert.equal(cardSweepAt(160, rect), 30);
  assert.equal(cardSweepAt(251, rect), 76);
  assert.equal(cardSweepAt(50, rect), 0);
  assert.equal(cardSweepAt(900, rect), 100);
  assert.equal(cardSweepAt(10, { left: 0, width: 0 }), 50);
});

test("a pull request's state is said and tinted; a state GitHub did not give is not", () => {
  assert.deepEqual(["open", "merged", "closed"].map((s) => cardLinkState(s, FR_TONGUE)), [{ label: "Ouverte", tone: "ok" }, { label: "Fusionnée", tone: "active" }, { label: "Fermée", tone: "bad" }]);
  assert.equal(cardLinkState("", FR_TONGUE), null);
  assert.equal(cardLinkState("toString", FR_TONGUE), null);
});

test("a link's source is said by its icon and its label, an unknown source as a link", () => {
  const said = (kind: string) => cardLinkSource(kind, FR_TONGUE);
  assert.deepEqual(["pull", "notion", "claude", "link"].map(said), [
    { icon: "i-lucide-git-pull-request", label: "PR GitHub" },
    { icon: "i-debussy-notion", label: "Notion" },
    { icon: "i-debussy-claude", label: "Claude" },
    { icon: "i-lucide-link", label: "Lien" },
  ]);
  assert.deepEqual(said("figma"), said("link"));
  assert.deepEqual(said("toString"), said("link"));
  assert.equal(cardLinkSource("pull", tongueOf("en")).label, "GitHub PR");
});

test("the states of the links are told by their line of the journal, and a link's address is shown short", () => {
  assert.deepEqual(cardLinkStates([{ id: 3, kind: "pull", state: "open", title: "A" }, { id: 8, kind: "link", state: "", title: "" }]), { 3: { id: 3, kind: "pull", state: "open", title: "A" }, 8: { id: 8, kind: "link", state: "", title: "" } });
  assert.equal(cardLinkWhere("https://github.com/acme/produit/pull/12/"), "github.com/acme/produit/pull/12");
});

test("a changed file is drawn by its name and the folder it is in", () => {
  assert.deepEqual(cardFileName("/w/core/a.py"), { name: "a.py", dir: "/w/core" });
  assert.deepEqual(cardFileName("a.py"), { name: "a.py", dir: "" });
});

// ---- the timeline

const row = (o: Partial<CardRow>): CardRow => ({
  at: "2026-11-09T10:00:00Z", kind: "note", text: "", label: "", actor: "", actor_name: "", session: "", session_name: "", run: 0, status: "", seconds: 0,
  cost_usd: null, open: false, friction: false, job: 0, code: null, queued_s: 0, long_queue: false, detached: true, ...o,
});
const phase = (o: Partial<CardPhase>): CardPhase => ({
  state: "build", label: "Construction", start: "2026-11-09T10:00:00Z", end: "2026-11-09T10:41:00Z", open: false, by: "director", by_name: "director",
  total_s: 2460, split: { work_s: 600, job_run_s: 0, job_queued_s: 0, wait_s: 1800, system_s: 60 }, cost_usd: 1.2, rows: [], ...o,
});
const timeline = (o: Partial<CardTimelineView>): CardTimelineView => ({
  card: 1, start: "", end: "", live: true, runs: 0, sessions: 0, interventions: 0, total_s: 3600, split: { work_s: 1500, job_run_s: 0, job_queued_s: 0, wait_s: 1800, system_s: 300 }, cost_usd: 1.7, waiting_s: 0,
  friction: [], phases: [], ...o,
});

test("the five parts in whole percents add up to 100, the largest remainders rounding up; none without time", () => {
  const split = (work_s: number, job_run_s: number, job_queued_s: number, wait_s: number, system_s: number) => ({ work_s, job_run_s, job_queued_s, wait_s, system_s });
  assert.deepEqual(cardSplitPct(split(1, 1, 1, 1, 1)), split(20, 20, 20, 20, 20));
  assert.deepEqual(cardSplitPct(split(1, 1, 1, 0, 0)), split(34, 33, 33, 0, 0));
  assert.deepEqual(cardSplitPct(split(1500, 300, 120, 1800, 300)), { work_s: 37, job_run_s: 8, job_queued_s: 3, wait_s: 45, system_s: 7 });
  assert.deepEqual(cardSplitPct(split(0, 0, 0, 0, 0)), split(0, 0, 0, 0, 0));
  for (const x of [split(7, 11, 13, 17, 19), split(1, 2, 3, 4, 5), split(1, 0, 0, 0, 2)]) assert.equal(Object.values(cardSplitPct(x)).reduce((a, n) => a + n, 0), 100);
});

test("a phase's bar reads in time, never under 2 % so as to be seen", () => {
  assert.deepEqual([cardPhaseWidth(2460, 2460), cardPhaseWidth(1140, 2460), cardPhaseWidth(1, 2460), cardPhaseWidth(0, 2460), cardPhaseWidth(5, 0)], [100, 46, 2, 0, 0]);
});

test("the first sentence says how long, what it cost, and how long the Director has been awaited", () => {
  const said = (t: CardTimelineView, outcome = "") => cardTimelineSummary(t, outcome, FR_TONGUE).map((p) => (p.bold ? `*${p.text}*` : p.text)).join("");
  assert.equal(said(timeline({})), "En cours depuis *1 h 00*, *$1.70*.");
  assert.equal(said(timeline({ waiting_s: 720, cost_usd: 0 })), "En cours depuis *1 h 00*. Elle t'attend depuis *12 min*.");
  assert.equal(said(timeline({ live: false, split: { work_s: 0, job_run_s: 0, job_queued_s: 0, wait_s: 0, system_s: 0 } })), "Archivée après *1 h 00*, *$1.70*.");
});

test("a card that is over says how it ended and how its time was shared, leaving out the parts at zero", () => {
  const said = (t: CardTimelineView, outcome = "") => cardTimelineSummary(t, outcome, FR_TONGUE).map((p) => (p.bold ? `*${p.text}*` : p.text)).join("");
  assert.equal(said(timeline({}), "success"), "Livrée en *1 h 00*, *$1.70*. Elle a travaillé *25 min* (42 %), attendu ta réponse *30 min* (50 %) et attendu le système *5 min* (8 %).");
  const five = { work_s: 1500, job_run_s: 300, job_queued_s: 120, wait_s: 1500, system_s: 180 };
  assert.equal(said(timeline({ split: five }), "success"), "Livrée en *1 h 00*, *$1.70*. Elle a travaillé *25 min* (42 %), exécuté ses jobs *5 min* (8 %), attendu la file des jobs *2 min* (3 %), attendu ta réponse *25 min* (42 %) et attendu le système *3 min* (5 %).");
  assert.equal(said(timeline({ split: { work_s: 600, job_run_s: 0, job_queued_s: 0, wait_s: 0, system_s: 600 } }), "failure"), "Fermée après *1 h 00*, *$1.70*. Elle a travaillé *10 min* (50 %) et attendu le système *10 min* (50 %).");
  assert.equal(said(timeline({ live: false })).startsWith("Archivée après"), true);
});

test("the Director's wait hint counts the waits of the rows and names the longest; none when he was never awaited", () => {
  assert.equal(cardWaitHint(timeline({}), FR_TONGUE), "");
  const waits = [phase({ rows: [row({ kind: "wait", seconds: 1800 }), row({ kind: "wait", seconds: 120 })] }), phase({ rows: [row({ kind: "run", seconds: 9000 })] })];
  assert.equal(cardWaitHint(timeline({ phases: waits }), FR_TONGUE), "2 attentes, la plus longue 30 min");
  assert.equal(cardWaitHint(timeline({ phases: [phase({ rows: [row({ kind: "wait", seconds: 60 })] })] }), FR_TONGUE), "1 attente, la plus longue 1 min");
});

test("friction is a chip per kind, toned and counted", () => {
  const chips = cardFrictionChips(timeline({ friction: [{ kind: "failed", count: 2 }, { kind: "long_wait", count: 1 }, { kind: "not_green", count: 3 }] }), FR_TONGUE);
  assert.deepEqual(chips.map((c) => [c.text, c.tone]), [["2 runs en échec", "bad"], ["Attente du Directeur > 20 min", "warn"], ["3 décisions pas vertes", "warn"]]);
});

test("a job's friction is two chips: the jobs that failed (bad) and the jobs that waited over 20 minutes (warn)", () => {
  const chips = cardFrictionChips(timeline({ friction: [{ kind: "job_failed", count: 2 }, { kind: "long_queue", count: 1 }] }), FR_TONGUE);
  assert.deepEqual(chips.map((c) => [c.text, c.tone]), [["2 jobs en échec", "bad"], ["Job > 20 min en file", "warn"]]);
  assert.deepEqual(cardFrictionChips(timeline({ friction: [{ kind: "job_failed", count: 1 }, { kind: "long_queue", count: 3 }] }), FR_TONGUE).map((c) => c.text), ["1 job en échec", "3 jobs > 20 min en file"]);
});

test("a job row says its number, its command and how it ended, in the words of the queue's tab, and a job is a cog (a cross when it failed)", () => {
  const job = (o: Partial<CardRow>) => row({ kind: "job", job: 12, text: "pytest -q", ...o });
  const said = (status: string, extra: Partial<CardRow> = {}) => cardRowText(job({ status, ...extra }), FR_TONGUE);
  assert.deepEqual(
    [said("queued"), said("running"), said("ok", { code: 0 }), said("failed", { code: 1 }), said("expired"), said("memory"), said("lost"), said("cancelled")],
    [
      "Job 12 pytest -q · en file", "Job 12 pytest -q · en cours", "Job 12 pytest -q · terminé", "Job 12 pytest -q · échoué (code 1)",
      "Job 12 pytest -q · délai dépassé", "Job 12 pytest -q · tué : mémoire", "Job 12 pytest -q · perdu", "Job 12 pytest -q · annulé",
    ],
  );
  assert.equal(cardRowText(job({ status: "failed", code: 1 }), tongueOf("en")), "Job 12 pytest -q · failed (code 1)");
  assert.deepEqual([job({}), job({ friction: true })].map(cardRowIcon), ["i-lucide-cog", "i-lucide-circle-x"]);
});

test("a job row has two cells, its wait in line and its execution, never added; the execution is empty until it starts, the wait orange when long", () => {
  const job = (o: Partial<CardRow>) => row({ kind: "job", job: 12, ...o });
  assert.deepEqual(cardJobCells(job({ status: "failed", queued_s: 180, seconds: 240 }), FR_TONGUE), { queued: "3 min", ran: "4 min", long: false });
  assert.deepEqual(cardJobCells(job({ status: "queued", queued_s: 45 }), FR_TONGUE), { queued: "1 min", ran: "", long: false });
  assert.deepEqual(cardJobCells(job({ status: "ok", queued_s: 1500, seconds: 60, long_queue: true }), FR_TONGUE), { queued: "25 min", ran: "1 min", long: true });
});

test("a phase says its state, its window, and unfolds when it is the card's last or it met friction", () => {
  assert.equal(cardPhaseLabel(phase({}), FR_TONGUE), "Construction");
  assert.equal(cardPhaseLabel(phase({ state: "", label: "" }), FR_TONGUE), "Avant son premier état");
  assert.equal(cardPhaseWindow(phase({}), "UTC", FR_TONGUE), "09/11 10:00 → 10:41");
  assert.equal(cardPhaseWindow(phase({ end: "2026-11-10T09:00:00Z" }), "UTC", FR_TONGUE), "09/11 10:00 → 10/11 09:00");
  assert.equal(cardPhaseWindow(phase({ open: true }), "UTC", FR_TONGUE), "09/11 10:00 → maintenant");
  assert.equal(cardPhaseWindow(phase({}), "Europe/Paris", FR_TONGUE), "09/11 11:00 → 11:41", "the zone passed is the one used");
  assert.equal(cardPhaseWindow(phase({ start: "2026-11-09T22:30:00Z", end: "2026-11-09T23:30:00Z" }), "Europe/Paris", FR_TONGUE), "09/11 23:30 → 10/11 00:30", "the day is the zone's, not the stamp's");
  assert.equal(cardPhaseUnfolded(phase({}), false), false);
  assert.equal(cardPhaseUnfolded(phase({}), true), true);
  assert.equal(cardPhaseUnfolded(phase({ rows: [row({ friction: true })] }), false), true);
  assert.equal(cardPhaseUnfolded(phase({ rows: [row({ kind: "job", long_queue: true })] }), false), true, "a job that waited too long unfolds its phase as a failure does");
});

test("a row says a line after who signed it, a run of a session, or a Director's wait, with its icon", () => {
  assert.equal(cardRowText(row({ kind: "decision", actor_name: "director", text: "Verdict : Go" }), FR_TONGUE), "director a décidé : Verdict : Go");
  assert.equal(cardRowText(row({ kind: "question", label: "Question", actor_name: "card-1", text: "Quel tri ?" }), FR_TONGUE), "card-1 Question : Quel tri ?");
  assert.equal(cardRowText(row({ kind: "run", session_name: "card-1", run: 2, status: "running" }), FR_TONGUE), "card-1 · run 2 en cours");
  assert.equal(cardRowText(row({ kind: "run", session_name: "sub", run: 1, status: "odd" }), FR_TONGUE), "sub · run 1 odd");
  assert.equal(cardRowText(row({ kind: "wait", text: "Validation", open: true }), FR_TONGUE), "Attente du Directeur : Validation (en cours)");
  assert.equal(cardRowText(row({ kind: "wait", text: "Validation" }), FR_TONGUE), "Attente du Directeur : Validation");
  assert.deepEqual(
    [row({ kind: "run" }), row({ kind: "run", friction: true }), row({ kind: "wait" }), row({ kind: "decision" }), row({ kind: "question" })].map(cardRowIcon),
    ["i-lucide-terminal", "i-lucide-circle-x", "i-lucide-hourglass", "i-lucide-gavel", "i-lucide-dot"],   // a kind its type declares has the journal's dot
  );
});

test("a card's trail is its board by its name, itself by its title, and the tab open", () => {
  const card = { id: 3, title: "Le flux", board: "le flux" };
  const groups = [{ label: "Revue", types: [{ type: "demo", label: "La démo" }] }] as unknown as CardGroup[];
  assert.deepEqual(cardCrumbs(card, "Le Flux", "diff", groups, FR_TONGUE), [
    { label: "Le Flux", to: "/boards/le%20flux" },
    { label: "Le flux", to: "/cards/3" },
    { label: "Diff" },
  ]);
  assert.equal(cardCrumbs(card, "", "demo", groups, FR_TONGUE)[0]?.label, "le flux");
  assert.equal(cardCrumbs(card, "x", "demo", groups, FR_TONGUE)[2]?.label, "La démo");
  assert.deepEqual(["journal", "timeline", "echange", "inconnu"].map((t) => cardCrumbs(card, "x", t, [], FR_TONGUE)[2]?.label), ["Journal", "Chronologie", "Échange", "inconnu"]);
});

test("a session of a card is drawn under its card, under its board; a board's steward under its board; a free one by its page's crumbs", () => {
  const home = { card: 39, card_title: "Fil d'Ariane", board: "self", board_name: "Self Amélioration" };
  assert.deepEqual(sessionHomeCrumbs(home, "card-39"), [
    { label: "Self Amélioration", to: "/boards/self" },
    { label: "Fil d'Ariane", to: "/cards/39" },
    { label: "card-39" },
  ]);
  assert.deepEqual(sessionHomeCrumbs({ card: 0, card_title: "", board: "self", board_name: "" }, "maitre"), [{ label: "self", to: "/boards/self" }, { label: "maitre" }]);
  assert.equal(sessionHomeCrumbs({ card: 0, card_title: "", board: "", board_name: "" }, "libre"), undefined);
  assert.equal(sessionHomeCrumbs(null, "libre"), undefined);
});

const demand = (type: string, more = {}) => ({ state: "validation", state_label: "À valider", type, type_label: type, required: true, deposited: false, missing: true, always: false, description: "", ...more });

test("a type of artifact asked for says how, and whether it is deposited, on its tab; a type nobody asked for says nothing", () => {
  const demands = [demand("shots"), demand("proto", { required: false, missing: false }), demand("plan", { deposited: true, missing: false })];
  assert.equal(cardDemandMark(demands, "shots", FR_TONGUE), "demandé · obligatoire · manquant");
  assert.equal(cardDemandMark(demands, "proto", FR_TONGUE), "demandé · facultatif · manquant");
  assert.equal(cardDemandMark(demands, "plan", FR_TONGUE), "demandé · obligatoire · déposé");
  assert.equal(cardDemandMark(demands, "demo", FR_TONGUE), "");
});

test("when a type is asked for several steps, the one still missing is the one said", () => {
  const demands = [demand("shots", { deposited: true, missing: false }), demand("shots", { state: "landing" })];
  assert.equal(cardDemandMark(demands, "shots", FR_TONGUE), "demandé · obligatoire · manquant");
});

test("a demand is told with its step, and that the board asks for the type too (a deposit after the demand is still needed)", () => {
  assert.equal(cardDemandText(demand("shots", { type_label: "Les captures" }), FR_TONGUE), "Les captures · obligatoire · manquant · pour À valider");
  assert.equal(cardDemandText(demand("shots", { type_label: "Le cadrage", deposited: true, missing: false, always: true }), FR_TONGUE), "Le cadrage · obligatoire · déposé · pour À valider · dépôt après la demande exigé aussi par le board");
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
  assert.equal(cardPrototypeProposal({ type: "choice", artifact: 12, question: "tri", option: "c" }, groups, FR_TONGUE), "Le prototype propose : réponse « Création » à « Quel tri ? »");
  assert.equal(cardPrototypeProposal({ type: "choice", artifact: 12, question: "tri", option: "a", note: "Plus clair" }, groups, FR_TONGUE), "Le prototype propose : réponse « Activité » à « Quel tri ? », avec la note « Plus clair »");
  assert.equal(cardPrototypeProposal({ type: "choice", artifact: 99, question: "tri", option: "c" }, groups, FR_TONGUE), "Le prototype propose : réponse « c » à « tri »");
  assert.equal(cardPrototypeProposal({ type: "note", text: "Trop dense" }, groups, FR_TONGUE), "Le prototype propose d'écrire cette note au journal : « Trop dense »");
});

test("a message of the handler not read opens the talk, unless an answer or a verdict awaits, which come first; a `?vue=` is always obeyed", () => {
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

test("cardArtifactPath builds the address under /cards/<n>", () => {
  assert.equal(cardArtifactPath({ id: 3 }, "framing", 2), "/cards/3/artifacts/framing/2");
  assert.equal(cardArtifactPath({ id: 3 }, "la démo", 1), "/cards/3/artifacts/la%20d%C3%A9mo/1");
});

test("cardArtifactCrumbs ends on the card with the tab, so that up keeps ?vue=", () => {
  const card = { id: 3, title: "Le flux", board: "le flux" };
  const crumbs = cardArtifactCrumbs(card, "Le Flux", "framing", "Le cadrage", 2, FR_TONGUE);
  assert.deepEqual(crumbs, [
    { label: "Le Flux", to: "/boards/le%20flux" },
    { label: "Le flux", to: "/cards/3" },
    { label: "Le cadrage", to: "/cards/3?vue=framing" },
    { label: "version 2" },
  ]);
  assert.equal(parentPath(crumbs), "/cards/3?vue=framing");
  const free = cardArtifactCrumbs({ ...card, board: "" }, "", "framing", "Le cadrage", 1, FR_TONGUE);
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
  const ok = { answers: { 7: { mobile: { option: "keep", other: false, note: "" }, bad: { option: 1 } } } };
  assert.deepEqual(cardDraftsRead(JSON.stringify(ok)), { answers: { 7: { mobile: ok.answers[7].mobile } }, boxes: {} });
  for (const raw of [null, "not json", "[]", "3", JSON.stringify({ answers: 1, boxes: [] })]) assert.deepEqual(cardDraftsRead(raw), { answers: {}, boxes: {} });
});

test("author message cites type, version and name", () => {
  assert.equal(cardAuthorMessage({ id: 77 }, "framing", 2, "cadrage.md", FR_TONGUE), "À propos de ton artefact « cadrage.md » (framing, version 2, carte 77) : ");
});

test("only a file has a margin", () => {
  assert.ok(cardLineCommentable("file"));
  for (const form of ["captures", "prototype", "questionnaire", "link"]) assert.ok(!cardLineCommentable(form), form);
});

test("a link, a prototype, an image and a video take a comment on the whole; a questionnaire, a text, captures and a dag do not", () => {
  for (const form of ["link", "prototype", "server"]) assert.ok(cardWholeCommentable(form), form);
  assert.ok(cardWholeCommentable("file", { name: "ecran.png" }));
  assert.ok(cardWholeCommentable("file", { name: "demo.mp4" }));
  assert.ok(!cardWholeCommentable("file", { name: "notes.md" }));
  assert.ok(!cardWholeCommentable("file"));
  for (const form of ["questionnaire", "captures", "dag"]) assert.ok(!cardWholeCommentable(form, { name: "a.png" }), form);
});

test("a video's playing time reads m:ss, h:mm:ss from an hour, and nothing before the first second", () => {
  assert.deepEqual([cardVideoAt(83), cardVideoAt(83.9), cardVideoAt(5), cardVideoAt(3600), cardVideoAt(3725)], ["1:23", "1:23", "0:05", "1:00:00", "1:02:05"]);
  assert.deepEqual([cardVideoAt(0), cardVideoAt(0.4), cardVideoAt(Number.NaN), cardVideoAt(-3)], ["", "", "", ""]);
});

// ---- the rail

const linkType = { type: "pr", label: "La PR", form: "link", count: 1, versions: [{ n: 1, deposits: [{ id: 7, type: "pr", name: "https://x/pull/7", url: "https://x/pull/7", at: "" }] }] };
const fileType = { type: "framing", label: "Le cadrage", form: "file", count: 2, versions: [{ n: 1, deposits: [{ id: 3, at: "2026-11-14T10:00:00Z" }] }, { n: 2, deposits: [{ id: 5, at: "2026-11-14T11:00:00Z" }] }] };
const railGroups = [{ label: "", types: [fileType, linkType] }] as unknown as CardGroup[];

test("a pull request is a link the domain says is one, with its title from GitHub", () => {
  assert.deepEqual(cardPulls(railGroups, {}), []);
  assert.deepEqual(cardPulls(railGroups, { 7: { id: 7, kind: "pull", state: "open", title: "Le rail" } }), [{ id: 7, title: "Le rail", url: "https://x/pull/7", state: "open" }]);
  assert.deepEqual(cardPulls(railGroups, { 7: { id: 7, kind: "link", state: "", title: "" } }), []);   // a link that is no pull request
  assert.deepEqual(cardPulls(railGroups, { 7: { id: 7, kind: "notion", state: "", title: "" } }), []);   // nor a page of Notion
});

test("a pull request address deposited twice is one pull, read by its last deposit; the open one is the first open, not the latest", () => {
  const dep = (id: number, url: string) => ({ id, type: "pr", name: url, url, at: "" });
  const type = { type: "pr", label: "La PR", form: "link", count: 3, versions: [{ n: 1, deposits: [dep(1, "https://x/pull/1"), dep(2, "https://x/pull/1")] }, { n: 2, deposits: [dep(3, "https://x/pull/3")] }] };
  const groups = [{ label: "", types: [type] }] as unknown as CardGroup[];
  const read = { 1: { id: 1, kind: "pull", state: "closed", title: "" }, 2: { id: 2, kind: "pull", state: "open", title: "Un" }, 3: { id: 3, kind: "pull", state: "merged", title: "Trois" } };
  assert.deepEqual(cardPulls(groups, read).map((p) => [p.id, p.state]), [[2, "open"], [3, "merged"]]);
  const card = { card: { archived_at: null }, activity: { word: "running" }, awaited: [], groups } as Record<string, unknown> as never;
  assert.deepEqual(cardRailAction(card, read, FR_TONGUE), { label: "Ouvrir la PR", href: "https://x/pull/1" });
});

test("the rail offers the gesture that is waited for: answer, decide, else open the pull request; none for an archived card", () => {
  const open = { 7: { id: 7, kind: "pull", state: "open", title: "" } };
  const card = (word: string, archived_at: string | null = null) => ({ card: { archived_at }, activity: { word }, awaited: [], groups: railGroups }) as Record<string, unknown> as never;
  assert.equal(cardRailAction(card("running"), {}, FR_TONGUE), null);
  assert.deepEqual(cardRailAction(card("running"), open, FR_TONGUE), { label: "Ouvrir la PR", href: "https://x/pull/7" });
  assert.equal(cardRailAction(card("running", "2026-11-14T10:00:00Z"), open, FR_TONGUE), null);
  const asked = [{ label: "", types: [{ ...fileType, open: 2 }] }] as unknown as CardGroup[];
  assert.deepEqual(cardRailAction({ ...(card("asks") as Record<string, unknown>), groups: asked } as never, open, FR_TONGUE), { label: "Répondre", tab: "framing" });
  assert.equal(cardRailAction(card("asks"), open, FR_TONGUE), null);   // nothing to open: no gesture
  const verdict = { ...(card("awaits") as Record<string, unknown>), awaited: [{ deposits: [{ type: "framing" }] }] };
  assert.deepEqual(cardRailAction(verdict as never, open, FR_TONGUE), { label: "Décider", tab: "framing", decide: true });
});

test("the course says where the card is among its states", () => {
  const stage = (statuses: string[]) => ({ steps: statuses.map((status, i) => ({ state: `s${i}`, label: `S${i}`, status })) }) as never;
  assert.deepEqual(cardRailCourse([stage(["visited", "current"]), stage(["never", "never", "never"])]), { at: 2, of: 5, label: "S1" });
  assert.equal(cardRailCourse([stage(["never"])]), null);
});

test("the cost splits in a bar by part, the models in a line", () => {
  const cost = { total_usd: 10, parts: [{ part: "handler", agent: "o", count: 1, cost_usd: 6 }, { part: "delegation", agent: "a", count: 1, cost_usd: 1 }, { part: "delegation", agent: "b", count: 1, cost_usd: 3 }],
    families: [{ family: "sonnet", cost_usd: 8, estimated: false }, { family: "opus", cost_usd: 2, estimated: true }] } as unknown as Parameters<typeof cardRailCost>[0];
  const r = cardRailCost(cost, FR_TONGUE);
  assert.deepEqual(r.parts.map((p) => [p.part, p.cost_usd, p.pct]), [["handler", 6, 60], ["delegation", 4, 40]]);
  assert.equal(r.models, "Sonnet 80 % · Opus (estimé) 20 %");
  assert.deepEqual(cardRailCost({ total_usd: 0, parts: [], families: [] } as never, FR_TONGUE), { parts: [], models: "" });
});

test("a parent card's sub-cards are a part of its cost, in the bar and in the split by who worked", () => {
  const cost = { total_usd: 10, parts: [{ part: "handler", agent: "o", count: 1, cost_usd: 6 }, { part: "sub-cards", agent: "", count: 2, cost_usd: 4 }], families: [] } as unknown as Parameters<typeof cardRailCost>[0];
  assert.deepEqual(cardRailCost(cost, FR_TONGUE).parts.map((p) => [p.part, p.label, p.pct]), [["handler", "Handler", 60], ["sub-cards", "Sous-cartes", 40]]);
  assert.equal(cardCostPartLabel(cost.parts[1]!, FR_TONGUE), "Sous-cartes · ×2");
});

test("the metrics are the timeline's figures", () => {
  const m = cardRailMetrics({ split: { work_s: 3600, job_run_s: 300, job_queued_s: 120, wait_s: 600, system_s: 60 }, runs: 9, sessions: 3, interventions: 4 } as never, FR_TONGUE);
  assert.deepEqual(m.map((x) => x.label), ["Temps de travail", "Exécution des jobs", "File des jobs", "Attente du Directeur", "Système", "Runs", "Sessions", "Interventions du Directeur"]);
  assert.deepEqual(m.slice(0, 5).map((x) => x.value), ["1 h 00", "5 min", "2 min", "10 min", "1 min"]);
  assert.deepEqual(m.slice(5).map((x) => x.value), ["9", "3", "4"]);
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

test("only an SVG follows the palette: the rasters, a Mermaid source and a lookalike do not", () => {
  assert.deepEqual(["archi.svg", "ARCHI.SVG", "a.png", "a.jpg", "a.webp", "archi.mmd", "svg", "a.svg.png"].map((name) => cardArtifactIsSvg({ name })), [true, true, false, false, false, false, false, false]);
});

test("the quality rows say a delta against the reference with its sign, and the hot spots a card touches", () => {
  const r = cardQualityRows([
    { metric: "hotspots", card: [{ name: "touched", value: 2 }], repo: [{ name: "top5_share", value: 0.93 }], files: ["core/a.py", "core/c.py"] },
    { metric: "coverage", card: [{ name: "total_delta", value: 0.2 }], repo: [{ name: "total", value: 98.4 }], files: [] },
    { metric: "complexity", card: [{ name: "python_delta", value: -1 }, { name: "console_delta", value: 0 }], repo: [{ name: "python", value: 22 }], files: [] },
    { metric: "tests", card: [{ name: "time.total_delta", value: 20 }], repo: [{ name: "time.total", value: 150 }], files: [] },
  ], FR_TONGUE);
  assert.equal(r[0]!.card, "points chauds touchés 2 (core/a.py, core/c.py)");
  assert.equal(r[0]!.repo, "part des 5 premiers 93 %");
  assert.equal(r[1]!.card, "Δ globale +0,2 pt");
  assert.equal(r[2]!.card, "Δ Python −1 · Δ console 0");
  assert.equal(r[3]!.card, "Δ durée totale +20 s");
});

test("the quality rows say each reading in words, an absent one « absente », never 0", () => {
  const r = cardQualityRows([
    { metric: "lines", card: [{ name: "source_added", value: 120 }, { name: "source_removed", value: 0 }, { name: "test_added", value: 80 }], repo: [{ name: "source", value: 49010 }, { name: "ratio", value: 1.15 }], files: [] },
    { metric: "concentration", card: [{ name: "source_grown", value: 1 }], repo: [{ name: "source_p95", value: 340 }, { name: "test_top5", value: 0.35 }], files: ["core/a.py"] },
    { metric: "coverage", card: [{ name: "patch_covered", value: 9 }, { name: "patch_total", value: 10 }], repo: [{ name: "total", value: 98.4 }, { name: "lines", value: 98.8 }, { name: "branches", value: 96.4 }], files: [] },
    { metric: "complexity", card: null, repo: [{ name: "python", value: 22 }, { name: "console", value: 15 }], files: [] },
    { metric: "debts", card: null, repo: [{ name: "lists", value: 92 }, { name: "escapes", value: 30 }], files: [] },
    { metric: "tests", card: null, repo: [{ name: "pytest", value: 2985 }, { name: "slow", value: 12 }, { name: "time.total", value: 412.5 }, { name: "time.e2e", value: 323 }], files: [] },
  ], FR_TONGUE);
  assert.deepEqual(r[0], { metric: "lines", label: "Lignes", card: "source +120 · source −0 · test +80", repo: "source 49010 · ratio 1,15" });
  assert.deepEqual(r[1], {
    metric: "concentration",
    label: "Concentration",
    card: "source grossit au-dessus du p95 1 (core/a.py)",
    repo: "source p95 340 · test top 5 % 35 %",
  });
  assert.deepEqual(r[2], {
    metric: "coverage",
    label: "Couverture",
    card: "lignes du patch couvertes 9 · lignes du patch 10",
    repo: "globale 98,4 % · lignes 98,8 % · branches 96,4 %",
  });
  assert.deepEqual(r[3], { metric: "complexity", label: "Complexité", card: "absente", repo: "Python 22 · console 15" });
  assert.deepEqual(r[4], { metric: "debts", label: "Dettes", card: "absente", repo: "listes 92 · échappatoires 30" });
  assert.deepEqual(r[5], {
    metric: "tests",
    label: "Tests",
    card: "absente",
    repo: "pytest 2985 · de plus d'1 s 12 · durée totale 412,5 s · durée e2e 323 s",
  });
});

test("the structure row says what moved with its sign, « inchangée » when nothing did and « absente » without a report", () => {
  const r = cardQualityRows([
    { metric: "structure", card: [{ name: "deps", value: -1 }, { name: "edges", value: 1 }, { name: "interface.card", value: 2 }], repo: null, files: [] },
    { metric: "structure", card: [], repo: null, files: [] },
    { metric: "structure", card: null, repo: null, files: [] },
  ], FR_TONGUE);
  assert.deepEqual(r[0], { metric: "structure", label: "Structure", card: "dépendances −1 · liens d'import +1 · interface card +2", repo: "absente" });
  assert.equal(r[1]!.card, "inchangée");
  assert.equal(r[2]!.card, "absente");
});

const wide = QUESTIONS_WIDE.versions[0]!.deposits[0]!;
const keys = ["12:a", "12:b", "12:c"];

test("a wider context is kept open by the deposit and the question it belongs to", () => {
  assert.equal(cardContextKey({ id: 12 }, { id: "mobile" }), "12:mobile");
  assert.deepEqual(cardContextKeys(wide), ["12:mobile"]);   // only the question that has a background
  assert.deepEqual(cardContextKeys(QUESTIONS.versions[0]!.deposits[0]!), []);
});

test("the key unfolds every wider context when one is folded, and folds them all otherwise", () => {
  assert.deepEqual([...cardContextsToggled(new Set(), keys)].sort(), keys);   // all folded
  assert.deepEqual([...cardContextsToggled(new Set(["12:b"]), keys)].sort(), keys);   // mixed: unfold all
  assert.deepEqual([...cardContextsToggled(new Set(keys), keys)], []);   // all unfolded
  assert.deepEqual([...cardContextsToggled(new Set(["9:x", ...keys]), keys)], ["9:x"]);   // another deposit's stay as they were
  assert.deepEqual([...cardContextsToggled(new Set(["9:x"]), [])], ["9:x"]);   // no key: nothing moves
});

test("the current deposit is the last one of the last version, of a questionnaire only", () => {
  assert.equal(cardContextDeposit(QUESTIONS_WIDE)?.id, 12);
  const more = { ...QUESTIONS_WIDE, versions: [...QUESTIONS_WIDE.versions, { ...QUESTIONS_WIDE.versions[0]!, n: 2, deposits: [{ ...wide, id: 15 }, { ...wide, id: 16 }] }] };
  assert.equal(cardContextDeposit(more)?.id, 16);
  assert.equal(cardContextDeposit({ ...QUESTIONS_WIDE, form: "file" }), undefined);
  assert.equal(cardContextDeposit(undefined), undefined);
});

test("card.question.context is on the card and on the artifact page, given only with an act", () => {
  assert.deepEqual(CARD_COMMANDS.list.find((c) => c.id === "card.question.context")?.keys, ["c"]);
  assert.deepEqual(CARD_ARTIFACT_COMMANDS.list.map((c) => c.id).slice(0, 3), ["card.question.context", "card.dag.back", "card.dag.next"]);
  assert.equal(CARD_ARTIFACT_COMMANDS.page, "card.artifact");
  assert.equal(cardActs()["card.question.context"], undefined);   // no act: `c` stays « Nouvelle carte »
  const toggle = () => {};
  assert.equal(cardActs(undefined, undefined, undefined, toggle)["card.question.context"], toggle);
});

test("the DAG's moves are the arrows, on the card and on the artifact page, and each has no act but the dag's", () => {
  const moves = { "card.dag.need": "arrowleft", "card.dag.unblock": "arrowright", "card.dag.prev": "arrowup", "card.dag.after": "arrowdown" };
  for (const list of [CARD_COMMANDS.list, CARD_ARTIFACT_COMMANDS.list]) {
    for (const [id, key] of Object.entries(moves)) assert.deepEqual(list.find((c) => c.id === id)?.keys, [key]);
  }
  assert.equal(Object.keys(moves).some((id) => id in cardActs() && cardActs()[id as keyof ReturnType<typeof cardActs>]), false);
});

test("a dag's box open is the deposit its wider contexts are unfolded on: the questions of that box, none when no box is open", () => {
  assert.equal(cardContextDeposit(DAG), undefined);
  assert.equal(cardContextDeposit(DAG, "nowhere"), undefined);
  const open = cardContextDeposit(DAG, "donnees");
  assert.deepEqual([open?.id, open?.questions.map((q) => q.id)], [40, ["donnees1", "donnees2", "donnees3"]]);
});

test("« Revenir au DAG » is Échap and « Prochaine prête » has no key of its own; both are given only with an act", () => {
  for (const commands of [CARD_COMMANDS, CARD_ARTIFACT_COMMANDS]) {
    assert.deepEqual(commands.list.find((c) => c.id === "card.dag.back")?.keys, ["escape"]);
    assert.deepEqual(commands.list.find((c) => c.id === "card.dag.next")?.keys, []);
  }
  assert.equal(cardActs()["card.dag.back"], undefined);   // no box open: Échap is left to the page
  const back = () => {}, next = () => {};
  const acts = cardActs(undefined, undefined, undefined, undefined, back, next);
  assert.deepEqual([acts["card.dag.back"], acts["card.dag.next"]], [back, next]);
});

test("« Plein écran » is f on the artifact page only: the card's page keeps f for « Ouvrir l'artefact en pleine page »", () => {
  const full = CARD_ARTIFACT_COMMANDS.list.find((c) => c.id === "card.viewer.full");
  assert.deepEqual([full?.label, full?.keys], ["card.commands.viewerFull", ["f"]]);
  assert.equal(CARD_COMMANDS.list.some((c) => c.id === "card.viewer.full"), false);
  assert.deepEqual(CARD_COMMANDS.list.find((c) => c.id === "card.artifact.open")?.keys, ["f"]);
  const keys = CARD_ARTIFACT_COMMANDS.list.flatMap((c) => c.keys);
  assert.equal(keys.filter((k) => k === "f").length, 1);   // one command per key on a page
});

test("a viewer is drawn for captures, and for an image that is not pruned and of no prototype, questionnaire or dag", () => {
  const png = { name: "a.png", pruned: false }, txt = { name: "a.md", pruned: false };
  assert.equal(cardArtifactViewed("captures", undefined), true);
  assert.equal(cardArtifactViewed("file", png), true);
  assert.equal(cardArtifactViewed("file", { ...png, pruned: true }), false);
  assert.equal(cardArtifactViewed("file", txt), false);
  assert.equal(cardArtifactViewed("file", undefined), false);
  for (const form of ["prototype", "questionnaire", "dag", "link"]) assert.equal(cardArtifactViewed(form, png), false);
});

test("the rail's targets are worded one row each: its value, its target, its signed gap or « dans la cible »", () => {
  const gap = (g: Partial<CardDetail["targets"][number]>): CardDetail["targets"][number] => ({ measure: "cost", state: "", state_label: "", value: 1, target: 2, over: false, delta: -1, ...g });
  assert.deepEqual(cardRailTargets([], FR_TONGUE), { rows: [], over: 0 });
  const t = cardRailTargets([
    gap({ measure: "cost", value: 3.2, target: 2, over: true, delta: 1.2 }),
    gap({ measure: "lead", value: 3600, target: 3000, over: true, delta: 600 }),
    gap({ measure: "stay", state: "landing", state_label: "Atterrissage", value: 600, target: 900, over: false, delta: -300 }),
  ], FR_TONGUE);
  assert.equal(t.over, 2);
  assert.deepEqual(t.rows.map((r) => [r.label, r.value, r.target, r.gap, r.over]), [
    ["Coût", "$3.20", "$2.00", "+$1.20", true],
    ["Délai", "1 h 00", "50 min", "+10 min", true],
    ["Séjour · Atterrissage", "10 min", "15 min", "dans la cible", false],
  ]);
});

test("a gap of exactly nothing over is in its target, and a measure read at zero is worded, never hidden", () => {
  const t = cardRailTargets([{ measure: "cost", state: "", state_label: "", value: 0, target: 2, over: false, delta: -2 }], FR_TONGUE);
  assert.deepEqual([t.rows[0]!.value, t.rows[0]!.gap, t.over], ["$0.00", "dans la cible", 0]);
});

test("the verdicts the Director may take ahead are offered by what he would not wait for", () => {
  assert.equal(cardAheadText(true, FR_TONGUE), "Trancher sans attendre les réponses");
  assert.equal(cardAheadText(false, FR_TONGUE), "Trancher sans attendre le nouveau dépôt");
});

const R = (kind: CardDiffRow["kind"], old: number | null, nw: number | null): CardDiffRow => ({ kind, old, new: nw, text: `t${old}/${nw}` });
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

test("cardTabPath opens the card on a type's tab, the type encoded", () => {
  assert.equal(cardTabPath({ id: 12 }, "plan"), "/cards/12?vue=plan");
  assert.equal(cardTabPath({ id: 12 }, "a b/c"), "/cards/12?vue=a%20b%2Fc");
});

const OK = { id: "ok", label: "Validé", green: true, note: false }, FIX = { id: "fix", label: "Corriger", green: false, note: true }, BACK = { id: "back", label: "Reprendre", green: false, note: false };

test("the consequences say, per option, what its data says: the way it opens, the note it takes", () => {
  const [ok, fix, back] = cardConsequences([OK, FIX, BACK], FR_TONGUE);
  assert.deepEqual([ok!.id, ok!.label], ["ok", "Validé"]);
  assert.equal(ok!.text, "Ouvre la suite. Note facultative.");
  assert.equal(fix!.text, "Renvoie au handler avec la note ; le verdict sera redemandé après un nouveau dépôt. Note requise.");
  assert.equal(back!.text, "Renvoie au handler avec la note ; le verdict sera redemandé après un nouveau dépôt. Note facultative.");
  assert.equal(cardConsequences([{ ...OK, note: true }], FR_TONGUE)[0]!.text, "Ouvre la suite. Note requise.");
  assert.deepEqual(cardConsequences([], FR_TONGUE), []);
});

test("a decision is taken on a piece: its type's label and version, the deposit's time and author; none without a deposit", () => {
  const demo = DEMO.versions[0]!;
  const on = cardDecisionOn({ deposits: demo.deposits }, [{ label: "Revue", types: [DEMO] }]);
  assert.deepEqual(on, { type: "demo", label: "La démo", n: 1, at: demo.deposits.at(-1)!.at, by: demo.deposits.at(-1)!.actor_name });
  assert.equal(cardDecisionOn({ deposits: [] }, [{ label: "Revue", types: [DEMO] }]), null);
  assert.equal(cardDecisionOn({ deposits: demo.deposits }, []), null);   // a type its card no longer shows
});

test("card.decide is d, given only with an act", () => {
  assert.deepEqual(CARD_COMMANDS.list.find((c) => c.id === "card.decide")?.keys, ["d"]);
  assert.equal(cardActs()["card.decide"], undefined);   // nothing awaited: d is left alone
  const decide = () => {};
  assert.equal(cardActs(undefined, undefined, undefined, undefined, undefined, undefined, decide)["card.decide"], decide);
});

// The course of a Debussy-shaped type: Cadrage ◆ Verdict de cadrage (the framing judged, the questions to answer before), Construction, then « À valider » as the result stage (the demo judged ◆ Validation, then the PR).
const step = (state: string, status = "visited") => ({ state, label: state, status, visits: [], seconds: 0 });
const taken = { decision: "framing", label: "Verdict de cadrage", status: "taken", option: "go", option_label: "Go", green: true, before: "build", opens: "build", pieces: [{ type: "framing", role: "judged" }, { type: "questions", role: "answer" }] };
const awaits = { decision: "validation", label: "Validation", status: "awaited", option: "", option_label: "", green: false, before: "landing", opens: "validation", pieces: [{ type: "demo", role: "judged" }] };
const COURSE = [
  { stage: "framing", label: "Cadrage", status: "visited", seconds: 0, result: false, decisions: [], pieces: [], steps: [step("framing")] },
  { stage: "build", label: "Construction", status: "visited", seconds: 0, result: false, decisions: [taken], pieces: [], steps: [step("build")] },
  { stage: "validation", label: "À valider", status: "current", seconds: 0, result: true, decisions: [awaits], pieces: [{ type: "pr", role: "entry" }], steps: [step("validation", "current"), step("landing", "never")] },
] as unknown as CardDetail["course"];
const SHELVES = [FRAMING, QUESTIONS, DEMO, PR];
const frieze = (more = {}) => cardCourseRows({ course: COURSE, groups: [{ label: "", types: SHELVES }], ...more });
const named = (rows: CardCourseRow[]) => rows.map((r) => `${r.kind}:${r.kind === "stage" ? r.stage : r.kind === "decision" ? r.decision : r.kind === "heading" ? r.section : r.tab}`);

test("the frieze draws the course in order: the pieces to answer under « Interactif » just before their decision, the others after it; the result stage is one block with its decision; « Observabilité » at the foot", () => {
  assert.deepEqual(named(frieze()), [
    "stage:framing", "heading:interactive", "piece:questions", "decision:framing", "piece:framing", "stage:build",
    "stage:validation", "piece:demo", "tool:diff", "tool:metrics", "piece:pr",
    "heading:observability", "tool:echange", "tool:journal", "tool:timeline",
  ]);
  assert.deepEqual(frieze().filter((r) => r.kind === "piece" || r.kind === "tool").map((r) => [r.tab, r.section]).filter(([, s]) => s), [["questions", "interactive"], ["echange", "observability"], ["journal", "observability"], ["timeline", "observability"]]);
});

test("no title for an empty group; the pieces to answer keep the board's order, the prototype before the questions; in the result stage the group to answer comes after the stage's pieces and before the diamond, and no piece is after a diamond", () => {
  const noAnswer = COURSE.map((g) => ({ ...g, decisions: g.decisions.map((x) => ({ ...x, pieces: x.pieces.filter((p) => p.role !== "answer") })) }));
  assert.ok(!named(frieze({ course: noAnswer } as never)).includes("heading:interactive"));
  const proto = { ...PR, type: "prototype", label: "Le prototype", count: 0, versions: [] };
  const both = COURSE.map((g) => ({ ...g, decisions: g.decisions.map((x) => (x.decision === "framing" ? { ...x, pieces: [{ type: "framing", role: "judged" }, { type: "prototype", role: "answer" }, { type: "questions", role: "answer" }] } : x)) }));
  const rows = named(frieze({ course: both, groups: [{ label: "", types: [...SHELVES, proto] }] } as never));
  assert.deepEqual(rows.slice(1, 5), ["heading:interactive", "piece:prototype", "piece:questions", "decision:framing"]);
  const validation = COURSE.map((g) => (g.result ? { ...g, decisions: [{ ...awaits, pieces: [{ type: "demo", role: "judged" }, { type: "prototype", role: "answer" }] }] } : g));
  const tail = named(frieze({ course: validation, groups: [{ label: "", types: [...SHELVES, proto] }] } as never));
  assert.deepEqual(tail.slice(tail.indexOf("stage:validation")), ["stage:validation", "piece:demo", "tool:diff", "tool:metrics", "piece:pr", "heading:interactive", "piece:prototype", "heading:observability", "tool:echange", "tool:journal", "tool:timeline"]);
  assert.ok(!tail.slice(tail.indexOf("stage:validation")).some((r) => r.startsWith("decision:")), "the decision is the stage's own line");
  const two = COURSE.map((g) => (g.result ? { ...g, decisions: [awaits, { ...awaits, decision: "landing", label: "Atterrissage", pieces: [] }] } : g));
  const many = named(frieze({ course: two } as never));
  assert.deepEqual(many.slice(many.indexOf("stage:validation"), -4), ["stage:validation", "piece:demo", "tool:diff", "tool:metrics", "piece:pr", "decision:validation", "decision:landing"], "with several decisions, the diamonds close the stage");
  const merged = frieze().find((r) => r.kind === "stage" && r.stage === "validation") as Extract<CardCourseRow, { kind: "stage" }>;
  assert.deepEqual(merged.decision, { decision: "validation", label: "Validation", status: "awaited", option: "" });
  assert.equal((frieze().find((r) => r.kind === "stage" && r.stage === "build") as Extract<CardCourseRow, { kind: "stage" }>).decision, null, "an ordinary stage keeps its diamond before it");
});

test("the free pieces of the stage before a decision (the plan, the architecture) are drawn under that decision, after the piece it judges; the group to answer opens the stage", () => {
  const plan = { ...PR, type: "plan", label: "Le plan" }, archi = { ...PR, type: "archi", label: "L'architecture" };
  const course = COURSE.map((g) => (g.stage === "framing" ? { ...g, pieces: [{ type: "plan", role: "free" }, { type: "archi", role: "free" }] } : g));
  const rows = named(frieze({ course, groups: [{ label: "", types: [...SHELVES, plan, archi] }] } as never));
  assert.deepEqual(rows.slice(0, 8), ["stage:framing", "heading:interactive", "piece:questions", "decision:framing", "piece:framing", "piece:plan", "piece:archi", "stage:build"]);
  assert.equal(new Set(rows).size, rows.length, "none twice");
  const toResult = COURSE.filter((g) => g.stage !== "build").map((g) => (g.stage === "framing" ? { ...g, pieces: [{ type: "plan", role: "free" }] } : g));
  assert.deepEqual(named(frieze({ course: toResult, groups: [{ label: "", types: [...SHELVES, plan] }] } as never)).slice(0, 3), ["stage:framing", "piece:plan", "stage:validation"], "before a result stage, they stay in their stage");
});

test("a type with no decision (large, quick) and a card on no board draw each piece once, none lost, with the foot", () => {
  const flat = [{ stage: "framing", label: "Cadrage", status: "current", seconds: 0, result: false, decisions: [], pieces: [{ type: "framing", role: "entry" }, { type: "questions", role: "free" }], steps: [step("framing", "current")] }];
  const rows = named(frieze({ course: flat } as never));
  assert.deepEqual(rows.slice(0, 3), ["stage:framing", "piece:framing", "piece:questions"]);
  assert.equal(new Set(rows).size, rows.length, "no duplicate line");
  assert.ok(!rows.includes("heading:interactive"));
  assert.deepEqual(named(frieze({ course: [] })), ["piece:framing", "piece:questions", "piece:demo", "piece:pr", "heading:observability", "tool:echange", "tool:journal", "tool:timeline"]);
});

test("each line of the frieze says what the data says: a piece awaits, is decided, or is expected / optional while not deposited; what is to come is dotted", () => {
  const rows = frieze();
  const piece = (tab: string) => rows.find((r) => r.kind === "piece" && r.tab === tab) as Extract<CardCourseRow, { kind: "piece" }>;
  assert.equal(piece("framing").state, "decided");   // judged by a decision taken
  assert.equal(piece("questions").state, "awaits");   // open questions
  assert.equal(piece("questions").answered, "1/2");
  assert.equal(piece("demo").state, "awaits");   // the validation awaits on it
  assert.deepEqual([piece("demo").version, piece("demo").at], [1, DEMO.versions[0]!.deposits.at(-1)!.at]);
  const pr = { ...PR, count: 0, versions: [] };
  const empty = frieze({ groups: [{ label: "", types: [FRAMING, QUESTIONS, DEMO, pr] }] });
  assert.equal((empty.find((r) => r.kind === "piece" && r.tab === "pr") as Extract<CardCourseRow, { kind: "piece" }>).state, "expected");   // asked for to enter a state
  const optional = frieze({ course: [{ ...COURSE[0]!, pieces: [{ type: "pr", role: "free" }] }], groups: [{ label: "", types: [pr] }] } as never);
  assert.equal((optional.find((r) => r.kind === "piece") as Extract<CardCourseRow, { kind: "piece" }>).state, "optional");
  const decision = (id: string) => rows.find((r) => r.kind === "decision" && r.decision === id) as Extract<CardCourseRow, { kind: "decision" }>;
  assert.deepEqual([decision("framing").status, decision("framing").option], ["taken", "Go"]);
  assert.equal((rows.find((r) => r.kind === "stage" && r.stage === "validation") as Extract<CardCourseRow, { kind: "stage" }>).decision?.status, "awaited");
  const ahead = frieze({ course: [{ ...COURSE[0]!, status: "current" }, { ...COURSE[1]!, status: "never", decisions: [{ ...taken, status: "upcoming", option: "", option_label: "" }] }, { ...COURSE[2]!, status: "never", decisions: [{ ...awaits, status: "upcoming" }] }] } as never);
  assert.deepEqual(ahead.filter((r) => r.future).map((r) => r.key), ["heading:interactive:framing", "piece:questions", "decision:framing", "piece:framing", "stage:build", "stage:validation", "piece:demo", "piece:pr"]);
});

test("a stage names the state the card waits in when it holds several and the card is not at the first; none otherwise", () => {
  const at = (state: string) => (frieze({ course: [{ ...COURSE[2]!, steps: [step("validation", state === "validation" ? "current" : "visited"), step("landing", state === "landing" ? "current" : "never")] }] } as never).find((r) => r.kind === "stage") as Extract<CardCourseRow, { kind: "stage" }>).waiting;
  assert.equal(at("validation"), "");
  assert.equal(at("landing"), "landing");
});

test("`?vue=metrics` opens the measure, as the other views of the page; a view the card does not have falls back", () => {
  assert.equal(CARD_METRICS_TAB, "metrics");
  assert.equal(cardTab("metrics", []), "metrics");
  assert.equal(cardTab("nope", [], "journal"), "journal");
});

test("a green option names the stage it opens, read in the course; an option that goes back, or a decision the course does not know, says only what its data says", () => {
  const opens = cardOpensStages(COURSE);
  assert.deepEqual(opens, { framing: "Construction" }, "the stage the card is in is not one it opens");
  assert.equal(cardConsequences([OK, FIX], FR_TONGUE, "Construction")[0]!.text, "Ouvre l'étape « Construction ». Note facultative.");
  assert.equal(cardConsequences([OK, FIX], FR_TONGUE, "Construction")[1]!.text, cardConsequences([OK, FIX], FR_TONGUE)[1]!.text);
  assert.equal(cardConsequences([OK], FR_TONGUE)[0]!.text, "Ouvre la suite. Note facultative.");
});

test("a decision that opens the stage the card is already in says where the way goes on from it, as the course names it, or nothing of its own", () => {
  const landing = (label: string) => COURSE.map((g) => (g.stage === "validation" ? { ...g, steps: [g.steps[0]!, { ...g.steps[1]!, label }] } : g));
  const lands = cardLandings(landing("Atterrissage"));
  assert.deepEqual(lands, { validation: "Atterrissage" });
  assert.equal(cardConsequences([OK, FIX], FR_TONGUE, "", lands.validation)[0]!.text, "Valide ; la suite part à « Atterrissage ». Note facultative.");
  assert.equal(cardConsequences([OK, FIX], FR_TONGUE, "", lands.validation)[1]!.text, cardConsequences([OK, FIX], FR_TONGUE)[1]!.text);
  const unknown = cardLandings(COURSE.map((g) => (g.stage === "validation" ? { ...g, steps: [g.steps[0]!] } : g)));
  assert.deepEqual(unknown, { validation: "" });
  assert.equal(cardConsequences([OK], FR_TONGUE, "", unknown.validation)[0]!.text, "Note facultative.", "nothing invented");
});

test("a type deposited that the course does not place is still a line, before the foot; a card with no course has the deposited types, then the foot", () => {
  const other = { ...PR, type: "notes", label: "Les notes" };
  assert.deepEqual(named(frieze({ groups: [{ label: "", types: [...SHELVES, other] }] })).slice(-6), ["piece:pr", "piece:notes", "heading:observability", "tool:echange", "tool:journal", "tool:timeline"]);
  assert.deepEqual(named(frieze({ course: [], groups: [{ label: "", types: [FRAMING, { ...other, count: 0, versions: [] }] }] })), ["piece:framing", "heading:observability", "tool:echange", "tool:journal", "tool:timeline"]);   // nothing deposited, nothing to open
});

test("`[` and `]` go to the previous and the next line of the frieze that opens a view, in the order of the frieze, the Échange among them; at its ends they stay, from a view it does not hold they enter it", () => {
  const rows = frieze();
  const tabs = rows.flatMap((r) => (r.kind === "piece" || r.kind === "tool" ? [r.tab] : []));
  assert.deepEqual(tabs, ["questions", "framing", "demo", "diff", "metrics", "pr", "echange", "journal", "timeline"]);
  assert.equal(cardCourseStep(rows, "questions", 1), "framing");
  assert.equal(cardCourseStep(rows, "demo", -1), "framing");
  assert.equal(cardCourseStep(rows, "questions", -1), null);
  assert.equal(cardCourseStep(rows, "pr", 1), "echange", "the Échange is in the frieze");
  assert.equal(cardCourseStep(rows, "echange", 1), "journal");
  assert.equal(cardCourseStep(rows, "echange", -1), "pr");
  assert.equal(cardCourseStep(rows, "timeline", 1), null);
  assert.equal(cardCourseStep(rows, "nope", 1), "questions");
  assert.equal(cardCourseStep(rows, "nope", -1), "timeline");
});

test("`[` and `]` are commands of the page, given only with an act", () => {
  assert.deepEqual(CARD_COMMANDS.list.find((c) => c.id === "card.course.previous")?.keys, ["["]);
  assert.deepEqual(CARD_COMMANDS.list.find((c) => c.id === "card.course.next")?.keys, ["]"]);
  assert.equal(cardActs()["card.course.next"], undefined);
  const seen: number[] = [];
  const acts = cardActs(undefined, undefined, undefined, undefined, undefined, undefined, undefined, (by) => seen.push(by));
  acts["card.course.previous"]!(); acts["card.course.next"]!();
  assert.deepEqual(seen, [-1, 1]);
});

// « À toi » : what waits for the Director, in the order of priority; the browser adds what it alone knows (an unread message of the handler, a piece not read).
const forYou = (more: Partial<CardDetail> = {}, news = { talk: false, pieces: [] as string[] }, kept: Parameters<typeof cardForYou>[3] = []) =>
  cardForYou({ course: COURSE, groups: [{ label: "", types: SHELVES }], awaited: [], waiting: [], handler: null, ...more } as never, news, FR_TONGUE, kept);

test("« À toi » lists a decision awaited, then the questions open, then a conversation that waits, then the handler's unread message, then a new piece", () => {
  const all = forYou(
    { awaited: [{ ...AWAITED, deposits: DEMO.versions[0]!.deposits }], waiting: [WAITING], handler: { name: "card-42", awaits: true } as never },
    { talk: true, pieces: ["framing", "pr"] },
  );
  assert.deepEqual(all.map((i) => [i.kind, i.tab]), [["decision", "demo"], ["questions", "questions"], ["conversation", CARD_TALK_TAB], ["conversation", CARD_TALK_TAB], ["piece", "framing"], ["piece", "pr"]]);
  assert.equal(all[2]!.label, "Le handler", "the conversation says the role, not the name of the session (card-42)");
  assert.deepEqual([all[3]!.key, all[3]!.tab], ["conversation:14", CARD_TALK_TAB], "a line that waits opens the conversation, where it is a bubble");
  assert.match(all[0]!.sub, /sur La démo v1 · ta décision/);
  assert.match(all[1]!.sub, /1 question ouverte/);
  const unread = forYou({ handler: { name: "card-42", awaits: false } as never }, { talk: true, pieces: [] });
  assert.deepEqual(unread.map((i) => [i.kind, i.tab, i.done]), [["questions", "questions", false], ["handler", CARD_TALK_TAB, false]]);   // the unread message comes after what the brick lists
  assert.equal(forYou({}, { talk: false, pieces: [] }).some((i) => i.kind === "handler" || i.kind === "piece"), false, "the server says nothing new");
});

test("a piece that already waits for an answer or a verdict is not listed a second time as new", () => {
  const list = forYou({ awaited: [{ ...AWAITED, deposits: DEMO.versions[0]!.deposits }] }, { talk: false, pieces: ["demo", "questions", "pr"] });
  assert.deepEqual(list.map((i) => i.tab), ["demo", "questions", "pr"]);
});

test("an entry once dealt with stays in its place, ticked, until the list is tidied", () => {
  const first = forYou({ handler: { name: "card-42", awaits: false } as never }, { talk: true, pieces: ["pr"] });
  assert.deepEqual(first.map((i) => i.key), ["questions:questions", "handler", "piece:pr"]);
  const later = forYou({ handler: { name: "card-42", awaits: false } as never, groups: [{ label: "", types: [FRAMING, { ...QUESTIONS, open: 0 }, DEMO, PR] }] }, { talk: false, pieces: ["pr"] }, first);
  assert.deepEqual(later.map((i) => [i.key, i.done]), [["questions:questions", true], ["handler", true], ["piece:pr", false]], "the same places, not moved up");
  assert.deepEqual(cardForYouTidy(later).map((i) => i.key), ["piece:pr"]);
  const added = forYou({ awaited: [{ ...AWAITED, deposits: DEMO.versions[0]!.deposits }] }, { talk: false, pieces: [] }, later);
  assert.deepEqual(added.map((i) => i.key).at(-1), "decision:validation", "what comes after the entries dealt with is added after them");
});

test("the handler that finishes while the page is open replaces its unread message in its place, and a new entry takes its rank without moving the ones before it", () => {
  const read = forYou({ handler: { name: "card-42", awaits: false } as never }, { talk: true, pieces: ["pr"] });
  assert.deepEqual(read.map((i) => i.key), ["questions:questions", "handler", "piece:pr"]);
  const awaits = forYou({ handler: { name: "card-42", awaits: true } as never }, { talk: true, pieces: ["pr"] }, read);
  assert.deepEqual(awaits.map((i) => [i.key, i.done]), [["questions:questions", false], ["conversation:handler", false], ["piece:pr", false]], "the same place, not ticked read, not added at the foot");
  const first = forYou({ handler: null }, { talk: false, pieces: ["pr"] });
  const decided = forYou({ handler: { name: "card-42", awaits: true } as never, awaited: [{ ...AWAITED, deposits: DEMO.versions[0]!.deposits }] }, { talk: false, pieces: ["pr"] }, first);
  assert.deepEqual(decided.map((i) => i.kind), ["decision", "questions", "conversation", "piece"], "by priority: before the lower ones");
  const clicked = forYou({ handler: null, groups: [{ label: "", types: [FRAMING, { ...QUESTIONS, open: 0 }, DEMO, PR] }] }, { talk: false, pieces: ["pr"] }, first);
  assert.deepEqual(clicked.map((i) => [i.key, i.done]), [["questions:questions", true], ["piece:pr", false]]);
  const after = forYou({ handler: { name: "card-42", awaits: true } as never, groups: [{ label: "", types: [FRAMING, { ...QUESTIONS, open: 0 }, DEMO, PR] }] }, { talk: false, pieces: ["pr"] }, clicked);
  assert.deepEqual(after.map((i) => i.key), ["questions:questions", "conversation:handler", "piece:pr"], "after the entry ticked, before the piece");
});

test("a ticked entry says what became of it: open, read, answered or decided", () => {
  const item = (kind: string, tab: string) => ({ key: kind, kind, tab, label: "", sub: "", done: true }) as never;
  assert.equal(cardForYouDone(item("piece", "pr"), "pr", FR_TONGUE), "ouverte");
  assert.equal(cardForYouDone(item("piece", "pr"), "demo", FR_TONGUE), "lue");
  assert.equal(cardForYouDone(item("handler", CARD_TALK_TAB), "demo", FR_TONGUE), "lue");
  assert.equal(cardForYouDone(item("questions", "questions"), "demo", FR_TONGUE), "répondu");
  assert.equal(cardForYouDone(item("decision", "demo"), "pr", FR_TONGUE), "tranché");
});

test("`n` is a command of the page, to the next « À toi » entry, given only with an act", () => {
  assert.deepEqual(CARD_COMMANDS.list.find((c) => c.id === "card.forYou.next")?.keys, ["n"]);
  assert.equal(cardActs()["card.forYou.next"], undefined);
  let n = 0;
  cardActs(undefined, undefined, undefined, undefined, undefined, undefined, undefined, undefined, () => n++)["card.forYou.next"]!();
  assert.equal(n, 1);
});

test("the next entry of « À toi » is the next one not dealt with after the one open, going round; none when all are", () => {
  const e = (key: string, done = false) => ({ key, kind: "piece", tab: key, label: "", sub: "", done }) as never;
  assert.equal(cardForYouNext([e("a"), e("b", true), e("c")], "a"), "c");
  assert.equal(cardForYouNext([e("a"), e("b"), e("c", true)], "b"), "a", "round");
  assert.equal(cardForYouNext([e("a"), e("b")], "elsewhere"), "a");
  assert.equal(cardForYouNext([e("a", true)], "a"), null);
  assert.equal(cardForYouNext([], "a"), null);
});

const fbShelf = (type: string, versions: { n: number; deposits: { id: number; pruned?: boolean }[] }[]) => ({ type, label: type.toUpperCase(), versions }) as unknown as CardShelf;
const fbItem = (artifact: number, extra: object = {}) => ({ artifact, type: "framing", version: 1, text: "x", ...extra });

test("the feedback buffer is read back whole, none if it is not a list", () => {
  assert.deepEqual(cardFeedbackRead(null), []);
  assert.deepEqual(cardFeedbackRead("{"), []);
  assert.deepEqual(cardFeedbackRead('{"a":1}'), []);
  assert.deepEqual(cardFeedbackRead(JSON.stringify([fbItem(1, { line: 2 }), { artifact: 1 }, fbItem(2, { line: 0 })])).map((c) => c.artifact), [1]);
  assert.equal(cardFeedbackStore("42"), "debussy:card:42:feedback");
});

test("an item kept before marks as `validated: true` is read `mark: conform`, an item with a mark keeps it, none stays none", () => {
  const [old, kept, bare, no] = cardFeedbackRead(JSON.stringify([fbItem(1, { validated: true }), fbItem(2, { mark: "adjust" }), fbItem(3), fbItem(4, { validated: false })]));
  assert.equal(old!.mark, "conform");
  assert.equal(kept!.mark, "adjust");
  assert.equal(bare!.mark, undefined);
  assert.equal(no!.mark, undefined);
  assert.equal("validated" in old!, false);
});

test("a second mark on the same capture replaces the first: a bare item goes, one with a text keeps its text and loses its mark", () => {
  const bare = fbItem(7, { text: "", mark: "conform" });
  const worded = fbItem(7, { text: "Trop sombre.", mark: "adjust" });
  const elsewhere = fbItem(8, { text: "", mark: "conform" });
  assert.deepEqual(cardFeedbackAdded([bare, elsewhere], fbItem(7, { text: "", mark: "adjust" })), [elsewhere, fbItem(7, { text: "", mark: "adjust" })]);
  const [kept, next] = cardFeedbackAdded([worded], fbItem(7, { text: "", mark: "conform" }));
  assert.deepEqual([kept, next], [fbItem(7, { text: "Trop sombre." }), fbItem(7, { text: "", mark: "conform" })]);
  assert.equal("mark" in kept!, false);
  const files = [new File(["x"], "a.png")];
  assert.equal(cardFeedbackAdded([fbItem(7, { text: "", mark: "conform", files })], fbItem(7, { text: "", mark: "adjust" })).length, 2, "a file is a content: the item stays");
});

test("an item with no mark is added as it is, and a mark replaces nothing on another capture or another item", () => {
  const worded = fbItem(7, { text: "Note." });
  assert.deepEqual(cardFeedbackAdded([fbItem(7, { text: "", mark: "conform" })], worded), [fbItem(7, { text: "", mark: "conform" }), worded]);
  assert.deepEqual(cardFeedbackAdded([worded], fbItem(9, { text: "", mark: "adjust" })), [worded, fbItem(9, { text: "", mark: "adjust" })]);
});

test("the feedback is grouped by artifact version in the card's order, each item in the order it was made, what is gone last", () => {
  const groups = [{ types: [fbShelf("framing", [{ n: 1, deposits: [{ id: 1 }] }]), fbShelf("demo", [{ n: 1, deposits: [{ id: 5 }] }, { n: 2, deposits: [{ id: 6 }] }])] }];
  const made = [fbItem(5, { type: "demo", text: "a" }), fbItem(1, { text: "b" }), fbItem(9, { text: "c" }), fbItem(5, { type: "demo", text: "d" }), fbItem(6, { type: "demo", text: "e" })];
  const out = cardFeedbackGroups(made, groups);
  assert.deepEqual(out.map((g) => [g.type, g.version, g.rows.map((r) => r.item.text)]), [["framing", 1, ["b"]], ["demo", 1, ["a", "d"]], ["demo", 2, ["e"]], ["framing", 1, ["c"]]]);
  assert.equal(out[1]!.label, "DEMO");
  assert.deepEqual(out[1]!.rows.map((r) => r.index), [0, 3]);
});

test("an item is marked newer, pruned, gone or lost; the last two but pruned and gone are sent", () => {
  const groups = [{ types: [fbShelf("demo", [{ n: 1, deposits: [{ id: 5 }, { id: 4, pruned: true }] }, { n: 2, deposits: [{ id: 6 }] }])] }];
  const rows = cardFeedbackGroups([fbItem(5, { type: "demo" }), fbItem(4, { type: "demo" }), fbItem(6, { type: "demo" }), fbItem(9), fbItem(6, { type: "demo", attached: ["a.png"] })], groups).flatMap((g) => g.rows);
  const by = (i: number) => rows.find((r) => r.index === i)!;
  assert.deepEqual([by(0).flags, by(0).sendable], [["newer"], true]);
  assert.deepEqual([by(1).flags, by(1).sendable], [["pruned", "newer"], false]);
  assert.deepEqual([by(2).flags, by(2).sendable], [[], true]);
  assert.deepEqual([by(3).flags, by(3).sendable], [["gone"], false]);
  assert.deepEqual([by(4).flags, by(4).sendable], [["lost"], true]);
});

test("the send is addressed to the handler, else the author of the artifact, else nobody", () => {
  assert.equal(cardFeedbackTo({ label: "Vivaldi" }, "Bach"), "Vivaldi");
  assert.equal(cardFeedbackTo(null, "Bach"), "Bach");
  assert.equal(cardFeedbackTo(undefined, ""), "");
});

test("an item of the buffer leads to its version's page, its file and its line", () => {
  assert.equal(cardFeedbackPath({ id: 3 }, { type: "framing", version: 2 }, { artifact: 7, line: 4 }), "/cards/3/artifacts/framing/2?f=7#L4");
  assert.equal(cardFeedbackPath({ id: 3 }, { type: "demo", version: 1 }, { artifact: 8 }), "/cards/3/artifacts/demo/1?f=8");
});

const TEXT = ["# Titre", "", "Un para", "graphe.", "", "- a", "  - b", "- c", "", "```", "x", "```"];

test("a text's units: a line each in Source, a block or an item each in Formatted, on the lines the brick counts", () => {
  assert.deepEqual(cardTextUnits(["a", "", "b"], false), [{ from: 1, to: 1 }, { from: 2, to: 2 }, { from: 3, to: 3 }]);
  assert.deepEqual(cardTextUnits(TEXT, true), [{ from: 1, to: 1 }, { from: 3, to: 4 }, { from: 6, to: 6 }, { from: 7, to: 7 }, { from: 8, to: 8 }, { from: 10, to: 12 }]);
});

test("a line belongs to the first unit that ends at or after it, the last one past the end", () => {
  const units = cardTextUnits(TEXT, true);
  assert.deepEqual([1, 2, 4, 5, 9, 12, 40].map((n) => cardUnitAt(units, n)), [0, 1, 1, 2, 5, 5, 5]);
  assert.equal(cardUnitAt([], 3), -1);
});

test("a range goes from the first line of a unit to the last of another, in order", () => {
  assert.deepEqual(cardUnitRange({ from: 6, to: 6 }, { from: 3, to: 4 }), { line: 3, end_line: 6 });
});

test("− and + move the end of a range by a unit, the first unit staying", () => {
  const units = cardTextUnits(TEXT, true);
  assert.deepEqual(cardUnitStep(units, { line: 3, end_line: 4 }, 1), { line: 3, end_line: 6 });
  assert.deepEqual(cardUnitStep(units, { line: 3, end_line: 6 }, -1), { line: 3, end_line: 4 });
  const one = { line: 3, end_line: 4 };
  assert.equal(cardUnitStep(units, one, -1), one);
  const last = { line: 10, end_line: 12 };
  assert.equal(cardUnitStep(units, last, 1), last);
});

test("a note sits under the unit that holds its last line", () => {
  const units = cardTextUnits(TEXT, true);
  const notes = [{ line: 1, end_line: 4, id: "a" }, { line: 6, id: "b" }, { line: 2, end_line: 2, id: "c" }];
  const by = cardNotesByUnit(units, notes);
  assert.deepEqual([...by].map(([from, n]) => [from, n.map((x) => x.id)]), [[3, ["a", "c"]], [6, ["b"]]]);
});

test("the page of a state: the address gives its state, search, agent, page and size; the gateway reads the board, the filters and an offset", () => {
  const l = cardStateList({ state: "done", q: "carte", agent: "ab12cd", page: "3", size: "25" });
  assert.deepEqual(l, { state: "done", q: "carte", agent: "ab12cd", page: 3, size: 25 });
  assert.deepEqual(cardStateListQuery("flux", l), { board: "flux", state: "done", q: "carte", agent: "ab12cd", limit: 25, offset: 50 });
  assert.deepEqual(cardStateList({ state: "done", page: "-2", size: "7" }), { state: "done", q: "", agent: "", page: 1, size: 50 });
  assert.deepEqual(cardStateListQuery("flux", cardStateList({ state: "done" })), { board: "flux", state: "done", limit: 50, offset: 0 });
});

const stepProof = (key: string, config: string, reference: boolean, mark: "conform" | "adjust" | null = null) => ({ key, label: key.toUpperCase(), expect: "", config, reference, mark, before: null, after: null });

test("the walk goes key by key, each key's reference config first and the others in their order", () => {
  const keys = cardCaptureKeys([stepProof("a", "x=2", false), stepProof("a", "x=1", true), stepProof("a", "x=3", false), stepProof("b", "y=1", false)]);
  const steps = cardCaptureSteps(keys);
  assert.deepEqual(steps.map((s) => `${s.key.key}:${s.proof.config}`), ["a:x=1", "a:x=2", "a:x=3", "b:y=1"], "no reference: the first stands in");
});

test("a config's state is its latest mark waiting to be sent, else the proof's, and says what waits", () => {
  const p = stepProof("a", "", true, "conform");
  const item = (mark?: "conform" | "adjust", text = "") => ({ artifact: 1, type: "s", version: 1, text, ...(mark ? { mark } : {}) });
  assert.deepEqual(cardStepState(p, []), { mark: "conform", pending: false, note: false });
  assert.deepEqual(cardStepState(p, [item("adjust"), item("conform")]), { mark: "conform", pending: true, note: false }, "the last waiting mark wins");
  assert.deepEqual(cardStepState(p, [item("adjust"), item(undefined, "mot")]), { mark: "adjust", pending: true, note: true });
  assert.deepEqual(cardStepState(stepProof("a", "", true), [item(undefined, "mot")]), { mark: undefined, pending: false, note: true }, "a text alone leaves the sent mark, none here");
});

test("the tally counts conform, adjust and none, and how many configs wait to be sent", () => {
  const states = [{ mark: "conform" as const, pending: true, note: false }, { mark: "adjust" as const, pending: false, note: false }, { pending: false, note: true }, { pending: false, note: false }];
  assert.deepEqual(cardStepsTally(states), { conform: 1, adjust: 1, none: 2, pending: 2 });
});

test("a config's state is said in words for a label", () => {
  const tongue = tongueOf("fr");
  assert.equal(cardStepSaid({ mark: "adjust", pending: true, note: false }, tongue), "à ajuster, en attente d'envoi");
  assert.equal(cardStepSaid({ pending: false, note: false }, tongue), "sans avis");
  assert.equal(cardStepSaid({ pending: false, note: true }, tongue), "sans avis, commentaire en attente");
});

const walkRow = (pos: number, key: string, keyLabel: string, mark?: "conform" | "adjust", pending = false) => ({ pos, key, keyLabel, where: "x", state: { mark, pending, note: false } });
const walk = [walkRow(0, "a", "Connexion", "conform"), walkRow(1, "a", "Connexion", undefined, true), walkRow(2, "b", "Éléphant"), walkRow(3, "c", "Carte", "adjust")];

test("the key rows count each key's appraised configs and start at its reference config", () => {
  const rows = cardCaptureKeyRows(walk);
  assert.deepEqual(rows.map((r) => [r.n, r.key, r.label, r.pos, r.configs, r.appraised]), [[1, "a", "Connexion", 0, 2, 1], [2, "b", "Éléphant", 2, 1, 0], [3, "c", "Carte", 3, 1, 1]]);
  assert.deepEqual(rows[0]!.states.map((s) => [s.mark, s.pending]), [["conform", false], [undefined, true]]);
});

test("the key filter ignores accents and case and matches a number's start", () => {
  const rows = cardCaptureKeyRows(walk);
  assert.deepEqual(cardCaptureKeyMatches(rows, "ele").map((r) => r.key), ["b"]);
  assert.deepEqual(cardCaptureKeyMatches(rows, "CARTE").map((r) => r.key), ["c"]);
  assert.deepEqual(cardCaptureKeyMatches(rows, "2").map((r) => r.key), ["b"]);
  assert.deepEqual(cardCaptureKeyMatches(rows, "  ").map((r) => r.key), ["a", "b", "c"]);
  assert.deepEqual(cardCaptureKeyMatches(rows, "zzz"), []);
});

test("⇧→ from the last key goes to Tout vu and ⇧← from Tout vu to the last key's reference config", () => {
  assert.equal(cardCaptureKeyJump(walk, 0, 1), 2, "next key's reference");
  assert.equal(cardCaptureKeyJump(walk, 1, 1), 2);
  assert.equal(cardCaptureKeyJump(walk, 3, 1), 4, "Tout vu");
  assert.equal(cardCaptureKeyJump(walk, 4, -1), 3, "the last key");
  assert.equal(cardCaptureKeyJump(walk, 4, 1), 4);
  assert.equal(cardCaptureKeyJump(walk, 1, -1), 0, "a key's other config goes back to its own reference");
  assert.equal(cardCaptureKeyJump(walk, 0, -1), 0);
  assert.equal(cardCaptureKeyJump(walk, 3, -1), 2);
});

test("known config values read as icons, any other as text", () => {
  assert.deepEqual(cardConfigIcons("device=mobile,theme=dark"), [{ icon: "i-lucide-smartphone" }, { icon: "i-lucide-moon" }]);
  assert.deepEqual(cardConfigIcons("device=desktop,theme=light"), [{ icon: "i-lucide-monitor" }, { icon: "i-lucide-sun" }]);
  assert.deepEqual(cardConfigIcons("appareil=bureau,theme=sombre"), [{ icon: "i-lucide-monitor" }, { icon: "i-lucide-moon" }]);
  assert.deepEqual(cardConfigIcons("device=mobile,lang=en"), [{ icon: "i-lucide-smartphone" }, { text: "en" }]);
  assert.deepEqual(cardConfigIcons("tablet"), [{ text: "tablet" }]);
  assert.deepEqual(cardConfigIcons(""), [], "no axis: nothing to draw, the caller says it");
});

test("past six configs the rest goes behind +n and the current one stays shown", () => {
  const ps = Array.from({ length: 9 }, (_, i) => ({ config: `c=${i}` }));
  assert.deepEqual(cardConfigsShown(ps.slice(0, 6), ps[0]!, 6), { shown: ps.slice(0, 6), rest: [] });
  const first = cardConfigsShown(ps, ps[1]!, 6);
  assert.deepEqual(first.shown, ps.slice(0, 6));
  assert.deepEqual(first.rest, ps.slice(6));
  const far = cardConfigsShown(ps, ps[8]!, 6);
  assert.deepEqual(far.shown, [...ps.slice(0, 5), ps[8]!], "the current takes the last visible place");
  assert.deepEqual(far.rest, ps.slice(5, 8));
  assert.deepEqual(cardConfigsShown(ps, ps[5]!, 6).shown, ps.slice(0, 6), "the sixth is already in");
});

const RECT = { left: 100, top: 50, width: 400, height: 200 };

test("a drag gives a zone in proportions of the image, rounded to 4 decimals, whatever its direction", () => {
  assert.deepEqual(cardZoneOf({ x: 140, y: 70 }, { x: 300, y: 150 }, RECT), { x: 0.1, y: 0.1, w: 0.4, h: 0.4 });
  assert.deepEqual(cardZoneOf({ x: 300, y: 150 }, { x: 140, y: 70 }, RECT), { x: 0.1, y: 0.1, w: 0.4, h: 0.4 }, "dragged up and left");
  assert.deepEqual(cardZoneOf({ x: 101, y: 51 }, { x: 134, y: 117 }, { left: 100, top: 50, width: 300, height: 300 }), { x: 0.0033, y: 0.0033, w: 0.11, h: 0.22 });
  assert.deepEqual(cardZoneOf({ x: 50, y: 20 }, { x: 700, y: 400 }, RECT), { x: 0, y: 0, w: 1, h: 1 }, "a drag out of the image stops at its edge");
});

test("a move under 6 px is a point", () => {
  assert.deepEqual(cardZoneOf({ x: 300, y: 150 }, { x: 300, y: 150 }, RECT), { x: 0.5, y: 0.5, w: 0, h: 0 });
  assert.deepEqual(cardZoneOf({ x: 300, y: 150 }, { x: 303, y: 154 }, RECT), { x: 0.5, y: 0.5, w: 0, h: 0 });
  assert.notDeepEqual(cardZoneOf({ x: 300, y: 150 }, { x: 306, y: 150 }, RECT).w, 0, "6 px is a drag");
});

test("a zone is valid with four numbers in 0..1 that stay in the image", () => {
  assert.equal(cardZoneValid({ x: 0.3, y: 0.1, w: 0.2, h: 0.1 }), true);
  assert.equal(cardZoneValid({ x: 0.5, y: 0.5, w: 0, h: 0 }), true);
  for (const bad of [{ x: 0.9, y: 0, w: 0.2, h: 0 }, { x: 0, y: 0.9, w: 0, h: 0.2 }, { x: -0.1, y: 0, w: 0, h: 0 }, { x: 0, y: 0, w: 1.1, h: 0 }, { x: "0", y: 0, w: 0, h: 0 }, { x: 0, y: 0, w: 0 }, null, 3]) assert.equal(cardZoneValid(bad), false, JSON.stringify(bad));
});

test("a zone reads as zone x–x % × y–y % and a point as point x % × y %, with its side", () => {
  assert.equal(cardZoneText({ x: 0.34, y: 0.12, w: 0.24, h: 0.08 }, "after", FR_TONGUE), "après, zone 34–58 % × 12–20 %");
  assert.equal(cardZoneText({ x: 0.34, y: 0.12, w: 0, h: 0 }, "before", FR_TONGUE), "avant, point 34 % × 12 %");
});

test("zones are numbered sent first in the journal's order, then pending in the buffer's, both sides, the shown artifacts only", () => {
  const z = (x: number) => ({ x, y: 0.1, w: 0.1, h: 0.1 });
  const sent = (id: number, x: number) => ({ id, text: `envoyée ${id}`, zone: z(x), mark: null, at: "", actor: "d", actor_name: "d", line: 0, end_line: 0, anchor: "" });
  const shots = [{ id: 21, side: "before", comments: [sent(9, 0.9)] }, { id: 22, side: "after", comments: [sent(7, 0.7), { ...sent(8, 0.8), zone: null }, sent(3, 0.3)] }];
  const pending = [
    { artifact: 22, type: "screens", version: 1, text: "texte seul" },
    { artifact: 22, type: "screens", version: 1, text: "b", zone: z(0.5) },
    { artifact: 99, type: "screens", version: 1, text: "ailleurs", zone: z(0.2) },
    { artifact: 21, type: "screens", version: 1, text: "a", zone: z(0.6) },
    { artifact: 22, type: "other", version: 1, text: "autre type", zone: z(0.4) },
  ];
  const got = cardZones(shots as never, pending, "screens");
  assert.deepEqual(got.map((e) => [e.n, e.side, e.state, e.text, e.index, e.artifact]), [
    [1, "after", "sent", "envoyée 3", undefined, 22], [2, "after", "sent", "envoyée 7", undefined, 22], [3, "before", "sent", "envoyée 9", undefined, 21],
    [4, "after", "pending", "b", 1, 22], [5, "before", "pending", "a", 3, 21],
  ]);
});

test("a buffer read back keeps a valid zone item and drops a malformed one", () => {
  const item = { artifact: 22, type: "screens", version: 1, text: "ok", zone: { x: 0.1, y: 0.2, w: 0.3, h: 0.1 } };
  const raw = JSON.stringify([item, { ...item, text: "hors image", zone: { x: 0.9, y: 0.2, w: 0.3, h: 0.1 } }, { ...item, text: "mal formée", zone: "0.1,0.2" }, { ...item, text: "sans zone", zone: undefined }]);
  assert.deepEqual(cardFeedbackRead(raw).map((i) => i.text), ["ok", "sans zone"]);
});

test("« Mode Zone » is z on the artifact page only, where f is, with no other command on that key", () => {
  const zone = CARD_ARTIFACT_COMMANDS.list.find((c) => c.id === "card.viewer.zone");
  assert.deepEqual([zone?.label, zone?.keys], ["card.commands.viewerZone", ["z"]]);
  assert.equal(CARD_COMMANDS.list.some((c) => c.id === "card.viewer.zone"), false);
  assert.equal(CARD_ARTIFACT_COMMANDS.list.flatMap((c) => c.keys).filter((k) => k === "z").length, 1);
});

test("the frame centres the zone and fits its width", () => {
  const f = cardZoneFrame({ x: 0.4, y: 0.3, w: 0.2, h: 0.1 });
  assert.equal(f["--sk-zt-cx"], "0.5");
  assert.equal(f["--sk-zt-cy"], "0.35");
  assert.equal(f["--sk-zt-s"], "3.125", "the crop is the zone's width plus a margin (0.32), the image is 1 / 0.32 wide");
  assert.deepEqual([f["--sk-zt-x"], f["--sk-zt-y"], f["--sk-zt-w"], f["--sk-zt-h"]], ["40%", "30%", "20%", "10%"]);
});

test("a point gets a frame of its own", () => {
  const f = cardZoneFrame({ x: 0.5, y: 0.5, w: 0, h: 0 });
  assert.equal(f["--sk-zt-s"], "4", "a quarter of the image around it");
  assert.deepEqual([f["--sk-zt-w"], f["--sk-zt-h"]], ["0%", "0%"]);
});

test("a zone at an edge stays framed", () => {
  const f = cardZoneFrame({ x: 0, y: 0, w: 0.1, h: 0.1 });
  assert.equal(f["--sk-zt-cx"], "0.125", "the centre is held at half the crop from the edge");
  assert.equal(f["--sk-zt-cy"], "0.075");
  const g = cardZoneFrame({ x: 1, y: 1, w: 0, h: 0 });
  assert.equal(g["--sk-zt-cx"], "0.875");
  assert.equal(g["--sk-zt-cy"], "0.925");
  assert.equal(cardZoneFrame({ x: 0, y: 0, w: 1, h: 1 })["--sk-zt-s"], "1", "the whole image never needs more");
});

test("a wide zone opens at 100 %, a small one at the zoom that makes it about 70 % of the stage", () => {
  const zooms = [100, 150, 200, 300, 400] as const;
  assert.equal(cardZoneZoom({ x: 0, y: 0, w: 0.8, h: 0.2 }, zooms), 100);
  assert.equal(cardZoneZoom({ x: 0, y: 0, w: 0.4, h: 0.2 }, zooms), 150);
  assert.equal(cardZoneZoom({ x: 0, y: 0, w: 0.2, h: 0.2 }, zooms), 300);
  assert.equal(cardZoneZoom({ x: 0, y: 0, w: 0.05, h: 0.05 }, zooms), 400);
  assert.equal(cardZoneZoom({ x: 0.5, y: 0.5, w: 0, h: 0 }, zooms), 200, "a point is taken as a quarter of the image");
});

const SOURCE = { repository: "app", clone: "/c/app", head: "card-7", base: "origin/HEAD", source: "default" as const, copied: false, missing: "" as const, missing_from: "" as const, looked: [], files: 0, added: 0, removed: 0, fetched_at: "", pull: 0, pull_state: "", pull_url: "", stale: false };

test("the diff's warning counts the repositories without a base or a clone, never one without a head", () => {
  assert.equal(cardDiffWarned([]), 0);
  assert.equal(cardDiffWarned([SOURCE, { ...SOURCE, missing: "head" }]), 0);
  assert.equal(cardDiffWarned([{ ...SOURCE, missing: "base" }, { ...SOURCE, missing: "clone" }, { ...SOURCE, missing: "head" }, SOURCE]), 2);
});

test("v reads the file in the Diff: declared on the card, given an act only with the diff's acts, and the step apart", () => {
  assert.deepEqual(CARD_COMMANDS.list.find((c) => c.id === "card.diff.seen")?.keys, ["v"]);
  assert.equal(cardActs()["card.diff.seen"], undefined);
  assert.equal(cardActs({ step: () => {} })["card.diff.seen"], undefined);
  const seen = () => {};
  assert.equal(cardActs({ seen })["card.diff.seen"], seen);
  assert.equal(cardActs({ seen })["card.diff.next"], undefined);
  const steps: number[] = [];
  cardActs({ step: (by) => steps.push(by) })["card.diff.previous"]?.();
  assert.deepEqual(steps, [-1]);
});

test("J and K bring the next and the previous hunk of the Diff: declared on the card, given an act only with the diff's hunk act", () => {
  assert.deepEqual(CARD_COMMANDS.list.find((c) => c.id === "card.diff.hunkNext")?.keys, ["shift+j"]);
  assert.deepEqual(CARD_COMMANDS.list.find((c) => c.id === "card.diff.hunkPrevious")?.keys, ["shift+k"]);
  assert.equal(cardActs()["card.diff.hunkNext"], undefined);
  assert.equal(cardActs({ step: () => {} })["card.diff.hunkPrevious"], undefined);
  const moves: number[] = [];
  const acts = cardActs({ hunk: (by) => moves.push(by) });
  acts["card.diff.hunkNext"]?.();
  acts["card.diff.hunkPrevious"]?.();
  assert.deepEqual(moves, [1, -1]);
});

test("m and M go to the next and the previous comment of the Diff: declared on the card, given an act only with the diff's note act", () => {
  assert.deepEqual(CARD_COMMANDS.list.find((c) => c.id === "card.diff.noteNext")?.keys, ["m"]);
  assert.deepEqual(CARD_COMMANDS.list.find((c) => c.id === "card.diff.notePrevious")?.keys, ["shift+m"]);
  assert.equal(cardActs()["card.diff.noteNext"], undefined);
  assert.equal(cardActs({ hunk: () => {} })["card.diff.notePrevious"], undefined);
  const moves: number[] = [];
  const acts = cardActs({ note: (by) => moves.push(by) });
  acts["card.diff.noteNext"]?.();
  acts["card.diff.notePrevious"]?.();
  assert.deepEqual(moves, [1, -1]);
});

test("a text typed with no option chosen chooses « Autre… »; after an option it stays that option's note", () => {
  assert.deepEqual(cardDraftTyped({ option: "", other: false, note: "" }, "Ni l'un"), { option: "", other: true, note: "Ni l'un" });
  assert.deepEqual(cardDraftTyped({ option: "a", other: true, note: "x" }, "y"), { option: "", other: true, note: "y" });
  assert.deepEqual(cardDraftTyped({ option: "a", other: false, note: "" }, "parce que"), { option: "a", other: false, note: "parce que" });
});

test("the parent card's command has an act only when one is given, and its key is held by no other command of the page nor of the console", () => {
  assert.equal(cardActs()["card.split.parent"], undefined);
  const up = () => {};
  assert.equal(cardActs(undefined, undefined, undefined, undefined, undefined, undefined, undefined, undefined, undefined, up)["card.split.parent"], up);
  const parent = CARD_COMMANDS.list.find((c) => c.id === "card.split.parent")!;
  assert.deepEqual(parent.keys, ["shift+u"]);
  const others: { label: string; keys?: readonly string[] }[] = [...CARD_COMMANDS.list.filter((c) => c.id !== parent.id), ...Object.values(CONSOLE_COMMANDS)];   // widened: the console's keys are literal tuples, none of which holds "shift+u" by type
  assert.deepEqual(others.filter((c) => c.keys?.includes("shift+u")).map((c) => c.label), []);
});
