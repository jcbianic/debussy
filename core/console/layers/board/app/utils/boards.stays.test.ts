import { test } from "node:test";
import assert from "node:assert/strict";
import { boardStayRows, type BoardStays } from "./boardStats.ts";
import { tongueOf } from "../../../../test/i18n.ts";

const FR = tongueOf("fr");
const state = (over: Partial<BoardStays["states"][number]> = {}): BoardStays["states"][number] => ({
  state: "build", label: "Build", entries: 12, returns: 3, net_median_s: 4800, net_p90_s: 9000, net_median_before_s: 11100, raw_median_s: 8000, wait_share: 0.4,
  target_s: null, over: null, net_change_s: -6300, change: "down", p90_over: null, ...over,
});
const stays = (...states: BoardStays["states"]): BoardStays => ({ board: "abc123", board_name: "Flux", since: "2026-10-23T00:00:00Z", until: "2026-11-22T00:00:00Z", states, drains: [] });
const row = (over: Partial<BoardStays["states"][number]> = {}) => boardStayRows(stays(state(over)), FR)[0]!;

test("the rows keep the order the brick gave, one per state", () => {
  const rows = boardStayRows(stays(state({ state: "b", label: "B" }), state({ state: "a", label: "A" })), FR);
  assert.deepEqual(rows.map((r) => r.label), ["B", "A"]);
});

test("entries say their returns when there are some: « 12 · 3 ret. »", () => {
  assert.equal(row().entries, "12 · 3 ret.");
  assert.equal(row({ returns: 0 }).entries, "12");
});

test("a state with no entry is « — » in every figure, its row and its label kept", () => {
  const r = row({ entries: 0, returns: 0, net_median_s: null, net_p90_s: null, net_median_before_s: null, raw_median_s: null, wait_share: null });
  assert.equal(r.empty, true);
  assert.equal(r.label, "Build");
  assert.deepEqual([r.entries, r.median, r.p90.text, r.wait.text], ["—", "—", "—", "—"]);
  assert.equal(r.delta, null);
});

test("durations have two units at most", () => {
  assert.equal(row().median, "1 h 20 min");
  assert.equal(row({ net_p90_s: 183_600 }).p90.text, "2 j 3 h");
});

test("the gap to the 30 days before is signed, says « était » and a word for the screen reader", () => {
  const d = row().delta!;
  assert.equal(d.text, "−1 h 45 min (était 3 h 05 min)");
  assert.match(d.label, /en baisse de 1 h 45 min, était 3 h 05 min/);
  const up = row({ net_median_before_s: 3600, net_change_s: 1200, change: "up" }).delta!;
  assert.equal(up.text, "+20 min (était 1 h)");
  assert.match(up.label, /en hausse de 20 min/);
});

test("the brick's `same` reads « ±0 », whatever the figures", () => {
  const d = row({ net_median_before_s: 4790, net_change_s: 10, change: "same" }).delta!;
  assert.equal(d.text, "±0 (était 1 h 19 min)");
  assert.match(d.label, /stable, était 1 h 19 min/);
});

test("the gap carries no tone: a drop is read, never alarmed", () => {
  assert.equal("tone" in row().delta!, false);
  assert.equal("tone" in row({ net_median_s: 9000, net_median_before_s: 10000, net_change_s: -1000, change: "down" }).delta!, false);
});

test("no median of the 30 days before: the gap is « — »", () => {
  const d = row({ net_median_before_s: null, net_change_s: null, change: null }).delta!;
  assert.equal(d.text, "—");
});

test("the p90 is flagged over as the brick says, never by comparing it to the target", () => {
  assert.equal(row().p90.over, false);
  assert.equal(row({ target_s: 5000, over: 2, p90_over: true }).p90.over, true);
  assert.match(row({ target_s: 5000, over: 2, p90_over: true }).p90.title, /p90 au-dessus de la cible \(1 h 23 min\)/);
});

test("contradiction: the brick says p90_over false for a p90 above the target, nothing is marked", () => {
  const r = row({ target_s: 1000, over: 2, net_p90_s: 9000, p90_over: false });
  assert.equal(r.p90.over, false);
  assert.equal(r.p90.title, "");
});

test("the Director's wait is written with the raw median it is a share of, not in a title alone", () => {
  const w = row().wait;
  assert.equal(w.text, "2 h 13 min · 40 %");
  assert.equal(row({ raw_median_s: 403_200, wait_share: 1 }).wait.text, "4 j 16 h · 100 %");
  assert.match(w.title, /40 % d'un séjour brut médian de 2 h 13/);
});

test("without a target one cell says so; with one, the target and « over / entries », warning from 1", () => {
  assert.equal(row().target, null);
  assert.deepEqual(row({ target_s: 3600, over: 4 }).target, { text: "1 h", over: "4 / 12", warn: true, title: "Entrées au-dessus de 1 h : 4 sur 12" });
  assert.equal(row({ target_s: 3600, over: 0 }).target!.warn, false);
});

test("a state with a target and no entry shows « — » beside the target", () => {
  const t = row({ entries: 0, returns: 0, net_median_s: null, net_p90_s: null, net_median_before_s: null, raw_median_s: null, wait_share: null, target_s: 3600, over: null }).target!;
  assert.equal(t.text, "1 h");
  assert.equal(t.over, "—");
  assert.equal(t.warn, false);
});
