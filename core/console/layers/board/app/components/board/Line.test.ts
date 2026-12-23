import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { boardWaitingFold } from "../../utils/boardWaiting.ts";
import Line from "./Line.vue";
import { tongueOf } from "../../../../../test/i18n.ts";
const FR_TONGUE = tongueOf("fr");

const NOW = Date.parse("2026-11-10T12:05:00Z");
const wait = (card: number, title: string, reason: string, rank = 0, late_by: number | null = null) => ({ card, title, reason, rank, since: "2026-11-10T09:00:00Z", late: !!late_by, late_by, director: "", director_name: "", for_reader: true });
const fold = (cards: ReturnType<typeof wait>[], o: { paused?: boolean; failed?: boolean } = {}) => boardWaitingFold({ board: "flux", cards, paused: !!o.paused } as never, !!o.failed, FR_TONGUE);
const props = (f: ReturnType<typeof fold>) => ({ board: "flux", fold: f, clock: () => NOW });

test("what waits for the Director comes first, under its verbs, then a rule and what the machine holds", async () => {
  const { find, findAll } = await mount(Line, props(fold([wait(4, "Retenue", "capacity", 1), wait(3, "Un verdict", "awaits"), wait(2, "Une question", "asks")])));
  assert.deepEqual(findAll("[data-test=board-awaiting] h4").map((h) => h.textContent!.replace(/\s+/g, " ").trim()), ["Répondre 1", "Trancher 1"]);
  assert.ok(find("[data-test=board-awaiting-asks]") && find("[data-test=board-awaiting-awaits]"));
  const held = find("[data-test=board-line]")!;
  assert.match(held.textContent!, /Retenues par la machine · 1/);
  assert.deepEqual([...held.querySelectorAll("h4")].map((h) => h.textContent), ["Board plein"]);
  assert.equal(find("[data-test=board-awaiting-none]"), null);
  const order = [...find("[data-test=board-awaiting]")!.parentElement!.querySelectorAll("[data-test=board-awaiting], [data-test=board-line]")];
  assert.deepEqual(order.map((e) => e.getAttribute("data-test")), ["board-awaiting", "board-line"]);
});

