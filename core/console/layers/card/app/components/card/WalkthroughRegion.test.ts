// The walkthrough's region on the fake gateway (ADR 0104 D3): the steps come from the card's read, the anchors' rows from the diff's, in one read of each; the keys move the step.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import { CHANGES, SOURCE, WALKTHROUGH, WALKTHROUGH_OUTDATED, detail } from "../../../test/fixtures.ts";
import WalkthroughRegion from "./WalkthroughRegion.vue";

startEach(import.meta.url);


test("457:C4 the steps come from card-<n> and the anchors from card-diff-<n>, in one read of the diff, and every step is on the page", async () => {
  gateway.on("GET /api/cards/42", detail({ groups: [{ label: "Construction", types: [WALKTHROUGH] }] }));
  gateway.on("GET /api/cards/42/diff", { card: 42, branch: "card-42", files: CHANGES, sources: [SOURCE], outdated: WALKTHROUGH_OUTDATED });
  const { find, findAll, unmount } = await mount(WalkthroughRegion, { card: "42", type: "walkthrough", n: 1 });
  await settle();
  assert.equal(findAll("[data-test=walk-step]").length, 2);
  assert.match(find("[data-test=walk-title]")!.textContent!, /Le tri/);
  assert.equal(findAll("[data-test=walk-row]").length, 3 + 3, "every step draws its rows, the moved anchor none");
  assert.equal(gateway.to("GET /api/cards/42/diff").length, 1);
  assert.equal(findAll("[data-test=walk-outdated]").length, 1);
  unmount();
});

test("527:C4 a click on a step's box writes the validation on the card and the count reads it back", async () => {
  const walked: string[] = [];
  gateway.on("GET /api/cards/42", () => detail({ groups: [{ label: "Construction", types: [WALKTHROUGH] }], walked: [...walked] }));
  gateway.on("GET /api/cards/42/diff", { card: 42, branch: "card-42", files: CHANGES, sources: [SOURCE], outdated: [] });
  gateway.on("POST /api/cards/42/walk", () => { walked.push("p1"); return { entry: {} }; });
  const { find, findAll, unmount } = await mount(WalkthroughRegion, { card: "42", type: "walkthrough", n: 1 });
  await settle();
  (findAll("[data-test=walk-seen]")[0] as HTMLElement).click();
  await settle();
  assert.deepEqual(gateway.to("POST /api/cards/42/walk").map((x) => x.body), [{ artifact: 21, step: 1, on: true }]);
  assert.match(find("[data-test=walk-bar-count]")!.textContent!, /1 \/ 2 validées/);
  unmount();
});

test("527:C5 a comment put on a line of the visit waits in the bar's basket, and one send posts it", async () => {
  gateway.on("GET /api/cards/42", detail({ groups: [{ label: "Construction", types: [WALKTHROUGH] }] }));
  gateway.on("GET /api/cards/42/diff", { card: 42, branch: "card-42", files: CHANGES, sources: [SOURCE], outdated: [] });
  gateway.on("POST /api/cards/42/review", { count: 1, told: "ok", why: "" });
  const store = new Map<string, string>();
  Object.defineProperty(globalThis, "sessionStorage", { configurable: true, value: { getItem: (k: string) => store.get(k) ?? null, setItem: (k: string, v: string) => { store.set(k, v); }, removeItem: (k: string) => { store.delete(k); } } });
  const { find, findAll, unmount } = await mount(WalkthroughRegion, { card: "42", type: "walkthrough", n: 1 });
  await settle();
  (find("[data-test=card-comment-add]") as HTMLElement).click();
  await settle();
  const field = find("[data-test=card-composer] textarea") as HTMLTextAreaElement;
  field.value = "Et les doublons ?";
  field.dispatchEvent(new Event("input"));
  await settle();
  find("[data-test=card-composer]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  await settle();
  assert.equal(find("[data-test=walk-bar-basket-count]")!.textContent!.trim(), "1");
  assert.ok(findAll("[data-test=card-note-queued]").length >= 1, "under the line, under every anchor that draws it");
  (find("[data-test=walk-bar-basket]") as HTMLElement).click();
  await settle();
  assert.deepEqual(gateway.to("POST /api/cards/42/review").map((x) => (x.body as { text: string }[]).map((c) => c.text)), [["Et les doublons ?"]]);
  assert.equal(find("[data-test=walk-bar-basket-count]")!.textContent!.trim(), "0");
  unmount();
});
