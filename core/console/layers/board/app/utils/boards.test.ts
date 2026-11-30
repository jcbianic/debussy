import { test } from "node:test";
import assert from "node:assert/strict";
import type { BoardStats, BoardWaiting, BoardConversation, BoardRoutine, BoardState, BoardView, BoardWatch } from "./boards.ts";
import { boardTabs, boardConversationTitle, boardWatchByCard, boardRecentConversations, boardDrawnConversations, boardStewardTally, boardRecruitPills, boardHeadOf, boardRecruitText, boardTalkContext, boardTalkTitle, boardAgent, boardAgentQuery, boardAgentFilter, boardRecruitSub, boardLineSpan, boardEveryText, boardUntilText, boardRoutineNext, boardRoutineAsks, boardsOpenToCards, cardFabBoard, boardAwaitingText, boardCapacityText, boardStateLineText, boardLimitedState, boardStateChip, boardWaitingFold, boardAwaitingLabel, boardWaitSince, boardStewardText, boardTab, boardTabQuery, boardSearch, boardSearchQuery, boardArmingGroup, boardArmingStatus, boardIssueStatus, boardArmableIssues, boardChosenIssue, boardGroupForm, boardIssueStateText, emptyBoardGroup, boardIssueFacts, emptyBoardArming, toBoardArmRequest, boardIcon, boardCloneText, boardRepositoryFacts, boardConfigPath, boardNavItems, boardSelfTag, boardPath, boardPipeline, emptyNewBoardCard, canCreateBoardCard, toBoardCardRequest, boardDraft, boardNextDraft, boardFileText, boardSources, boardUnreadableText, canCreateBoard, emptyNewBoard, toBoardRequest, canAskBoardType, emptyNewBoardType, toBoardTypeRequest, BOARD_COMMANDS, boardActs, boardLookOf, canSetBoardLook, toBoardLookRequest, boardIsPost, boardsOwn, boardsOfPosts, boardCardWord, canRemoveBoard, boardRemovalText, BOARD_LIST_PATH, boardArmOffered, BOARD_POST_MODEL_TEXT, BOARDS_NAV, boardTargetRows, boardWatchOf, boardPresence, boardFaceOf, BOARD_PRESENCE, boardPresenceText, boardStatePath, boardFilterQuery, boardPeekCards, BOARD_PEEK_CARDS, boardAgentTab } from "./boards.ts";
import { tongueOf } from "../../../../test/i18n.ts";
const FR_TONGUE = tongueOf("fr");

const state = (id: string, sources: string[] | null = null, label = id): BoardState => ({ id, label, start: id === "todo", sources, when: "", end: "", fold: false, steward: null, demandable: [] });
const BOARD: BoardView = {
  id: "flux", name: "Flux", description: "", created_at: "", updated_at: "", requester: "director", requester_name: "director", start: "todo",
  states: [state("todo", null, "À faire"), state("doing", ["todo"])], columns: [{ id: "all", label: "Tout", states: ["todo", "doing"], drain: false }],
  types: [], issues: [], steward: { function: "board-steward", agent: "board-steward", agent_name: "board-steward" }, activity: { first: "awaits", late: 0 }, routines: [], recipes: [], presets: [], preset: "", modified: false, watch: null, repositories: [{ id: "product", repository: "acme/p", role: "", default: true, product: true }], migration: "", former: [], problem: "", bounded: false, file: "", icon: "kanban", color: "", is_self: false, group: "", group_rank: 0, capacity: 0, state_capacity: {}, state_pause: {}, paused: false, model: "", post: false,
};
const UNREADABLE: BoardView = { ...BOARD, start: "", states: [], columns: [], repositories: [], migration: "", problem: "decisions : se déclare dans un type de carte" };

test("a new-board form starts empty, and a name is all it needs: the system emits the id", () => {
  assert.deepEqual(emptyNewBoard(), { name: "", brief: "", repository: "", clone: "", files: [] });
  assert.equal(canCreateBoard(emptyNewBoard()), false);
  assert.equal(canCreateBoard({ ...emptyNewBoard(), name: "  " }), false);
  assert.equal(canCreateBoard({ ...emptyNewBoard(), name: "Mon Board" }), true);
  assert.equal(canCreateBoard({ ...emptyNewBoard(), name: " Livraison " }), true);
});

test("the request is the form, trimmed", () => {
  assert.deepEqual(toBoardRequest({ name: " B ", brief: " trois états\n", repository: " acme/b ", clone: " /srv/b ", files: [] }),
    { name: "B", brief: "trois états", repository: "acme/b", clone: "/srv/b" });
});

test("whence a state is entered, and the file beside the definition, in words", () => {
  assert.equal(boardSources(state("a"), FR_TONGUE), "depuis tout état");
  assert.equal(boardSources(state("a", ["b", "c"]), FR_TONGUE), "depuis b, c");
  assert.equal(boardSources(state("a", []), FR_TONGUE), "depuis aucun état");
  for (const status of ["same", "changed", "invalid", "missing"] as const) assert.ok(boardFileText({ path: "", status, problem: "", text: "" }, FR_TONGUE).length > 10);
  assert.match(boardFileText({ path: "", status: "same", problem: "decisions : …", text: "" }, FR_TONGUE), /ne se lit plus/);   // the active definition no longer reads
});

test("a board whose definition no longer reads says why and what to do, and its entry in the sidebar says so", () => {
  assert.equal(boardUnreadableText(BOARD, FR_TONGUE), "");
  assert.match(boardUnreadableText(UNREADABLE, FR_TONGUE), /^Sa définition ne se lit plus \(decisions : se déclare dans un type de carte\)\. Ses cartes attendent .* Steward/);
  assert.equal(boardNavItems([UNREADABLE], undefined, FR_TONGUE)[0]!.hint, "définition illisible");
  assert.equal(boardNavItems([UNREADABLE], undefined, FR_TONGUE)[0]!.to, "/boards/flux");   // it still opens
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
  assert.deepEqual(boardNavItems([BOARD], undefined, FR_TONGUE), [{ id: "board-flux", to: "/boards/flux", match: "/boards/flux", label: "Flux", icon: "i-lucide-kanban", hint: "", keys: ["g b"] }]);
  assert.deepEqual(boardNavItems([BOARD, { ...BOARD, id: "ops" }], undefined, FR_TONGUE).map((i) => i.keys), [["g b"], undefined]);   // the first board only
  assert.deepEqual(boardNavItems([], undefined, FR_TONGUE), []);
  const paused = boardNavItems([{ ...BOARD, paused: true }], { boards: { flux: { todo: 2 } }, awaiting: { flux: 1 } }, FR_TONGUE)[0]!;   // folded to a line: no hint, no pipeline
  assert.deepEqual([paused.paused, paused.hint, paused.pipeline], [true, "", undefined]);
  assert.equal(boardNavItems([{ ...UNREADABLE, paused: true }], undefined, FR_TONGUE)[0]!.paused, undefined);   // an unreadable one says that first
  assert.deepEqual(emptyNewBoardCard(), { title: "", brief: "", type: "", files: [], ask: { to: "", picks: {} } });
});

