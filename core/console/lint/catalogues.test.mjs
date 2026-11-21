// The catalogues hold (ADR 0080): the real ones are sound, and each fault is reported, in a sentence that says what to do. The faults
// are given in memory: `problems(catalogues, files)` takes the messages of each layer and the sources that use them.
import { test } from "node:test";
import assert from "node:assert/strict";
import { everything, problems, usedKeys } from "./catalogues.mjs";

const sound = () => ({
  catalogues: [{ prefix: "shell", fr: { "shell.ask.optional": "{n} facultatif | {n} facultatifs" }, en: { "shell.ask.optional": "{n} optional" } }, { prefix: "agent", fr: { "agent.title": "Agents" }, en: { "agent.title": "Agents" } }],
  files: [{ file: "app/a.vue", text: `<p>{{ $t("shell.ask.optional", 2) }}</p>` }, { file: "layers/agent/b.ts", text: `const title = t('agent.title');` }],
});
const check = (change) => { const s = sound(); change(s); return problems(s.catalogues, s.files); };

test("the catalogues of the console, of the layers, of the extensions and of the probe are sound", () => {
  const { catalogues, files } = everything();
  assert.deepEqual(problems(catalogues, files), []);
});

test("sound catalogues report nothing", () => assert.deepEqual(check(() => undefined), []));

test("a key without its layer's prefix is refused", () => {
  const found = check((s) => { s.catalogues[1].fr = { "title": "Agents" }; s.catalogues[1].en = { "title": "Agents" }; });
  assert.ok(found.some((p) => /« title » \(fr\) does not start with its layer's prefix « agent\. »/.test(p)), found.join("\n"));
  assert.ok(check((s) => { s.catalogues[1].fr["session.x"] = "x"; s.catalogues[1].en["session.x"] = "x"; }).some((p) => /« session\.x » .* « agent\. »/.test(p)));
});

test("a key missing in English is refused, and one missing in French", () => {
  assert.ok(check((s) => { s.catalogues[1].fr["agent.more"] = "Plus"; s.files.push({ file: "x.ts", text: "t('agent.more')" }); }).some((p) => /« agent\.more » is in fr and missing in en/.test(p)));
  assert.ok(check((s) => { s.catalogues[1].en["agent.more"] = "More"; s.files.push({ file: "x.ts", text: "t('agent.more')" }); }).some((p) => /« agent\.more » is in en and missing in fr/.test(p)));
});

test("a key nobody uses is refused", () => {
  const found = check((s) => { s.catalogues[1].fr["agent.unused"] = "x"; s.catalogues[1].en["agent.unused"] = "x"; });
  assert.deepEqual(found.map((p) => p.replace(/:.*/, "")), ["« agent.unused » is never used"]);
});

test("a key used and in no catalogue is refused, with where it is used", () => {
  const found = check((s) => s.files.push({ file: "layers/agent/c.vue", text: `<p>{{ $t("agent.nope") }}</p>` }));
  assert.equal(found.length, 1);
  assert.match(found[0], /« agent\.nope » is used \(layers\/agent\/c\.vue\) and is in no catalogue/);
});

test("the keys read are those of t(, $t(, tk( and keypath=, written as a literal", () => {
  const text = [`t("a.one")`, `$t('a.two', 2)`, "tk(`a.three`)", `<i18n-t keypath="a.four">`, `const x = foo.t("a.no")`, `format("a.no")`, `t(name)`, `tk("…")`].join("\n");
  assert.deepEqual(usedKeys(text), ["a.one", "a.two", "a.three", "a.four"]);
});
