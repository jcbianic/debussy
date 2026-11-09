import { test } from "node:test";
import assert from "node:assert/strict";
import type { BoardActivity, BoardCards, BoardPlaced, BoardState, BoardView } from "./boards.ts";
import { boardArmingGroup, boardChosenIssue, boardGroupForm, boardIssueStateText, emptyBoardGroup, boardIssueFacts, emptyBoardArming, toBoardArmRequest, boardActivity, boardCost, boardMessage, boardSince, boardSpan, boardTime, boardAwaitedText, boardAwaiting, boardBand, boardCapacityText, boardInLine, boardIcon, boardCloneText, boardRepositoryText, boardCardPath, boardConfigPath, boardNavItems, boardPath, boardPipeline, emptyNewBoardCard, boardDraft, boardNextDraft, boardFileText, boardRefusal, boardSources, boardUnreadableText, canCreateBoard, emptyNewBoard, toBoardRequest, canAskBoardType, emptyNewBoardType, toBoardTypeRequest } from "./boards.ts";

const state = (id: string, sources: string[] | null = null, label = id): BoardState => ({ id, label, start: id === "todo", sources, when: "", end: "", fold: false });
const BOARD: BoardView = {
  id: "flux", name: "Flux", description: "", created_at: "", updated_at: "", requester: "director", requester_name: "director", start: "todo",
  states: [state("todo", null, "À faire"), state("doing", ["todo"])], columns: [{ id: "all", label: "Tout", states: ["todo", "doing"] }],
  types: [], issues: [], master: { model: "", instructions: "" }, activity: { first: "awaits", late: 0 }, repository: "acme/p", product: true, problem: "", icon: "kanban", color: "", capacity: 0,
};
const UNREADABLE: BoardView = { ...BOARD, start: "", states: [], columns: [], repository: "", product: false, problem: "decisions : se déclare dans un type de carte" };

test("a new-board form starts empty, and an id is all it needs: its form is the board's rule, judged by the gateway", () => {
  assert.deepEqual(emptyNewBoard(), { id: "", name: "", brief: "", repository: "", clone: "" });
  assert.equal(canCreateBoard(emptyNewBoard()), false);
  assert.equal(canCreateBoard({ ...emptyNewBoard(), id: "  " }), false);
  assert.equal(canCreateBoard({ ...emptyNewBoard(), id: "Mon Board" }), true);
  assert.equal(canCreateBoard({ ...emptyNewBoard(), id: " livraison " }), true);
});

test("the request is the form, trimmed", () => {
  assert.deepEqual(toBoardRequest({ id: " b ", name: " B ", brief: " trois états\n", repository: " acme/b ", clone: " /srv/b " }),
    { id: "b", name: "B", brief: "trois états", repository: "acme/b", clone: "/srv/b" });
});

test("a board says why it refuses a card a state, and nothing for a state it admits or the card already holds", () => {
  const card = { id: 1, title: "T", brief: "", board: "flux", state: "todo", state_at: "", created_at: "", updated_at: "", requester: "director", requester_name: "director", archived_at: null, type: "", issue: "", issue_url: "" };
  const activity: BoardPlaced["activity"] = { word: "manual", since: "", late: false, orchestrator: "", orchestrator_name: "", active: 0, cost_usd: 0, deposited: [], progress: "", progress_at: "", turn: 0 };
  const p: BoardPlaced = { card, activity, moves: [{ state: "doing", label: "En cours", refused: "" }, { state: "done", label: "Fait", refused: "pas depuis todo" }], awaited: [], outcome: "" };
  assert.deepEqual([boardRefusal(p, "doing"), boardRefusal(p, "done"), boardRefusal(p, "todo")], ["", "pas depuis todo", ""]);
});

test("whence a state is entered, and the file beside the definition, in words", () => {
  assert.equal(boardSources(state("a")), "depuis tout état");
  assert.equal(boardSources(state("a", ["b", "c"])), "depuis b, c");
  assert.equal(boardSources(state("a", [])), "depuis aucun état");
  for (const status of ["same", "changed", "invalid", "missing"] as const) assert.ok(boardFileText({ path: "", status, problem: "", text: "" }).length > 10);
  assert.match(boardFileText({ path: "", status: "same", problem: "decisions : …", text: "" }), /ne se lit plus/);   // the active definition no longer reads
});

test("a board whose definition no longer reads says why and what to do, and its entry in the sidebar says so", () => {
  assert.equal(boardUnreadableText(BOARD), "");
  assert.match(boardUnreadableText(UNREADABLE), /^Sa définition ne se lit plus \(decisions : se déclare dans un type de carte\)\. Ses cartes attendent .* master/);
  assert.equal(boardNavItems([UNREADABLE])[0]!.hint, "définition illisible");
  assert.equal(boardNavItems([UNREADABLE])[0]!.to, "/boards/flux");   // it still opens
});