test("a board whose cards await the Director wears their number as a warning badge, and none when there is none to wait or to say", () => {
  const counts = (awaiting: Record<string, number>) => ({ boards: { flux: { todo: 3 } }, awaiting });
  const [one] = boardNavItems([BOARD], counts({ flux: 1 }), FR_TONGUE);
  assert.deepEqual([one!.badge, one!.badgeLabel, one!.badgeTone], [1, "1 carte vous attend", "warn"]);
  assert.equal(boardNavItems([BOARD], counts({ flux: 2 }), FR_TONGUE)[0]!.badgeLabel, "2 cartes vous attendent");
  assert.equal(boardNavItems([BOARD], counts({}), FR_TONGUE)[0]!.badge, undefined);   // none waits: no badge at 0
  assert.equal(boardNavItems([BOARD], counts({ flux: 0 }), FR_TONGUE)[0]!.badge, undefined);
  assert.equal(boardNavItems([BOARD], null, FR_TONGUE)[0]!.badge, undefined);   // not read yet
  assert.equal(boardNavItems([UNREADABLE], counts({ flux: 2 }), FR_TONGUE)[0]!.badge, undefined);   // a board that does not read
  assert.equal(boardNavItems([{ ...BOARD, paused: true }], counts({ flux: 2 }), FR_TONGUE)[0]!.badge, undefined);   // a paused board, dimmed on one line
});

test("a board's repositories, in words: one as the repository, several each with its id and its role", () => {
  const app = { id: "app", repository: "acme/app", role: "l'app mobile", default: true, product: false };
  const api = { id: "api", repository: "acme/api", role: "", default: false, product: false };
  assert.deepEqual(boardRepositoryFacts({ ...BOARD, repositories: [app] }, FR_TONGUE), [{ label: "Dépôt", value: "acme/app — l'app mobile", mono: true }]);
  assert.deepEqual(boardRepositoryFacts({ ...BOARD, repositories: [app, api] }, FR_TONGUE), [
    { label: "Dépôt app", value: "acme/app (par défaut) — l'app mobile", mono: true },
    { label: "Dépôt api", value: "acme/api", mono: true },
  ]);
  const product = { id: "product", repository: "acme/p", role: "", default: true, product: true };
  assert.deepEqual(boardRepositoryFacts({ ...BOARD, repositories: [product] }, FR_TONGUE), [{ label: "Dépôt", value: "acme/p (le Product de l'instance)", mono: true }]);
  assert.match(boardRepositoryFacts({ ...BOARD, repositories: [] }, FR_TONGUE)[0]!.value as string, /^aucun/);
});

test("a board's clone, in words", () => {
  assert.equal(boardCloneText({ path: "/srv/b", designated: true, present: false, repository: "" }, FR_TONGUE), "chemin désigné — pas encore cloné");
  assert.equal(boardCloneText({ path: "/r/clones/b", designated: false, present: true, repository: "" }, FR_TONGUE), "dans le runtime de l'instance — cloné");
  assert.equal(boardCloneText({ path: "", designated: false, present: false, repository: "" }, FR_TONGUE), "nulle part : désignez un chemin");
});

const COUNTED = { todo: 2, doing: 0 };

test("a board's cards are spread by state in its columns' order, empty states included, each placed along the flow", () => {
  assert.deepEqual(boardPipeline(BOARD, COUNTED), [{ id: "todo", label: "À faire", n: 2, progress: 0 }, { id: "doing", label: "doing", n: 0, progress: 100 }]);
  assert.deepEqual(boardPipeline({ ...BOARD, columns: [] }, COUNTED), []);
  assert.deepEqual(boardPipeline({ ...BOARD, columns: [{ id: "x", label: "X", states: ["todo"], drain: false }] }, {}), [{ id: "todo", label: "À faire", n: 0, progress: 0 }]);
});

test("a board whose cards are counted shows how many and how they are spread; the others keep a plain entry", () => {
  const [flux] = boardNavItems([BOARD], { boards: { flux: { todo: 2, doing: 1, gone: 1 } }, awaiting: {} }, FR_TONGUE);   // a card at a state no column shows counts in the total
  assert.equal(flux!.hint, "4 carte(s)");
  assert.deepEqual(flux!.pipeline!.map((s) => s.n), [2, 1]);
  const [empty] = boardNavItems([BOARD], { boards: {}, awaiting: {} }, FR_TONGUE);   // counted, no card yet
  assert.equal(empty!.hint, "0 carte(s)");
  assert.deepEqual(empty!.pipeline!.map((s) => s.n), [0, 0]);
  assert.equal(boardNavItems([BOARD], undefined, FR_TONGUE)[0]!.pipeline, undefined);   // not counted (yet, or the read failed)
  assert.equal(boardNavItems([UNREADABLE], { boards: { flux: { todo: 1 } }, awaiting: { flux: 2 } }, FR_TONGUE)[0]!.hint, "définition illisible");
  assert.equal(boardNavItems([UNREADABLE], { boards: { flux: { todo: 1 } }, awaiting: { flux: 2 } }, FR_TONGUE)[0]!.pipeline, undefined);
});

test("a board's look is its icon, Lucide's, on a tile of its colour in its entry when it has one", () => {
  assert.equal(boardIcon({ icon: "rocket" }), "i-lucide-rocket");
  const [tinted] = boardNavItems([{ ...BOARD, icon: "rocket", color: "teal" }], undefined, FR_TONGUE);
  assert.deepEqual([tinted!.icon, tinted!.tint], ["i-lucide-rocket", "teal"]);
  assert.equal(boardNavItems([BOARD], undefined, FR_TONGUE)[0]!.tint, undefined);   // no colour: the icon alone
});

