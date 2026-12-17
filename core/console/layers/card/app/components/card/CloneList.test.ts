import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { CloneBranch } from "../../utils/cardClone.ts";
import CloneList from "./CloneList.vue";

const branch = (name: string, extra: Partial<CloneBranch> = {}): CloneBranch => ({ name, side: "rest", stays: "", current: false, commit: "abc1234", subject: "Corrige le tronc", committed_at: "2026-11-30T10:00:00Z", ahead: 1, behind: 2, upstream: `origin/${name}`, gone: false, unpushed: 0, worktree: "", state: null, card: 0, card_title: "", pull_url: "", sessions: [], own: true, armable: null, ...extra });

test("each branch is a row with its distance to the trunk, its upstream and its last commit, in the brick's order", async () => {
  const { findAll } = await mount(CloneList, { label: "Branches", now: Date.parse("2026-12-01T12:00:00Z"), branches: [branch("zeta", { side: "work", ahead: 3, behind: 0 }), branch("alpha")] });
  const rows = findAll("[data-test=clone-branch]");
  assert.deepEqual(rows.map((r) => r.querySelector("code")!.textContent), ["zeta", "alpha"]);
  assert.deepEqual(rows.map((r) => r.getAttribute("data-side")), ["work", "rest"]);
  assert.equal(rows[0]!.querySelector("[data-test=clone-ahead]")!.textContent, "↑3");
  assert.equal(rows[1]!.querySelector("[data-test=clone-behind]")!.textContent, "↓2");
  assert.equal(rows[1]!.querySelector("[data-test=clone-upstream]")!.textContent!.trim(), "origin/alpha");
  assert.match(rows[1]!.textContent!, /abc1234\s*Corrige le tronc/);
});

test("the upstream says when it is gone, when there is none and how many commits are not pushed", async () => {
  const { findAll } = await mount(CloneList, { label: "Branches", now: Date.parse("2026-12-01T12:00:00Z"), branches: [branch("a", { gone: true, upstream: "origin/a" }), branch("b", { upstream: "" }), branch("c", { unpushed: 2 })] });
  const [a, b, c] = findAll("[data-test=clone-upstream]").map((u) => u.textContent!.replace(/\s+/g, " ").trim());
  assert.equal(a, "amont supprimé");
  assert.equal(b, "sans amont");
  assert.match(c!, /^⇡2\s*origin\/c$/, "the gap between them is the CSS's");
});

test("a worktree shows its path and the state read of it; a branch without one shows none; the root's branch is marked", async () => {
  const state = { path: "/w/a", answered: true, missing: false, modified: 3, conflict: false, operation: "" as const };
  const { findAll } = await mount(CloneList, { label: "Branches", now: Date.parse("2026-12-01T12:00:00Z"), branches: [branch("a", { side: "work", worktree: "/w/a", state, current: true }), branch("b")] });
  const [a, b] = findAll("[data-test=clone-branch]");
  assert.match(a!.querySelector("[data-test=clone-worktree]")!.textContent!, /●.*a/s);
  assert.equal(a!.querySelector(".clone-row__state")!.getAttribute("title"), "3 fichiers modifiés");
  assert.ok(a!.querySelector("[data-test=clone-current]"));
  assert.equal(b!.querySelector("[data-test=clone-worktree]")!.textContent!.trim(), "");
  assert.equal(b!.querySelector("[data-test=clone-current]"), null);
});
