import { test } from "node:test";
import assert from "node:assert/strict";
import { cloneCounts, cloneWorktree, cloneFetch, cloneNotice, cloneShown, type CloneBranch, type CloneTree } from "./cardClone.ts";
import { tongueOf } from "../../../../test/i18n.ts";

const FR = tongueOf("fr");
const NOW = Date.parse("2026-12-01T12:00:00Z");
const branch = (name: string, worktree = ""): CloneBranch => ({ name, side: worktree ? "work" : "rest", current: false, commit: "abc1234", subject: "x", committed_at: "", ahead: 0, behind: 0, upstream: "", gone: false, unpushed: 0, worktree, state: null });
const tree = (state: CloneTree["state"], extra: Partial<CloneTree> = {}) => ({ board: "b", state, branches: [], others: [], detached: [], at_work: 0, at_rest: 0, ...extra }) as CloneTree;

test("a state with nothing to draw has its notice, and a read one has none", () => {
  assert.equal(cloneNotice("absent"), "card.clone.absent");
  assert.equal(cloneNotice("missing"), "card.clone.missing");
  assert.equal(cloneNotice("mute"), "card.clone.mute");
  assert.equal(cloneNotice("read"), null);
});

test("the last fetch is dated, and warns after a day or when there never was one", () => {
  assert.deepEqual(cloneFetch("2026-12-01T10:00:00Z", NOW, FR), { text: "il y a 2 h", stale: false });
  assert.equal(cloneFetch("2026-11-30T12:00:00Z", NOW, FR).stale, false, "a day exactly is not yet stale");
  assert.deepEqual(cloneFetch("2026-11-28T12:00:00Z", NOW, FR), { text: "il y a 3 j", stale: true });
  assert.deepEqual(cloneFetch("", NOW, FR), { text: "jamais", stale: true });
});

test("the counts are the brick's: every branch drawn or not, the worktrees open on them and the detached ones", () => {
  const counts = cloneCounts(tree("read", { branches: [branch("a", "/w/a"), branch("b")], others: [branch("c", "/w/c"), branch("d")], detached: [{ path: "/w/x", commit: "1" }], at_work: 2, at_rest: 15 }));
  assert.deepEqual(counts, { branches: 17, worktrees: 3, work: 2, rest: 15 });
});

test("a mute reading shows the last good one, stale; any other shows itself", () => {
  const good = tree("read", { at_work: 1 });
  const mute = tree("mute");
  assert.deepEqual(cloneShown(mute, good), { tree: good, stale: true });
  assert.deepEqual(cloneShown(mute, undefined), { tree: mute, stale: false });
  assert.deepEqual(cloneShown(good, tree("read")), { tree: good, stale: false });
  assert.deepEqual(cloneShown(tree("missing"), good), { tree: tree("missing"), stale: false }, "a clone that is gone is not drawn from memory");
  assert.deepEqual(cloneShown(undefined, undefined), { tree: undefined, stale: false });
});

test("a worktree is said by one glyph, the gravest thing it says first", () => {
  const w = (extra: Partial<Parameters<typeof cloneWorktree>[0]> = {}) => cloneWorktree({ path: "/w", answered: true, missing: false, modified: 0, conflict: false, operation: "", ...extra });
  assert.deepEqual(w(), { glyph: "✓", key: "card.clone.worktree.clean", n: 0, tone: "ok" });
  assert.deepEqual(w({ modified: 4 }), { glyph: "●", key: "card.clone.worktree.modified", n: 4, tone: "warn" });
  assert.equal(w({ modified: 4, operation: "rebase" }).key, "card.clone.worktree.rebase");
  assert.equal(w({ operation: "merge" }).glyph, "⚠");
  assert.equal(w({ conflict: true, operation: "rebase" }).key, "card.clone.worktree.conflict");
  assert.equal(w({ answered: false }).glyph, "?");
  assert.equal(w({ missing: true, answered: false }).glyph, "⊘", "a folder that is gone is not git being mute");
});