test("an issue says, besides its title, whether it is closed, its labels, whom it is assigned to and its milestone", () => {
  const issue = { ref: "a/b#1", number: 1, title: "t", url: "", body: "", state: "open", assignees: [] as string[], milestone: "", labels: [] as string[], updated_at: "", projects: [] };
  assert.equal(boardIssueFacts(issue, FR_TONGUE), "");
  assert.equal(boardIssueFacts({ ...issue, state: "closed", labels: ["ui", "bug"], assignees: ["octocat", "jc"], milestone: "v5" }, FR_TONGUE), "fermée · ui, bug · @octocat @jc · milestone v5");
});

test("the arming form names its group, the board's first by default, its issue chosen among those read, and is sent with its board", () => {
  const groups = ["backlog", "v5"].map((id) => ({ id, label: id, state: "open", assignee: "", milestone: "", status: "Todo", criteria: "ouvertes", repository: "app", connected: false }));
  assert.equal(boardArmingGroup(groups, emptyBoardArming())?.id, "backlog");
  assert.equal(boardArmingGroup(groups, { group: "v5", issue: 0, query: "", status: null })?.id, "v5");
  assert.equal(boardArmingGroup([], emptyBoardArming()), undefined);
  assert.deepEqual(toBoardArmRequest("p", { group: "v5", issue: 12, query: "tab", status: "" }), { board: "p", group: "v5", issue: 12 });
  const issue = { ref: "a/b#12", number: 12, title: "t", url: "", body: "", state: "open", assignees: [], milestone: "", labels: [], updated_at: "", projects: [{ project: "Roadmap", status: "Todo" }] };
  const armable = { board: "p", repository: "a/b", group: groups[0]!, statuses: ["Todo"], issues: [{ issue, card: null }] };
  assert.equal(boardChosenIssue(armable, { group: "", issue: 12, query: "", status: null }), issue);
  assert.equal(boardChosenIssue(armable, { group: "", issue: 7, query: "", status: null }), null);
  assert.equal(boardArmingStatus(groups, emptyBoardArming()), "Todo");   // the group's own, while none is chosen
  assert.equal(boardArmingStatus(groups, { group: "", issue: 0, query: "", status: "" }), "");   // all, chosen
  assert.equal(boardIssueStatus(issue), "Todo");
  assert.deepEqual(boardArmableIssues(armable, { group: "", issue: 0, query: "#12", status: "Todo" }, "Todo"), armable.issues);
  assert.deepEqual(boardArmableIssues(armable, emptyBoardArming(), "Done"), []);
  assert.equal(boardChosenIssue(null, { group: "", issue: 12, query: "", status: null }), null);
});

test("an issue group's form starts on open issues assigned to @me, is filled from a group, and says its state in words", () => {
  assert.deepEqual(emptyBoardGroup(), { id: "", label: "", state: "open", assignee: "@me", milestone: "", status: "", repository: "" });
  const g = { id: "bugs", label: "Bugs", state: "all", assignee: "", milestone: "v5", status: "Todo", criteria: "ouvertes ou fermées · milestone « v5 »", repository: "app", connected: false };
  assert.deepEqual(boardGroupForm(g), { id: "bugs", label: "Bugs", state: "all", assignee: "", milestone: "v5", status: "Todo", repository: "" });
  assert.equal(boardGroupForm({ ...g, repository: "api", connected: true }).repository, "api");
  assert.deepEqual(["open", "closed", "all", "odd"].map((s) => boardIssueStateText(s, FR_TONGUE)), ["ouvertes", "fermées", "ouvertes ou fermées", "odd"]);
});

test("a type asked of the board needs an id and is sent trimmed", () => {
  assert.equal(canAskBoardType(emptyNewBoardType()), false);
  assert.deepEqual(toBoardTypeRequest({ id: " analyse ", label: " Analyse ", brief: " Une question. ", files: [] }), { id: "analyse", label: "Analyse", brief: "Une question." });
});

const TURNS = { capacity: 3, active: [1, 2], queue: [4, 5], paused: false };
test("a capacity is said as the places taken over the places it has and what waits; without a limit, only who works", () => {
  assert.equal(boardCapacityText(TURNS, FR_TONGUE), "2 / 3 actives · 2 en file");
  assert.equal(boardCapacityText({ capacity: 3, active: [1], queue: [], paused: false }, FR_TONGUE), "1 / 3 actives");
  assert.equal(boardCapacityText({ capacity: 0, active: [], queue: [], paused: false }, FR_TONGUE), "Capacité : aucune");
  assert.equal(boardCapacityText({ capacity: 0, active: [1, 2], queue: [], paused: false }, FR_TONGUE), "Capacité : aucune · 2 actives");
});

test("a paused board says so before its capacity, which stays readable", () => {
  assert.equal(boardCapacityText({ ...TURNS, paused: true }, FR_TONGUE), "En pause · 2 / 3 actives · 2 en file");
  assert.equal(boardCapacityText({ capacity: 0, active: [], queue: [4], paused: true }, FR_TONGUE), "En pause · Capacité : aucune");
});

test("what waits for the Director on a board is worded from the brick's tally, its total first, a part at zero left out; the sidebar's badge is the same total", () => {
  const tally = { board: "flux", total: 4, asks: 1, awaits: 2, failed: 1, verdict: 3 };
  assert.equal(boardAwaitingText(tally, FR_TONGUE), "À vous : 4 · 2 à trancher · 1 réponse · 1 outil manquant");
  assert.equal(boardAwaitingText({ ...tally, total: 3, asks: 3, awaits: 0, failed: 0 }, FR_TONGUE), "À vous : 3 · 3 réponses");
  assert.equal(boardAwaitingText({ ...tally, total: 0, asks: 0, awaits: 0, failed: 0 }, FR_TONGUE), "");
  assert.equal(boardAwaitingText(null, FR_TONGUE), "");
  assert.equal(boardNavItems([BOARD], { boards: { flux: { todo: 6 } }, awaiting: { flux: 4 } }, FR_TONGUE)[0]!.badge, tally.total);   // both the brick's figure
});

