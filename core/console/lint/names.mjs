// The names that files say: what is worth linting again (eslint.config.mjs), and what the type check needs of the types Nuxt writes (scripts/typecheck.mjs).
import { globSync, readFileSync, renameSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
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

/* Makes the type check light: the types Nuxt writes in `nuxt` give every template all the auto-imports and all the components with their lazy twins, some 3300 names, which TypeScript copies for
 * each component it checks. They keep those that a template of `folders` says, until what this gives is called: the editor finds them whole. One missed is an error where it is used:
 * TypeScript says so of an auto-import, and `checkUnknownComponents` of a component. */
export function lightened(nuxt, folders) {
  const files = folders.flatMap((folder) => globSync("**/*.vue", { cwd: folder, exclude: (path) => /(^|\/)node_modules$/.test(path) }).map((file) => resolve(folder, file)));
  const names = said(files.flatMap((file) => /<template[^]*<\/template>/.exec(readFileSync(file, "utf8")) ?? []));
  const whole = Object.keys(GIVEN).map((file) => [file, readFileSync(resolve(nuxt, file), "utf8")]);
  const write = (file, text) => {   // at once: the tests may be reading the file
    writeFileSync(resolve(nuxt, `${file}.new`), text);
    renameSync(resolve(nuxt, `${file}.new`), resolve(nuxt, file));
  };
  for (const [file, text] of whole) write(file, onlySaid(file, text, names));
  return () => { for (const [file, text] of whole) write(file, text); };
}
