import { readFileSync } from "node:fs";

export const doc = readFileSync(new URL("../../../../../domain/debussy/board/grammar.py", import.meta.url), "utf8").split('"""')[1]!;

export const grammar = new Map<string, Set<string>>();
let table = "";
for (const line of doc.split("is this module's:")[1]!.split(/\n(?=\S)/)[0]!.split("\n")) {
  const head = /^ {4}(\[\[?[\w.]+\]\]?)/.exec(line)?.[1];
  const key = /^ {4}(\w+) =/.exec(line)?.[1];
  if (head) grammar.set((table = head), grammar.get(head) ?? new Set());
  else if (key) grammar.get(table)!.add(key);
}

export const conditions = [...doc.matchAll(/`\{ (\w+) = "<\w+>" \}`/g)].map((m) => m[1]!);
