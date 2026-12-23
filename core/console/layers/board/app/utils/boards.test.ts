import { test } from "node:test";
import assert from "node:assert/strict";
import type { BoardView } from "./boards.ts";
import { boardLineSpan, boardsOpenToCards, cardFabBoard, boardCapacityText, boardStateLineText, boardLimitedState, boardStateChip, boardStewardText, boardIcon, boardCloneText, boardConfigPath, boardPath, boardLotPath, emptyNewBoardCard, canCreateBoardCard, toBoardCardRequest, boardDraft, boardFileText, boardSources, boardUnreadableText, canCreateBoard, emptyNewBoard, toBoardRequest, canAskBoardType, emptyNewBoardType, toBoardTypeRequest, BOARD_COMMANDS, boardActs, boardLookOf, canSetBoardLook, toBoardLookRequest, boardIsPost, boardsOwn, boardsOfPosts, boardCardWord, canRemoveBoard, boardRemovalText, BOARD_LIST_PATH, boardFabLift, boardArmPlace, boardArmText, boardArmPullOffered, BOARD_POST_MODEL_TEXT } from "./boards.ts";
import { boardNavItems } from "./boardNav.ts";
import { tongueOf } from "../../../../test/i18n.ts";
import { BOARD, state } from "../../test/fixtures.ts";
const FR_TONGUE = tongueOf("fr");

const UNREADABLE: BoardView = { ...BOARD, start: "", states: [], columns: [], repositories: [], problem: "decisions : se déclare dans un type de carte" };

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
  assert.match(boardFileText({ path: "", status: "same", problem: "decisions : …", text: "" }, FR_TONGUE), /ne se lit plus/);
});

test("a board whose definition no longer reads says why and what to do, and its entry in the sidebar says so", () => {
  assert.equal(boardUnreadableText(BOARD, FR_TONGUE), "");
  assert.match(boardUnreadableText(UNREADABLE, FR_TONGUE), /^Sa définition ne se lit plus \(decisions : se déclare dans un type de carte\)\. Ses cartes attendent .* Steward/);
  assert.equal(boardNavItems([UNREADABLE], undefined, FR_TONGUE)[0]!.hint, "définition illisible");
  assert.equal(boardNavItems([UNREADABLE], undefined, FR_TONGUE)[0]!.to, "/boards/flux");
});

test("the draft is the file's text, or the active definition when there is no file", () => {
  assert.equal(boardDraft("ACTIVE", { path: "", status: "same", problem: "", text: "FILE" }), "FILE");
  assert.equal(boardDraft("ACTIVE", { path: "", status: "missing", problem: "", text: "" }), "ACTIVE");
});

test("a board has its page and its configuration, each board defined its entry in the sidebar, and its cards are seen in it", () => {
  assert.equal(boardPath("a b"), "/boards/a%20b");
  assert.equal(boardConfigPath("a b"), "/instance/boards/a%20b");
  assert.deepEqual(boardNavItems([BOARD], undefined, FR_TONGUE), [{ id: "board-flux", to: "/boards/flux", match: "/boards/flux", label: "Flux", icon: "i-lucide-kanban", hint: "", room: true, keys: ["g b"] }]);
  assert.deepEqual(boardNavItems([BOARD, { ...BOARD, id: "ops" }], undefined, FR_TONGUE).map((i) => i.keys), [["g b"], undefined]);   // the first board only
  assert.deepEqual(boardNavItems([], undefined, FR_TONGUE), []);
  const paused = boardNavItems([{ ...BOARD, paused: true }], { boards: { flux: { todo: 2 } }, awaiting: { flux: 1 } }, FR_TONGUE)[0]!;
  assert.deepEqual([paused.paused, paused.hint, paused.pipeline], [true, "", undefined]);
  assert.equal(boardNavItems([{ ...UNREADABLE, paused: true }], undefined, FR_TONGUE)[0]!.paused, undefined);
  assert.deepEqual(emptyNewBoardCard(), { title: "", brief: "", type: "", files: [], ask: { to: "", picks: {} } });
});

