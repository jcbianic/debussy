// Card 488: a line of a text read line by line is 20 px, tag included. A browser measures it in the proof; here the stylesheet is held to the rule.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

const css = readFileSync(fileURLToPath(new URL("../../../../../app/assets/css/components/card-artifact.css", import.meta.url)), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
const rules = (selector: string) => [...css.matchAll(/([^{}]+)\{([^{}]*)\}/g)].filter((m) => m[1]!.split(",").some((s) => s.trim() === selector)).map((m) => m[2]!).join(";");

test("488:C1 the cell of a line lays its children on one line, and its tag fits in 20 px", () => {
  assert.match(rules(".source__table--lines .source__cell"), /display:\s*flex/);
  assert.match(rules(".source__table--lines .source__cell code"), /flex:\s*none/);
  assert.ok(Number(/height:\s*(\d+)px/.exec(rules(".source__tag"))![1]) <= 20);
});

// A flex cell takes the baseline of its first item. In the Changes view that is the sign, empty on a kept line: with `center` the browser makes up a baseline
// for it, the code drops 4 px under its number and the row is 24 px (measured in Chromium: kept row 24 / added row 20 before, 20 / 20 after).
test("488:C1 the cell of a line aligns its children on their baseline, so the empty sign of a kept line cannot push the code down", () => {
  const cell = rules(".source__table--lines .source__cell");
  assert.match(cell, /align-items:\s*baseline/);
  assert.doesNotMatch(cell, /align-items:\s*center/);
});
