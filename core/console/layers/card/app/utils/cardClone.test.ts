import { test } from "node:test";
import assert from "node:assert/strict";
import { CLONE_COMMANDS, cloneActs, cloneCounts, cloneOffAction, cloneMatches, cloneMove, cloneWorktree, cloneFetch, cloneNotice, cloneShown, type CloneBranch, type CloneTree } from "./cardClone.ts";
import { tongueOf } from "../../../../test/i18n.ts";

const FR = tongueOf("fr");
const NOW = Date.parse("2026-12-01T12:00:00Z");
const branch = (name: string, worktree = ""): CloneBranch => ({ name, side: worktree ? "work" : "rest", stays: "", current: false, commit: "abc1234", subject: "x", committed_at: "", ahead: 0, behind: 0, upstream: "", gone: false, unpushed: 0, worktree, state: null, card: 0, card_title: "", pull_url: "", sessions: [], own: true, armable: null });
const tree = (state: CloneTree["state"], extra: Partial<CloneTree> = {}) => ({ board: "b", state, branches: [], others: [], detached: [], off: [], spent: [], pulls_why: "", at_work: 0, at_spent: 0, at_rest: 0, ...extra }) as CloneTree;

test("a state with nothing to draw has its notice, and a read one has none", () => {
  assert.match(cloneNotice("absent", FR)!, /pas de dépôt/);
  assert.match(cloneNotice("missing", FR)!, /introuvable/);
  assert.match(cloneNotice("mute", FR)!, /Git n'a pas répondu/);
  assert.equal(cloneNotice("read", FR), null);
});

test("the last fetch is dated, and warns after a day or when there never was one", () => {
  assert.deepEqual(cloneFetch("2026-12-01T10:00:00Z", NOW, FR), { text: "il y a 2 h", stale: false });
  assert.equal(cloneFetch("2026-11-30T12:00:00Z", NOW, FR).stale, false, "a day exactly is not yet stale");
  assert.deepEqual(cloneFetch("2026-11-28T12:00:00Z", NOW, FR), { text: "il y a 3 j", stale: true });
  assert.deepEqual(cloneFetch("", NOW, FR), { text: "jamais", stale: true });
});

test("the counts are the brick's: every branch drawn or not, the worktrees open on them and the detached ones", () => {
  const counts = cloneCounts(tree("read", { branches: [branch("a", "/w/a"), branch("b")], others: [branch("c", "/w/c"), branch("d")], detached: [{ path: "/w/x", commit: "1" }], at_work: 2, at_rest: 15 }));
  assert.deepEqual(counts, { branches: 17, worktrees: 3, work: 2, off: 0, spent: 0, rest: 15 });
});

test("554:C1 the spent worktrees are counted apart and are part of the branches and of the worktrees open", () => {
  const counts = cloneCounts(tree("read", { spent: [branch("s", "/w/s"), branch("t", "/w/t")], at_work: 6, at_spent: 330, at_rest: 12 }));
  assert.deepEqual(counts, { branches: 348, worktrees: 2, work: 6, off: 0, spent: 330, rest: 12 });
});

test("472:C1 the counts are a partition: at work, off circuit and at rest add up to the branches, and the off ones' worktrees are open", () => {
  const counts = cloneCounts(tree("read", { branches: [branch("a", "/w/a")], off: [branch("o", "/w/o"), branch("p", "/w/p")], at_work: 290, at_rest: 82 }));
  assert.deepEqual(counts, { branches: 374, worktrees: 3, work: 290, off: 2, spent: 0, rest: 82 });
});

test("the action of an off-circuit branch: arm it, its pull request is held, it is refused, GitHub did not answer, or no pull request", () => {
  const pull = (extra = {}) => ({ ref: "o/n#7", number: 7, title: "t", refusal: "", why: "", card: null, ...extra }) as CloneBranch["armable"];
  assert.equal(cloneOffAction(branch("a", "/w"), ""), "none");
  assert.equal(cloneOffAction(branch("a", "/w"), "gh: offline"), "unknown", "no pull request and no answer: neither a button nor the gesture");
  assert.equal(cloneOffAction({ ...branch("a", "/w"), armable: pull() }, ""), "arm");
  assert.equal(cloneOffAction({ ...branch("a", "/w"), armable: pull({ refusal: "HELD", card: 9 }) }, ""), "held");
  assert.equal(cloneOffAction({ ...branch("a", "/w"), armable: pull({ refusal: "FORK" }) }, ""), "refused");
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
  const w = (extra: Partial<Parameters<typeof cloneWorktree>[0]> = {}) => cloneWorktree({ path: "/w", answered: true, missing: false, modified: 0, conflict: false, operation: "", ...extra }, FR);
  assert.deepEqual(w(), { glyph: "✓", text: "propre", tone: "ok" });
  assert.deepEqual(w({ modified: 4 }), { glyph: "●", text: "4 fichiers modifiés", tone: "warn" });
  assert.equal(w({ modified: 4, operation: "rebase" }).text, "rebase en cours");
  assert.equal(w({ operation: "merge" }).glyph, "⚠");
  assert.equal(w({ conflict: true, operation: "rebase" }).text, "conflit");
  assert.equal(w({ answered: false }).glyph, "?");
  assert.equal(w({ missing: true, answered: false }).glyph, "⊘", "a folder that is gone is not git being mute");
});

test("the page's commands take f to filter and y to copy the path, and neither / nor c, which the console keeps", () => {
  const keys = (id: string) => CLONE_COMMANDS.list.find((c) => c.id === id)?.keys;
  assert.deepEqual(keys("card.clone.filter"), ["f"]);
  assert.deepEqual(keys("card.clone.copy"), ["y"]);
  assert.deepEqual([keys("card.clone.next"), keys("card.clone.previous")], [["j", "arrowdown"], ["k", "arrowup"]]);
  assert.deepEqual([keys("card.clone.first"), keys("card.clone.last"), keys("card.clone.close")], [["home"], ["end"], ["escape"]]);
  const all = CLONE_COMMANDS.list.flatMap((c) => c.keys ?? []);
  assert.deepEqual(all.filter((k) => k === "/" || k === "c"), []);
  assert.equal(new Set(all).size, all.length, "one command per key on a page");
});

test("a command is given an act only when it has something to do", () => {
  const go = () => {};
  const none = cloneActs({});
  assert.deepEqual(Object.values(none).filter(Boolean), []);
  const acts = cloneActs({ move: go, copy: go, filter: go });
  assert.ok(acts["card.clone.next"] && acts["card.clone.previous"] && acts["card.clone.first"] && acts["card.clone.last"]);
  assert.ok(acts["card.clone.copy"] && acts["card.clone.filter"]);
  assert.equal(acts["card.clone.close"], undefined, "no panel open: Échap is left to the page");
  assert.ok(cloneActs({ close: go })["card.clone.close"]);
});

test("the filter reads a branch's name, its worktree's path, its card and its sessions' agents", () => {
  const b = { ...branch("feat-x", "/w/card-9-x"), card: 9, card_title: "Le volet", sessions: [{ id: "s1", name: "vivaldi.2", label: "", owner_name: "Vivaldi", role: "developer", status: "running" }] } as unknown as CloneBranch;
  for (const q of ["feat", "CARD-9", "volet", "#9", "vivaldi"]) assert.equal(cloneMatches(b, q), true, q);
  assert.equal(cloneMatches(b, "zzz"), false);
  assert.equal(cloneMatches(b, "  "), true, "an empty filter keeps everything");
  assert.equal(cloneMatches(branch("rest-y"), "card"), false, "a branch with no card nor worktree has only its name");
});

test("the selection moves a step, to the ends, and stays inside the list; with none yet, the first is chosen", () => {
  const names = ["a", "b", "c"];
  assert.equal(cloneMove(names, "", 1), "a");
  assert.equal(cloneMove(names, "", -1), "a");
  assert.equal(cloneMove(names, "a", 1), "b");
  assert.equal(cloneMove(names, "c", 1), "c", "no wrapping at the end");
  assert.equal(cloneMove(names, "a", -1), "a");
  assert.equal(cloneMove(names, "b", "first"), "a");
  assert.equal(cloneMove(names, "b", "last"), "c");
  assert.equal(cloneMove(names, "gone", 1), "a", "a branch that left the list counts as none");
  assert.equal(cloneMove([], "a", 1), "", "nothing to choose");
});
