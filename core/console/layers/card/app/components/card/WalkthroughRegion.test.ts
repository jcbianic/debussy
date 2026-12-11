// The walkthrough's region on the fake gateway (ADR 0104 D3): the steps come from the card's read, the anchors' rows from the diff's, in one read of each; the keys move the step.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, nuxt, settle, startEach } from "../../../../../test/composable.ts";
import { CHANGES, SOURCE, WALKTHROUGH, WALKTHROUGH_OUTDATED, detail } from "../../../test/fixtures.ts";
import WalkthroughRegion from "./WalkthroughRegion.vue";

startEach(import.meta.url);

const acts = () => Object.assign({}, ...(nuxt.states.get("page-acts")!.value as (() => Record<string, (() => void) | undefined>)[]).map((a) => a()));

test("457:C4 the steps come from card-<n> and the anchors from card-diff-<n>, in one read of the diff, and → shows the next step", async () => {
  gateway.on("GET /api/cards/42", detail({ groups: [{ label: "Construction", types: [WALKTHROUGH] }] }));
  gateway.on("GET /api/cards/42/diff", { card: 42, branch: "card-42", files: CHANGES, sources: [SOURCE], outdated: WALKTHROUGH_OUTDATED });
  const { find, findAll, unmount } = await mount(WalkthroughRegion, { card: "42", type: "walkthrough", n: 1 });
  await settle();
  assert.equal(findAll("[data-test=walk-link]").length, 2);
  assert.equal(findAll("[data-test=walk-row]").length, 3);
  assert.equal(gateway.to("GET /api/cards/42/diff").length, 1);
  acts()["card.walkthrough.next"]!();
  await settle();
  assert.match(find("[data-test=walk-step-title]")!.textContent!, /Les notes/);
  assert.equal(findAll("[data-test=walk-outdated]").length, 1);
  unmount();
});