test("a board's clone, in words", () => {
  assert.equal(boardCloneText({ path: "/srv/b", designated: true, present: false, repository: "" }, FR_TONGUE), "chemin désigné — pas encore cloné");
  assert.equal(boardCloneText({ path: "/r/clones/b", designated: false, present: true, repository: "" }, FR_TONGUE), "dans le runtime de l'instance — cloné");
  assert.equal(boardCloneText({ path: "", designated: false, present: false, repository: "" }, FR_TONGUE), "nulle part : désignez un chemin");
});

test("a board's look is its icon, Lucide's, on a tile of its colour in its entry when it has one", () => {
  assert.equal(boardIcon({ icon: "rocket" }), "i-lucide-rocket");
  const [tinted] = boardNavItems([{ ...BOARD, icon: "rocket", color: "teal" }], undefined, FR_TONGUE);
  assert.deepEqual([tinted!.icon, tinted!.tint], ["i-lucide-rocket", "teal"]);
  assert.equal(boardNavItems([BOARD], undefined, FR_TONGUE)[0]!.tint, undefined);
});

test("a type asked of the board needs an id and is sent trimmed", () => {
  assert.equal(canAskBoardType(emptyNewBoardType()), false);
  assert.deepEqual(toBoardTypeRequest({ id: " analyse ", label: " Analyse ", brief: " Une question. ", files: [] }), { id: "analyse", label: "Analyse", brief: "Une question." });
});

const TURNS = { capacity: 3, active: [1, 2], queue: [4, 5], paused: false };

test("a capacity is said as the places taken over the places it has and what waits; without a limit, only who works", () => {
  assert.equal(boardCapacityText(TURNS, FR_TONGUE), "2 / 3 actives · 2 en file");
  assert.equal(boardCapacityText({ capacity: 3, active: [1], queue: [], paused: false }, FR_TONGUE), "1 / 3 actives");
  assert.equal(boardCapacityText({ capacity: 0, active: [], queue: [], paused: false }, FR_TONGUE), "Sans limite");
  assert.equal(boardCapacityText({ capacity: 0, active: [1, 2], queue: [], paused: false }, FR_TONGUE), "Sans limite · 2 actives");
});