test("the draft is the file's text, or the active definition when there is no file", () => {
  assert.equal(boardDraft("ACTIVE", { path: "", status: "same", problem: "", text: "FILE" }), "FILE");
  assert.equal(boardDraft("ACTIVE", { path: "", status: "missing", problem: "", text: "" }), "ACTIVE");
});

test("a file read again replaces a draft left as it was read, and keeps a draft being edited", () => {
  assert.equal(boardNextDraft("", null, "FILE"), "FILE");   // the first read
  assert.equal(boardNextDraft("FILE", "FILE", "FILE v2"), "FILE v2");   // not edited: it follows the file
  assert.equal(boardNextDraft("EDITED", "FILE", "FILE v2"), "EDITED");   // being edited: kept
});

test("a board has its page and its configuration, each board defined its entry in the sidebar, and its cards are seen in it", () => {
  assert.equal(boardPath("a b"), "/boards/a%20b");
  assert.equal(boardConfigPath("a b"), "/instance/boards/a%20b");
  assert.equal(boardCardPath("le flux", 3), "/boards/le%20flux/cards/3");
  assert.deepEqual(boardNavItems([BOARD]), [{ id: "board-flux", to: "/boards/flux", match: "/boards/flux", label: "Flux", icon: "i-lucide-kanban", hint: "board flux", keys: ["g b"] }]);
  assert.deepEqual(boardNavItems([BOARD, { ...BOARD, id: "ops" }]).map((i) => i.keys), [["g b"], undefined]);   // the first board only
  assert.deepEqual(boardNavItems([]), []);
  assert.deepEqual(emptyNewBoardCard(), { title: "", brief: "", type: "" });
});

test("a board's repository and its clone, in words", () => {
  assert.equal(boardRepositoryText({ ...BOARD, repository: "acme/p", product: true }), "acme/p (le Product de l'instance)");
  assert.equal(boardRepositoryText({ ...BOARD, repository: "acme/site", product: false }), "acme/site");
  assert.match(boardRepositoryText({ ...BOARD, repository: "", product: false }), /^aucun/);
  assert.equal(boardCloneText({ path: "/srv/b", designated: true, present: false }), "chemin désigné — pas encore cloné");
  assert.equal(boardCloneText({ path: "/r/clones/b", designated: false, present: true }), "celui de Debussy, dans le runtime de l'instance — cloné");
  assert.equal(boardCloneText({ path: "", designated: false, present: false }), "nulle part : désignez un chemin");
});

test("what a card awaits reads as its decisions' labels, and nothing when it awaits nothing", () => {
  const x = (label: string) => ({ id: label, label, on: [], by: "", options: [] });
  assert.equal(boardAwaitedText({ awaited: [] }), "");
  assert.equal(boardAwaitedText({ awaited: [x("Verdict de cadrage"), x("Validation")] }), "attend : Verdict de cadrage, Validation");
});

const at = (state: string, n: number) => ({ state, label: state.toUpperCase(), start: false, fold: false, cards: Array.from({ length: n }, () => ({}) as BoardPlaced) });
const CARDS: BoardCards = { board: "flux", total: 3, strays: [], turns: { capacity: 0, active: [], queue: [] }, columns: [
  { id: "x", label: "X", count: 2, states: [at("todo", 2), at("doing", 0)] }, { id: "y", label: "Y", count: 1, states: [at("done", 1)] }] };

test("a board's cards are spread by state in its columns' order, empty states included, each placed along the flow", () => {
  assert.deepEqual(boardPipeline(CARDS), [
    { id: "todo", label: "TODO", n: 2, progress: 0 }, { id: "doing", label: "DOING", n: 0, progress: 50 }, { id: "done", label: "DONE", n: 1, progress: 100 }]);
  assert.deepEqual(boardPipeline({ ...CARDS, columns: [] }), []);
  assert.deepEqual(boardPipeline({ ...CARDS, columns: [{ id: "x", label: "X", count: 0, states: [at("only", 0)] }] }), [{ id: "only", label: "ONLY", n: 0, progress: 0 }]);
});

test("a board whose cards are read shows how many and how they are spread; the others keep a plain entry", () => {
  const [flux] = boardNavItems([BOARD], { flux: CARDS });
  assert.equal(flux!.hint, "3 carte(s)");
  assert.equal(flux!.pipeline!.length, 3);
  assert.equal(boardNavItems([BOARD], { other: CARDS })[0]!.pipeline, undefined);
});

