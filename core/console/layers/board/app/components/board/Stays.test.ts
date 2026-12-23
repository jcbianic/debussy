import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardStays } from "../../utils/boardStats.ts";
import Stays from "./Stays.vue";

const full = { net_median_s: 4800, net_p90_s: 9000, net_median_before_s: 11100, raw_median_s: 8000, wait_share: 0.4, net_change_s: -6300, change: "down" as const };
const none = { net_median_s: null, net_p90_s: null, net_median_before_s: null, raw_median_s: null, wait_share: null, net_change_s: null, change: null };
const state = (id: string, label: string, over: Partial<BoardStays["states"][number]> = {}): BoardStays["states"][number] => ({
  state: id, label, entries: 12, returns: 3, ...full, target_s: null, over: null, p90_over: null, ...over,
});
const stays: BoardStays = {
  board: "abc123", board_name: "Flux", since: "2026-10-23T00:00:00Z", until: "2026-11-22T00:00:00Z",
  states: [state("framing", "Cadrage"), state("go", "Go", { entries: 0, returns: 0, ...none }), state("build", "Build", { target_s: 5000, over: 4, p90_over: true })], drains: [],
};
const first = (el: Element | null) => el!.textContent!.replace(/\s+/g, " ").trim();

test("the rows come in the order received, no sort", async () => {
  const { findAll } = await mount(Stays, { stays });
  assert.deepEqual(findAll("[data-test=stays-table] tbody tr").map((tr) => tr.querySelector("td")!.textContent), ["Cadrage", "Go", "Build"]);
});

test("a state with no entry shows « — » in its figures and keeps its row", async () => {
  const { findAll } = await mount(Stays, { stays });
  const cells = [...findAll("[data-test=stays-table] tbody tr")[1]!.querySelectorAll("td")].map((td) => first(td));
  assert.deepEqual(cells.slice(0, 6), ["Go", "—", "—", "—", "—", "—"]);
});

test("without a target one merged cell says « sans cible » over both columns", async () => {
  const { findAll } = await mount(Stays, { stays });
  const cell = findAll("[data-test=stays-table] tbody tr")[0]!.querySelector("td.stays__none")!;
  assert.equal(cell.getAttribute("colspan"), "2");
  assert.equal(first(cell), "sans cible");
});

test("with a target: the target, « 4 / 12 » marked as a warning and the p90 marked over", async () => {
  const { findAll } = await mount(Stays, { stays });
  const tr = findAll("[data-test=stays-table] tbody tr")[2]!;
  assert.equal(first(tr.querySelector("td.stays__target")), "1 h 23 min");
  assert.equal(first(tr.querySelector("[data-warn]")), "4 / 12");
  assert.equal(first(tr.querySelector("[data-over]")), "2 h 30 min");
});

test("the gap is signed with its word and no tone", async () => {
  const { find } = await mount(Stays, { stays });
  const delta = find("[data-test=stays-table] tbody tr .stays__delta")!;
  assert.equal(first(delta), "−1 h 45 min (était 3 h 05 min)");
  assert.equal(delta.hasAttribute("data-tone"), false);
  assert.equal(find("[data-tone=down]"), null);
  assert.match(delta.getAttribute("aria-label")!, /en baisse de 1 h 45 min/);
});

test("the list for a narrow screen carries the same rows, the overshoot visible", async () => {
  const { findAll } = await mount(Stays, { stays });
  const cards = findAll("[data-test=stays-cards] > li");
  assert.deepEqual(cards.map((li) => li.querySelector(".stay-card__state")!.textContent), ["Cadrage", "Go", "Build"]);
  assert.equal(first(cards[2]!.querySelector("[data-warn]")), "4 / 12");
  assert.match(first(cards[1]!), /—/);
  assert.match(first(cards[0]!), /sans cible/);
});

const heads = (find: (s: string) => Element | null) => [...find("[data-test=stays-table] thead tr")!.querySelectorAll("th")].map((th) => th.textContent);

test("a column no state fills is replaced by a note: no target, with the way to set one; nothing to compare with", async () => {
  const bare = { ...stays, states: [state("go", "Go", { net_median_before_s: null, net_change_s: null, change: null }), state("build", "Build", { entries: 0, returns: 0, ...none })] };
  const { find, findAll } = await mount(Stays, { stays: bare });
  assert.deepEqual(heads(find), ["État", "Entrées", "Séjour net médian", "p90", "Attente du Directeur"]);
  assert.deepEqual(findAll("[data-test=stays-table] tbody tr").map((tr) => tr.querySelectorAll("td").length), [5, 5]);
  assert.equal(first(find("[data-test=stays-no-target]")), "Aucune cible de séjour : en fixer une dans [targets]. Cibles");
  assert.equal(find("[data-test=stays-no-target] a")!.getAttribute("href"), "/instance/boards/abc123#targets");
  assert.match(first(find("[data-test=stays-no-compare]")), /^Aucune comparaison/);
  assert.doesNotMatch(first(find("[data-test=stays-cards]")), /sans cible|était/);
});

test("a column one state fills is drawn for all, with no note", async () => {
  const { find } = await mount(Stays, { stays });
  assert.equal(heads(find).length, 8);
  assert.deepEqual([find("[data-test=stays-no-target]"), find("[data-test=stays-no-compare]")], [null, null]);
});
