// the lots table never clips its actions column (a browser measures it in the proof; here the stylesheet is held to the rule)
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

// Narrow (a phone, or the sidebar and rail taking their share), five columns do not fit: a lot is a card of labelled cells (the pattern of `.board-t`), by the table's own width.
const narrow = /@container\s*\(max-width:\s*(\d+)px\)\s*\{((?:[^{}]*\{[^{}]*\})*)\s*\}/.exec(css.slice(css.indexOf(".board-lots {")))!;
const inNarrow = (selector: string) => [...narrow[2]!.matchAll(/([^{}]+)\{([^{}]*)\}/g)].filter((m) => m[1]!.split(",").some((s) => s.trim() === selector)).map((m) => m[2]!).join(";");

test("568:lots the region's table is a container, and under its threshold the rows stack as cards", () => {
  assert.match(rules(".board-lots .table-wrap"), /container-type:\s*inline-size/);
  assert.ok(Number(narrow[1]) >= 480);
  assert.match(inNarrow(".board-lots .table tr"), /display:\s*block/);
  assert.match(inNarrow(".board-lots .table td"), /display:\s*flex/);
  assert.match(inNarrow(".board-lots .table td::before"), /content:\s*attr\(data-l\)/);
});

test("568:lots the headers are said by the cells when stacked, and the actions start at the left, free to wrap", () => {
  assert.match(inNarrow(".board-lots .table thead"), /clip-path/);
  assert.match(inNarrow(".board-lots__actions"), /justify-content:\s*flex-start/);
});

test("647:C5 the head's confirmation wraps under the threshold: its text takes the width, its buttons pass below", () => {
  assert.match(rules(".board-lothead .notice"), /flex-wrap:\s*wrap/);
  const phone = /@media\s*\(max-width:\s*520px\)\s*\{\s*\.board-lothead__asked\s*\{([^{}]*)\}/.exec(css);
  assert.match(phone?.[1] ?? "", /flex-basis:\s*calc\(100% - 32px\)/);
});

test("664:C2 the meaning of a lot holds two lines of 20px until it is unfolded", () => {
  assert.match(rules(".board-lothead__meaning .clamp__box"), /max-height:\s*40px/);
  assert.match(rules(".board-lothead__meaning"), /line-height:\s*20px/);
});

test("664:C2 folded, no gap between blocks: two lines in two paragraphs are 40px, not a cut text", () => {
  assert.match(css, /\.board-lothead__meaning \.clamp:not\(\[data-open\]\) \.md :is\(p, ul, ol\) \{\s*margin-bottom:\s*0/);
});
