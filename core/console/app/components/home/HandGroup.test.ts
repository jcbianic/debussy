import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import { inLanguage } from "../../../test/i18n.ts";
import { homeHand, type HomeHandGroup } from "../../utils/home.ts";
import HandGroup from "./HandGroup.vue";

const NOW = Date.parse("2026-11-27T12:00:00Z");
const card = (id: number, since: string, late = false) => ({ card: { id, board: "debussy", board_name: "Debussy", title: `Carte ${id}` }, word: "awaits", since, late, waiting: [] }) as never;
const looks = [{ id: "debussy", name: "Debussy", color: "violet", icon: "rocket" }];
const group = (cards: unknown[]): HomeHandGroup => homeHand([], cards as never, looks, NOW)[0]!;
const late2 = group([card(1, "2026-11-24T12:00:00Z", true), card(2, "2026-11-27T10:00:00Z", true), card(3, "2026-11-27T11:00:00Z")]);

test("563:C4 the header shows the board, its count, its late ones and its longest wait, and says it all in its label", async () => {
  const { find } = await mount(HandGroup, { group: late2, folded: false });
  const head = find("[data-test=hand-group-head]")!;
  assert.match(head.textContent!, /Debussy/);
  assert.equal(find("[data-test=hand-group-count]")!.textContent!.trim(), "3");
  assert.equal(find("[data-test=hand-group-late]")!.textContent!.trim(), "2");
  assert.match(find("[data-test=hand-group-oldest]")!.textContent!, /3 j/);
  assert.equal(head.getAttribute("aria-label"), "Debussy : 3 demandes, dont 2 en retard, la plus ancienne attend depuis 3 j.");
  assert.equal(head.getAttribute("aria-expanded"), "true");
});

test("563:C4 no late one, no late mark, and the label does not speak of any", async () => {
  const { find } = await mount(HandGroup, { group: group([card(1, "2026-11-27T10:00:00Z")]), folded: false });
  assert.equal(find("[data-test=hand-group-late]"), null);
  assert.ok(!/retard/.test(find("[data-test=hand-group-head]")!.getAttribute("aria-label")!));
});

test("563:C8 the label is in English in English", async () => {
  const said = await inLanguage("en", async () => (await mount(HandGroup, { group: late2, folded: false })).find("[data-test=hand-group-head]")!.getAttribute("aria-label"));
  assert.match(said!, /^Debussy: 3 requests, 2 late, the oldest has waited 3 d/);
});

test("563:C2 « Hors board » takes the name of the shell's off-board scope", async () => {
  const off: HomeHandGroup = { key: "off", board: null, rows: [], late: 0, oldest: 5 };
  const { find } = await mount(HandGroup, { group: off, folded: false });
  assert.match(find("[data-test=hand-group-head]")!.textContent!, /Hors board/);
});

test("pressing the header emits fold with the key of the group; a folded group keeps its figures and hides its rows", async () => {
  const open = await mount(HandGroup, { group: late2, folded: false });
  assert.equal(open.findAll("li[data-test=thread]").length, 3);
  (open.find("[data-test=hand-group-head]") as HTMLElement).click();
  assert.deepEqual(open.emitted.fold, [["board:debussy"]]);
  const closed = await mount(HandGroup, { group: late2, folded: true });
  assert.equal(closed.findAll("li[data-test=thread]").length, 0);
  assert.equal(closed.find("[data-test=hand-group-head]")!.getAttribute("aria-expanded"), "false");
  assert.equal(closed.find("[data-test=hand-group-count]")!.textContent!.trim(), "3");
});
