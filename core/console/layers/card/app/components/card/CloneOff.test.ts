// The off-circuit group, drawn: a flat list before the tree, a row a branch, the gesture to get it a card (472).
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { CloneBranch } from "../../utils/cardClone.ts";
import CloneOff from "./CloneOff.vue";

const NOW = Date.parse("2026-12-12T12:00:00Z");
const pull = (n: number, extra: Record<string, unknown> = {}) => ({ ref: `o/r#${n}`, number: n, title: "t", url: `https://github.com/o/r/pull/${n}`, refusal: "", why: "", card: null, ...extra }) as CloneBranch["armable"];
const branch = (name: string, extra: Partial<CloneBranch> = {}): CloneBranch => ({ name, side: "work", stays: "", current: false, commit: "abc1234", subject: `Sujet de ${name}`, committed_at: "2026-12-03T10:00:00Z", ahead: 1, behind: 76, upstream: `origin/${name}`, gone: false, unpushed: 0, worktree: `/r/.worktrees/${name}`, state: { path: `/r/.worktrees/${name}`, answered: true, missing: false, modified: 0, conflict: false, operation: "" }, card: 0, card_title: "", pull_url: "", sessions: [], own: true, armable: null, ...extra });
const props = (branches: CloneBranch[], extra: Record<string, unknown> = {}) => ({ branches, total: branches.length, pullsWhy: "", stale: false, now: NOW, rows: {}, ...extra });

test("the group keeps its title and a count; empty, it says that the check was made", async () => {
  const { find, findAll } = await mount(CloneOff, props([]));
  assert.equal(find("[data-test=clone-off-count]")!.textContent!.trim(), "0");
  assert.equal(find("[data-test=clone-off]")!.hasAttribute("data-empty"), true);
  assert.match(find("[data-test=clone-off-empty]")!.textContent!, /Aucune branche hors circuit/);
  assert.equal(findAll("[data-test=clone-off-row]").length, 0);
});

test("472:C4 a row a branch, in the brick's order: its name, subject, ↑n ↓n, worktree and age", async () => {
  const { findAll, find } = await mount(CloneOff, props([branch("zeta", { ahead: 3, behind: 9 }), branch("alpha")]));
  const rows = findAll("[data-test=clone-off-row]");
  assert.deepEqual(rows.map((r) => r.querySelector("code")!.textContent), ["zeta", "alpha"]);
  assert.match(rows[0]!.textContent!, /Sujet de zeta/);
  assert.equal(rows[0]!.querySelector("[data-test=clone-ahead]")!.textContent, "↑3");
  assert.equal(rows[0]!.querySelector("[data-test=clone-behind]")!.textContent, "↓9");
  assert.match(rows[0]!.querySelector("[data-test=clone-worktree]")!.textContent!, /worktrees\/zeta/);
  assert.match(rows[0]!.querySelector("time")!.textContent!, /9\s?j/);
  assert.equal(find("[data-test=clone-off-count]")!.textContent!.trim(), "2");
  assert.equal(find("[data-test=clone-off]")!.hasAttribute("data-empty"), false);
});

test("with a pull request: its pill is a link, and the button has its full accessible name", async () => {
  const { find } = await mount(CloneOff, props([branch("agents", { armable: pull(1199) })]));
  const a = find("[data-test=clone-off-pull]") as HTMLAnchorElement;
  assert.equal(a.textContent!.trim(), "#1199");
  assert.equal(a.getAttribute("href"), "https://github.com/o/r/pull/1199");
  const b = find("[data-test=clone-off-arm]")!;
  assert.equal(b.getAttribute("aria-label"), "En faire une carte : agents, PR #1199");
  assert.match(b.textContent!, /Carte/);
});

