// The Diff's line in the frieze, as a region (ADR 0104 D3): the number of files and the warning, read under the key the tab reads, with nothing to press (it lives in a tab's button).
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import { CHANGES, SOURCE } from "../../../test/fixtures.ts";
import DiffRegion from "./DiffRegion.vue";
import DiffTallyRegion from "./DiffTallyRegion.vue";

startEach(import.meta.url);

const card = () => ({ card: { id: 42 }, activity: { word: "run", active: true, cost_usd: 1, paused_since: null }, journal: [] });
const serve = (sources: unknown[] = [SOURCE]) => {
  gateway.on("GET /api/cards/42", card());
  gateway.on("GET /api/cards/42/diff", { card: 42, branch: "card-42", files: CHANGES, sources });
};

test("it shows the number of files of the diff", async () => {
  serve();
  const { find, unmount } = await mount(DiffTallyRegion, { card: "42" });
  await settle();
  assert.equal(find("[data-test=card-diff-tally]")!.textContent!.trim(), "2");
  unmount();
});

test("it warns with the number of repositories that have no base, and nothing at none", async () => {
  serve([{ ...SOURCE, missing: "base" }, { ...SOURCE, missing: "clone" }]);
  const { find, unmount } = await mount(DiffTallyRegion, { card: "42" });
  await settle();
  const warn = find("[data-test=card-course-diff-warn]")!;
  assert.equal(warn.textContent, "2");
  assert.match(warn.getAttribute("aria-label")!, /2 dépôts sans base/);
  unmount();
});

test("no warning when every repository has its base", async () => {
  serve();
  const { find, unmount } = await mount(DiffTallyRegion, { card: "42" });
  await settle();
  assert.equal(!!find("[data-test=card-course-diff-warn]"), false);
  unmount();
});

test("mounted with the tab's region, the two read the diff once", async () => {
  serve();
  const tab = await mount(DiffRegion, { card: "42" });
  const tally = await mount(DiffTallyRegion, { card: "42" });
  await settle();
  assert.equal(gateway.to("GET /api/cards/42/diff").length, 1);
  assert.equal(tally.find("[data-test=card-diff-tally]")!.textContent!.trim(), "2");
  tally.unmount();
  tab.unmount();
});

test("it holds nothing to press: it lives in a tab's button", async () => {
  serve([{ ...SOURCE, missing: "base" }]);
  const { find, unmount } = await mount(DiffTallyRegion, { card: "42" });
  await settle();
  assert.equal(!!find("button, a"), false);
  unmount();
});
