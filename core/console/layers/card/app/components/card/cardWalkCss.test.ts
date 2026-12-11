// Card 458: the visit holds two columns (story left, diff right) at 1400px with the card's frieze open (the content area is then under 940px), and its sticky
// bar is opaque (the diff's code never shows through). A browser measures it in the demo; here the stylesheet is held to the rule.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

const css = readFileSync(fileURLToPath(new URL("../../../../../app/assets/css/components/card-walk.css", import.meta.url)), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");

test("458: the step goes to two columns from a container of 720px at most, and stays one column under", () => {
  const query = css.match(/@container card-walk \(min-width:\s*(\d+)px\)\s*\{[^{}]*\.card-walk__step\s*\{[^}]*grid-template-columns:\s*minmax\(\d+px,\s*5fr\)\s+minmax\(0,\s*9fr\)/);
  assert.ok(query, "a container query puts the step in two columns");
  assert.ok(Number(query![1]) <= 720, `threshold ${query![1]}px is above 720px`);
  assert.match(css.match(/\.card-walk__step\s*\{([^}]*)\}/)![1]!, /grid-template-columns:\s*minmax\(0,\s*1fr\)/);
});

test("458: the sticky bar has an opaque ground under the surface", () => {
  const bar = css.match(/\.card-walk__bar\s*\{([^}]*)\}/)![1]!;
  assert.match(bar, /background:[^;]*var\(--sk-ground\)/);
});
