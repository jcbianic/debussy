import { test } from "node:test";
import assert from "node:assert/strict";
import { cardDiffContents, CARD_DIFF_BY, type CardDiffView } from "./cardDiffContents.ts";
import type { CardChange, CardDiffSource, CardReviewComment } from "./cards.ts";

const file = (path: string, nature: CardChange["nature"], more: Partial<CardChange> = {}): CardChange => ({
  path, nature, kind: "edit", added: 1, removed: 1, rows: [], truncated: false, comments: [], repository: "app", pull: 0, ...more,
});
const REFERENCE = [
  file("core/console/A.test.ts", "test"), file("core/console/A.vue", "source"), file("core/cli/b.py", "source"),
  file("core/domain/tests/test_c.py", "test"), file("core/domain/c.py", "source"), file("docs/adr/x.md", "docs"),
  file("AGENTS.md", "docs"), file("core/console/pnpm-lock.yaml", "generated", { added: 10, removed: 4 }),
];
const SOURCE = { repository: "app" } as CardDiffSource;
const view = (more: Partial<CardDiffView> = {}): CardDiffView => ({ by: "module", filter: "", toggled: new Set(), queue: [], seen: () => false, ...more });
const groups = (files: CardChange[], more: Partial<CardDiffView> = {}) => cardDiffContents(files, [SOURCE], view(more)).sections[0]!.groups;
const names = (files: CardChange[], more: Partial<CardDiffView> = {}) => groups(files, more).map((g) => g.label ?? g.name);

test("the selector offers module first, then nature and folder", () => {
  assert.deepEqual([...CARD_DIFF_BY], ["module", "nature", "folder"]);
});

test("by module: the reference branch gives cli, console, domain, docs, racine, then the generated, folded; sources before tests", () => {
  const g = groups(REFERENCE);
  assert.deepEqual(g.map((x) => x.label ?? x.name), ["cli", "console", "domain", "docs", "card.changes.root", "card.changes.generated"]);
  assert.deepEqual(g.map((x) => x.kind), ["module", "module", "module", "module", "root", "generated"]);
  assert.deepEqual(g.map((x) => x.folded), [false, false, false, false, false, true]);
  assert.deepEqual(g[1]!.entries.map((e) => e.change.path), ["core/console/A.vue", "core/console/A.test.ts"]);
  assert.deepEqual(g[2]!.entries.map((e) => e.change.path), ["core/domain/c.py", "core/domain/tests/test_c.py"]);
  assert.deepEqual([g[1]!.added, g[1]!.removed, g[5]!.added, g[5]!.removed], [2, 2, 10, 4]);
  assert.equal(g[1]!.entries[0]!.parent, "core/console");
});

test("the common prefix is read on the code only: a doc at the root does not flatten the modules", () => {
  assert.deepEqual(names([file("core/console/a.vue", "source"), file("core/cli/b.py", "source"), file("AGENTS.md", "docs")]), ["cli", "console", "card.changes.root"]);
});

test("one folder gives one group, and sub-folders of a folder one group each, with no code a first segment each", () => {
  assert.deepEqual(names([file("a/b/x.py", "source"), file("a/b/y.py", "source")]), ["b"]);
  assert.deepEqual(names([file("a/b/x/1.py", "source"), file("a/b/y/2.py", "source")]), ["x", "y"]);
  assert.deepEqual(names([file("docs/a.md", "docs"), file("api/b.json", "config"), file("c.md", "docs")]), ["api", "docs", "card.changes.root"]);
  assert.deepEqual(names([file("x.py", "source")]), ["card.changes.root"]);
});

test("by nature: source, tests, config, docs, generated, the empty ones left out; by module then path inside", () => {
  const g = groups(REFERENCE, { by: "nature" });
  assert.deepEqual(g.map((x) => x.label), ["card.changes.nature.source", "card.changes.nature.test", "card.changes.nature.docs", "card.changes.generated"]);
  assert.deepEqual(g[0]!.entries.map((e) => e.change.path), ["core/cli/b.py", "core/console/A.vue", "core/domain/c.py"]);
  assert.equal(g[3]!.folded, true);
});

