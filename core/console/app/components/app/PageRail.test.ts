import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { railName, railStep } from "../../utils/rail.ts";

// AppPageRail reads the shell's state (`useAside`), which a presenter's test may not bind: what its template draws is held from its source.
const template = readFileSync(new URL("./PageRail.vue", import.meta.url), "utf8").split("<template>")[1]!;

test("the rail's label names its aside and is not drawn in its head above 1100 px", () => {
  assert.match(template, /<aside [^>]*:aria-label="label"/, "the aside is named by the label");
  assert.doesNotMatch(template.split('<div class="page__rail-head">')[1]!.split("</div>")[0]!, /\{\{\s*label\s*\}\}/, "the head does not draw it");
});

test("a gutter icon is named in full: the title and its state, the flag before the alert, or the title alone", () => {
  assert.equal(railName({ title: "Conversations", flag: { kind: "awaits", label: "1 attend" } }), "Conversations · 1 attend");
  assert.equal(railName({ title: "Cibles", alert: { count: 1, label: "1 dépassée" } }), "Cibles · 1 dépassée");
  assert.equal(railName({ title: "Coût" }), "Coût");
});

test("the gutter draws a dot per flag and a count per alert, with the icon's full name, and nothing else of the section", () => {
  const nav = template.split('class="page__gutter"')[1]!.split("</nav>")[0]!;
  assert.match(nav, /:aria-label="railName\(s\)"/);
  assert.match(nav, /<UTooltip[^>]*:text="s\.title"[^>]*side:\s*'left'/, "the tooltip, at the left of the icon");
  assert.match(nav, /v-if="s\.flag"[^>]*class="page__dot"[^>]*:data-kind="s\.flag\.kind"/);
  assert.match(nav, /v-else-if="s\.alert"[^>]*class="page__tally"/);
  assert.match(nav, /@keydown/, "the arrows are the nav's own");
});

test("↑ and ↓ go from icon to icon, round; no other key moves", () => {
  assert.deepEqual([railStep("ArrowDown", 0, 3), railStep("ArrowDown", 2, 3), railStep("ArrowUp", 0, 3), railStep("ArrowUp", 2, 3)], [1, 0, 2, 1]);
  assert.equal(railStep("Tab", 1, 3), -1);
});
