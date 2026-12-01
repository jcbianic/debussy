import { test } from "node:test";
import assert from "node:assert/strict";
import { rangeScale } from "./rangeScale.ts";

test("a value inside the range lands between the band's edges, not pinned", () => {
  const s = rangeScale({ low: 10, high: 20 }, [15]);
  const { left, width } = s.band!;
  const at = s.place(15);
  assert.equal(at.pinned, false);
  assert.ok(at.pct > left && at.pct < left + width);
  assert.ok(s.place(10).pct <= s.place(15).pct && s.place(15).pct <= s.place(20).pct);
});

test("a far value is pinned to the edge of the scale and says so", () => {
  const s = rangeScale({ low: 10, high: 20 }, [15, 1000, -1000]);
  assert.deepEqual(s.place(1000), { pct: 100, pinned: true });
  assert.deepEqual(s.place(-1000), { pct: 0, pinned: true });
  assert.equal(s.place(15).pinned, false);
});

test("a range with no width (MAD = 0) is still drawn, at a minimal width", () => {
  const s = rangeScale({ low: 5, high: 5 }, [5, 5.5]);
  assert.ok(s.band!.width >= 2);
  assert.ok(s.place(5).pct >= s.band!.left && s.place(5).pct <= s.band!.left + s.band!.width);
});

test("a bound alone (a fixed target) is a band from the scale's start up to it", () => {
  const s = rangeScale({ low: null, high: 2 }, [1, 3]);
  assert.equal(s.band!.left, 0);
  assert.ok(s.place(1).pct < s.band!.width);
  assert.ok(s.place(3).pct > s.band!.width);
});

test("no range draws no band, and the values spread over the scale", () => {
  const s = rangeScale({ low: null, high: null }, [1, 3, 5]);
  assert.equal(s.band, null);
  assert.deepEqual([s.place(1).pct, s.place(5).pct], [0, 100]);
  assert.equal(s.place(3).pct, 50);
});

test("a single value, or none, sits in the middle", () => {
  assert.equal(rangeScale({ low: null, high: null }, [4]).place(4).pct, 50);
  assert.equal(rangeScale({ low: null, high: null }, []).place(4).pct, 50);
});
