import { test } from "node:test";
import assert from "node:assert/strict";
import { everything, problems, TO_AN_AGENT, usedKeys, wording } from "./catalogues.mjs";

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

test("the French catalogues say « vous » to the Director, and no catalogue holds a reversed plural, « (s) » or French in English", () => {
  const { catalogues } = everything();
  assert.deepEqual(wording(catalogues), []);
  const known = new Set(catalogues.flatMap((c) => Object.keys(c.fr)));
  assert.deepEqual(TO_AN_AGENT.filter((key) => !known.has(key)), [], "an exception names a key that exists");
});

const says = (fr, en) => wording([{ prefix: "card", fr: { "card.x": fr }, en: { "card.x": en } }]);

test("each form of « tu » is refused in French, and no word that only holds its letters", () => {
  for (const said of ["Attend ta réponse", "À toi", "Tes réponses", "ton message", "Tu poursuis", "ce qui t'attend", "Rien ne t’attend", "il te propose"]) {
    assert.match(says(said, "x").join(), /« card\.x » \(fr\) says « tu »/, said);
  }
  for (const said of ["Attend votre réponse", "État à toiser", "le contexte tient", "détail"]) assert.deepEqual(says(said, "x"), [], said);
  assert.deepEqual(wording([{ prefix: "card", fr: { [TO_AN_AGENT[0]]: "À propos de ton artefact" }, en: {} }]), []);
});

test("a reversed English plural is refused, « (s) » in either language, and French in English", () => {
  assert.match(says("x", "{n} works | {n} work").join(), /plural reversed/);
  assert.match(says("x", "None | {n} boards | {n} board").join(), /plural reversed/);
  assert.deepEqual(says("x", "{n} boards | {n} board | {n} boards"), []);
  assert.deepEqual(says("x", "{n} is working | {n} are working"), []);
  assert.match(says("{n} mission(s)", "{n} mission(s)").join("\n"), /\(fr\) writes « \(s\) »[\s\S]*\(en\) writes « \(s\) »/);
  for (const said of ["Its handler must déposer it", "It waits for vous", "Ready pour review"]) assert.match(says("x", said).join(), /holds French/, said);
  assert.deepEqual(says("x", "Labels, unelected, avocados"), [], "only whole words");
});

test("a message that holds what vue-i18n takes for an HTML tag is refused, in either language, and a comparison is not", () => {
  assert.match(says("dans skills/<nom>/SKILL.md", "x").join(), /« card\.x » \(fr\) holds « <nom> »/);
  assert.match(says("x", "a <b>word</b>").join(), /« card\.x » \(en\) holds « <b> »/);
  assert.deepEqual(says("moins de < 5", "less than < 5"), []);
});
