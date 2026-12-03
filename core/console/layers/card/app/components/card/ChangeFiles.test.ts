import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { cardDiffContents, type CardDiffBy } from "../../utils/cardDiffContents.ts";
import type { CardChange, CardDiffSource, CardReviewComment } from "../../utils/cards.ts";

import ChangeFiles from "./ChangeFiles.vue";

const file = (path: string, nature: CardChange["nature"], more: Partial<CardChange> = {}): CardChange => ({ path, nature, kind: "edit", added: 3, removed: 1, rows: [], truncated: false, comments: [], repository: "app", pull: 0, ...more });
const SENT = { line: 1, side: "new", text: "x", at: "", actor: "d", actor_name: "D", anchor: "", outdated: false } as CardChange["comments"][number];
const FILES = [
  file("core/console/A.vue", "source", { kind: "write", comments: [SENT, { ...SENT, outdated: true }] }), file("core/console/A.test.ts", "test"),
  file("core/cli/b.py", "source"), file("core/console/pnpm-lock.yaml", "generated"),
];
const props = (by: CardDiffBy = "module", queue: CardReviewComment[] = [], seen: (c: CardChange) => boolean = () => false) => ({
  groups: cardDiffContents(FILES, [{ repository: "app" } as CardDiffSource], { by, filter: "", toggled: new Set(), queue, seen }).sections[0]!.groups, by, selected: FILES[0]!,
});

test("a head per group with its lines, the files below it, and the generated one reduced to its head", async () => {
  const { findAll } = await mount(ChangeFiles, props());
  const groups = findAll("[data-test=card-group]");
  assert.deepEqual(groups.map((g) => g.querySelector("b")!.textContent), ["cli", "console", "Généré"]);
  assert.match(groups[1]!.querySelector("[data-test=card-group-head]")!.textContent!, /console.*\+6.*−2/);
  assert.equal(groups[1]!.querySelectorAll("[data-test=card-change]").length, 2);
  assert.equal(groups[2]!.querySelectorAll("[data-test=card-change]").length, 0);
  assert.equal(groups[2]!.querySelector("[data-test=card-group-head]")!.getAttribute("aria-expanded"), "false");
});

test("a click on a head asks to fold its group, by its key", async () => {
  const { find, emitted } = await mount(ChangeFiles, props());
  (find("[data-test=card-group-head]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.act, [[{ fold: "module:app:0:cli" }]]);
});

test("a row: created or modified, the folder, the name, the comments sent (not outdated) and queued, the lines; a click chooses it", async () => {
  const queue: CardReviewComment[] = [{ path: "core/console/A.vue", line: 1, side: "new", text: "q" }];
  const { findAll, emitted } = await mount(ChangeFiles, props("module", queue));
  const rows = findAll("[data-test=card-change]");
  assert.equal(rows[1]!.getAttribute("aria-current"), "true");
  assert.equal(rows[1]!.querySelector("[data-test=card-change-kind]")!.getAttribute("data-kind"), "write");
  assert.equal(rows[0]!.querySelector("[data-test=card-change-kind]")!.getAttribute("data-kind"), "edit");
  assert.match(rows[1]!.textContent!, /core\/console.*A\.vue.*1.*1.*\+3.*−1/);
  assert.equal(rows[1]!.querySelector("[data-test=card-change-sent]")!.textContent, "1");
  assert.equal(rows[1]!.querySelector("[data-test=card-change-pending]")!.textContent, "1");
  assert.equal(rows[0]!.querySelector("[data-test=card-change-sent]"), null);
  (rows[0] as HTMLButtonElement).click();
  assert.deepEqual(emitted.select, [["core/cli/b.py"]]);
});

test("grouped by folder, the row leaves the folder out: the head says it", async () => {
  const { findAll } = await mount(ChangeFiles, props("folder"));
  assert.equal(findAll("[data-test=card-change-parent]").length, 0);
  assert.equal(findAll("[data-test=card-group-head] b")[0]!.textContent, "core/cli");
});

test("a mark per row says whether the file is seen and asks to turn it over without choosing the file", async () => {
  const { findAll, emitted } = await mount(ChangeFiles, props("module", [], (c) => c.path === "core/console/A.vue"));
  const marks = findAll("[data-test=card-change-seen]") as HTMLButtonElement[];
  assert.deepEqual(marks.map((m) => m.getAttribute("aria-checked")), ["false", "true", "false"], "cli/b.py, console/A.vue, console/A.test.ts");
  assert.equal(marks[0]!.getAttribute("role"), "checkbox");
  marks[0]!.click();
  marks[1]!.click();
  assert.deepEqual(emitted.act, [[{ seen: "core/cli/b.py", on: true }], [{ seen: "core/console/A.vue", on: false }]]);
  assert.equal(emitted.select, undefined, "no file chosen");
});

test("each group says the files seen over its total, marked done when all are", async () => {
  const { findAll } = await mount(ChangeFiles, props("module", [], (c) => c.path.startsWith("core/cli") || c.path === "core/console/A.vue"));
  const groups = findAll("[data-test=card-group]");
  const progress = groups.map((g) => g.querySelector("[data-test=card-group-seen]")?.textContent?.trim());
  assert.deepEqual(progress, ["1/1", "1/2", "0/1"]);
  assert.deepEqual(groups.map((g) => g.querySelector("[data-test=card-group-seen]")!.hasAttribute("data-done")), [true, false, false]);
});

test("a file seen is drawn as read", async () => {
  const { findAll } = await mount(ChangeFiles, props("module", [], (c) => c.path === "core/cli/b.py"));
  assert.deepEqual(findAll("[data-test=card-change]").map((r) => r.closest("li")!.hasAttribute("data-seen")), [true, false, false]);
});
