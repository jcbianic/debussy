// A board's grammar as the Board brick states it: the module docstring of core/domain/debussy/board/grammar.py, an indented example after "is this
// module's:". Read here once, for the tests that hold a screen to it: the hint of the editor (Definition.test.ts) and the page's sections (Settings.test.ts).
import { readFileSync } from "node:fs";

export const doc = readFileSync(new URL("../../../../../domain/debussy/board/grammar.py", import.meta.url), "utf8").split('"""')[1]!;

/** Each table of the example (`[[states]]`, `[presets.paused]`), with the keys written under it. */
export const grammar = new Map<string, Set<string>>();
let table = "";
for (const line of doc.split("is this module's:")[1]!.split(/\n(?=\S)/)[0]!.split("\n")) {
  const head = /^ {4}(\[\[?[\w.]+\]\]?)/.exec(line)?.[1];
  const key = /^ {4}(\w+) =/.exec(line)?.[1];
  if (head) grammar.set((table = head), grammar.get(head) ?? new Set());
  else if (key) grammar.get(table)!.add(key);
}

/** The forms of a condition (`{ artifact = "<id>" }`). */
export const conditions = [...doc.matchAll(/`\{ (\w+) = "<\w+>" \}`/g)].map((m) => m[1]!);
