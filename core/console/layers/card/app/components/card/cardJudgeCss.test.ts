// Card 329, then 462: ✓ ✗ 💬 of a bullet in the Formatted view never cover its text, and never move it. Since 462 the group is out of the flow (absolute), beside the
// column, past its measure (`--sk-read-col`): appearing shifts nothing, and the row is no longer a grid whose second column takes room from the text. A browser
// measures it in the proof; here the stylesheet is held to the rule.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

const css = readFileSync(fileURLToPath(new URL("../../../../../app/assets/css/components/card-artifact.css", import.meta.url)), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
const rules = (selector: string) => [...css.matchAll(/([^{}]+)\{([^{}]*)\}/g)].filter((m) => m[1]!.split(",").some((s) => s.trim() === selector)).map((m) => m[2]!);

test("329:C10 the group of a bullet is out of the flow, past the column of the text, and no rule of the Formatted view lays it over the text", () => {
  const row = rules(".source__table--md .source__row[data-item]").join(";");
  assert.doesNotMatch(row, /display:\s*grid/, "the row is not a grid: the group takes no column from the text");
  assert.match(row, /position:\s*relative/, "the row is what the group is placed against");
  const group = rules(".source__table--md .source__judge").join(";");
  assert.match(group, /position:\s*absolute/);
  assert.match(group, /left:\s*calc\(var\(--sk-read-col\)\s*\+/, "past the column's measure");
  const ofTheText = [...css.matchAll(/([^{}]+)\{([^{}]*)\}/g)].filter((m) => /source__table--md/.test(m[1]!) && /source__cell/.test(m[1]!));
  assert.ok(ofTheText.every((m) => !/padding/.test(m[2]!)), "no rule on the text's cell pads it: the margins of the blocks merge through it");
});
