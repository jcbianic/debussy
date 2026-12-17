// The "À nettoyer" group, drawn (card 554, T1): its count, two bullets (what may go, what was closed without delivery) and the list on demand.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { CloneBranch } from "../../utils/cardClone.ts";
import CloneSpent from "./CloneSpent.vue";

const branch = (name: string, extra: Partial<CloneBranch> = {}): CloneBranch => ({ name, side: "spent", stays: "", current: false, commit: "abc1234", subject: `Sujet de ${name}`, committed_at: "2026-12-03T10:00:00Z", ahead: 1, behind: 0, upstream: "", gone: false, unpushed: 0, worktree: `/r/.worktrees/${name}`, state: null, card: 545, card_title: "Une carte", pull_url: "", sessions: [], own: false, armable: null, ...extra });
const many = (n: number, extra: Partial<CloneBranch> = {}) => Array.from({ length: n }, (_, i) => branch(`card-545-t${i}`, extra));
const props = (branches: CloneBranch[], extra: Record<string, unknown> = {}) => ({ branches, total: branches.length, ...extra });

test("554:C2 the group says how many worktrees are to clean, and the two bullets split them by what the brick said", async () => {
  const { find } = await mount(CloneSpent, props([...many(3), branch("closed", { stays: "undelivered" })]));
  assert.equal(find("[data-test=clone-spent-count]")!.textContent!.trim(), "4");
  assert.match(find("[data-test=clone-spent-removable]")!.textContent!, /3/);
  assert.match(find("[data-test=clone-spent-undelivered]")!.textContent!, /1/);
  assert.match(find("[data-test=clone-spent-undelivered]")!.textContent!, /fermée/i);
});

test("554:C2 the list is closed at first and opens on demand: branch, card number and path, and the reason when there is one", async () => {
  const { find, findAll } = await mount(CloneSpent, props([branch("a"), branch("b", { stays: "undelivered" })]));
  assert.equal(findAll("[data-test=clone-spent-row]").length, 0);
  (find("[data-test=clone-spent-toggle]") as HTMLButtonElement).click();
  await new Promise((r) => setTimeout(r, 0));
  const rows = findAll("[data-test=clone-spent-row]");
  assert.deepEqual(rows.map((r) => r.querySelector("code")!.textContent), ["a", "b"]);
  assert.match(rows[0]!.textContent!, /#545/);
  assert.match(rows[0]!.textContent!, /worktrees\/a/);
  assert.equal(rows[0]!.querySelector("[data-test=clone-spent-why]"), null);
  assert.match(rows[1]!.querySelector("[data-test=clone-spent-why]")!.textContent!, /fermée/i);
});

test("554:C2 a long list is cut and says how many others there are; the count stays the whole group's", async () => {
  const { find, findAll } = await mount(CloneSpent, props(many(80), { total: 330 }));
  (find("[data-test=clone-spent-toggle]") as HTMLButtonElement).click();
  await new Promise((r) => setTimeout(r, 0));
  assert.equal(find("[data-test=clone-spent-count]")!.textContent!.trim(), "330");
  assert.ok(findAll("[data-test=clone-spent-row]").length < 80);
  assert.match(find("[data-test=clone-spent-more]")!.textContent!, /autres/);
});

test("554:C3 the others are reached by asking for them, fifty at a time, down to the last", async () => {
  const { find, findAll } = await mount(CloneSpent, props(many(130), { total: 130 }));
  (find("[data-test=clone-spent-toggle]") as HTMLButtonElement).click();
  await new Promise((r) => setTimeout(r, 0));
  assert.equal(findAll("[data-test=clone-spent-row]").length, 50);
  for (const shown of [100, 130]) {
    (find("[data-test=clone-spent-more]") as HTMLButtonElement).click();
    await new Promise((r) => setTimeout(r, 0));
    assert.equal(findAll("[data-test=clone-spent-row]").length, shown);
  }
  assert.equal(find("[data-test=clone-spent-more]"), null);
});

test("an empty group is quiet: the count, and no list to open", async () => {
  const { find } = await mount(CloneSpent, props([]));
  assert.equal(find("[data-test=clone-spent-count]")!.textContent!.trim(), "0");
  assert.equal(find("[data-test=clone-spent-toggle]"), null);
});
