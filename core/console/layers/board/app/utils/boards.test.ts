import { test } from "node:test";
import assert from "node:assert/strict";
import type { BoardView } from "./boards.ts";
import { boardLineSpan, boardsOpenToCards, cardFabBoard, boardCapacityText, boardStateLineText, boardLimitedState, boardStateChip, boardStewardText, boardIcon, boardCloneText, boardRepositoryFacts, boardConfigPath, boardNavItems, boardSelfTag, boardPath, boardPipeline, emptyNewBoardCard, canCreateBoardCard, toBoardCardRequest, boardDraft, boardFileText, boardSources, boardUnreadableText, canCreateBoard, emptyNewBoard, toBoardRequest, canAskBoardType, emptyNewBoardType, toBoardTypeRequest, BOARD_COMMANDS, boardActs, boardLookOf, canSetBoardLook, toBoardLookRequest, boardIsPost, boardsOwn, boardsOfPosts, boardCardWord, canRemoveBoard, boardRemovalText, BOARD_LIST_PATH, boardArmOffered, BOARD_POST_MODEL_TEXT, BOARDS_NAV } from "./boards.ts";
import { tongueOf } from "../../../../test/i18n.ts";
import { BOARD, state } from "../../test/fixtures.ts";
const FR_TONGUE = tongueOf("fr");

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

test("a card is put on a board with a title or with what is asked, and not with neither", () => {
  const form = emptyNewBoardCard();
  assert.equal(canCreateBoardCard(form), false);
  assert.equal(canCreateBoardCard({ ...form, title: "  ", brief: " \n " }), false);
  assert.equal(canCreateBoardCard({ ...form, title: "Le tableau" }), true);
  assert.equal(canCreateBoardCard({ ...form, brief: "Une page." }), true);
  assert.deepEqual(toBoardCardRequest("self", { ...form, brief: " Une page. " }), { title: "", brief: "Une page.", board: "self", type: "" });   // no title: the card derives its own
});
