// The names that files say, which decide what is worth reading again. Pure: eslint.config.mjs reads the files.
import { eager, pascal } from "./debussy.mjs";

/* The words of these texts, and the component of each tag, a lazy twin's too, however it is spelled. */
export function said(texts) {
  const names = new Set();
  for (const text of texts) {
    for (const word of text.match(/[\w$]+/g) ?? []) names.add(word);
    for (const [, tag] of text.matchAll(/<([\w-]+)/g)) names.add(pascal(tag)).add(eager(pascal(tag)));
  }
  return names;
}

/* Of these names, each with its owner, those that another layer says: a word of its own, most often. `layers`: the texts of each one's files. */
export function foreign(names, layers) {
  const words = layers.map(([layer, texts]) => [layer, said(texts)]);
  return names.filter(([name, owner]) => words.some(([layer, its]) => layer !== owner && its.has(name)));
}