const wc = (card: number, reason: string, since = "") => ({ card, title: `Carte ${card}`, reason, rank: 0, since, late: false }) as BoardWaiting;
const read = (cards: BoardWaiting[], paused = false) => ({ board: "flux", cards, paused });

test("what waits is folded in the order the Director reads it: what waits for him first, then what the machine holds, the brick's order kept in each; a group with none is left out", () => {
  const fold = boardWaitingFold(read([wc(9, "awaits"), wc(8, "asks"), wc(7, "asks"), wc(1, "barrier"), wc(2, "capacity"), wc(3, "start"), wc(4, "capacity"), wc(5, "paused")]), false, FR_TONGUE);
  assert.deepEqual(fold.yours.map((g) => [g.reason, g.label, g.cards.map((c) => c.card)]), [["asks", "Répondre", [8, 7]], ["awaits", "Trancher", [9]]]);
  assert.deepEqual(fold.held.map((g) => [g.reason, g.label, g.cards.map((c) => c.card)]), [
    ["capacity", "Board plein", [2, 4]],
    ["start", "Démarrage à venir", [3]],
    ["paused", "En pause", [5]],
    ["barrier", "Retenue par une barrière", [1]],
  ]);
  assert.deepEqual(fold.yours.map((g) => g.icon), ["i-lucide-message-circle-reply", "i-lucide-gavel"]);
  assert.deepEqual([fold.read, fold.paused, fold.count, fold.heldCount], ["ok", false, 3, 5]);   // the count is what waits for him, never what the machine holds
  assert.deepEqual(boardWaitingFold(read([]), false, FR_TONGUE).yours, []);
  assert.deepEqual(boardWaitingFold(read([wc(1, "barrier")]), false, FR_TONGUE).yours, []);
});

test("a fold says whether it is still read, failed to be, or read, and whether the board is paused (the brick says it)", () => {
  const empty = { yours: [], held: [], count: 0, heldCount: 0, paused: false };
  assert.deepEqual(boardWaitingFold(null, false, FR_TONGUE), { read: "loading", ...empty });
  assert.deepEqual(boardWaitingFold(undefined, true, FR_TONGUE), { read: "failed", ...empty });
  const stale = boardWaitingFold(read([wc(3, "asks")]), true, FR_TONGUE);   // a read that failed after one succeeded keeps the last list, and never says nothing waits
  assert.deepEqual([stale.read, stale.count], ["failed", 1]);
  assert.equal(boardWaitingFold(read([wc(1, "capacity")], true), false, FR_TONGUE).paused, true);
});

test("what waits for the Director is counted in the words of the sidebar's badge, and the badge uses the same", () => {
  assert.equal(boardAwaitingLabel(1, FR_TONGUE), "1 carte vous attend");
  assert.equal(boardAwaitingLabel(3, FR_TONGUE), "3 cartes vous attendent");
  assert.equal(boardNavItems([BOARD], { boards: { flux: { todo: 3 } }, awaiting: { flux: 3 } }, FR_TONGUE)[0]!.badgeLabel, boardAwaitingLabel(3, FR_TONGUE));
});

test("since when a card waits is a duration, as the Accueil says it", () => {
  const at = Date.parse("2026-11-10T12:05:00Z");
  assert.equal(boardWaitSince("2026-11-10T09:00:00Z", at, FR_TONGUE), "depuis 3 h 05");
  assert.equal(boardWaitSince("2026-11-10T12:00:00Z", at, FR_TONGUE), "depuis 5 min");
  assert.equal(boardWaitSince("", at, FR_TONGUE), "");
});

test("a board's page shows its cards unless the URL asks for its journal, which alone goes into the URL", () => {
  assert.equal(boardTab({}), "cards");
  assert.equal(boardTab({ view: "journal" }), "journal");
  assert.equal(boardTab({ view: ["journal", "x"] }), "journal");
  assert.equal(boardTab({ view: "autre" }), "cards");
  assert.deepEqual(boardTabQuery("cards"), {});
  assert.deepEqual(boardTabQuery("journal"), { view: "journal" });
});

test("the journal tab says what it holds: what happened to the board and to its cards", () => {
  assert.equal(boardTabs(FR_TONGUE).find((t) => t.id === "journal")!.hint, "ce qui est arrivé au board et à ses cartes");
});

test("a steward's pill says in its tooltip what a click does", () => {
  assert.equal(boardStewardText({ name: "Flux" }, { label: "Ravel · steward · Flux" }, undefined, FR_TONGUE), "Parler au Board Steward du board Flux (Ravel · steward · Flux)");
  assert.equal(boardStewardText({ name: "Flux" }, { label: "Ravel · steward · Flux" }, "working", FR_TONGUE), "Parler au Board Steward du board Flux (Ravel · steward · Flux) · au travail");
  assert.equal(boardStewardText({ name: "Flux" }, null, undefined, FR_TONGUE), "Démarrer le Board Steward du board Flux");
});


test("a state's limit is said as the places taken over the places it has, its pause and what is in line; none says it has no limit", () => {
  assert.equal(boardStateLineText({ capacity: 2, placed: [1, 2], queue: [3], paused: false }, FR_TONGUE), "2 / 2 places · 1 en file");
  assert.equal(boardStateLineText({ capacity: 2, placed: [1], queue: [], paused: false }, FR_TONGUE), "1 / 2 places");
  assert.equal(boardStateLineText({ capacity: 0, placed: [], queue: [], paused: false }, FR_TONGUE), "aucune limite");
  assert.equal(boardStateLineText({ capacity: 0, placed: [1], queue: [4, 5], paused: true }, FR_TONGUE), "aucune limite · en pause · 2 en file");
  assert.equal(boardStateLineText({ capacity: 1, placed: [1], queue: [], paused: true }, FR_TONGUE), "1 / 1 places · en pause");
  assert.equal(boardStateLineText(undefined, FR_TONGUE), "aucune limite");
});

test("a state's chip is the cards placed over its places and what is in line, short; none has no figure", () => {
  assert.equal(boardStateChip({ capacity: 2, placed: [1], queue: [3, 4], paused: false }), "1/2 +2");
  assert.equal(boardStateChip({ capacity: 0, placed: [1, 2], queue: [], paused: true }), "2");
  assert.equal(boardStateChip(undefined), "");
});

