import { test } from "node:test";
import assert from "node:assert/strict";
import { ref, toRaw } from "vue";
import { composed, i18n } from "../../test/i18n.ts";
import { pluralRules } from "./locale.ts";
import { quickly } from "./said.ts";

const FR = { a: { plain: "Bonjour", one: "Carte {n}", two: "{ a } et {b}", plural: "aucune {b} | une {b} | {n} {b}", linked: "@:a.plain", literal: "{'@'}x", hyphen: "{user-name}", group: { x: "x" } } };
const said = () => {
  const language = ref("fr"), full: unknown[][] = [];
  const say = quickly((...a) => { full.push(a); return `vue-i18n(${a[0]})`; }, () => language.value, () => ({ fr: FR, en: { a: { plain: "Hello", one: "Card {n}", plural: "one | many" } } })[language.value], { fr: pluralRules.fr! });
  return { say, language, full };
};

test("a plain message is its text and one with values its pieces, vue-i18n not asked", () => {
  const { say, full } = said();
  assert.deepEqual([say("a.plain"), say("a.plain"), say("a.one", { n: 12 }), say("a.two", { a: "x", b: "y" }), full.length], ["Bonjour", "Bonjour", "Carte 12", "x et y", 0]);
});

test("a plural is the case its language's rule tells of the values' own count, or of the one said beside them, which it can say", () => {
  const { say, full } = said();
  assert.deepEqual([say("a.plural", { n: 0, b: "carte" }), say("a.plural", { b: "carte" }, 1), say("a.plural", { b: "cartes" }, 3), say("a.plural", { n: "3 000", b: "cartes" }, 3000), say("a.one", 7)],
    ["aucune carte", "une carte", "3 cartes", "3 000 cartes", "Carte 7"]);
  assert.equal(full.length, 0);
});

test("a link, a literal, a plural of no count or of a language with no rule, a value missing or not a word, a key not in the catalogue: vue-i18n's", () => {
  const { say, full, language } = said();
  const asked: [string, ...unknown[]][] = [["a.linked"], ["a.literal"], ["a.hyphen", { "user-name": "A" }], ["a.plural"], ["a.plural", { b: "carte" }], ["a.plural", 2], ["a.one"], ["a.one", {}], ["a.one", { n: true }], ["a.one", { n: 1 }, "x"], ["a.group"], ["a.none"], ["b.c.d"]];
  for (const a of asked) assert.match(say(...a), /^vue-i18n/, JSON.stringify(a));
  language.value = "en";
  assert.match(say("a.plural", 2), /^vue-i18n/);
  assert.equal(full.length, asked.length + 1);
});

test("a change of language says the words anew", () => {
  const { say, language } = said();
  assert.equal(say("a.one", { n: 1 }), "Carte 1");
  language.value = "en";
  assert.deepEqual([say("a.one", { n: 1 }), say("a.plain")], ["Card 1", "Hello"]);
});

test("each message of the catalogues, in both languages, is said as vue-i18n says it, whatever it counts and however it is told", () => {
  const { locale } = i18n.global, messages = toRaw(i18n.global.messages.value) as Record<string, object>;
  let own = 0, all = 0;
  const say = quickly((...a) => { own -= 1; return composed(...a); }, () => locale.value, () => messages[locale.value], pluralRules);
  const each = (at: object, path: string[] = []): void => {
    for (const [key, value] of Object.entries(at)) {
      if (typeof value === "object" && value !== null) { each(value as object, [...path, key]); continue; }
      const name = [...path, key].join("."), text = String(value), values = Object.fromEntries([...text.matchAll(/\{\s*(\w+)\s*\}/g)].map(([, v], i) => [v, i % 2 ? i : `<b>${v}</b>`]));
      const { n: _, count: __, ...others } = values;
      const counts = [[], [0, 0.5, 1, 1.5, 2, 12], [0, 1, 2, 12]][text.split("|").length - 1]!;   // vue-i18n's own rule of three cases knows no half
      const told = counts.length ? counts.flatMap((n) => [[{ ...values, n }], [others, n], [{ ...values, n: `<b>${n}</b>` }, n]]) : [[values]];
      for (const rest of told) {
        own += 1; all += 1;
        assert.equal(say(name, ...rest), composed(name, ...rest.map((r) => (typeof r === "object" ? { ...r } : r))), `${locale.value}: ${name} ${JSON.stringify(rest)}`);
      }
    }
  };
  try { for (const language of ["fr", "en"] as const) { locale.value = language; each(messages[language]!); } } finally { locale.value = "fr"; }
  assert.ok(own > all * 0.95, `most are said without vue-i18n: ${own} of ${all}`);
});
