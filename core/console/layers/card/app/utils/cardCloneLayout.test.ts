import { test } from "node:test";
import assert from "node:assert/strict";
import { cloneLayout, cloneOrder } from "./cardCloneLayout.ts";
import type { CloneBranch, CloneTree } from "./cardClone.ts";

const branch = (name: string, extra: Partial<CloneBranch> = {}): CloneBranch => ({ name, side: "rest", stays: "", current: false, commit: "abc1234", subject: "x", committed_at: "", ahead: 1, behind: 1, upstream: `origin/${name}`, gone: false, unpushed: 0, worktree: "", state: null, card: 0, card_title: "", pull_url: "", sessions: [], own: true, armable: null, ...extra });
const work = (name: string, extra: Partial<CloneBranch> = {}) => branch(name, { side: "work", worktree: `/w/${name}`, ...extra });
const tree = (branches: CloneBranch[], others: CloneBranch[] = []): CloneTree => ({ board: "b", state: "read", trunk: "next", head: "25b9a7d", branches, others, detached: [], at_work: branches.filter((b) => b.side === "work").length, at_rest: branches.filter((b) => b.side === "rest").length, root: null }) as unknown as CloneTree;
const lane = (l: ReturnType<typeof cloneLayout>, name: string) => l.lanes.find((x) => x.branch.name === name)!;

test("the trunk's head is the highest point and the forks go down with the commits the branch is behind", () => {
  const l = cloneLayout(tree([work("a", { behind: 2 }), work("b", { behind: 7 }), branch("c", { behind: 30 })]), false, 1000);
  const forks = ["a", "b", "c"].map((n) => lane(l, n).fy);
  assert.ok(l.headY < Math.min(...l.lanes.map((x) => x.y)) || l.headY <= forks[0]!);
  assert.ok(forks[0]! > l.headY && forks[1]! > forks[0]! && forks[2]! > forks[1]!);
});

test("a branch at work is left of the trunk and one at rest right of it; at the same fork the first of the view is the nearest", () => {
  const l = cloneLayout(tree([work("w1"), work("w2"), branch("r1"), branch("r2")]), false, 1000);
  assert.ok(lane(l, "w1").x < l.tx && lane(l, "w2").x < l.tx);
  assert.ok(lane(l, "r1").x > l.tx && lane(l, "r2").x > l.tx);
  assert.ok(l.tx - lane(l, "w1").x < l.tx - lane(l, "w2").x);
  assert.ok(lane(l, "r1").x - l.tx < lane(l, "r2").x - l.tx);
});

test("a gap longer than the threshold is one elision, a short one keeps its commits", () => {
  const far = cloneLayout(tree([work("a", { behind: 1 }), branch("b", { behind: 1305 })]), false, 1000);
  assert.deepEqual(far.elisions.map((e) => e.n), [1301]);
  const near = cloneLayout(tree([work("a", { behind: 1 }), branch("b", { behind: 3 })]), false, 1000);
  assert.deepEqual(near.elisions, []);
  assert.equal(near.stops.filter((s) => !s.fork).length, 1, "the commit between the forks");
});

test("a branch draws its commits, five at most then « +k », and the unpushed ones are the highest", () => {
  const l = cloneLayout(tree([work("three", { ahead: 3, unpushed: 1 }), work("nine", { ahead: 9, unpushed: 2 })]), false, 1000);
  assert.equal(lane(l, "three").dots.length, 3);
  assert.equal(lane(l, "three").more, 0);
  assert.deepEqual(lane(l, "three").dots.map((d) => d.open), [true, false, false]);
  assert.equal(lane(l, "nine").dots.length, 5);
  assert.equal(lane(l, "nine").more, 4);
  assert.deepEqual(lane(l, "nine").dots.map((d) => d.open), [true, true, false, false, false]);
  const ys = lane(l, "nine").dots.map((d) => d.y);
  assert.deepEqual(ys, [...ys].sort((a, b) => a - b));
});

test("without an upstream every commit is unpushed, and with a deleted one none is", () => {
  const l = cloneLayout(tree([work("never", { ahead: 2, upstream: "" }), work("gone", { ahead: 2, gone: true })]), false, 1000);
  assert.deepEqual(lane(l, "never").dots.map((d) => d.open), [true, true]);
  assert.deepEqual(lane(l, "gone").dots.map((d) => d.open), [false, false]);
});

