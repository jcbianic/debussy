import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { watch } from "vue";
import { mountComposable, tick, startEach } from "../../test/composable.ts";
import { useNow } from "./useNow.ts";

startEach(import.meta.url);

/** The page goes to the background (`true`) or comes back, as the browser tells it. */
function hide(hidden: boolean) {
  Object.defineProperty(document, "hidden", { configurable: true, get: () => hidden });
  document.dispatchEvent(new Event("visibilitychange"));
}

test("the time moves every second, the same for every caller, as long as one is there", async () => {
  const shell = await mountComposable(useNow);
  const page = await mountComposable(useNow);
  const moves: number[] = [];
  const stopWatch = watch(shell.result, (t) => { moves.push(t); });
  const before = shell.result.value;
  await tick(1000);
  assert.deepEqual(moves, [before + 1000]);
  assert.equal(page.result.value, shell.result.value);
  await page.unmount();
  await tick(1000);
  assert.equal(moves.length, 2, "it goes on while one caller is there");
  stopWatch();
  await shell.unmount();
});

test("a hidden page stops the time; shown again, it is set at once", async (t) => {
  t.after(() => { delete (document as { hidden?: boolean }).hidden; });
  const { result, unmount } = await mountComposable(useNow);
  const before = result.value;
  hide(true);
  await tick(5000);
  assert.equal(result.value, before, "nothing moves for a tab nobody looks at");
  hide(false);
  await tick(0);
  assert.equal(result.value, before + 5000);
  await unmount();
});

/** The names a component's template reads for the time: `now` drawn there redraws the whole component at each tick. */
const templateReadsNow = (path: string) => /\bnow\b/.test(readFileSync(new URL(path, import.meta.url), "utf8").split("<template>").slice(1).join("<template>"));

test("the layout and the board, instance and card pages read no clock in their templates: they hand the getter, so a tick redraws none of them", () => {
  const pages = ["../layouts/default.vue", "../../layers/board/app/pages/boards/[id]/index.vue", "../../layers/instance/app/pages/instance/index.vue", "../../layers/card/app/pages/cards/[id]/index.vue"];
  assert.deepEqual(pages.filter(templateReadsNow), []);
});