test("a card may be put on any board whose definition reads; the button opens on the board shown, else on the first", () => {
  const boards = [{ id: "a", problem: "", post: false }, { id: "b", problem: "grammaire", post: false }, { id: "c", problem: "", post: false }, { id: "poste-instance", problem: "", post: true }];
  assert.deepEqual(boardsOpenToCards(boards).map((b) => b.id), ["a", "c"]);   // not a post's board either
  assert.equal(cardFabBoard(boardsOpenToCards(boards), "c"), "c");
  assert.equal(cardFabBoard(boardsOpenToCards(boards), "b"), "a");   // the board shown cannot take it
  assert.equal(cardFabBoard(boardsOpenToCards(boards), "poste-instance"), "a");   // nor can a post's board
  assert.equal(cardFabBoard(boardsOpenToCards(boards), undefined), "a");
  assert.equal(cardFabBoard([], "a"), "");
});

const routine = (more: Partial<BoardRoutine> = {}, declared: Partial<BoardRoutine["routine"]> = {}): BoardRoutine => ({
  routine: { id: "hygiene", label: "Hygiène", every: 30, title: "Hygiène", type: "", brief: "", quota: "", places: 0, ...declared },
  on: true, card: 0, last_at: "", next_at: "", held: "", why: "", ...more,
});
const AT = Date.parse("2026-11-10T10:00:00Z");

test("an interval is said in the largest unit that divides it", () => {
  assert.deepEqual([1, 30, 60, 120, 90, 1440, 10080].map((m) => boardEveryText(m, FR_TONGUE)), ["1 min", "30 min", "1 h", "2 h", "90 min", "1 j", "7 j"]);
});

test("the time until an instant is said to the minute, and an instant gone is the next pass", () => {
  const until = (s: string) => boardUntilText(s, AT, FR_TONGUE);
  assert.equal(until("2026-11-10T10:12:00Z"), "dans 12 min");
  assert.equal(until("2026-11-10T10:00:20Z"), "dans moins d'une minute");
  assert.equal(until("2026-11-10T12:05:00Z"), "dans 2 h 05");
  assert.equal(until("2026-11-10T09:00:00Z"), "à la prochaine passe");
  assert.equal(until(""), "à la prochaine passe");
});

test("a routine says when its next card is due, or what holds it back, in the brick's words", () => {
  assert.equal(boardRoutineNext(routine({ held: "waiting", next_at: "2026-11-10T10:12:00Z" }), AT, FR_TONGUE), "prochaine dans 12 min");
  assert.equal(boardRoutineNext(routine({ held: "quota", why: "le quota dépasse « ok »" }), AT, FR_TONGUE), "le quota dépasse « ok »");
  assert.equal(boardRoutineNext(routine(), AT, FR_TONGUE), "prête : s'ouvre à la prochaine passe");
});

test("what a routine asks is read from its declaration, empty when it asks nothing", () => {
  assert.equal(boardRoutineAsks(routine().routine, FR_TONGUE), "");
  assert.equal(boardRoutineAsks(routine({}, { quota: "ok", places: 1 }).routine, FR_TONGUE), "quota « ok » au pire · 1 place libre");
  assert.equal(boardRoutineAsks(routine({}, { places: 2 }).routine, FR_TONGUE), "2 places libres");
});

test("the search among a board's cards is read from the URL and written there only when it says something", () => {
  assert.equal(boardSearch({}), "");
  assert.equal(boardSearch({ q: "garde" }), "garde");
  assert.equal(boardSearch({ q: ["a", "b"] }), "a");
  assert.deepEqual(boardSearchQuery("garde"), { q: "garde" });
  assert.deepEqual(boardSearchQuery("  "), {});
});

test("the agent whose cards are shown is read from the URL and written there only when there is one, beside the search", () => {
  assert.equal(boardAgent({}), "");
  assert.equal(boardAgent({ agent: "farrenc" }), "farrenc");
  assert.equal(boardAgent({ agent: ["a", "b"] }), "a");
  assert.deepEqual(boardAgentQuery("farrenc"), { agent: "farrenc" });
  assert.deepEqual(boardAgentQuery(""), {});
});

test("a click on a number sets the filter, a second click on the same one or the cross removes it, another number replaces it", () => {
  assert.equal(boardAgentFilter("", "farrenc"), "farrenc");
  assert.equal(boardAgentFilter("farrenc", "farrenc"), "");
  assert.equal(boardAgentFilter("farrenc", "ravel"), "ravel");
});

test("a line of a text is its span, for the editor's cursor", () => {
  assert.deepEqual(boardLineSpan("ab\ncde\nf", 2), [3, 6]);
  assert.deepEqual(boardLineSpan("ab\ncde\nf", 1), [0, 2]);
  assert.equal(boardLineSpan("ab", 0), null);
  assert.equal(boardLineSpan("ab", 2), null);
});

test("a card is sent with its board, its type and, when something is asked for its next step, the demand", () => {
  const card = { title: " Le tableau ", brief: " Une page. ", type: "fix", files: [], ask: { to: "", picks: {} } };
  assert.deepEqual(toBoardCardRequest("self", card), { title: "Le tableau", brief: "Une page.", board: "self", type: "fix" });   // nothing asked: no demand
  const asked = { ...card, ask: { to: "", picks: { framing: "required", proto: "optional" } } } as const;
  assert.deepEqual(toBoardCardRequest("self", asked).ask, { to: "", required: ["framing"], optional: ["proto"] });
});

test("a column's limit is drawn for a state the board knows and works at, never for an end state nor one it does not know yet (the cards and the board are two reads)", () => {
  const states = [state("todo", null, "À faire"), { ...state("done"), end: "success" as const }];
  assert.equal(boardLimitedState(states, "todo")?.label, "À faire");
  assert.equal(boardLimitedState(states, "done"), undefined);
  assert.equal(boardLimitedState(states, "review"), undefined);
});

