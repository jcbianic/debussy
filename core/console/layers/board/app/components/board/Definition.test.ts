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

// A board's grammar is the Board brick's: the module docstring of core/domain/debussy/board/grammar.py, an indented example after "is this
// module's:". The hint sums it up in French, a table per entry (its line and the indented lines under it); the tests below hold it to that
// reference, table by table, key by key.
const doc = readFileSync(new URL("../../../../../../domain/debussy/board/grammar.py", import.meta.url), "utf8").split('"""')[1]!;
const grammar = new Map<string, Set<string>>();
let table = "";
for (const line of doc.split("is this module's:")[1]!.split(/\n(?=\S)/)[0]!.split("\n")) {
  const head = /^ {4}(\[\[?[\w.]+\]\]?)/.exec(line)?.[1];
  const key = /^ {4}(\w+) =/.exec(line)?.[1];
  if (head) grammar.set((table = head), grammar.get(head) ?? new Set());
  else if (key) grammar.get(table)!.add(key);
}
const conditions = [...doc.matchAll(/`\{ (\w+) = "<\w+>" \}`/g)].map((m) => m[1]!);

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
  assert.deepEqual([...grammar.get("[[states]]")!], ["id", "label", "start", "from", "when", "demandable", "end", "fold", "sort", "steward", "steward_after", "steward_relieve_after"]);
  assert.deepEqual(conditions, ["artifact", "decision"]);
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

test("the file is shown by its folder: the board's id, which names the file, is not read", async () => {
  const { find } = await mount(Definition, props());
  const code = find(".board-definition__file code")!;
  assert.equal(code.textContent, "/i/boards/");
  assert.equal(code.getAttribute("title"), "/i/boards/b.toml");
});

test("a line asked for at the mounting is selected in the editor: a link from the view lands on it", async () => {
  const { find, unmount } = await mount(Definition, props({ modelValue: "[board]\nname = \"B\"\n[[states]]", cursor: { line: 2, at: 1 } }));
  const box = find("[data-test=board-editor]") as HTMLTextAreaElement;
  assert.deepEqual([box.selectionStart, box.selectionEnd], [8, 18]);
  unmount();
});
