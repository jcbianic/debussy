import { test, beforeEach, afterEach } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, nuxt, start, stop } from "../../../../test/composable.ts";
import { useLaneOpening } from "./useLaneOpening.ts";

beforeEach(start);
afterEach(stop);

test("a lane opened on the board of the page leads to its page, and the form is emptied", async () => {
  gateway.on("POST /api/lanes", (call: { body?: unknown }) => ({ ...(call.body as object), type: "release", state: "scope", destination: "", branch: "release/1.8.0", brief: "" }));
  const { result, unmount } = await mountComposable(() => useLaneOpening(ref("flux")));
  result.open.value = true;
  result.form.value = { id: " 1.8.0 ", title: "La 1.8.0", brief: "", type: "feature", destination: "1.7.0" };
  assert.equal(await result.submit(), true);
  assert.deepEqual(gateway.to("POST /api/lanes")[0]?.body, { id: "1.8.0", board: "flux", title: "La 1.8.0", brief: "", type: "feature", destination: "1.7.0" });
  assert.deepEqual(nuxt.navigations, ["/boards/flux/lanes/1.8.0"]);
  assert.equal(result.open.value, false);
  assert.deepEqual(result.form.value, { id: "", title: "", brief: "", type: "", destination: "" });
  await unmount();
});

test("a lane the brick refuses stays in the form, which says why", async () => {
  gateway.on("POST /api/lanes", () => { throw gateway.failure(409, "le board « flux » n'a pas de type de lane"); });
  const { result, unmount } = await mountComposable(() => useLaneOpening(ref("flux")));
  result.open.value = true;
  result.form.value = { id: "1.8.0", title: "La 1.8.0", brief: "", type: "", destination: "" };
  assert.equal(await result.submit(), false);
  assert.match(result.failure.value, /pas de type de lane/);
  assert.equal(result.open.value, true);
  assert.equal(result.form.value.id, "1.8.0");
  assert.deepEqual(nuxt.navigations, []);
  await unmount();
});
