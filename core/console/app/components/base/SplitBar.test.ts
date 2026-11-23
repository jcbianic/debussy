import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import type { CardSplit } from "../../utils/split.ts";
import SplitBar from "./SplitBar.vue";

const sub = (id: number, word: string, outcome = ""): CardSplit["cards"][number] => ({ id, title: `Sous-carte ${id}`, state: "", column: "", outcome, word }) as CardSplit["cards"][number];

test("a box for each sub-card, in order, of the kind its outcome and activity give", async () => {
  const cards = [sub(1, "done", "success"), sub(2, "done", "failure"), sub(3, "awaits"), sub(4, "asks"), sub(5, "failed"), sub(6, "running")];
  const { find, findAll } = await mount(SplitBar, { cards });
  assert.deepEqual(findAll("[data-test=split-box]").map((b) => b.getAttribute("data-kind")), ["done", "closed", "you", "you", "bad", "rest"]);
  assert.equal(find("[data-test=split-bar]")!.getAttribute("role"), "img");
});

test("it says in words what it draws, and each box names its sub-card", async () => {
  const { find, findAll } = await mount(SplitBar, { cards: [sub(7, "done", "success"), sub(8, "awaits"), sub(9, "awaits")] });
  assert.equal(find("[data-test=split-bar]")!.getAttribute("aria-label"), "1 terminée, 2 vous attendent");
  assert.equal(findAll("[data-test=split-box]")[1]!.getAttribute("title"), "n° 8 · Sous-carte 8");
});

test("twenty sub-cards make twenty boxes in the one bar", async () => {
  const cards = Array.from({ length: 20 }, (_, i) => sub(i + 1, i % 2 ? "done" : "running", i % 2 ? "success" : ""));
  const { find, findAll } = await mount(SplitBar, { cards });
  assert.equal(findAll("[data-test=split-box]").length, 20);
  assert.equal(find("[data-test=split-bar]")!.getAttribute("aria-label"), "10 terminées");
});