test("the sidebar groups the boards: a heading for a named group, a divider between unnamed ones, a tag on the self board", () => {
  const at = (id: string, group: string, group_rank: number, is_self = false): BoardView => ({ ...BOARD, id, name: id, group, group_rank, is_self });
  const items = boardNavItems([at("a", "Inklyne", 0), at("b", "Inklyne", 0), at("c", "", 1), at("d", "", 2, true), at("e", "Autre", 3)], undefined, FR_TONGUE);
  assert.deepEqual(items.map((i) => [i.id, i.heading, i.divider, i.tag]), [
    ["board-a", "Inklyne", undefined, undefined],   // the first group opens with its heading
    ["board-b", undefined, undefined, undefined],   // the same group: nothing between
    ["board-c", undefined, true, undefined],        // an unnamed group: a divider
    ["board-d", undefined, true, "self"],           // another unnamed group, kept apart from its neighbour: a divider; the self board's tag
    ["board-e", "Autre", undefined, undefined],     // a heading is separation enough
  ]);
  assert.deepEqual(boardNavItems([at("a", "", 0), at("b", "", 0)], undefined, FR_TONGUE).map((i) => [i.heading, i.divider]), [[undefined, undefined], [undefined, undefined]]);   // no groups: as before
  assert.equal(boardSelfTag, "self");
});

const conversation = (name: string, born_at: string, archived = false) => ({ name, born_at, archived }) as BoardConversation;

test("the rail lists a board's three most recent conversations that are not archived, in the order the brick gave them", () => {
  const all = [conversation("a", "4"), conversation("b", "3", true), conversation("c", "2"), conversation("d", "1"), conversation("e", "0")];
  assert.deepEqual(boardRecentConversations(all).map((c) => c.name), ["a", "c", "d"]);
  assert.deepEqual(boardRecentConversations([]), []);
});

test("a post's board is the core's model: the sidebar and the instance's own boards leave it out, and its cards are requests", () => {
  const post: BoardView = { ...BOARD, id: "poste-master-flux", name: "Requêtes du Board Steward de Flux", model: "poste", post: true, steward: null };
  assert.deepEqual([boardIsPost(BOARD), boardIsPost(post)], [false, true]);
  assert.deepEqual(boardNavItems([post, BOARD], undefined, FR_TONGUE).map((i) => i.id), ["board-flux"]);   // not in the sidebar
  assert.deepEqual(boardNavItems([post, BOARD], undefined, FR_TONGUE).map((i) => i.keys), [["g b"]]);   // the shortcut stays on the first board listed
  assert.deepEqual(boardsOwn([post, BOARD]), [BOARD]);
  assert.deepEqual(boardsOfPosts([post, BOARD]), [post]);
  assert.equal(boardCardWord(post, FR_TONGUE).new, "Nouvelle requête");
  assert.equal(boardCardWord(BOARD, FR_TONGUE).new, "Nouvelle carte");
  assert.equal(BOARD_POST_MODEL_TEXT, "board.config.postModel");
});

test("the board's page declares s for its steward, e for its team and [ ] for the steward's conversations; acts come only when there is something to open", () => {
  assert.deepEqual(BOARD_COMMANDS.list.map((c) => [c.id, c.keys]), [["board.steward", ["s"]], ["board.team", ["e"]], ["board.talk.previous", ["["]], ["board.talk.next", ["]"]], ["board.delete", undefined]]);   // deleting has no default key
  const seen: number[] = [];
  const asked: string[] = [];
  const acts = boardActs({ step: (by) => seen.push(by), remove: () => asked.push("remove"), steward: () => asked.push("steward"), team: () => asked.push("team") });
  acts["board.delete"]!();
  acts["board.steward"]!();
  acts["board.team"]!();
  assert.deepEqual(asked, ["remove", "steward", "team"]);
  acts["board.talk.next"]!();
  acts["board.talk.previous"]!();
  assert.deepEqual(seen, [1, -1]);
  assert.deepEqual(boardActs({}), { "board.steward": undefined, "board.team": undefined, "board.talk.previous": undefined, "board.talk.next": undefined, "board.delete": undefined });
});

test("a board's look form starts from its words, needs a name, and is sent trimmed", () => {
  const form = boardLookOf({ ...BOARD, description: "Court.", color: "blue" });
  assert.deepEqual(form, { name: "Flux", description: "Court.", icon: "kanban", color: "blue" });
  assert.equal(canSetBoardLook(form), true);
  assert.equal(canSetBoardLook({ ...form, name: "  " }), false);
  assert.deepEqual(toBoardLookRequest({ ...form, name: " Autre ", description: " Dit. " }), { name: "Autre", description: "Dit.", icon: "kanban", color: "blue" });
});

test("a post's board between two groups does not break them: the groups are read among the boards the sidebar shows", () => {
  const at = (id: string, group: string, group_rank: number, post = false): BoardView => ({ ...BOARD, id, name: id, group, group_rank, post });
  const items = boardNavItems([at("a", "G", 0), at("poste-x", "", 1, true), at("b", "G", 0)], undefined, FR_TONGUE);
  assert.deepEqual(items.map((i) => [i.id, i.heading, i.divider]), [["board-a", "G", undefined], ["board-b", undefined, undefined]]);
});

test("a card is armed from an issue only on a board that has issue groups and a card type", () => {
  const group = { id: "backlog", label: "À cadrer", criteria: "", state: "open", assignee: "", milestone: "", status: "", repository: "app", connected: false };
  const type = { id: "carte" } as BoardView["types"][number];
  assert.equal(boardArmOffered({ ...BOARD, issues: [group], types: [type] }), true);
  assert.equal(boardArmOffered({ ...BOARD, issues: [], types: [type] }), false);   // no issue group: nothing to arm from
  assert.equal(boardArmOffered({ ...BOARD, issues: [group], types: [] }), false);   // no type: no card is put before one is asked
});

test("« Gérer les boards » closes the boards' section: the page of the boards, current under it, with no key of its own; an instance with no board has it alone", () => {
  assert.deepEqual([BOARDS_NAV.to, BOARDS_NAV.match, BOARDS_NAV.label, BOARDS_NAV.keys], ["/instance/boards", "/instance/boards", "Gérer les boards", undefined]);
  assert.deepEqual([...boardNavItems([], undefined, FR_TONGUE), BOARDS_NAV].map((i) => i.label), ["Gérer les boards"]);
});

const recruit = (agent: string) => ({ agent, agent_name: agent.toUpperCase(), posts: ["P"], department: "", working: false, awaits: false, has_face: false, cards: 0, reliefs: 0 });

