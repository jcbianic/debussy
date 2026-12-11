import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { cardWalkthroughSteps } from "../../utils/cardWalkthrough.ts";
import { CHANGES, WALKTHROUGH, WALKTHROUGH_OUTDATED } from "../../../test/fixtures.ts";
import type { CardDiff } from "../../utils/cards.ts";
import WalkthroughStep from "./WalkthroughStep.vue";

const dep = WALKTHROUGH.versions[0]!.deposits[0]!;
const steps = (outdated: CardDiff["outdated"] = []) => cardWalkthroughSteps(dep, { card: 42, branch: "b", files: CHANGES, sources: [], outdated } as CardDiff);
const props = (at: number, open: number[] = [], outdated: CardDiff["outdated"] = []) => ({ step: steps(outdated)[at]!, at, of: 2, open, commit: "abc1234def" });

test("457:C4 a step is its why, then its point of attention, then the rows its anchor designates, then its context, folded", async () => {
  const { find, findAll } = await mount(WalkthroughStep, props(0));
  const order = [...find("[data-test=walk-step]")!.children].map((c) => c.getAttribute("data-test") ?? c.tagName.toLowerCase());
  assert.deepEqual(order, ["header", "walk-why", "walk-attention", "walk-anchor", "walk-contexts"]);
  assert.match(find("[data-test=walk-why]")!.innerHTML, /<strong>garde<\/strong>/);
  assert.deepEqual(findAll("[data-test=walk-row]").map((r) => r.getAttribute("data-kind")), ["ctx", "del", "add"]);
  assert.match(find("[data-test=walk-anchor-lines]")!.textContent!, /:4–5/);
  assert.equal(find("[data-test=walk-context-body]"), null, "folded");
  assert.equal(find("[data-test=walk-context-head]")!.getAttribute("aria-expanded"), "false");
});

test("457:C4 a click on a context asks to unfold it, and an unfolded one draws its lines numbered", async () => {
  const folded = await mount(WalkthroughStep, props(0));
  (folded.find("[data-test=walk-context-head]") as HTMLButtonElement).click();
  assert.deepEqual(folded.emitted.toggle, [[0]]);
  const { find, findAll } = await mount(WalkthroughStep, props(0, [0]));
  assert.equal(findAll("[data-test=walk-context-body] [data-kind]").length, 2);
  assert.match(find("[data-test=walk-context-body]")!.textContent!, /1.*def f\(\).*2.*pass/s);
});

test("457:C5 an outdated step says « périmée », keeps its why, and replaces the anchor that moved by a notice naming the commit", async () => {
  const { find, findAll } = await mount(WalkthroughStep, props(1, [], WALKTHROUGH_OUTDATED));
  assert.match(find("[data-test=walk-outdated]")!.textContent!, /périmée/);
  assert.match(find("[data-test=walk-why]")!.textContent!, /On le dit/);
  assert.match(find("[data-test=walk-anchor-outdated]")!.textContent!, /abc1234/);
  assert.doesNotMatch(find("[data-test=walk-anchor-outdated]")!.textContent!, /abc1234d/);
  assert.equal(findAll("[data-test=walk-anchor-missing]").length, 0);
  assert.equal(findAll("[data-test=walk-anchor-rows]").length, 1, "the other anchor still shows its rows");
});

test("a fresh step carries no mention", async () => {
  const { find } = await mount(WalkthroughStep, props(0));
  assert.equal(find("[data-test=walk-outdated]"), null);
});