test("no leaf overlaps the previous one of its side", () => {
  const bs = [...Array.from({ length: 6 }, (_, i) => work(`w${i}`, { behind: 1, ahead: 1 })), ...Array.from({ length: 6 }, (_, i) => branch(`r${i}`, { behind: 1, ahead: 0 }))];
  const l = cloneLayout(tree(bs), false, 1000);
  for (const side of ["work", "rest"] as const) {
    const boxes = l.lanes.filter((x) => x.side === side).sort((a, b) => a.leafTop - b.leafTop);
    boxes.slice(1).forEach((b, i) => assert.ok(b.leafTop >= boxes[i]!.leafTop + boxes[i]!.leafHeight, `${b.branch.name} under ${boxes[i]!.branch.name}`));
  }
});

test("a worktree makes its leaf taller", () => {
  const l = cloneLayout(tree([work("a", { behind: 1 }), branch("b", { behind: 1 })]), false, 1000);
  assert.ok(lane(l, "a").leafHeight > lane(l, "b").leafHeight);
});

test("a card makes its leaf taller, and no leaf overlaps with it", () => {
  const l = cloneLayout(tree([work("a", { behind: 1, card: 7 }), work("c", { behind: 1 }), branch("b", { behind: 1 })]), false, 1000);
  assert.ok(lane(l, "a").leafHeight > lane(l, "c").leafHeight);
  assert.ok(lane(l, "c").leafTop >= lane(l, "a").leafTop + lane(l, "a").leafHeight);
});

test("narrow keeps the same topology and fits 375 px", () => {
  const bs = [work("a", { behind: 2, ahead: 3 }), work("b", { behind: 2 }), branch("c", { behind: 9 }), branch("d", { behind: 9, ahead: 7 }), branch("e", { behind: 40 })];
  const wide = cloneLayout(tree(bs), false, 1000), narrow = cloneLayout(tree(bs), true, 375);
  assert.deepEqual(narrow.lanes.map((x) => [x.branch.name, x.side]), wide.lanes.map((x) => [x.branch.name, x.side]));
  assert.deepEqual(narrow.lanes.map((x) => x.dots.length), wide.lanes.map((x) => x.dots.length));
  assert.ok(narrow.width <= 375, `${narrow.width}`);
  assert.ok(narrow.height > narrow.width, "the tree stays vertical");
});

test("the others stand at the foot of their side, below everything of it", () => {
  const l = cloneLayout(tree([work("a"), branch("b")], [branch("o1"), work("o2"), branch("o3")]), false, 1000);
  assert.equal(l.foot.rest?.n, 2);
  assert.equal(l.foot.work?.n, 1);
  assert.ok(l.foot.rest!.leafTop >= lane(l, "b").leafTop + lane(l, "b").leafHeight);
  assert.ok(l.foot.work!.leafTop >= lane(l, "a").leafTop + lane(l, "a").leafHeight);
  assert.equal(cloneLayout(tree([work("a")]), false, 1000).foot.rest, null, "a side with none has no foot");
});

test("a realistic clone, fifteen branches and one far behind, has a bounded height", () => {
  const bs = Array.from({ length: 14 }, (_, i) => (i < 4 ? work : branch)(`b${i}`, { behind: i * 3, ahead: (i % 7) + 1 }));
  bs.push(branch("legacy", { behind: 1305, ahead: 412 }));
  const l = cloneLayout(tree(bs, Array.from({ length: 200 }, (_, i) => branch(`o${i}`))), false, 1000);
  assert.ok(l.height < 2400, `${l.height}`);
  assert.equal(l.elisions.length > 0, true);
});

test("the order the keys walk is the order the branches are drawn, the head's first", () => {
  const bs = [work("a", { behind: 7 }), branch("b", { behind: 0 }), work("c", { behind: 7 }), branch("d", { behind: 2 })];
  const drawn = cloneLayout(tree(bs), false, 1000).lanes.map((l) => l.branch.name);
  assert.deepEqual(cloneOrder(bs).map((b) => b.name), drawn);
  assert.deepEqual(drawn, ["b", "d", "a", "c"], "by fork, then the view's order");
});
