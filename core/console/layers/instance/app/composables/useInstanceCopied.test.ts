import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, nuxt, settle, shallowRef, startEach } from "../../../../test/composable.ts";
import { tk } from "../../../../app/utils/i18n.ts";
import { copiedKey, type PaletteOffer } from "../utils/palettes.ts";
import type { StyleOffer } from "../utils/styles.ts";
import { useInstanceCopied } from "./useInstanceCopied.ts";
import { useInstanceSkinsTally } from "./useInstanceSkinsTally.ts";

startEach(import.meta.url);

const palettes = [{ word: "aurore", source: "acme/s", version: "abc1234", state: "to_pull" }] as PaletteOffer[];
const styles = [{ word: "mat", source: "acme/s", state: "to_pull" }, { word: "verre", source: "acme/t", state: "pulled" }] as StyleOffer[];

/** The page's composable, with an `onChange` that counts, and the offers the layout would have read. */
async function page() {
  nuxt.data.set(copiedKey("palettes"), { data: shallowRef(palettes), error: shallowRef(undefined) });
  const changes = { n: 0 };
  const mounted = await mountComposable(() => useInstanceCopied<PaletteOffer>("palettes", async () => { changes.n += 1; }));
  return { ...mounted, changes };
}

test("the page reads nothing: the offers are the layout's", async () => {
  const { result, unmount } = await page();
  assert.equal(gateway.calls.length, 0);
  assert.deepEqual(result.offers.value?.map((o) => o.word), ["aurore"]);
  await unmount();
});

test("a pull goes to the route at the version shown, then tells the layout once; a refusal tells nothing", async () => {
  let refuse = false;
  gateway.on("POST /api/palettes/aurore/pull", () => { if (refuse) throw gateway.failure(409, "déjà tirée"); return {}; });
  const { result, changes, unmount } = await page();
  assert.equal(await result.pull("aurore", "acme/s", "abc1234"), true);
  assert.deepEqual(gateway.to("POST /api/palettes/aurore/pull")[0]?.body, { source: "acme/s", version: "abc1234" });
  assert.equal(changes.n, 1);
  refuse = true;
  assert.equal(await result.pull("aurore", "acme/s", "abc1234"), false);
  assert.match(result.failure.value, /déjà/);
  assert.equal(changes.n, 1);
  await unmount();
});

test("the layout reads the palettes and the styles once on the arrival; the tab Skins counts both", async () => {
  gateway.on("GET /api/palettes", () => palettes);
  gateway.on("GET /api/styles", () => styles);
  const on = shallowRef(false);
  const { result, unmount } = await mountComposable(() => useInstanceSkinsTally(() => on.value));
  assert.equal(gateway.calls.length, 0);
  assert.equal(result.tallies[tk("instance.skins.kind")]!.value, null);
  on.value = true;
  await settle();
  assert.equal(gateway.to("GET /api/palettes").length, 1);
  assert.equal(gateway.to("GET /api/styles").length, 1);
  assert.deepEqual(result.tallies[tk("instance.skins.kind")]!.value, { "acme/s": 2, "acme/t": 1 });
  await result.refresh();
  assert.equal(gateway.to("GET /api/palettes").length, 2);
  await unmount();
});
