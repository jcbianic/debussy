// The names that files say: what is worth linting again (eslint.config.mjs), and what the type check needs of the types Nuxt writes (modules/typecheck.ts). Pure: these two read the files.
import { camel, eager, pascal } from "./debussy.mjs";

/* The words of these texts, what a bound attribute alone stands for (`:is-mine` for `:is-mine="isMine"`), and the component of each tag, a lazy twin's too, however it is spelled. */
export function said(texts) {
  const names = new Set();
  for (const text of texts) {
    for (const word of text.match(/[\w$]+/g) ?? []) names.add(word);
    for (const [, attribute] of text.matchAll(/:([\w-]+)/g)) names.add(camel(attribute));
    for (const [, tag] of text.matchAll(/<([\w-]+)/g)) names.add(pascal(tag)).add(eager(pascal(tag)));
  }
  return names;
}

/* Of these names, each with its owner, those that another layer says: a word of its own, most often. `layers`: the texts of each one's files. */
export function foreign(names, layers) {
  const words = layers.map(([layer, texts]) => [layer, said(texts)]);
  return names.filter(([name, owner]) => words.some(([layer, its]) => layer !== owner && its.has(name)));
}

/* The lines that give an auto-import or a component to the templates, in the types Nuxt writes. */
export const GIVEN = {
  "types/imports.d.ts": /^ +readonly ([\w$]+): UnwrapRef<.*\n/gm,
  "types/components.d.ts": /^ +(\w+): (?:typeof import\(|LazyComponent<|IslandComponent<).*\n/gm,
};

/* The text of one of these files, less what is given and that none of `names` is. */
export const onlySaid = (file, text, names) => text.replace(GIVEN[file], (line, name) => (names.has(name) ? line : ""));
