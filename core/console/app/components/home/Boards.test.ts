import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick, ref } from "vue";
import { mount } from "../../../test/mount.ts";
import { homeBoardLines } from "../../utils/home.ts";
import { inLanguage } from "../../../test/i18n.ts";
import Boards from "./Boards.vue";

const NOW = Date.parse("2026-11-17T12:00:00Z");
const wait = (id: number, board: string, o: Record<string, unknown> = {}) => ({ card: { id, board, title: `Carte ${id}` }, word: "asks", since: "2026-11-17T10:00:00Z", late: false, awaited: [], waiting: [], ...o }) as never;
const boards = [{ id: "debussy", name: "Debussy", color: "violet", icon: "rocket" }, { id: "site", name: "Site", color: "blue", icon: "globe" }];
const line = (id: string, o: Record<string, unknown> = {}) => ({ board: id, board_name: id, awaiting: 0, running: 0, queued: 0, failed: 0, delivered_7d: 0, paused: false, problem: "", ...o }) as never;
const props = (lines: unknown[], o: Record<string, unknown> = {}, cards: unknown[] = []) => ({ lines: homeBoardLines(lines as never, boards, cards as never), read: "ok", unfolded: [], clock: () => NOW, ...o });

test("a board is one line: its name and its figures, a zero marked as such and the failed ones shown only when there are some", async () => {
  const { find, findAll } = await mount(Boards, props([line("debussy", { awaiting: 2, running: 3, queued: 1, delivered_7d: 7 }), line("site")]));
  assert.deepEqual(findAll("li[data-test^=home-board-]").map((l) => l.getAttribute("data-test")), ["home-board-debussy", "home-board-site"]);
  assert.equal(find("[data-test=home-board-debussy-name]")!.textContent, "Debussy");
  assert.equal(find("[data-test=home-board-debussy-running]")!.textContent!.trim(), "3");
  assert.equal(find("[data-test=home-board-debussy-queued]")!.textContent!.trim(), "1");
  assert.equal(find("[data-test=home-board-debussy-delivered]")!.textContent!.trim(), "7");
  assert.equal(find("[data-test=home-board-site-running]")!.hasAttribute("data-zero"), true);
  assert.equal(find("[data-test=home-board-debussy-failed]"), null, "a failure count of 0 is not drawn");
});

test("failures are drawn, in the bad tone, when there are some", async () => {
  const { find } = await mount(Boards, props([line("debussy", { failed: 2 })]));
  assert.equal(find("[data-test=home-board-debussy-failed]")!.getAttribute("data-tone"), "bad");
});

test("UX 1: the legend names the icon of the failed cards as soon as a line draws it, and only then", async () => {
  const some = await mount(Boards, props([line("debussy", { failed: 1 }), line("site")]));
  const named = some.find("[data-test=home-boards-legend-failed]")!;
  assert.equal(named.textContent!.trim(), "échouées");
  assert.equal(named.querySelector("[data-icon]")!.getAttribute("data-icon"), some.find("[data-test=home-board-debussy-failed] [data-icon]")!.getAttribute("data-icon"));
  assert.equal((await mount(Boards, props([line("debussy")]))).find("[data-test=home-boards-legend-failed]"), null);
});

test("the hand opens the cards that wait: it says it is open, emits unfold, and the unfolded cards emit their answers", async () => {
  const cards = [wait(1, "debussy")];
  const closed = await mount(Boards, props([line("debussy", { awaiting: 1 })], {}, cards));
  const hand = closed.find("[data-test=home-board-debussy-hand]")!;
  assert.equal(hand.getAttribute("aria-expanded"), "false");
  assert.equal(closed.find("[data-test=home-card-1]"), null);
  hand.dispatchEvent(new MouseEvent("click", { bubbles: true }));
  assert.deepEqual(closed.emitted.unfold, [["debussy"]]);
  const open = await mount(Boards, props([line("debussy", { awaiting: 1 })], { unfolded: ["debussy"] }, cards));
  assert.equal(open.find("[data-test=home-board-debussy-hand]")!.getAttribute("aria-expanded"), "true");
  assert.match(open.find("[data-test=home-card-1]")!.textContent!, /Carte 1/);
});

