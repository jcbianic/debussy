import { test } from "node:test";
import assert from "node:assert/strict";
import { scrollEdges } from "./scroll.ts";

const row = (scrollWidth: number, clientWidth: number, scrollLeft = 0) => ({ scrollWidth, clientWidth, scrollLeft });

test("a row that fits has no edge to scroll to", () => {
  assert.equal(scrollEdges(row(300, 400)), undefined);
  assert.equal(scrollEdges(row(400, 400)), undefined);
});

test("a row cut at its end says end, scrolled it says both, and at its end it says start", () => {
  assert.equal(scrollEdges(row(600, 400, 0)), "end");
  assert.equal(scrollEdges(row(600, 400, 100)), "both");
  assert.equal(scrollEdges(row(600, 400, 200)), "start");
});

test("a pixel of rounding is not an edge", () => {
  assert.equal(scrollEdges(row(600, 400, 1)), "end");
  assert.equal(scrollEdges(row(600, 400, 199.5)), "start");
});
