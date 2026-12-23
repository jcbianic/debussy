import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { i18n } from "../../test/i18n.ts";
import { quickly } from "./said.ts";

const FR = { a: { plain: "Bonjour", one: "Carte {n}", two: "{ a } et {b}", plural: "une | deux", linked: "@:a.plain", literal: "{'@'}x", hyphen: "{user-name}", group: { x: "x" } } };
const said = () => {
  const language = ref("fr"), full: unknown[][] = [];
  const say = quickly((...a) => { full.push(a); return `vue-i18n(${a[0]})`; }, () => language.value, () => ({ fr: FR, en: { a: { plain: "Hello", one: "Card {n}" } } })[language.value]);
  return { say, language, full };
};

test("a plain message is its text and one with values its pieces, vue-i18n not asked", () => {
  const { say, full } = said();
  assert.deepEqual([say("a.plain"), say("a.plain"), say("a.one", { n: 12 }), say("a.two", { a: "x", b: "y" }), full.length], ["Bonjour", "Bonjour", "Carte 12", "x et y", 0]);
});

test("a plural, a link, a literal, a count, a value missing or not a word, a key not in the catalogue: vue-i18n's", () => {
  const { say, full } = said();
  for (const a of [["a.plural", 2], ["a.linked"], ["a.literal"], ["a.hyphen", { "user-name": "A" }], ["a.one", { n: 1 }, 1], ["a.one"], ["a.one", {}], ["a.one", { n: true }], ["a.group"], ["a.none"], ["b.c.d"]] as [string, ...unknown[]][]) assert.match(say(...a), /^vue-i18n/);
  assert.equal(full.length, 11);
});

test("a change of language says the words anew", () => {
  const { say, language } = said();
  assert.equal(say("a.one", { n: 1 }), "Carte 1");
  language.value = "en";
  assert.deepEqual([say("a.one", { n: 1 }), say("a.plain")], ["Card 1", "Hello"]);
});

test("each message of the catalogues, in both languages, is said as vue-i18n says it", () => {
  const { t: vue, locale, messages } = i18n.global as unknown as { t: Parameters<typeof quickly>[0]; locale: { value: string }; messages: { value: Record<string, object> } };
  let own = 0, all = 0;
  const say = quickly((...a) => { own -= 1; return vue(...a); }, () => locale.value, () => messages.value[locale.value]);
  const each = (at: object, path: string[] = []): void => {
    for (const [key, value] of Object.entries(at)) {
      if (typeof value === "object" && value !== null) { each(value as object, [...path, key]); continue; }
      const name = [...path, key].join("."), values = Object.fromEntries([...String(value).matchAll(/\{\s*(\w+)\s*\}/g)].map(([, v], i) => [v, i % 2 ? i : `<b>${v}</b>`]));
      own += 1; all += 1;
      assert.equal(say(name, values), vue(name, values), `${locale.value}: ${name}`);
    }
  };
  try { for (const language of ["fr", "en"]) { locale.value = language; each(messages.value[language]!); } } finally { locale.value = "fr"; }
  assert.ok(own > all * 0.8, `most are said without vue-i18n: ${own} of ${all}`);
});
