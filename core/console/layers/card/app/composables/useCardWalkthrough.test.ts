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
  assert.deepEqual(result.steps.value.map((s) => s.title), ["Le tri devient stable", "Les notes"]);
  assert.equal(result.steps.value[0]!.anchors[0]!.rows.length, 3);
  assert.equal(gateway.to("GET /api/cards/42/diff").length, 1);
  assert.equal(gateway.to("GET /api/cards/42").length, 1);
  await unmount();
});

test("457:C5 an anchor the diff names outdated is read as such", async () => {
  serve(WALKTHROUGH_OUTDATED);
  const { result, unmount } = await mountComposable(() => useCardWalkthrough(() => "42", () => "walkthrough", () => 1));
  await settle();
  assert.deepEqual(result.steps.value.map((s) => s.outdated), [false, true]);
  await unmount();
});

test("457:C4 the previous and next acts change the step, and there is none at the bounds", async () => {
  serve();
  const { result, unmount } = await mountComposable(() => useCardWalkthrough(() => "42", () => "walkthrough", () => 1));
  await settle();
  assert.equal(result.at.value, 0);
  assert.equal(acts()["card.walkthrough.previous"], undefined);
  acts()["card.walkthrough.next"]!();
  assert.equal(result.at.value, 1);
  assert.equal(acts()["card.walkthrough.next"], undefined);
  acts()["card.walkthrough.previous"]!();
  assert.equal(result.at.value, 0);
  await unmount();
  assert.equal(acts()["card.walkthrough.next"], undefined, "none once the tab is shut");
});

test("a context unfolds and folds back by its place, and another step starts folded", async () => {
  serve();
  const { result, unmount } = await mountComposable(() => useCardWalkthrough(() => "42", () => "walkthrough", () => 1));
  await settle();
  assert.equal(result.unfolded.value.has("0:0"), false);
  result.toggle(0);
  assert.equal(result.unfolded.value.has("0:0"), true);
  result.toggle(0);
  assert.equal(result.unfolded.value.has("0:0"), false);
  await unmount();
});