test("a paused board says so before its capacity, which stays readable", () => {
  assert.equal(boardCapacityText({ ...TURNS, paused: true }, FR_TONGUE), "En pause · 2 / 3 actives · 2 en file");
  assert.equal(boardCapacityText({ capacity: 0, active: [], queue: [4], paused: true }, FR_TONGUE), "En pause · Sans limite");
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

test("a card may be put on any board whose definition reads; the button opens on the board shown, else on none: the Director chooses, unless there is only one (UX 2)", () => {
  const boards = [{ id: "a", problem: "", post: false }, { id: "b", problem: "grammaire", post: false }, { id: "c", problem: "", post: false }, { id: "poste-instance", problem: "", post: true }];
  assert.deepEqual(boardsOpenToCards(boards).map((b) => b.id), ["a", "c"]);
  assert.equal(cardFabBoard(boardsOpenToCards(boards), "c"), "c");
  assert.equal(cardFabBoard(boardsOpenToCards(boards), "b"), "");   // the board shown cannot take it
  assert.equal(cardFabBoard(boardsOpenToCards(boards), "poste-instance"), "");   // nor can a post's board
  assert.equal(cardFabBoard(boardsOpenToCards(boards), undefined), "");
  assert.equal(cardFabBoard([{ id: "a" }], undefined), "a", "nothing to choose from one");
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
  assert.deepEqual(toBoardCardRequest("self", card), { title: "Le tableau", brief: "Une page.", board: "self", type: "fix" });
  const asked = { ...card, ask: { to: "", picks: { framing: "required", proto: "optional" } } } as const;
  assert.deepEqual(toBoardCardRequest("self", asked).ask, { to: "", required: ["framing"], optional: ["proto"] });
});

test("353:C3 a card is sent with the tuning chosen for it, and with none when none was", () => {
  const card = { title: "T", brief: "", type: "", files: [], ask: { to: "", picks: {} } };
  assert.deepEqual(toBoardCardRequest("flux", { ...card, tuning: { model: "sonnet", effort: "low" } }).tuning, { model: "sonnet", effort: "low" });
  assert.equal("tuning" in toBoardCardRequest("flux", { ...card, tuning: undefined }), false);
});

test("a column's limit is drawn for a state the board knows and works at, never for an end state nor one it does not know yet (the cards and the board are two reads)", () => {
  const states = [state("todo", null, "À faire"), { ...state("done"), end: "success" as const }];
  assert.equal(boardLimitedState(states, "todo")?.label, "À faire");
  assert.equal(boardLimitedState(states, "done"), undefined);
  assert.equal(boardLimitedState(states, "review"), undefined);
});

test("a post's board is the core's model: the sidebar and the instance's own boards leave it out, and its cards are requests", () => {
  const post: BoardView = { ...BOARD, id: "poste-master-flux", name: "Requêtes du Board Steward de Flux", model: "poste", post: true, steward: null };
  assert.deepEqual([boardIsPost(BOARD), boardIsPost(post)], [false, true]);
  assert.deepEqual(boardNavItems([post, BOARD], undefined, FR_TONGUE).map((i) => i.id), ["board-flux"]);
  assert.deepEqual(boardNavItems([post, BOARD], undefined, FR_TONGUE).map((i) => i.keys), [["g b"]]);
  assert.deepEqual(boardsOwn([post, BOARD]), [BOARD]);
  assert.deepEqual(boardsOfPosts([post, BOARD]), [post]);
  assert.equal(boardCardWord(post, FR_TONGUE).new, "Nouvelle requête");
  assert.equal(boardCardWord(BOARD, FR_TONGUE).new, "Nouvelle carte");
  assert.equal(BOARD_POST_MODEL_TEXT, "board.config.postModel");
});

test("the board's page declares s for its steward, e for its team, r for the release axis of its delivered cards and [ ] for the steward's conversations; acts come only when there is something to open", () => {
  assert.deepEqual(BOARD_COMMANDS.list.map((c) => [c.id, c.keys]), [["board.steward", ["s"]], ["board.team", ["e"]], ["board.talk.previous", ["["]], ["board.talk.next", ["]"]], ["board.axis", ["r"]], ["board.delete", undefined]]);
  const seen: number[] = [];
  const asked: string[] = [];
  const acts = boardActs({ step: (by) => seen.push(by), remove: () => asked.push("remove"), steward: () => asked.push("steward"), team: () => asked.push("team"), axis: () => asked.push("axis") });
  acts["board.delete"]!();
  acts["board.steward"]!();
  acts["board.team"]!();
  acts["board.axis"]!();
  assert.deepEqual(asked, ["remove", "steward", "team", "axis"]);
  acts["board.talk.next"]!();
  acts["board.talk.previous"]!();
  assert.deepEqual(seen, [1, -1]);
  assert.deepEqual(boardActs({}), { "board.steward": undefined, "board.team": undefined, "board.talk.previous": undefined, "board.talk.next": undefined, "board.axis": undefined, "board.delete": undefined });
});

test("a board's look form starts from its words, needs a name, and is sent trimmed", () => {
  const form = boardLookOf({ ...BOARD, description: "Court.", color: "blue" });
  assert.deepEqual(form, { name: "Flux", description: "Court.", icon: "kanban", color: "blue" });
  assert.equal(canSetBoardLook(form), true);
  assert.equal(canSetBoardLook({ ...form, name: "  " }), false);
  assert.deepEqual(toBoardLookRequest({ ...form, name: " Autre ", description: " Dit. " }), { name: "Autre", description: "Dit.", icon: "kanban", color: "blue" });
});

test("a card is armed from an issue only on a board that has issue groups and a card type; from a pull request on one that has a repository, groups or not", () => {
  const group = { id: "backlog", label: "À cadrer", criteria: "", state: "open", assignee: "", milestone: "", status: "", repository: "app", connected: false, kind: "issues", labels: [] };
  const type = { id: "carte" } as BoardView["types"][number];
  const bare = { ...BOARD, repositories: [] };
  assert.equal(boardArmPlace({ ...bare, issues: [group], types: [type] }), "column");
  assert.equal(boardArmPlace({ ...bare, issues: [], types: [type] }), "");
  assert.equal(boardArmPlace({ ...bare, issues: [group], types: [] }), "");
  assert.equal(boardArmPullOffered({ ...bare, types: [type] }), false);
  assert.equal(boardArmPullOffered({ ...BOARD, types: [type] }), true);
  assert.equal(boardArmPlace({ ...BOARD, issues: [], types: [type], repositories: BOARD.repositories.map((r) => ({ ...r, product: false })) }), "column");
  assert.equal(boardArmPullOffered({ ...BOARD, types: [] }), false);
});

test("a board with no issue group and no repository of its own offers no arming in its column: it moves under « More actions », named by its source", () => {
  const type = { id: "work", label: "Travail" } as BoardView["types"][number];
  const inherited = { ...BOARD, issues: [], types: [type], repositories: BOARD.repositories.map((r) => ({ ...r, product: true })) };
  assert.equal(boardArmPlace(inherited), "menu");
  assert.deepEqual(["fr", "en"].map((l) => boardArmText(inherited, tongueOf(l as "fr" | "en"))), ["Armer depuis une PR", "Arm from a pull request"]);
  assert.deepEqual(["fr", "en"].map((l) => boardArmText({ issues: [{} as BoardView["issues"][number]] }, tongueOf(l as "fr" | "en"))), ["Armer depuis une issue", "Arm from an issue"]);
});

test("the floating button rises above the highest bar docked at the window's foot under it, and above no other", () => {
  const fab = { left: 314, right: 366 };
  const bar = (top: number, bottom: number, left = 0, right = 390) => ({ left, right, top, bottom });
  assert.equal(boardFabLift(fab, [], 844), 0);
  assert.equal(boardFabLift(fab, [bar(804, 844), bar(690, 832)], 844), 154);
  assert.equal(boardFabLift(fab, [bar(300, 400), bar(900, 940), bar(804, 844, 0, 300)], 844), 0);   // in the page's flow, below the window, beside the button
});

test("a board is deleted only once its name is typed exactly", () => {
  assert.equal(canRemoveBoard("Flux", { name: "Flux" }), true);
  for (const typed of ["", "flux", "Flux ", " Flux", "Flu"]) assert.equal(canRemoveBoard(typed, { name: "Flux" }), false, typed);
  assert.equal(canRemoveBoard("", { name: "" }), false);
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
  assert.deepEqual(toBoardCardRequest("self", { ...form, brief: " Une page. " }), { title: "", brief: "Une page.", board: "self", type: "" });
});

test("598:C1 a lot's page is the board's, then /lots/ and the name encoded once: a dot, a blank and an accent come back whole", () => {
  assert.equal(boardLotPath("flux", "1.9.0"), "/boards/flux/lots/1.9.0");
  assert.equal(boardLotPath("flux", "a b"), "/boards/flux/lots/a%20b");
  assert.equal(boardLotPath("a b", "Lot été 2"), "/boards/a%20b/lots/Lot%20%C3%A9t%C3%A9%202");
  for (const name of ["1.9.0", "a b", "Lot été 2"]) assert.equal(decodeURIComponent(boardLotPath("flux", name).split("/lots/")[1]!), name);
});
