import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { cardWalkthrough } from "../../utils/cardWalkthrough.ts";
import { CHANGES, WALKTHROUGH, WALKTHROUGH_OUTDATED } from "../../../test/fixtures.ts";
import type { CardDiff } from "../../utils/cards.ts";
import WalkthroughStep from "./WalkthroughStep.vue";

const dep = WALKTHROUGH.versions[0]!.deposits[0]!;
const steps = (outdated: CardDiff["outdated"] = []) => cardWalkthrough(dep, { card: 42, branch: "b", files: CHANGES, sources: [], outdated } as CardDiff).steps;
const props = (at: number, open: number[] = [], outdated: CardDiff["outdated"] = []) => ({ step: steps(outdated)[at]!, at, of: 2, open, commit: "abc1234def" });

test("457:C4 a step is its story (why, point of attention, pills, context folded) on one side and the rows its anchors designate on the other", async () => {
  const { find, findAll } = await mount(WalkthroughStep, props(0));
  const order = [...find("[data-test=walk-step]")!.children].map((c) => c.getAttribute("data-test") ?? c.tagName.toLowerCase());
  assert.deepEqual(order, ["walk-story", "walk-diffs"]);
  assert.deepEqual([...find("[data-test=walk-story]")!.children].map((c) => c.getAttribute("data-test") ?? c.tagName.toLowerCase()), ["header", "walk-why", "walk-attention", "nav", "walk-actions"]);
  assert.deepEqual([...find("[data-test=walk-diffs]")!.children].map((c) => c.getAttribute("data-test") ?? c.tagName.toLowerCase()).at(-1), "walk-contexts", "458:C2 the contexts follow the anchors, on the diff's side");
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

test("458:C7 a pill per anchor leads to it and carries its + and −", async () => {
  const { findAll } = await mount(WalkthroughStep, props(1));
  const pills = findAll("[data-test=walk-pill]");
  assert.equal(pills.length, 2);
  assert.match(pills[0]!.getAttribute("href")!, /#etape-2-ancre-1$/);
  assert.match(pills[1]!.getAttribute("href")!, /#etape-2-ancre-2$/);
  assert.match(pills[0]!.textContent!, /notes\.md:1–2\s*\+2\s*−0/);
  assert.match(pills[1]!.textContent!, /tri\.py:4–5\s*\+1\s*−1/);
  assert.deepEqual(findAll("[data-test=walk-anchor]").map((a) => a.id), ["etape-2-ancre-1", "etape-2-ancre-2"]);
});

test("458:C8 the pill of an anchor that moved has no + and −", async () => {
  const { findAll } = await mount(WalkthroughStep, props(1, [], WALKTHROUGH_OUTDATED));
  assert.doesNotMatch(findAll("[data-test=walk-pill]")[0]!.textContent!, /\+|−/);
});

test("527:C4 « Valider l'étape » validates, « Validée » reopens, « Valider et passer » validates then asks for the next step", async () => {
  const open = await mount(WalkthroughStep, props(0));
  assert.match(open.find("[data-test=walk-seen]")!.textContent!, /Valider l'étape/);
  (open.find("[data-test=walk-seen]") as HTMLElement).click();
  (open.find("[data-test=walk-seen-next]") as HTMLElement).click();
  assert.deepEqual(open.emitted.mark, [[true], [true]]);
  assert.equal(open.emitted.next?.length, 1);
  const done = await mount(WalkthroughStep, { ...props(0), step: { ...props(0).step, validated: true } });
  assert.match(done.find("[data-test=walk-seen]")!.textContent!, /Validée/);
  (done.find("[data-test=walk-seen]") as HTMLElement).click();
  assert.deepEqual(done.emitted.mark, [[false]]);
  assert.equal(done.find("[data-test=walk-seen-next]"), null, "a validated step offers no more than its reopening");
});

test("527:C4 a validated step says so in its header", async () => {
  const { find } = await mount(WalkthroughStep, { ...props(0), step: { ...props(0).step, validated: true } });
  assert.match(find("[data-test=walk-validated]")!.textContent!, /Validée/);
});
