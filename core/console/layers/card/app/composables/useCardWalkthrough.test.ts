import { ref } from "vue";
import { test } from "node:test";
import assert from "node:assert/strict";
import { mountComposable, gateway, nuxt, settle, startEach } from "../../../../test/composable.ts";
import { CHANGES, SOURCE, WALKTHROUGH, WALKTHROUGH_OUTDATED, detail } from "../../test/fixtures.ts";
import { useCardWalkthrough } from "./useCardWalkthrough.ts";

startEach(import.meta.url);

const serve = (outdated: unknown[] = []) => {
  gateway.on("GET /api/cards/42", detail({ groups: [{ label: "Construction", types: [WALKTHROUGH] }] }));
  gateway.on("GET /api/cards/42/diff", { card: 42, branch: "card-42", files: CHANGES, sources: [SOURCE], outdated });
};
const acts = () => Object.assign({}, ...(nuxt.states.get("page-acts")!.value as (() => Record<string, (() => void) | undefined>)[]).map((a) => a()));

test("457:C4 the steps come from the card read and their anchors from the diff read, in one read of each", async () => {
  serve();
  const { result, unmount } = await mountComposable(() => useCardWalkthrough(() => "42", () => "walkthrough", () => 1));
  await settle();
  assert.deepEqual(result.walk.value.steps.map((s) => s.title), ["Le tri devient stable", "Les notes"]);
  assert.equal(result.walk.value.steps[0]!.anchors[0]!.rows.length, 3);
  assert.equal(gateway.to("GET /api/cards/42/diff").length, 1);
  assert.equal(gateway.to("GET /api/cards/42").length, 1);
  await unmount();
});

test("457:C5 an anchor the diff names outdated is read as such", async () => {
  serve(WALKTHROUGH_OUTDATED);
  const { result, unmount } = await mountComposable(() => useCardWalkthrough(() => "42", () => "walkthrough", () => 1));
  await settle();
  assert.deepEqual(result.walk.value.steps.map((s) => s.outdated), [false, true]);
  await unmount();
});

test("458:C3 → scrolls the next step to the top of the screen, and there is no act at the bounds", async () => {
  serve();
  const step = document.createElement("article");
  step.id = "etape-2";
  const scrolled: unknown[] = [];
  step.scrollIntoView = ((o: unknown) => { scrolled.push(o); }) as never;
  document.body.append(step);
  const { result, unmount } = await mountComposable(() => useCardWalkthrough(() => "42", () => "walkthrough", () => 1));
  await settle();
  assert.equal(result.at.value, 0);
  assert.equal(acts()["card.walkthrough.previous"], undefined, "none on the first step");
  acts()["card.walkthrough.next"]!();
  assert.deepEqual(scrolled, [{ block: "start" }]);
  await unmount();
  step.remove();
  assert.equal(acts()["card.walkthrough.next"], undefined, "none once the tab is shut");
});

test("458:C1 the card's title comes from the card read", async () => {
  serve();
  const { result, unmount } = await mountComposable(() => useCardWalkthrough(() => "42", () => "walkthrough", () => 1));
  await settle();
  assert.equal(result.title.value, "Le tri");
  assert.equal(result.walk.value.preamble, "Le **tri** devient stable, et les notes le disent.");
  await unmount();
});

test("a context unfolds and folds back by its place, and another step starts folded", async () => {
  serve();
  const { result, unmount } = await mountComposable(() => useCardWalkthrough(() => "42", () => "walkthrough", () => 1));
  await settle();
  assert.equal(result.unfolded.value.has("0:0"), false);
  result.toggle(0, 0);
  assert.equal(result.unfolded.value.has("0:0"), true);
  assert.equal(result.unfolded.value.has("1:0"), false, "another step's context is untouched");
  result.toggle(0, 0);
  assert.equal(result.unfolded.value.has("0:0"), false);
  await unmount();
});

test("458:C6 a band unfolds by its step, anchor and place, and starts folded again when the version changes", async () => {
  serve();
  const n = ref(1);
  const { result, unmount } = await mountComposable(() => useCardWalkthrough(() => "42", () => "walkthrough", () => n.value));
  await settle();
  result.unfold(0, 1, 2);
  assert.equal(result.opened.value.has("0:1:2"), true);
  assert.equal(result.opened.value.has("1:1:2"), false, "another step's band is untouched");
  n.value = 2;
  await settle();
  assert.equal(result.opened.value.size, 0);
  await unmount();
});