test("the header draws the steward apart, then five faces, and folds the rest into +N; without a steward, five faces", () => {
  const all = ["ravel", "satie", "lucie", "faure", "bizet", "cage", "debussy"].map((a) => recruit(a));
  const pills = boardRecruitPills(all, "ravel");
  assert.equal(pills.steward?.agent, "ravel");   // the steward is apart, first
  assert.deepEqual(pills.shown.map((r) => r.agent), ["satie", "lucie", "faure", "bizet", "cage"]);   // then five faces
  assert.deepEqual(pills.more.map((r) => r.agent), ["debussy"]);   // 7 recruits: N = 1
  assert.deepEqual(boardRecruitPills(all.slice(0, 6), "ravel").more, []);   // 6 recruits: the steward and five faces, no +N
  const none = boardRecruitPills(all, undefined);
  assert.equal(none.steward, undefined);
  assert.deepEqual(none.shown.map((r) => r.agent), ["ravel", "satie", "lucie", "faure", "bizet"]);
  const alone = boardRecruitPills([all[0]!], "ravel");
  assert.deepEqual([alone.steward, alone.shown, alone.more], [all[0], [], []]);   // the steward alone
});

test("an agent is at work when the board says so, quiet otherwise, and says nothing while the board cannot say (an unreadable definition)", () => {
  assert.equal(boardPresence(["ravel"], "ravel"), "working");
  assert.equal(boardPresence(["ravel"], "satie"), "quiet");
  assert.equal(boardPresence(null, "ravel"), undefined);
  assert.deepEqual(BOARD_PRESENCE, { working: "board.presence.working", quiet: "board.presence.quiet" });
  assert.equal(boardPresenceText("working", FR_TONGUE), "au travail");
  assert.equal(boardPresenceText(undefined, FR_TONGUE), "");
});

test("the head of a board is the holder of its steward's post, none without one; a recruit's face says whom a click talks to", () => {
  const held = (agent: string) => ({ function: "board-steward", agent, agent_name: agent });
  assert.equal(boardHeadOf({ ...BOARD, steward: held("ravel") }), "ravel");
  assert.equal(boardHeadOf({ ...BOARD, steward: undefined } as never), undefined);
  assert.equal(boardRecruitText(recruit("ravel"), undefined, FR_TONGUE), "Parler à RAVEL");
  assert.equal(boardRecruitText(recruit("ravel"), "quiet", FR_TONGUE), "Parler à RAVEL (silencieux)");
  assert.equal(boardRecruitText({ ...recruit("ravel"), awaits: true }, "working", FR_TONGUE), "Parler à RAVEL (au travail) : vous attend");   // a conversation waits for the Director
});

test("a recruit's subtitle is its posts, or its department when it holds none, or nothing; the brick's order is kept", () => {
  assert.equal(boardRecruitSub({ posts: ["A", "B"], department: "Tech" }), "A, B");
  assert.equal(boardRecruitSub({ posts: [], department: "Design" }), "Design");
  assert.equal(boardRecruitSub({ posts: [], department: "" }), "");
  const team = ["farrenc", "ravel", "chopin", "cage", "bach", "satie", "lucie", "faure"].map((a) => recruit(a));   // not alphabetical: no sort
  assert.deepEqual(boardRecruitPills(team, "farrenc").shown.map((r) => r.agent), ["ravel", "chopin", "cage", "bach", "satie"]);
  assert.deepEqual(boardRecruitPills(team, "farrenc").more.map((r) => r.agent), ["lucie", "faure"]);
});

test("a board is deleted only once its name is typed exactly", () => {
  assert.equal(canRemoveBoard("Flux", { name: "Flux" }), true);
  for (const typed of ["", "flux", "Flux ", " Flux", "Flu"]) assert.equal(canRemoveBoard(typed, { name: "Flux" }), false, typed);
  assert.equal(canRemoveBoard("", { name: "" }), false);   // a board always has a name: an empty one arms nothing
});

test("what a deletion takes is said in words, in the plural when there are several", () => {
  assert.equal(boardRemovalText({ cards: 3 }, FR_TONGUE), "3 cartes");
  assert.equal(boardRemovalText({ cards: 1 }, FR_TONGUE), "1 carte");
  assert.equal(boardRemovalText({ cards: 0 }, FR_TONGUE), "aucune carte");
  assert.equal(BOARD_LIST_PATH, "/instance/boards");
});

test("a recruit's panel says who and where, and the rights in the brick's word", () => {
  assert.equal(boardTalkTitle("Farrenc", "debussy"), "Farrenc · debussy");
  assert.equal(boardTalkContext("declared", FR_TONGUE), "Voit les cartes et l'équipe du board · lecture seule déclarée");
  assert.equal(boardTalkContext("real", FR_TONGUE), "Voit les cartes et l'équipe du board · lecture seule");
});

test("the watch's cards are found by number, each with its keeper and its round", () => {
  const w: BoardWatch = { board: "flux", unsaid: [], stopped: 1, keepers: [
    { name: "task-flux-1", session: "", status: "", cost_usd: 0, last_said: "", last_card: 4, cards: [{ id: 4, title: "A", state: "build", since: "", told_at: "2026-11-19T14:52:00Z", n: 1, tries: 2, asks: false }] },
  ] };
  assert.deepEqual(boardWatchByCard(w), { 4: { keeper: "task-flux-1", told_at: "2026-11-19T14:52:00Z", n: 1, tries: 2 } });
  assert.deepEqual(boardWatchByCard(null), {});
});

test("the face of an agent is read from the recruits, none when it is no recruit", () => {
  const recruits = [{ agent: "ravel", agent_name: "Ravel", has_face: true }] as unknown as Parameters<typeof boardFaceOf>[0];
  assert.deepEqual(boardFaceOf(recruits, "ravel"), { id: "ravel", name: "Ravel", has_face: true });
  assert.equal(boardFaceOf(recruits, "satie"), undefined);
});


test("the watch is read from the stewards: the post `watch`, its keepers and the brick's figures, never counted from its cards", () => {
  const keepers = [{ name: "task-flux-1", session: "", status: "", cost_usd: 0, last_said: "", last_card: 0, cards: [] }];
  const stewards = { board: "flux", stewards: [
    { id: "stage:landing", keepers: [], cards: [{ card: 2, told: false }], unsaid: [], stopped: 0 },
    { id: "watch", keepers, cards: [{ card: 4, told: true }, { card: 9, told: false }, { card: 11, told: false }], unsaid: [9], stopped: 1 },
  ] } as unknown as Parameters<typeof boardWatchOf>[0];
  assert.deepEqual(boardWatchOf(stewards), { board: "flux", keepers, unsaid: [9], stopped: 1 });   // 11 is not due yet: the brick says so
  assert.equal(boardWatchOf({ board: "flux", stewards: [] }), null);
  assert.equal(boardWatchOf(null), null);
});

