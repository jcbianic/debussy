import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

// AppPageRail reads the shell's state (`useAside`), which a presenter's test may not bind: what its template draws is held from its source.
const template = readFileSync(new URL("./PageRail.vue", import.meta.url), "utf8").split("<template>")[1]!;

test("the rail's label names its aside and is not drawn in its head above 1100 px", () => {
  assert.match(template, /<aside [^>]*:aria-label="label"/, "the aside is named by the label");
  assert.doesNotMatch(template.split('<div class="page__rail-head">')[1]!.split("</div>")[0]!, /\{\{\s*label\s*\}\}/, "the head does not draw it");
});