test("472:C6 without a pull request there is no button: the chain of gestures, and a copy of the worktree's path", async () => {
  const { find, emitted } = await mount(CloneOff, props([branch("demo", { own: false })]));
  assert.equal(find("[data-test=clone-off-arm]"), null);
  assert.match(find("[data-test=clone-off-gesture]")!.getAttribute("aria-label")!, /Sans PR : pousser et ouvrir une PR brouillon, puis en faire une carte/);
  (find("[data-test=clone-off-copy]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.copy, [["/r/.worktrees/demo"]]);
});

test("when GitHub did not answer there is neither button nor chain, but a note", async () => {
  const { find } = await mount(CloneOff, props([branch("demo")], { pullsWhy: "gh n'a pas répondu" }));
  assert.equal(find("[data-test=clone-off-arm]"), null);
  assert.equal(find("[data-test=clone-off-gesture]"), null);
  assert.match(find("[data-test=clone-off-unknown]")!.textContent!, /PR non lues : gh n'a pas répondu/);
});

test("⇡n only when the upstream is the branch's own (and amber); otherwise ◌ and the upstream it follows", async () => {
  const { findAll } = await mount(CloneOff, props([branch("own", { unpushed: 2, armable: pull(5) }), branch("foreign", { own: false, unpushed: 456, upstream: "origin/next" })]));
  const [own, foreign] = findAll("[data-test=clone-off-row]");
  assert.equal(own!.querySelector("[data-test=clone-off-unpushed]")!.textContent, "⇡2");
  assert.equal(own!.querySelector("[data-test=clone-off-unpushed]")!.getAttribute("data-tone"), "warn");
  assert.equal(foreign!.querySelector("[data-test=clone-off-unpushed]"), null, "a gap measured against next means nothing");
  assert.match(foreign!.querySelector("[data-test=clone-off-foreign]")!.textContent!, /◌\s*origin\/next/);
});

test("a pull request a card already holds: no button, a link to that card", async () => {
  const { find } = await mount(CloneOff, props([branch("dup", { armable: pull(8, { refusal: "HELD", card: 12 }) })]));
  assert.equal(find("[data-test=clone-off-arm]"), null);
  const held = find("[data-test=clone-off-held]")!;
  assert.match(held.textContent!, /PR #8 déjà portée par #12/);
  assert.match(held.querySelector("a")!.getAttribute("href")!, /\/cards\/12$/);
});

test("a read that is old: the button is disabled", async () => {
  const { find } = await mount(CloneOff, props([branch("a", { armable: pull(1) })], { stale: true }));
  assert.equal((find("[data-test=clone-off-arm]") as HTMLButtonElement).disabled, true);
});

test("the button is busy, then the row says the card, or the failure with a way to try again", async () => {
  const b = branch("a", { armable: pull(1) });
  const busy = await mount(CloneOff, props([b], { rows: { a: { phase: "busy" } } }));
  const btn = busy.find("[data-test=clone-off-arm]") as HTMLButtonElement;
  assert.equal(btn.getAttribute("aria-busy"), "true");
  assert.equal(btn.disabled, true);
  assert.match(btn.textContent!, /Carte…/);
  const done = await mount(CloneOff, props([b], { rows: { a: { phase: "done", card: 473 } } }));
  assert.equal(done.find("[data-test=clone-off-row]")!.hasAttribute("data-done"), true);
  assert.match(done.find("[data-test=clone-off-done]")!.textContent!, /#473/);
  assert.match(done.find("[data-test=clone-off-done] a")!.getAttribute("href")!, /\/cards\/473$/);
  assert.equal(done.find("[data-test=clone-off-arm]"), null);
  const failed = await mount(CloneOff, props([b], { rows: { a: { phase: "failed", why: "gh n'a pas répondu" } } }));
  const err = failed.find("[data-test=clone-off-error]")!;
  assert.equal(err.getAttribute("role"), "alert");
  assert.match(err.textContent!, /Carte pas créée : gh n'a pas répondu\./);
  (err.querySelector("button") as HTMLButtonElement).click();
  assert.deepEqual(failed.emitted.arm, [["a"]]);
  assert.ok(failed.find("[data-test=clone-off-arm]"), "the button is back");
});

test("a click on the button asks to arm that branch", async () => {
  const { find, emitted } = await mount(CloneOff, props([branch("a", { armable: pull(1) })]));
  (find("[data-test=clone-off-arm]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.arm, [["a"]]);
});
