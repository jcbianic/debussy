import { test } from "node:test";
import assert from "node:assert/strict";
import type { BoardView } from "./boards.ts";
import { boardSelfTag } from "./boards.ts";
import { BOARDS_NAV, boardNav, boardNavItems, boardPipeline } from "./boardNav.ts";
import { tongueOf } from "../../../../test/i18n.ts";
import { BOARD } from "../../test/fixtures.ts";
const FR_TONGUE = tongueOf("fr");

const UNREADABLE: BoardView = { ...BOARD, start: "", states: [], columns: [], repositories: [], problem: "decisions : se déclare dans un type de carte" };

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

test("« Gérer les boards » closes the boards' section: the page of the boards, current under it, with no key of its own; an instance with no board has it alone", () => {
  assert.deepEqual([BOARDS_NAV.to, BOARDS_NAV.match, BOARDS_NAV.label, BOARDS_NAV.keys], ["/instance/boards", "/instance/boards", "Gérer les boards", undefined]);
  assert.deepEqual([...boardNavItems([], undefined, FR_TONGUE), BOARDS_NAV].map((i) => i.label), ["Gérer les boards"]);
});

test("a post's board between two groups does not break them: the groups are read among the boards the sidebar shows", () => {
  const at = (id: string, group: string, group_rank: number, post = false): BoardView => ({ ...BOARD, id, name: id, group, group_rank, post });
  const items = boardNavItems([at("a", "G", 0), at("poste-x", "", 1, true), at("b", "G", 0)], undefined, FR_TONGUE);
  assert.deepEqual(items.map((i) => [i.id, i.heading, i.divider]), [["board-a", "G", undefined], ["board-b", undefined, undefined]]);
});


// A board a Director hid leaves their sidebar, not the palette nor the shortcuts (card 287).
const listed = (id: string, more: Partial<BoardView> & { hidden?: boolean } = {}) => ({ ...BOARD, id, name: id, ...more }) as BoardView & { hidden: boolean };
const entries = (r: { items: { id: string }[] }) => r.items.map((i) => i.id);

test("a hidden board leaves the entries, its group's heading goes with the last of its group, the dividers are recomputed, and g b goes to the first board shown", () => {
  const at = (id: string, group: string, group_rank: number, hidden = false) => listed(id, { group, group_rank, hidden });
  const boards = [at("a", "Inklyne", 0, true), at("b", "Inklyne", 0), at("c", "", 1), at("d", "", 2), at("e", "Autre", 3, true)];
  const { items } = boardNav(boards, undefined, FR_TONGUE);
  assert.deepEqual(items.map((i) => [i.id, i.heading, i.divider, i.keys]), [
    ["board-b", "Inklyne", undefined, ["g b"]],   // the group keeps its heading through b, and g b moves to the first shown
    ["board-c", undefined, true, undefined],
    ["board-d", undefined, true, undefined],
    ["boards", undefined, undefined, undefined],   // « Gérer les boards »: the heading of "Autre" fell with its only board
  ]);
  const gone = boardNav([at("a", "Inklyne", 0, true), at("b", "", 1)], undefined, FR_TONGUE).items;
  assert.deepEqual(gone.map((i) => [i.id, i.heading, i.divider]), [["board-b", undefined, undefined], ["boards", undefined, undefined]]);   // no heading, no divider before the first
});

test("a hidden board stays a destination apart: its path, no key, no title, no badge, no pipeline", () => {
  const { items, apart } = boardNav([listed("a", { hidden: true, group: "G", color: "teal" }), listed("b")], { boards: { a: { todo: 2 } }, awaiting: { a: 3 } }, FR_TONGUE);
  assert.deepEqual(apart, [{ id: "board-a", to: "/boards/a", match: "/boards/a", label: "a", icon: "i-lucide-kanban", tint: "teal" }]);
  assert.ok(!entries({ items }).includes("board-a"));
  assert.deepEqual(boardNav([listed("a")], undefined, FR_TONGUE).apart, []);
});

test("« Gérer les boards » says how many are hidden, and that all are when none is left, keeping the section's entry", () => {
  const manage = (boards: ReturnType<typeof listed>[]) => boardNav(boards, undefined, FR_TONGUE).items.at(-1)!;
  assert.deepEqual([manage([listed("a")]).label, manage([listed("a")]).hint], ["Gérer les boards", undefined]);
  assert.equal(manage([listed("a", { hidden: true }), listed("b", { hidden: true }), listed("c")]).hint, "2 masqués");
  assert.equal(manage([listed("a", { hidden: true }), listed("b")]).hint, "1 masqué");
  const all = boardNav([listed("a", { hidden: true }), listed("b", { hidden: true })], undefined, FR_TONGUE);
  assert.deepEqual(all.items.map((i) => [i.id, i.hint]), [["boards", "tous masqués de votre barre"]]);
  assert.deepEqual(boardNav([], undefined, FR_TONGUE).items.map((i) => [i.id, i.hint]), [["boards", undefined]]);   // no board at all: nothing to say
  assert.equal(boardNav([listed("p", { post: true, hidden: true })], undefined, FR_TONGUE).items.at(-1)!.hint, undefined);   // a post's board is not the Director's to hide
});

test("hidden and paused are two things: a shown paused board keeps `paused`, a hidden one never takes it, and posts' boards are in neither list", () => {
  const { items, apart } = boardNav([listed("a", { paused: true }), listed("b", { paused: true, hidden: true }), listed("p", { post: true })], undefined, FR_TONGUE);
  assert.equal(items.find((i) => i.id === "board-a")!.paused, true);
  assert.equal("paused" in apart[0]!, false);
  assert.deepEqual([...items, ...apart].map((i) => i.id).filter((id) => id === "board-p"), []);
});

test("596:N3 a live board keeps the room of its hint and its bar until the counts come; the frame's hints stay the server's", () => {
  const [live] = boardNavItems([BOARD], null, FR_TONGUE);
  assert.deepEqual([live!.room, live!.framed], [true, undefined]);
  const [paused] = boardNavItems([{ ...BOARD, paused: true }], null, FR_TONGUE);
  assert.deepEqual([paused!.room, paused!.framed], [undefined, undefined]);   // one line, no hint, no bar: nothing to keep
  const [broken] = boardNavItems([UNREADABLE], null, FR_TONGUE);
  assert.deepEqual([broken!.room, broken!.framed, broken!.hint], [undefined, true, "définition illisible"]);
  const manage = boardNav([BOARD, { ...BOARD, id: "b", hidden: true }], null, FR_TONGUE).items.at(-1)!;
  assert.deepEqual([manage.framed, manage.hint], [true, "1 masqué"]);
});
