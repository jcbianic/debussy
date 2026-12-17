import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { cardWalkthrough } from "../../utils/cardWalkthrough.ts";
import { CHANGES, WALKTHROUGH, WALKTHROUGH_OUTDATED } from "../../../test/fixtures.ts";
import type { CardDiff } from "../../utils/cards.ts";
import Walkthrough from "./Walkthrough.vue";

const deposit = WALKTHROUGH.versions[0]!.deposits[0]!;
const diff = { card: 42, branch: "b", files: CHANGES, sources: [], outdated: WALKTHROUGH_OUTDATED } as CardDiff;
const walk = cardWalkthrough(deposit, diff);

test("458:C1 the header shows the card's title, the preamble as markdown, and the figures of the walk", async () => {
  const { find } = await mount(Walkthrough, { walk, title: "Le tri", unfolded: new Set<string>() });
  assert.match(find("[data-test=walk-title]")!.textContent!, /Le tri/);
  assert.match(find("[data-test=walk-preamble]")!.innerHTML, /<strong>tri<\/strong>/);
  assert.match(find("[data-test=walk-figures]")!.textContent!, /2 étapes.*2 fichiers.*\+2.*−2.*abc1234/s);
});

test("458:C1 without a preamble, there is no summary", async () => {
  const { find } = await mount(Walkthrough, { walk: { ...walk, preamble: "" }, unfolded: new Set<string>() });
  assert.equal(find("[data-test=walk-preamble]"), null);
  assert.ok(find("[data-test=walk-figures]"));
});

test("458:C2 every step is drawn, each with a story and its diff", async () => {
  const { findAll } = await mount(Walkthrough, { walk, unfolded: new Set<string>() });
  assert.equal(findAll("[data-test=walk-step]").length, 2);
  assert.equal(findAll("[data-test=walk-story]").length, 2);
  assert.equal(findAll("[data-test=walk-diffs]").length, 2);
  assert.deepEqual(findAll("[data-test=walk-step-title]").map((t) => t.textContent), ["Le tri devient stable", "Les notes"]);
  assert.deepEqual(findAll("[data-test=walk-step]").map((s) => s.id), ["etape-1", "etape-2"]);
});

test("a click on a context asks to turn it over in its step, and the unfolded one is the region's", async () => {
  const { findAll, emitted } = await mount(Walkthrough, { walk, unfolded: new Set(["0:0"]) });
  assert.equal(findAll("[data-test=walk-context-body]").length, 1);
  (findAll("[data-test=walk-context-head]")[0] as HTMLButtonElement).click();
  assert.deepEqual(emitted.toggle, [[0, 0]]);
});

test("with no step, it says it is reading, or that the version holds none", async () => {
  const none = cardWalkthrough({ id: 0, steps: [] }, null);
  assert.match((await mount(Walkthrough, { walk: none, unfolded: new Set<string>(), busy: true })).find("[data-test=walkthrough]")!.textContent!, /Lecture/);
  assert.match((await mount(Walkthrough, { walk: none, unfolded: new Set<string>() })).find("[data-test=walkthrough]")!.textContent!, /aucune étape/);
});

test("458:C11 the bar names the step read, lists the steps with the outdated ones marked, and relays a go", async () => {
  const { find, findAll, emitted } = await mount(Walkthrough, { walk, at: 0, unfolded: new Set<string>() });
  assert.match(find("[data-test=walk-bar-rank]")!.textContent!, /1\s*\/\s*2/);
  assert.deepEqual(findAll("[data-test=walk-bar-pill]").map((i) => i.getAttribute("data-state") === "outdated"), walk.steps.map((s) => s.outdated));
  (find("[data-test=walk-next]") as HTMLElement).click();
  assert.deepEqual(emitted.go, [[1]]);
});

test("458:C11 no bar without a step", async () => {
  const { find } = await mount(Walkthrough, { walk: { ...walk, steps: [] }, at: 0, unfolded: new Set<string>() });
  assert.equal(find("[data-test=walk-bar]"), null);
});

test("527:C4 the figures count the steps validated, and a step's box is checked when it is", async () => {
  const done = cardWalkthrough(deposit, { ...diff, outdated: [] }, ["p2"]);
  const { find, findAll, emitted } = await mount(Walkthrough, { walk: done, unfolded: new Set<string>() });
  assert.match(find("[data-test=walk-bar-count]")!.textContent!, /1 \/ 2 validées/);
  assert.deepEqual(findAll("[data-test=walk-seen]").map((b) => b.getAttribute("aria-pressed")), ["false", "true"]);
  (findAll("[data-test=walk-seen]")[0] as HTMLElement).click();
  assert.deepEqual(emitted.mark, [[0, true]]);
  (findAll("[data-test=walk-seen]")[1] as HTMLElement).click();
  assert.deepEqual(emitted.mark, [[0, true], [1, false]], "a validated step is reopened by the same button");
});

test("527:C4 without a validation, the server draws « 0 / N validées », and a refusal is said", async () => {
  const { find } = await mount(Walkthrough, { walk, unfolded: new Set<string>(), failure: "Refusé" });
  assert.match(find("[data-test=walk-bar-count]")!.textContent!, /0 \/ 2 validées/);
  assert.match(find("[data-test=walk-failure]")!.textContent!, /Refusé/);
});

test("527:C1 the bar is the first thing of the visit, before its header", async () => {
  const { find } = await mount(Walkthrough, { walk, unfolded: new Set<string>() });
  assert.equal(find("[data-test=walkthrough]")!.firstElementChild!.getAttribute("data-test"), "walk-bar");
});

test("527:C4 « Valider et passer » validates the step and goes to the next one", async () => {
  const { findAll, emitted } = await mount(Walkthrough, { walk, unfolded: new Set<string>() });
  (findAll("[data-test=walk-seen-next]")[0] as HTMLElement).click();
  assert.deepEqual(emitted.mark, [[0, true]]);
  assert.deepEqual(emitted.go, [[1]]);
  assert.equal(findAll("[data-test=walk-seen-next]").length, 1, "the last step has no next one");
});

test("549:C9 the visit ends on a mark after its last step, and has none without a step", async () => {
  const { find, findAll } = await mount(Walkthrough, { walk, unfolded: new Set<string>() });
  const end = find(".card-walk__end")!;
  assert.ok(end, "a mark");
  assert.ok(findAll("[data-test=walk-step]").at(-1)!.compareDocumentPosition(end) & 4, "after the last step");
  const none = await mount(Walkthrough, { walk: cardWalkthrough({ id: 0, steps: [] }, diff), unfolded: new Set<string>() });
  assert.equal(none.find(".card-walk__end"), null);
});