test("a board's types with a target are worded one row each: the median beside its target, over it marked", () => {
  const type = (t: Partial<BoardStats["by_type"][number]>): BoardStats["by_type"][number] => ({ type: "m", label: "Moyenne", cards: 3, cost_median_usd: 1.8, cost_target_usd: 2, lead_median_s: 7200, lead_target_s: 3600, ...t });
  assert.deepEqual(boardTargetRows([], FR_TONGUE), []);
  const rows = boardTargetRows([type({}), type({ type: "s", label: "Petite", cost_median_usd: 2.5, lead_median_s: null }), type({ type: "l", label: "Grande", cost_target_usd: null, lead_target_s: null, cards: 0, cost_median_usd: null, lead_median_s: null })], FR_TONGUE);
  assert.deepEqual(rows.map((r) => [r.label, r.cost.text, r.cost.miss, r.lead.text, r.lead.miss]), [
    ["Moyenne", "$1.80 / $2.00", false, "2 h 00 / 1 h 00", true],
    ["Petite", "$2.50 / $2.00", true, "—", false],
    ["Grande", "—", false, "—", false],
  ]);
});

test("a type with no target for a measure shows its median alone, its target « — » titled « sans cible »", () => {
  const [row] = boardTargetRows([{ type: "m", label: "Moyenne", cards: 2, cost_median_usd: 1.8, cost_target_usd: null, lead_median_s: 600, lead_target_s: 900 }], FR_TONGUE);
  assert.deepEqual([row!.cost.text, row!.cost.title, row!.cost.miss], ["$1.80 / —", "sans cible", false]);
  assert.deepEqual([row!.lead.text, row!.lead.title], ["10 min / 15 min", ""]);
});

test("a conversation is shown by its current session's title, or by its own when the session is not read", () => {
  const talk = (title: string, current: { title: string } | null) => ({ title, current }) as unknown as BoardConversation;
  assert.equal(boardConversationTitle(talk("Steward du board X", { title: "Les cartes bloquées" })), "Les cartes bloquées");
  assert.equal(boardConversationTitle(talk("Steward du board X", { title: "" })), "Steward du board X");
  assert.equal(boardConversationTitle(talk("Steward du board X", null)), "Steward du board X");
});

test("a card is put on a board with a title or with what is asked, and not with neither", () => {
  const form = emptyNewBoardCard();
  assert.equal(canCreateBoardCard(form), false);
  assert.equal(canCreateBoardCard({ ...form, title: "  ", brief: " \n " }), false);
  assert.equal(canCreateBoardCard({ ...form, title: "Le tableau" }), true);
  assert.equal(canCreateBoardCard({ ...form, brief: "Une page." }), true);
  assert.deepEqual(toBoardCardRequest("self", { ...form, brief: " Une page. " }), { title: "", brief: "Une page.", board: "self", type: "" });   // no title: the card derives its own
});

test("the tally counts the open conversations and those for the Director: the archived never, one with no session only open", () => {
  const c = (archived: boolean, current: unknown) => ({ name: "x", archived, current }) as unknown as BoardConversation;
  const awaiting = { awaits: true };
  const all = [c(false, awaiting), c(false, awaiting), c(false, { awaits: false }), c(true, awaiting), c(false, null)];
  assert.deepEqual(boardStewardTally(all), { open: 4, yours: 2 });
  assert.deepEqual(boardStewardTally([]), { open: 0, yours: 0 });
});

test("the conversations drawn: the archived ones only when asked, the order kept", () => {
  const all = [{ name: "a", archived: false }, { name: "b", archived: true }, { name: "c", archived: false }] as never[];
  assert.deepEqual(boardDrawnConversations(all, false).map((c) => c.name), ["a", "c"]);
  assert.deepEqual(boardDrawnConversations(all, true).map((c) => c.name), ["a", "b", "c"]);
});

test("the page of an end state keeps the state, the search and the agent, and leaves the empty ones out", () => {
  assert.equal(boardStatePath("flux", "done"), "/boards/flux/cards?state=done");
  assert.equal(boardStatePath("flux", "done", "  carte  ", "ab12cd"), "/boards/flux/cards?state=done&q=carte&agent=ab12cd");
  assert.equal(boardStatePath("le flux", "done", "", "ab12cd"), "/boards/le%20flux/cards?state=done&agent=ab12cd");
});

test("the board's page under a filter: the search and the agent it had, none when there is none", () => {
  assert.equal(boardFilterQuery(), "");
  assert.equal(boardFilterQuery(" carte ", "ab12cd"), "?q=carte&agent=ab12cd");
});

test("boardPeekCards: the peek shows at most five cards, then how many more", () => {
  const card = (id: number) => ({ id, title: `T${id}`, state: "todo", state_label: "À faire", working: false });
  const two = boardPeekCards([card(1), card(2)]);
  assert.deepEqual(two.shown.map((c) => c.id), [1, 2]);
  assert.equal(two.rest, 0);
  const seven = boardPeekCards([1, 2, 3, 4, 5, 6, 7].map(card));
  assert.deepEqual(seven.shown.map((c) => c.id), [1, 2, 3, 4, 5]);
  assert.equal(seven.rest, 2);
  assert.equal(BOARD_PEEK_CARDS, 5);
});

test("boardAgentTab: an agent a conversation waits on opens on « Conversation », any other on « En cours »", () => {
  assert.equal(boardAgentTab({ awaits: true }), "talk");
  assert.equal(boardAgentTab({ awaits: false }), "work");
});

test("the cards that await the Director on every board are the sum of the brick's counts, none while they are not read", async () => {
  const { boardAwaitingTotal } = await import("./boards.ts");
  assert.equal(boardAwaitingTotal({ boards: {}, awaiting: { flux: 2, site: 1 } } as never), 3);
  assert.equal(boardAwaitingTotal({ boards: {}, awaiting: {} } as never), 0);
  assert.equal(boardAwaitingTotal(null), 0);
});
