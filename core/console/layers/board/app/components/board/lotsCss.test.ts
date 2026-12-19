// Card 568: the lots table never clips its actions column. A browser measures it in the proof; here the stylesheet is held to the rule.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

const css = readFileSync(fileURLToPath(new URL("../../../../../app/assets/css/components/board.css", import.meta.url)), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
const rules = (selector: string) => [...css.matchAll(/([^{}]+)\{([^{}]*)\}/g)].filter((m) => m[1]!.split(",").some((s) => s.trim() === selector)).map((m) => m[2]!).join(";");

test("568:lots the table may shrink to the region (a flex child does not by default) and its cells wrap, so no column is cut off", () => {
  assert.match(rules(".board-lots .table-wrap"), /min-width:\s*0/);
  assert.match(rules(".board-lots .table td"), /white-space:\s*normal/);
});

test("568:lots the actions wrap one under another when the cell is narrow, none is left out of reach", () => {
  assert.match(rules(".board-lots__actions"), /flex-wrap:\s*wrap/);
});
