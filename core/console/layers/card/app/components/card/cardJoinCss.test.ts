// The joined conversation sits in the talk's panel, and carries a `.chat` and a `.runnav` of its own: the rules that fold the exchange's thread
// into the panel (`display: contents`, the grid of the run bar) must not reach it, or the star's column collapses to 0 px (card 135).
// A browser measures it in the e2e capture; here the stylesheet is held to the exclusion.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

const css = readFileSync(fileURLToPath(new URL("../../../../../app/assets/css/components/card.css", import.meta.url)), "utf8");
const rules = css.split("\n").filter((l) => /^\s*(@media[^{]*\{\s*)?\.card-split\[data-talk\] \.card-panel/.test(l) && /\.(chat|runnav)\b/.test(l));

test("every rule that folds an exchange's thread into the talk panel leaves the joined conversation out", () => {
  assert.ok(rules.length >= 8);
  for (const rule of rules) {
    const head = rule.slice(0, rule.indexOf("{", rule.indexOf("card-panel")));
    assert.match(head, /\.card-join/, rule);
  }
});
