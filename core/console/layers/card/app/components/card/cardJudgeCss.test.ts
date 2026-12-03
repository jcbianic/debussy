// Card 329: ✓ ✗ 💬 of a bullet in the Formatted view never cover its text. The group is a column of the row's grid, so its width (the « reprise » label of a
// `[Pn]` makes it wider) pushes the text aside; it is not laid over a padding of a fixed width. A browser measures it in the proof; here the stylesheet is
// held to the rule.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

const css = readFileSync(fileURLToPath(new URL("../../../../../app/assets/css/components/card-artifact.css", import.meta.url)), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
const rules = (selector: string) => [...css.matchAll(/([^{}]+)\{([^{}]*)\}/g)].filter((m) => m[1]!.split(",").some((s) => s.trim() === selector)).map((m) => m[2]!);

test("329:C10 the group of a bullet is a column of its row, not laid over a fixed padding of the text", () => {
  const row = rules(".source__table--md .source__row[data-item]").join(";");
  assert.match(row, /display:\s*grid/);
  assert.match(row, /grid-template-columns:\s*minmax\(0,\s*1fr\)\s+auto/);
  const group = rules(".source__table--md .source__judge").join(";");
  assert.doesNotMatch(group, /position:\s*absolute/);
  assert.doesNotMatch(rules(".source__table--md .source__row[data-item] .source__cell").join(";"), /padding-right/);
});