const opened = (o: Record<string, unknown>) => mount(Boards, props([line("debussy", { awaiting: 1 })], { unfolded: ["debussy"] }, [wait(36, "debussy", o)]));

test("UX 6: the link of a card that waits is the gesture expected of the Director, as in the groups", async () => {
  for (const [word, verb] of [["asks", "Répondre"], ["awaits", "Trancher"], ["failed", "Voir pourquoi"]]) {
    const { find } = await opened({ word });
    assert.equal(find("[data-test=home-card-gesture]")!.textContent!.trim(), verb);
    assert.equal(find("[data-test=home-card-gesture]")!.getAttribute("href"), "/cards/36");
    assert.doesNotMatch(find("[data-test=home-card-36]")!.textContent!, /voir #36/);
  }
});

test("UX 6: a late card says « en retard » in a pill, in French and in English, and one in time says nothing", async () => {
  assert.equal((await opened({ late: true })).find("[data-test=home-card-late]")!.textContent, "en retard");
  assert.equal((await opened({})).find("[data-test=home-card-late]"), null);
  await inLanguage("en", async () => assert.equal((await opened({ late: true })).find("[data-test=home-card-late]")!.textContent, "late"));
});

test("UX 6: a card says what it awaits, as the board's tile does, and one that awaits nothing named says nothing", async () => {
  const { find } = await opened({ word: "awaits", awaited: [{ id: "framing", label: "Verdict de cadrage" }] });
  assert.equal(find("[data-test=home-card-awaited]")!.textContent, "attend : Verdict de cadrage");
  assert.equal((await opened({ word: "failed" })).find("[data-test=home-card-awaited]"), null);
});

test("a paused board shows its pill and « Reprendre », which asks to resume it", async () => {
  const { find, emitted } = await mount(Boards, props([line("debussy", { paused: true, running: 4 })]));
  assert.ok(find("[data-test=home-board-debussy-paused]"));
  find("[data-test=home-board-debussy-resume]")!.dispatchEvent(new MouseEvent("click", { bubbles: true }));
  assert.deepEqual(emitted.resume, [["debussy"]]);
});

test("a board that no longer reads says so in place of its figures", async () => {
  const { find } = await mount(Boards, props([line("debussy", { problem: "grammaire" })]));
  assert.ok(find("[data-test=home-board-debussy-problem]"));
  assert.equal(find("[data-test=home-board-debussy-running]"), null);
});

test("a read that failed says so, and is never an empty list", async () => {
  const { find } = await mount(Boards, props([], { read: "failed" }));
  assert.ok(find("[data-test=home-boards-failed]"));
  assert.equal(find("[data-test=home-boards-none]"), null);
});

test("no working board says so, and offers where to define one", async () => {
  const { find } = await mount(Boards, props([]));
  assert.match(find("[data-test=home-boards-none]")!.textContent!, /Aucun board de travail/);
  assert.equal(find("[data-test=home-boards-define]")!.getAttribute("href"), "/instance/boards");
});

test("the boards rest: a tick that changes no word draws them not again, one that moves an unfolded card's wait does", async () => {
  const at = ref(NOW);
  const { find, updates } = await mount(Boards, props([line("debussy", { awaiting: 1 })], { unfolded: ["debussy"], clock: () => at.value }, [wait(1, "debussy")]));
  assert.match(find("[data-test=home-card-1]")!.textContent!, /2 h/);
  updates();
  at.value += 30_000;
  await nextTick();
  assert.deepEqual(updates(), {});
  at.value += 30_000;
  await nextTick();
  assert.equal(updates().Boards, 1);
  assert.match(find("[data-test=home-card-1]")!.textContent!, /2 h 01/);
});