test("by folder: one group per exact folder by path, files by name, then the generated", () => {
  const g = groups(REFERENCE, { by: "folder" });
  assert.deepEqual(g.map((x) => x.name), ["core/cli", "core/console", "core/domain", "core/domain/tests", "docs/adr", "/", ""]);
  assert.equal(g[1]!.entries[0]!.change.path, "core/console/A.test.ts");
  assert.equal(g.at(-1)!.kind, "generated");
});

test("the generated is folded in the three modes, and a toggle unfolds it, or folds another group", () => {
  for (const by of CARD_DIFF_BY) assert.equal(groups(REFERENCE, { by }).at(-1)!.folded, true, by);
  const gen = groups(REFERENCE).at(-1)!;
  assert.equal(groups(REFERENCE, { toggled: new Set([gen.fold]) }).at(-1)!.folded, false);
  const first = groups(REFERENCE)[0]!;
  assert.equal(groups(REFERENCE, { toggled: new Set([first.fold]) })[0]!.folded, true);
  assert.notEqual(groups(REFERENCE, { by: "nature" })[0]!.fold, first.fold);
});

test("the filter reads the path without case, drops the groups it empties and the order skips the folded", () => {
  const c = cardDiffContents(REFERENCE, [SOURCE], view({ filter: "A.VUE" }));
  assert.deepEqual(c.sections[0]!.groups.map((g) => g.name), ["console"]);
  assert.deepEqual(c.order.map((e) => e.change.path), ["core/console/A.vue"]);
  assert.equal(c.every.length, REFERENCE.length, "every keeps what the filter hides");
  assert.equal(cardDiffContents(REFERENCE, [SOURCE], view({ filter: "zzz" })).sections[0]!.groups.length, 0);
});

test("order walks what is shown, group after group, folded ones skipped; every keeps all, in the same order", () => {
  const c = cardDiffContents(REFERENCE, [SOURCE], view());
  assert.deepEqual(c.order.map((e) => e.change.path), ["core/cli/b.py", "core/console/A.vue", "core/console/A.test.ts", "core/domain/c.py", "core/domain/tests/test_c.py", "docs/adr/x.md", "AGENTS.md"]);
  assert.equal(c.every.length, 8);
  assert.equal(c.every.at(-1)!.change.path, "core/console/pnpm-lock.yaml");
});

const repo = (repository: string, more: Partial<CardDiffSource> = {}) => ({ repository, pull: 0, missing: "", missing_from: "", ...more }) as CardDiffSource;
const ids = (c: ReturnType<typeof cardDiffContents>) => c.sections.map((s) => s.source.repository);
const inApi = file("api/x.py", "source", { repository: "api", added: 5, removed: 0 });

test("two sources: a repository with files is kept, one with no file, no pull request and no fault is hidden, and the counts are the same", () => {
  const c = cardDiffContents([file("a.py", "source"), inApi], [repo("app"), repo("api"), repo("web", { missing: "head", missing_from: "default" })], view());
  assert.deepEqual(ids(c), ["app", "api"]);
  assert.deepEqual([c.files, c.added, c.removed], [2, 6, 1]);
  assert.deepEqual(c.order.map((e) => e.change.path), ["a.py", "api/x.py"]);
});

test("two touched repositories: two sections, in the board's order", () => {
  assert.deepEqual(ids(cardDiffContents([inApi, file("a.py", "source")], [repo("app"), repo("api")], view())), ["app", "api"]);
});

test("only the secondary repository touched: its section alone, the default's gone, its files still found by index", () => {
  const c = cardDiffContents([inApi], [repo("app"), repo("api")], view());
  assert.deepEqual(ids(c), ["api"]);
  assert.deepEqual(c.every.map((e) => e.change.path), ["api/x.py"]);
});

test("a pull request with no file keeps its section", () => {
  assert.deepEqual(ids(cardDiffContents([file("a.py", "source")], [repo("app"), repo("api", { pull: 7 })], view())), ["app", "api"]);
});

test("a clone or a base that cannot be read keeps its section, with no file", () => {
  for (const missing of ["clone", "base"] as const) {
    assert.deepEqual(ids(cardDiffContents([file("a.py", "source")], [repo("app"), repo("api", { missing })], view())), ["app", "api"], missing);
  }
});

