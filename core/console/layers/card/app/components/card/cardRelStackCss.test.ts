// Card 209: stacked, the star and every panel under it sit in one column of the grid, 12px apart. No panel carries a margin of its own, or the
// instruments' panel and the reading note (which the margin rule missed) stand at another distance. A browser measures it in the e2e; here the
// stylesheet is held to the rule, in both blocks that stack the star.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

const css = readFileSync(fileURLToPath(new URL("../../../../../app/assets/css/components/card-relations.css", import.meta.url)), "utf8");

// The body of the at-rule that opens with `head`, braces balanced.
function block(head: string): string {
  const at = css.indexOf(head);
  assert.ok(at >= 0, `${head} not found`);
  const open = css.indexOf("{", at);
  let depth = 0;
  for (let i = open; i < css.length; i++) {
    if (css[i] === "{") depth++;
    else if (css[i] === "}" && --depth === 0) return css.slice(open + 1, i);
  }
  throw new Error(`${head} is not closed`);
}

const stacked = ["@container (max-width: 820px)", "@media (max-width: 1000px)"].map((head) => [head, block(head)] as const);

test("the stacked star is a one-column grid with a 12px gap and no panel has a margin of its own", () => {
  for (const [head, body] of stacked) {
    const star = /(?:^|\})\s*\.card-rel\s*\{([^}]*)\}/.exec(body)?.[1] ?? "";
    assert.match(star, /grid-template-columns:\s*minmax\(0,\s*1fr\)/, `${head}: one column`);
    assert.match(star, /gap:\s*12px/, `${head}: 12px gap`);
    assert.doesNotMatch(star, /display:\s*block/, `${head}: stays a grid`);
    assert.doesNotMatch(body, /margin-top/, `${head}: no margin-top at all`);
  }
});