test("a board's look is its icon, Lucide's, on a tile of its colour in its entry when it has one", () => {
  assert.equal(boardIcon({ icon: "rocket" }), "i-lucide-rocket");
  const [tinted] = boardNavItems([{ ...BOARD, icon: "rocket", color: "teal" }]);
  assert.deepEqual([tinted!.icon, tinted!.tint], ["i-lucide-rocket", "teal"]);
  assert.equal(boardNavItems([BOARD])[0]!.tint, undefined);   // no colour: the icon alone
});

const QUIET: BoardActivity = { word: "manual", since: "", late: false, orchestrator: "", orchestrator_name: "", active: 0, cost_usd: 0, deposited: [], progress: "", progress_at: "", turn: 0 };
const NOW = Date.parse("2026-11-09T12:00:00Z");
const on = (activity: Partial<BoardActivity>, awaited: BoardPlaced["awaited"] = []): BoardPlaced => ({
  card: { id: 1, title: "T", brief: "", board: "flux", state: "todo", state_at: "", created_at: "2026-11-09T09:00:00Z", updated_at: "", requester: "director", requester_name: "director", archived_at: null, type: "", issue: "", issue_url: "" },
  activity: { ...QUIET, ...activity }, moves: [], awaited, outcome: "",
});

test("each activity has its band's words and the one gesture the tile offers", () => {
  assert.deepEqual(boardActivity("awaits"), { label: "À toi", icon: "i-lucide-hand", act: "decide" });
  assert.deepEqual(["failed", "idle", "unstarted", "running", "queued", "manual", "done"].map((w) => boardActivity(w as BoardActivity["word"]).act),
    ["relaunch", "relaunch", "start", "open", "open", "open", "open"]);
  assert.equal(boardActivity("done").label, "");   // a card that is done shows its state's label
});

test("a span of time is short; since when, a card that is done says when", () => {
  assert.deepEqual(["2026-11-09T11:59:20Z", "2026-11-09T11:48:00Z", "2026-11-09T09:00:00Z", "2026-11-07T12:00:00Z"].map((s) => boardSpan(s, null, NOW)), ["40 s", "12 min", "3 h", "2 j"]);
  assert.equal(boardSpan("x", null, NOW), "—");
  assert.equal(boardSince({ ...QUIET, word: "running", since: "2026-11-09T11:48:00Z" }, NOW), "depuis 12 min");
  assert.equal(boardSince({ ...QUIET, word: "done", since: "2026-11-07T12:00:00Z" }, NOW), "il y a 2 j");
  assert.equal(boardTime(on({ word: "running" }), NOW), "3 h");
  assert.equal(boardTime(on({ word: "done", since: "2026-11-09T10:00:00Z" }), NOW), "1 h");   // until its end state
});

test("what its sessions cost, « — » when it owns none", () => {
  assert.equal(boardCost({ ...QUIET, orchestrator: "id-1", cost_usd: 0 }), "$0.00");
  assert.equal(boardCost({ ...QUIET, cost_usd: 1.5 }), "$1.50");
  assert.equal(boardCost(QUIET), "—");
});

