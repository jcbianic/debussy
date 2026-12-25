// `t` as vue-i18n gives it, quick: a page draws thousands of words, and vue-i18n composes each anew (its message looked up through reactive proxies, a cache key of JSON, a context
// of twelve functions). Here a message is cut once a language: a plain one is its text, one with values its pieces, joined, and a plural its cases, one of them told by the language's
// rule. What needs vue-i18n's grammar (a link, a literal, a language with no rule) or is not in the catalogue goes to it.
type Translate = (key: string, ...rest: unknown[]) => string;
type Rule = (count: number, cases: number) => number;

/** A text; or text, name, text, name… */
type Cut = string | string[];

const VALUE = /\{\s*(\w+)\s*\}/;
const cutText = (text: string): Cut => (VALUE.test(text) ? text.split(VALUE) : text);
const isNumber = (x: unknown): x is number => typeof x === "number";

/** `catalogue()` says the messages of the language spoken, `language()` which it is, tracked: a change of language draws the words again. `rules`: how each language counts. */
export function quickly(full: Translate, language: () => string, catalogue: () => unknown, rules: Readonly<Record<string, Rule>> = {}): Translate {
  let spoken: string | undefined;
  let cut = new Map<string, Cut | { cases: Cut[] } | null>();   // `null`: vue-i18n's
  const of = (key: string): Cut | { cases: Cut[] } | null => {
    const found = key.split(".").reduce<unknown>((at, part) => (at as Record<string, unknown> | undefined)?.[part], catalogue());
    if (typeof found !== "string" || /[@\\]|\{(?!\s*\w+\s*\})/.test(found)) return null;
    return found.includes("|") ? { cases: found.split("|").map((text) => cutText(text.trim())) } : cutText(found);
  };
  return (key, ...rest) => {
    const now = language();
    if (now !== spoken) { spoken = now; cut = new Map(); }
    let made = cut.get(key);
    if (made === undefined) { made = of(key); if (made !== null) cut.set(key, made); }
    if (typeof made === "string" && rest.length < 2) return made;
    // The count is the values' own (`count`, else `n`), or the number said beside them, which `{n}` and `{count}` then say too.
    const beside = isNumber(rest[0]) ? rest[0] : rest[1];
    const values = (isNumber(rest[0]) ? {} : rest[0]) as Record<string, unknown> | undefined;
    if (made === null || rest.length > 2 || typeof values !== "object" || values === null || !(beside === undefined || isNumber(beside))) return full(key, ...rest);
    const count = isNumber(values.count) ? values.count : isNumber(values.n) ? values.n : beside;
    const said = typeof made === "object" && "cases" in made ? (count === undefined ? undefined : made.cases[rules[now]?.(count, made.cases.length) ?? -1]) : made;
    if (typeof said === "string") return said;
    if (said === undefined) return full(key, ...rest);
    let out = said[0]!;
    for (let i = 1; i < said.length; i += 2) {
      const name = said[i]!, value = values[name] || (beside !== undefined && (name === "n" || name === "count") ? count : values[name]);
      if (typeof value !== "string" && !isNumber(value)) return full(key, ...rest);
      out += value + said[i + 1]!;
    }
    return out;
  };
}
