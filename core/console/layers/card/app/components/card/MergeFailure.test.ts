import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import MergeFailure from "./MergeFailure.vue";
import type { CardMergeView } from "../../utils/cards.ts";

const FAILED: CardMergeView = { artifact: 5, number: 18, title: "t", base: "main", recipe: "fusion", label: "Fusion", command: ["gh", "pr", "merge"], state: "failed", blocked: "", by: "director:jc", by_name: "jc", at: "2026-11-20T14:32:00", code: 1, outcome: "failed", tail: "X not mergeable\nexit status 1" };

test("a failed merge says its code and the end of its output, and « Réessayer » asks to try again", async () => {
  const { find, emitted } = await mount(MergeFailure, { merge: FAILED, now: Date.parse("2026-11-20T14:40:00") });
  const block = find("[data-test=card-merge-failure]")!;
  assert.equal(block.getAttribute("role"), "alert");
  assert.match(block.textContent!, /Fusion en échec/);
  assert.match(block.textContent!, /code 1/);
  assert.match(block.querySelector("pre")!.textContent!, /X not mergeable\s*exit status 1/);
  (find("[data-test=card-merge-retry]") as HTMLButtonElement).click();
  assert.equal(emitted.retry?.length, 1);
});

test("each way a merge ends badly has its words", async () => {
  const cases: [Partial<CardMergeView>, RegExp][] = [
    [{ outcome: "timeout", code: null }, /Délai dépassé/],
    [{ outcome: "unmerged", code: 0 }, /encore ouverte/],
    [{ state: "interrupted", outcome: "", code: null, tail: "" }, /interrompue/],
  ];
  for (const [more, words] of cases) {
    const { find } = await mount(MergeFailure, { merge: { ...FAILED, ...more }, now: 0 });
    assert.match(find("[data-test=card-merge-failure]")!.textContent!, words);
  }
});

test("a merge that is ready or running has no block, and a dimmed retry keeps its reason", async () => {
  for (const state of ["ready", "running"] as const) {
    const { find } = await mount(MergeFailure, { merge: { ...FAILED, state }, now: 0 });
    assert.equal(find("[data-test=card-merge-failure]"), null);
  }
  const { find, emitted } = await mount(MergeFailure, { merge: { ...FAILED, blocked: "WORKING" }, now: 0 });
  const retry = find("[data-test=card-merge-retry]") as HTMLButtonElement;
  assert.equal(retry.getAttribute("aria-disabled"), "true");
  retry.click();
  assert.equal(emitted.retry, undefined);
});