test("a tile says one thing under its title, by the card's activity", () => {
  const verdict = { id: "framing", label: "Verdict de cadrage", on: [], by: "director", options: [] };
  const look = { id: "check", label: "Vérification", on: [], by: "", options: [] };
  assert.deepEqual(boardMessage(on({ word: "awaits" }, [verdict]), NOW), { kind: "awaits", text: "attend : Verdict de cadrage", when: "" });
  assert.equal(boardMessage(on({ word: "failed" }), NOW)?.kind, "failed");
  assert.match(boardMessage(on({ word: "queued" }), NOW)!.text, /créneau/);
  assert.match(boardMessage(on({ word: "unstarted" }), NOW)!.text, /n'a pas démarré/);
  assert.deepEqual(boardMessage(on({ word: "running", progress: "Plan validé", progress_at: "2026-11-09T11:55:00Z" }), NOW),
    { kind: "progress", text: "Plan validé", when: "avancement · il y a 5 min" });
  assert.equal(boardMessage(on({ word: "idle", progress: "Tests verts", progress_at: "2026-11-09T09:00:00Z" }), NOW)?.kind, "stale");
  assert.deepEqual(boardMessage(on({ word: "running" }, [look]), NOW), { kind: "quiet", text: "attend : Vérification", when: "" });
  assert.equal(boardMessage(on({ word: "manual" }), NOW), null);
});

test("an issue says, besides its title, whether it is closed, its labels, whom it is assigned to and its milestone", () => {
  const issue = { ref: "a/b#1", number: 1, title: "t", url: "", body: "", state: "open", assignees: [] as string[], milestone: "", labels: [] as string[], updated_at: "" };
  assert.equal(boardIssueFacts(issue), "");
  assert.equal(boardIssueFacts({ ...issue, state: "closed", labels: ["ui", "bug"], assignees: ["octocat", "jc"], milestone: "v5" }), "fermée · ui, bug · @octocat @jc · milestone v5");
});

test("the arming form names its group, the board's first by default, its issue chosen among those read, and is sent with its board", () => {
  const groups = ["backlog", "v5"].map((id) => ({ id, label: id, state: "open", assignee: "", milestone: "", criteria: "ouvertes" }));
  assert.equal(boardArmingGroup(groups, emptyBoardArming())?.id, "backlog");
  assert.equal(boardArmingGroup(groups, { group: "v5", issue: 0 })?.id, "v5");
  assert.equal(boardArmingGroup([], emptyBoardArming()), undefined);
  assert.deepEqual(toBoardArmRequest("p", { group: "v5", issue: 12 }), { board: "p", group: "v5", issue: 12 });
  const issue = { ref: "a/b#12", number: 12, title: "t", url: "", body: "", state: "open", assignees: [], milestone: "", labels: [], updated_at: "" };
  const armable = { board: "p", repository: "a/b", group: groups[0]!, issues: [{ issue, card: null }] };
  assert.equal(boardChosenIssue(armable, { group: "", issue: 12 }), issue);
  assert.equal(boardChosenIssue(armable, { group: "", issue: 7 }), null);
  assert.equal(boardChosenIssue(null, { group: "", issue: 12 }), null);
});

test("an issue group's form starts on open issues assigned to @me, is filled from a group, and says its state in words", () => {
  assert.deepEqual(emptyBoardGroup(), { id: "", label: "", state: "open", assignee: "@me", milestone: "" });
  const g = { id: "bugs", label: "Bugs", state: "all", assignee: "", milestone: "v5", criteria: "ouvertes ou fermées · milestone « v5 »" };
  assert.deepEqual(boardGroupForm(g), { id: "bugs", label: "Bugs", state: "all", assignee: "", milestone: "v5" });
  assert.deepEqual(["open", "closed", "all", "odd"].map(boardIssueStateText), ["ouvertes", "fermées", "ouvertes ou fermées", "odd"]);
});

test("a card in its board's line says its place in its band and under its title", () => {
  assert.equal(boardBand({ ...QUIET, word: "queued", turn: 2 }), "En file · n° 2");
  assert.equal(boardBand({ ...QUIET, word: "running" }), "En cours");
  assert.equal(boardBand({ ...QUIET, word: "done" }, "Livrée"), "Livrée");   // a card that is done shows its state's label
  assert.match(boardMessage(on({ word: "queued", turn: 1 }), NOW)!.text, /plein.*n° 1/);
});

const TURNS = { capacity: 3, active: [1, 2], queue: [4, 5] };
test("a capacity is said as the places taken over the places it has and what waits; without a limit, only who works", () => {
  assert.equal(boardCapacityText(TURNS), "2 / 3 actives · 2 en file");
  assert.equal(boardCapacityText({ capacity: 3, active: [1], queue: [] }), "1 / 3 actives");
  assert.equal(boardCapacityText({ capacity: 0, active: [], queue: [] }), "Capacité : aucune");
  assert.equal(boardCapacityText({ capacity: 0, active: [1, 2], queue: [] }), "Capacité : aucune · 2 actives");
});

test("the cards that await the Director, and the cards in line in the brick's order, are read from the board's cards", () => {
  const placed = (id: number, word: BoardActivity["word"], turn = 0): BoardPlaced => ({ ...on({ word, turn }), card: { ...on({}).card, id } });
  const cards = { board: "flux", total: 3, strays: [], turns: TURNS, columns: [{ id: "all", label: "Tout", count: 3, states: [{ state: "todo", label: "À faire", start: true, fold: false, cards: [placed(5, "queued", 2), placed(4, "queued", 1), placed(2, "awaits")] }] }] } as BoardCards;
  assert.deepEqual(boardAwaiting(cards), [2]);
  assert.deepEqual(boardInLine(cards).map((p) => [p.card.id, p.activity.turn]), [[4, 1], [5, 2]]);   // the next to start first, whatever the column says
  assert.deepEqual([boardAwaiting(null), boardInLine(undefined)], [[], []]);
});

test("a type asked of the board needs an id and is sent trimmed", () => {
  assert.equal(canAskBoardType(emptyNewBoardType()), false);
  assert.deepEqual(toBoardTypeRequest({ id: " analyse ", label: " Analyse ", brief: " Une question. " }), { id: "analyse", label: "Analyse", brief: "Une question." });
});
