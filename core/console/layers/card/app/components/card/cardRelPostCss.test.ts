// Card 209 T3: the stylesheet is held to the post tag's rules (a browser draws it in the e2e): the role's tone only, never the alert colour, and
// a text a person can read on a narrow stage.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

const css = readFileSync(fileURLToPath(new URL("../../../../../app/assets/css/components/card-relations.css", import.meta.url)), "utf8");
const rules = [...css.matchAll(/([^{}]+)\{([^{}]*)\}/g)].map((m) => ({ sel: m[1]!.replace(/\/\*.*?\*\//gs, "").trim(), body: m[2]!.trim() }));
const of = (re: RegExp) => rules.filter((r) => re.test(r.sel));

test("the post tag takes its outline and its text from the role's tone, and never the warn colour", () => {
  const post = of(/\[data-post\]/);
  assert.ok(post.length >= 2, "a rule for the rect and one for the text");
  assert.match(post.find((r) => /rect/.test(r.sel))!.body, /stroke:\s*var\(--sk-role\)/);
  assert.match(post.find((r) => /text/.test(r.sel))!.body, /fill:\s*var\(--sk-role\)/);
  for (const r of post) assert.doesNotMatch(r.body, /--sk-warn/);
  assert.doesNotMatch(of(/data-lateral/).map((r) => r.body).join(), /dasharray:\s*2 6.*role/s, "the lateral dots stay the off-handler's");
});

test("a steward's line is not the lateral one: nothing ties [data-post] to the warn dots", () => {
  assert.ok(!of(/data-post/).some((r) => /dasharray:\s*2 6/.test(r.body)));
});

test("on a compact stage the text of a tag is 13px or more", () => {
  const compact = of(/\.card-rel__stage\[data-compact\] \.card-rel__offhandler text/);
  assert.equal(compact.length, 1);
  assert.ok(Number(/font-size:\s*(\d+)px/.exec(compact[0]!.body)?.[1]) >= 13);
});
