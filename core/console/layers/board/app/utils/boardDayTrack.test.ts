import { test } from "node:test";
import assert from "node:assert/strict";
import { hour } from "../../../../app/utils/format.ts";
import { dayNetwork } from "./boardDay.ts";
import { dayTrack } from "./boardDayTrack.ts";
import { dayLine, dayCall, BOARDS, DAY } from "../test/day.ts";

const PR = { name: "PR", label: "PR", url: "https://github.com/acme/forge/pull/4", form: "link" } as never;
const net = dayNetwork(DAY, [
  dayLine(1, { at: `${DAY}T08:59:00Z` }),
  dayLine(2, { at: `${DAY}T09:00:00Z`, actor: "director", actor_name: "director", player: "", player_name: "" }),
  dayLine(3, { at: `${DAY}T10:30:00Z`, role: "attaches", file: PR, owner: "card:2" }),
  dayLine(4, { at: `${DAY}T10:30:00Z`, owner: "card:2" }),
], BOARDS);
const track = (zone: string, selected: string | null = null, width = 302) => dayTrack(net, width, (at) => hour(at, zone), selected);

test("a bar an active minute, spread over the width, its height by the root of its lines", () => {
  const { bars } = track("UTC");
  assert.deepEqual(bars.map((b) => b.x), [1, 151, 301]);
  assert.equal(bars[0]!.h.toFixed(1), (3 + Math.sqrt(1 / 71) * 29).toFixed(1));
  assert.ok(bars[2]!.h > bars[0]!.h);
});

test("the PRs have their point, the Director's minutes are marked, a chosen node keeps its share", () => {
  const { bars } = track("UTC", "c:2");
  assert.deepEqual(bars.map((b) => b.pr), [false, false, true]);
  assert.deepEqual(bars.map((b) => b.director), [false, true, false]);
  assert.deepEqual(bars.map((b) => b.of > 0), [false, false, true]);
});

test("the hours are those of the reader's zone, where there is room for them", () => {
  assert.deepEqual(track("UTC").hours.map((h) => h.h), [8, 9], "none at the right edge");
  assert.deepEqual(track("Europe/Paris").hours.map((h) => h.h), [9, 10]);
  assert.deepEqual(track("UTC", null, 60).hours.map((h) => h.h), [8], "too near to be written");
});

test("calls are no lines: they raise no bar, and a chosen skill keeps its share", () => {
  const of = dayNetwork(DAY, [dayLine(1)], BOARDS, [dayCall({ skills: { tdd: 4 } })]);
  const bar = (selected: string | null) => dayTrack(of, 100, (at) => hour(at, "UTC"), selected).bars[0]!;
  assert.equal(bar(null).h.toFixed(1), (3 + Math.sqrt(1 / 71) * 29).toFixed(1));
  assert.equal(bar("a:ada").of, bar(null).h);
  assert.ok(bar("s:tdd").of > 0);
});