test("a repository with no head of the card is hidden: it is no fault", () => {
  assert.deepEqual(ids(cardDiffContents([file("a.py", "source")], [repo("app"), repo("api", { missing: "head", missing_from: "default" })], view())), ["app"]);
});

test("a declared head that cannot be found keeps its section: the fault is the card's own", () => {
  const c = cardDiffContents([file("a.py", "source")], [repo("app"), repo("api", { missing: "head", missing_from: "declared" })], view());
  assert.deepEqual(ids(c), ["app", "api"]);
});

test("no repository kept: the first source alone, with what it says", () => {
  const c = cardDiffContents([], [repo("app", { missing: "head", missing_from: "default" }), repo("api", { missing: "head", missing_from: "default" })], view());
  assert.deepEqual(ids(c), ["app"]);
  assert.equal(c.sections[0]!.source.missing, "head");
});

test("a filter that finds only another repository's files leaves this one under its head, with no group", () => {
  const c = cardDiffContents([file("a.py", "source"), inApi], [repo("app"), repo("api")], view({ filter: "api/" }));
  assert.deepEqual(c.sections.map((s) => [s.source.repository, s.groups.length]), [["app", 0], ["api", 1]]);
});

test("a single source with nothing is kept, as a board of one repository", () => {
  assert.deepEqual(ids(cardDiffContents([], [repo("app")], view())), ["app"]);
});

test("an entry counts its sent comments, outdated ones left out, and the queued ones of its path", () => {
  const sent = { line: 1, side: "new", text: "x", at: "", actor: "d", actor_name: "D", anchor: "", outdated: false } as CardChange["comments"][number];
  const f = file("a.py", "source", { comments: [sent, { ...sent, outdated: true }, sent] });
  const queue: CardReviewComment[] = [{ path: "a.py", line: 1, side: "new", text: "q" }, { path: "b.py", line: 1, side: "new", text: "q" }];
  const e = groups([f], { queue })[0]!.entries[0]!;
  assert.equal(e.sent, 2);
  assert.deepEqual(e.queued, [queue[0]]);
});

test("the seen counts: per group, and in all, whatever the filter and the folds", () => {
  const done = new Set(["core/console/A.vue", "core/console/pnpm-lock.yaml", "core/cli/b.py"]);
  const c = cardDiffContents(REFERENCE, [SOURCE], view({ seen: (f) => done.has(f.path), filter: "console" }));
  assert.equal(c.seen, 3, "counted over every file: not filtered, and the folded generated file counts");
  const g = c.sections[0]!.groups;
  assert.deepEqual(g.map((x) => [x.label ?? x.name, x.seen, x.entries.length]), [["console", 1, 2], ["card.changes.generated", 1, 1]]);
  assert.deepEqual(c.every.filter((e) => e.seen).map((e) => e.change.path).sort(), [...done].sort());
});

test("the seen state does not depend on the grouping", () => {
  const done = new Set(["core/console/A.vue", "docs/adr/x.md"]);
  const seen = (by: "module" | "nature" | "folder") => cardDiffContents(REFERENCE, [SOURCE], view({ by, seen: (f) => done.has(f.path) }));
  assert.deepEqual([seen("module").seen, seen("nature").seen, seen("folder").seen], [2, 2, 2]);
  for (const by of CARD_DIFF_BY) assert.equal(seen(by).sections[0]!.groups.reduce((n, x) => n + x.seen, 0), 2);
});

test("a comment queued on the pull 7 is not placed on the file of the default read, nor the other way round (card 319)", () => {
  const queue: CardReviewComment[] = [{ path: "a.py", line: 1, side: "new", text: "sept", pull: 7 }, { path: "a.py", line: 1, side: "new", text: "défaut", pull: 0 }, { path: "a.py", line: 1, side: "new", text: "ancien" }];
  assert.deepEqual(groups([file("a.py", "source")], { queue })[0]!.entries[0]!.queued.map((x) => x.text), ["défaut", "ancien"]);
  assert.deepEqual(groups([file("a.py", "source", { pull: 7 })], { queue })[0]!.entries[0]!.queued.map((x) => x.text), ["sept"]);
});
