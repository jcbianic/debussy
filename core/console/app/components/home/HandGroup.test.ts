import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import { inLanguage } from "../../../test/i18n.ts";
import { homeThreadGroups, type HomeThreadGroup } from "../../utils/home.ts";
import HandGroup from "./HandGroup.vue";

const NOW = Date.parse("2026-11-27T12:00:00Z");
const card = (id: number, since: string, late = false) => ({ card: { id, board: "debussy", board_name: "Debussy", title: `Carte ${id}` }, word: "awaits", since, late, waiting: [] }) as never;
const looks = [{ id: "debussy", name: "Debussy", color: "violet", icon: "rocket" }];
const group = (cards: unknown[]): HomeThreadGroup => homeThreadGroups([], "", cards as never, looks, NOW)[0]!;
const late2 = group([card(1, "2026-11-24T12:00:00Z", true), card(2, "2026-11-27T10:00:00Z", true), card(3, "2026-11-27T11:00:00Z")]);

test("563:C4 the header shows the board, its count, its late ones and its longest wait, and says it all in its label", async () => {
  const { find } = await mount(HandGroup, { group: late2, scope: "", folded: false });
  const head = find("[data-test=hand-group-head]")!;
  assert.match(head.textContent!, /Debussy/);
  assert.equal(find("[data-test=hand-group-count]")!.textContent!.trim(), "3");
  assert.equal(find("[data-test=hand-group-late]")!.textContent!.trim(), "2");
  assert.match(find("[data-test=hand-group-oldest]")!.textContent!, /3 j/);
  assert.equal(head.getAttribute("aria-label"), "Debussy : 3 lignes, 2 en retard, 3 à vous, la plus ancienne attend depuis 3 j.");
  assert.equal(head.getAttribute("aria-expanded"), "true");
});

test("563:C4 no late one, no late mark, and the label does not speak of any", async () => {
  const { find } = await mount(HandGroup, { group: group([card(1, "2026-11-27T10:00:00Z")]), scope: "", folded: false });
  assert.equal(find("[data-test=hand-group-late]"), null);
  assert.ok(!/retard/.test(find("[data-test=hand-group-head]")!.getAttribute("aria-label")!));
});

test("563:C8 the label is in English in English", async () => {
  const said = await inLanguage("en", async () => (await mount(HandGroup, { group: late2, scope: "", folded: false })).find("[data-test=hand-group-head]")!.getAttribute("aria-label"));
  assert.match(said!, /^Debussy: 3 rows, 2 late, 3 yours, the oldest has waited 3 d/);
});

test("631:C1 the group off the boards is named by the shell's word", async () => {
  const off: HomeThreadGroup = { key: "off", board: null, rows: [], count: 0, hand: 0, late: 0, oldest: -1 };
  const { find } = await mount(HandGroup, { group: off, scope: "", folded: false });
  assert.match(find("[data-test=hand-group-head]")!.textContent!, /Hors board/);
});

test("631:C3 a group where nothing waits for the Director has no hand and no hourglass, and its label says its rows alone", async () => {
  const quiet: HomeThreadGroup = { key: "off", board: null, rows: [{ key: "a", type: "conversation", state: "agent", agent: "Ravel", title: "T", place: "", since: "", minutes: 3, session: "s" }], count: 1, hand: 0, late: 0, oldest: -1 };
  const { find } = await mount(HandGroup, { group: quiet, scope: "", folded: false });
  assert.equal(find("[data-test=hand-group-hand]"), null);
  assert.equal(find("[data-test=hand-group-oldest]"), null);
  assert.equal(find("[data-test=hand-group-head]")!.getAttribute("aria-label"), "Hors board : 1 ligne.");
});

test("pressing the header emits fold with the key of the group; a folded group keeps its figures and hides its rows", async () => {
  const open = await mount(HandGroup, { group: late2, scope: "", folded: false });
  assert.equal(open.findAll("li[data-test=thread]").length, 3);
  (open.find("[data-test=hand-group-head]") as HTMLElement).click();
  assert.deepEqual(open.emitted.fold, [["board:debussy"]]);
  const closed = await mount(HandGroup, { group: late2, scope: "", folded: true });
  assert.equal(closed.findAll("li[data-test=thread]").length, 0);
  assert.equal(closed.find("[data-test=hand-group-head]")!.getAttribute("aria-expanded"), "false");
  assert.equal(closed.find("[data-test=hand-group-count]")!.textContent!.trim(), "3");
});

test("631:C6 the header counts the rows still under the filter, not one held on its way out", async () => {
  const g = group([card(1, "2026-11-27T10:00:00Z"), card(2, "2026-11-27T11:00:00Z")]);
  const { find, findAll } = await mount(HandGroup, { group: { ...g, count: 1 }, scope: "", folded: false });
  assert.equal(find("[data-test=hand-group-count]")!.textContent!.trim(), "1");
  assert.match(find("[data-test=hand-group-head]")!.getAttribute("aria-label")!, /1 ligne/);
  assert.equal(findAll("[data-test=thread]").length, 2);
});

test("a group draws its rows down to where its list is drawn, and its header counts them all", async () => {
  const { find, findAll, set } = await mount(HandGroup, { group: late2, scope: "", folded: false, drawn: 1 });
  assert.deepEqual([findAll("[data-test=thread]").length, find("[data-test=hand-group-count]")!.textContent!.trim()], [1, "3"]);
  await set({ drawn: 30 });
  assert.equal(findAll("[data-test=thread]").length, 3);
});
