// `t` as vue-i18n gives it, quick: a page draws thousands of words, and vue-i18n composes each anew (its message looked up through reactive proxies, a cache key of JSON, a context
// of twelve functions). Here a message is cut once a language: a plain one is its text, one with values its pieces, joined. What needs vue-i18n's grammar (a plural, a link, a
// literal, a count) or is not in the catalogue goes to it.
type Translate = (key: string, ...rest: unknown[]) => string;

const VALUE = /\{\s*(\w+)\s*\}/;

/** `catalogue()` says the messages of the language spoken, `language()` which it is, tracked: a change of language draws the words again. */
export function quickly(full: Translate, language: () => string, catalogue: () => unknown): Translate {
  let spoken: string | undefined;
  let cut = new Map<string, string | string[] | null>();   // a text; or text, name, text, name…; `null`: vue-i18n's
  const of = (key: string): string | string[] | null => {
    const found = key.split(".").reduce<unknown>((at, part) => (at as Record<string, unknown> | undefined)?.[part], catalogue());
    if (typeof found !== "string") return null;
    if (/[@|\\]|\{(?!\s*\w+\s*\})/.test(found)) return null;
    return VALUE.test(found) ? found.split(VALUE) : found;
  };
  return (key, ...rest) => {
    const now = language();
    if (now !== spoken) { spoken = now; cut = new Map(); }
    let made = cut.get(key);
    if (made === undefined) { made = of(key); if (made !== null) cut.set(key, made); }
    if (made === null || rest.length > 1) return full(key, ...rest);
    if (typeof made === "string") return made;
    const values = rest[0] as Record<string, unknown> | undefined;
    if (typeof values !== "object" || values === null) return full(key, ...rest);
    let out = made[0]!;
    for (let i = 1; i < made.length; i += 2) {
      const value = values[made[i]!];
      if (typeof value !== "string" && typeof value !== "number") return full(key, ...rest);
      out += value + made[i + 1]!;
    }
    return out;
  };
}
