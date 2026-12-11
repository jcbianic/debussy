import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { cardWalkthroughSteps } from "../../utils/cardWalkthrough.ts";
import { CHANGES, WALKTHROUGH, WALKTHROUGH_OUTDATED } from "../../../test/fixtures.ts";
import type { CardDiff } from "../../utils/cards.ts";
import Walkthrough from "./Walkthrough.vue";

const steps = cardWalkthroughSteps(WALKTHROUGH.versions[0]!.deposits[0]!, { card: 42, branch: "b", files: CHANGES, sources: [], outdated: WALKTHROUGH_OUTDATED } as CardDiff);

test("the list marks the current step, shows the outdated one, and draws that step alone", async () => {
  const { findAll, find } = await mount(Walkthrough, { steps, at: 1, unfolded: new Set<string>() });
  const links = findAll("[data-test=walk-link]");
  assert.deepEqual(links.map((l) => l.getAttribute("aria-current")), [null, "step"]);
  assert.match(links[1]!.textContent!, /périmée/);
  assert.doesNotMatch(links[0]!.textContent!, /périmée/);
  assert.equal(findAll("[data-test=walk-step]").length, 1);
  assert.match(find("[data-test=walk-step-title]")!.textContent!, /Les notes/);
});

test("a click on a step emits go, and the context unfolded is the one the region holds", async () => {
  const { findAll, emitted } = await mount(Walkthrough, { steps, at: 0, unfolded: new Set(["0:0"]) });
  (findAll("[data-test=walk-link]")[1] as HTMLButtonElement).click();
  assert.deepEqual(emitted.go, [[1]]);
  assert.equal(findAll("[data-test=walk-context-body]").length, 1);
});

test("with no step, it says it is reading, or that the version holds none", async () => {
  assert.match((await mount(Walkthrough, { steps: [], at: 0, unfolded: new Set<string>(), busy: true })).find("[data-test=walkthrough]")!.textContent!, /Lecture/);
  assert.match((await mount(Walkthrough, { steps: [], at: 0, unfolded: new Set<string>() })).find("[data-test=walkthrough]")!.textContent!, /aucune étape/);
});
