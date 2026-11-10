import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { mount } from "../../../../../test/mount.ts";
import type { BoardFile } from "../../utils/boards.ts";
import Definition from "./Definition.vue";

const file = (status: BoardFile["status"], problem = ""): BoardFile => ({ path: "/i/boards/b.toml", status, problem, text: "[board]" });
const props = (more = {}) => ({ file: file("same"), busy: false, failure: "", dirty: false, modelValue: "[board]", ...more });

test("a file that does not read says why, unless it is the active definition, whose problem the page says", async () => {
  const { find, set } = await mount(Definition, props({ file: file("invalid", "board.name : un texte non vide est attendu") }));
  assert.equal(find("[data-test=board-file-problem]")!.textContent!.trim(), "board.name : un texte non vide est attendu");
  await set({ file: file("same", "decisions : se déclare dans un type de carte") });
  assert.equal(find("[data-test=board-file-problem]"), null);
  assert.match(find(".board-definition__file")!.textContent!, /ne se lit plus/);
});

test("the draft is saved once edited", async () => {
  const { find, set, emitted } = await mount(Definition, props());
  assert.equal((find("[data-test=board-save]") as HTMLButtonElement).disabled, true);
  await set({ dirty: true });
  find("[data-test=board-editor]")!.closest("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.save, [[]]);
});

// A board's grammar is the Board brick's: the module docstring of core/domain/debussy/board/model.py, an indented example after "is this
// module's:". The hint sums it up in French, a table per entry (its line and the indented lines under it); the tests below hold it to that
// reference, table by table, key by key.
const doc = readFileSync(new URL("../../../../../../domain/debussy/board/model.py", import.meta.url), "utf8").split('"""')[1]!;
const block = doc.split("is this module's:")[1]!.split(/\n(?=\S)/)[0]!;
const grammar = new Map<string, Set<string>>();
let table = "";
for (const line of block.split("\n")) {
  const head = /^ {4}(\[\[?[\w.]+\]\]?)/.exec(line)?.[1];
  const key = /^ {4}(\w+) =/.exec(line)?.[1];
  if (head) grammar.set((table = head), grammar.get(head) ?? new Set());
  else if (key) grammar.get(table)!.add(key);
}
const conditions = [...doc.matchAll(/`\{ (\w+) = "<\w+>" \}`/g)].map((m) => m[1]!);
const laneConditions = [...new Set([...block.matchAll(/\{ (cards|lanes) = /g)].map((m) => m[1]!))]; // a lane's only (ADR 0024, D3)

async function hint() {
  const entries = new Map<string, string>();
  let at = "";
  for (const line of (await mount(Definition, props())).find(".board-grammar pre")!.textContent!.split("\n")) {
    if (line.startsWith("[")) entries.set((at = line.split(" ")[0]!), line);
    else if (at && line.startsWith(" ")) entries.set(at, `${entries.get(at)!}\n${line}`);
    else at = "";
  }
  return entries;
}

test("the reference is read: its tables, their keys, the forms of a condition", () => {
  assert.ok(grammar.size >= 9, [...grammar.keys()].join(" "));
  assert.deepEqual([...grammar.get("[[states]]")!], ["id", "label", "from", "when", "end", "fold"]);
  assert.deepEqual([...grammar.get("[[lanes.states]]")!], ["id", "from", "when"]); // the cards' one step higher: no fold
  assert.deepEqual([...grammar.get("[[lanes.types]]")!], ["id", "branch", "wake", "orchestrator"]);
  assert.deepEqual(conditions, ["artifact", "decision"]);
  assert.deepEqual(laneConditions, ["cards", "lanes"]);
});

test("the hint gives every table of the grammar, with its keys, and no other", async () => {
  const entries = await hint();
  for (const [table, keys] of grammar) {
    assert.ok(entries.has(table), `${table} is missing`);
    for (const key of keys) assert.match(entries.get(table)!, new RegExp(`\\b${key}\\b`), `${table}: ${key}`);
  }
  assert.deepEqual([...entries.keys()].filter((t) => !grammar.has(t)), []);
});

test("the hint gives both forms of a condition", async () => {
  const states = (await hint()).get("[[states]]")!;
  for (const c of conditions) assert.ok(states.includes(`{ ${c} =`), c);
});

test("the hint gives a lane's states the cards' two conditions and their own two, and a card's states only the cards'", async () => {
  const entries = await hint();
  for (const c of [...conditions, ...laneConditions]) assert.ok(entries.get("[[lanes.states]]")!.includes(`{ ${c} =`), c);
  for (const c of laneConditions) assert.ok(!entries.get("[[states]]")!.includes(`{ ${c} =`), `${c} is a lane's alone`);
});

test("the hint says what a lane state and a lane type take that a card's do not, and what they do not", async () => {
  const entries = await hint();
  const states = entries.get("[[lanes.states]]")!;
  for (const key of ["label", "start", "end"]) assert.match(states, new RegExp(`\\b${key}\\b`), `[[lanes.states]]: ${key}`);
  assert.match(states, /pas de fold/); // the console folds cards, never lanes: the key is refused
  const types = entries.get("[[lanes.types]]")!;
  for (const key of ["label", "branch", "wake", "orchestrator", "states", "from"]) assert.match(types, new RegExp(`\\b${key}\\b`), `[[lanes.types]]: ${key}`);
  for (const table of ["artifacts", "decisions", "journal"]) assert.ok(types.includes(`[[lanes.types.${table}]]`), table); // as a card type's
});