test("a card that waits for him is a whole link to its card, with how long, and a late one says so", async () => {
  const { find } = await mount(Line, props(fold([wait(2, "Une question", "asks", 0, 1), wait(3, "Un verdict", "awaits")])));
  const late = find("[data-test=board-awaiting-card-2]")!;
  assert.equal(late.getAttribute("href"), "/cards/2");
  assert.ok(late.hasAttribute("data-late"));
  assert.match(late.textContent!, /Une question/);
  assert.match(late.textContent!, /#2 · depuis 3 h 05 min/);
  assert.match(late.textContent!, /en retard/);
  assert.equal(late.getAttribute("aria-label"), "Une question, #2, depuis 3 h 05 min, en retard");
  const calm = find("[data-test=board-awaiting-card-3]")!;
  assert.ok(!calm.hasAttribute("data-late") && !/en retard/.test(calm.textContent!));
  assert.equal(calm.getAttribute("aria-label"), "Un verdict, #3, depuis 3 h 05 min");
});

test("what the machine holds is grouped by reason, each card a link with its place when it has one and since when, as a duration", async () => {
  const { find, findAll } = await mount(Line, props(fold([wait(7, "Une garde", "barrier"), wait(4, "Une carte", "capacity", 1), wait(5, "Une autre", "capacity", 2), wait(6, "Prête", "start")])));
  const groups = findAll("[data-test=board-line] section");
  assert.deepEqual(groups.map((g) => g.querySelector("h4")!.textContent), ["Board plein", "Démarrage à venir", "Retenue par une barrière"]);
  const items = groups[0]!.querySelectorAll("li");
  assert.deepEqual([...items].map((li) => li.querySelector(".num")?.textContent ?? ""), ["n° 1", "n° 2"]);
  assert.equal(items[0]!.querySelector("a")!.getAttribute("href"), "/cards/4");
  assert.equal(groups[1]!.querySelector(".num"), null);
  assert.equal(items[0]!.querySelector("small")!.textContent, "depuis 3 h 05 min");
  assert.equal(find("[data-test=board-awaiting]"), null);
});

test("when nothing waits for him it says so, and says nothing of a machine that holds nothing", async () => {
  const { find } = await mount(Line, props(fold([])));
  assert.equal(find("[data-test=board-awaiting-none]")!.textContent!.trim(), "Rien ne vous attend.");
  assert.equal(find("[data-test=board-line]"), null);
  assert.equal(find("[data-test=board-awaiting-failed]"), null);
});

test("a card held by the machine alone leaves « Rien ne vous attend. » above what it holds", async () => {
  const { find } = await mount(Line, props(fold([wait(4, "Une carte", "capacity", 1)])));
  assert.ok(find("[data-test=board-awaiting-none]"));
  assert.ok(find("[data-test=board-line]"));
});

test("a paused board says what waits for him is not counted there, never that nothing waits, and still lists what it holds", async () => {
  const { find } = await mount(Line, props(fold([wait(4, "Une carte", "paused", 1)], { paused: true })));
  assert.equal(find("[data-test=board-awaiting-paused]")!.textContent!.trim(), "Board en pause : ce qui vous attend n'y est pas compté.");
  assert.equal(find("[data-test=board-awaiting-none]"), null);
  assert.ok(find("[data-test=board-line]"));
});

test("a read that failed says so, never that nothing waits, and keeps the last list drawn", async () => {
  const none = await mount(Line, props(fold([], { failed: true })));
  assert.match(none.find("[data-test=board-awaiting-failed]")!.textContent!, /n'a pas pu être lu/);
  assert.equal(none.find("[data-test=board-awaiting-none]"), null);
  const stale = await mount(Line, props(fold([wait(2, "Une question", "asks")], { failed: true })));
  assert.ok(stale.find("[data-test=board-awaiting-failed]") && stale.find("[data-test=board-awaiting-card-2]"));
  assert.equal(stale.find("[data-test=board-awaiting-none]"), null);
});

test("while it is read, it says so and nothing else", async () => {
  const { find } = await mount(Line, props(boardWaitingFold(null, false, FR_TONGUE)));
  assert.ok(find("[data-test=board-awaiting-loading]"));
  assert.equal(find("[data-test=board-awaiting-none]"), null);
});

test("a long group shows those that waited longest and the rest on demand; its count says them all", async () => {
  const { find, findAll, set } = await mount(Line, props(fold(Array.from({ length: 40 }, (_, i) => wait(i + 1, `Carte ${i + 1}`, i < 30 ? "awaits" : "capacity", i < 30 ? 0 : i - 29)))));
  const drawn = () => [findAll("[data-test=board-awaiting] li").length, findAll("[data-test=board-line] li").length];
  assert.deepEqual(drawn(), [8, 8]);
  assert.match(find("[data-test=board-awaiting] h4")!.textContent!, /30/);
  const rest = find("[data-test=board-awaiting-rest-awaits]") as HTMLButtonElement;
  assert.equal(rest.textContent, "Voir les 22 autres");
  rest.click();
  await set({});
  assert.deepEqual(drawn(), [30, 8]);
  assert.equal(find("[data-test=board-awaiting-rest-awaits]"), null);
});

test("a wait on time, one twice over its board's threshold and one six times over have three tones and three words", async () => {
  const cards = [wait(1, "A", "awaits", 0, 0), wait(2, "B", "awaits", 0, 2), wait(3, "C", "awaits", 0, 6)];
  const { find } = await mount(Line, props(fold(cards)));
  const row = (n: number) => find(`[data-test=board-awaiting-card-${n}]`)!;
  assert.deepEqual([1, 2, 3].map((n) => row(n).getAttribute("data-late")), ["calm", "warn", "bad"]);
  assert.deepEqual([1, 2, 3].map((n) => row(n).querySelector(".pill")?.getAttribute("data-tone") ?? null), [null, "warn", "bad"]);
  assert.deepEqual([1, 2, 3].map((n) => row(n).querySelector(".board-awaiting__since > :last-child")!.textContent), ["dans les temps", "en retard", "très en retard"]);
});
