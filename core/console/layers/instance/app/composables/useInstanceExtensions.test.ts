import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, ledOnceGone, mountComposable, nuxt, startEach } from "../../../../test/composable.ts";
import { useInstanceExtensions } from "./useInstanceExtensions.ts";

startEach(import.meta.url);

const declared = [{ name: "demo-ext", state: "loaded", why: "" }, { name: "demo-off", state: "absent", why: "aucun paquet" }];

test("the extensions are read with their state; the composer opens for one, or for them in general", async () => {
  gateway.on("GET /api/instance/extensions", declared);
  const { result, unmount } = await mountComposable(() => useInstanceExtensions());
  assert.deepEqual(result.extensions.value, declared);
  assert.equal(result.talking.value, undefined);
  result.draft.value = "reste d'avant";
  result.open("demo-off");
  assert.deepEqual([result.talking.value, result.draft.value], ["demo-off", ""]);
  result.open(null);
  assert.equal(result.talking.value, null);
  result.close();
  assert.equal(result.talking.value, undefined);
  await unmount();
});

test("a conversation on one extension is told its name and the text, then its session opens; the composer is cleared", async () => {
  gateway.on("GET /api/instance/extensions", declared);
  gateway.on("POST /api/instance/extensions/sessions", { session: "s 7" });
  const { result, unmount } = await mountComposable(() => useInstanceExtensions());
  result.open("demo-off");
  result.draft.value = "Active-la";
  assert.equal(await result.ask(), true);
  assert.deepEqual(gateway.to("POST /api/instance/extensions/sessions")[0]!.body, { text: "Active-la", extension: "demo-off" });
  assert.deepEqual([result.draft.value, result.talking.value], ["", undefined]);
  assert.deepEqual(nuxt.navigations, ["/observability/sessions/s%207"]);
  await unmount();
});

test("who left while the conversation was being opened stays where they went", async () => {
  gateway.on("GET /api/instance/extensions", declared);
  const { result, unmount } = await mountComposable(() => useInstanceExtensions());
  assert.deepEqual(await ledOnceGone("POST /api/instance/extensions/sessions", { session: "s 7" }, result.ask), []);
  await unmount();
});

test("in general, no extension is named; a refusal is said and keeps the composer", async () => {
  gateway.on("GET /api/instance/extensions", declared);
  gateway.on("POST /api/instance/extensions/sessions", () => { throw gateway.failure(404, "Debussy tourne nu"); });
  const { result, unmount } = await mountComposable(() => useInstanceExtensions());
  result.open(null);
  result.draft.value = "Installer";
  assert.equal(await result.ask(), false);
  assert.deepEqual(gateway.to("POST /api/instance/extensions/sessions")[0]!.body, { text: "Installer", extension: null });
  assert.equal(result.askFailure.value, "Debussy tourne nu");
  assert.equal(result.draft.value, "Installer");
  await unmount();
});

test("the files of a conversation on the extensions go with the text, and are forgotten, also when the composer is opened again", async () => {
  gateway.on("GET /api/instance/extensions", declared);
  gateway.on("POST /api/instance/extensions/sessions", { session: "s 7" });
  const { result, unmount } = await mountComposable(() => useInstanceExtensions());
  result.open(null);
  result.files.value = [new File(["bonjour"], "n.txt")];
  result.open("demo-ext");
  assert.deepEqual(result.files.value, []);
  result.files.value = [new File(["bonjour"], "n.txt")];
  assert.equal(await result.ask(), true);
  assert.deepEqual(gateway.to("POST /api/instance/extensions/sessions")[0]!.body, { text: "", extension: "demo-ext", files: [{ name: "n.txt", data: "Ym9uam91cg==" }] });
  assert.deepEqual(result.files.value, []);
  await unmount();
});

test("extensions the gateway refuses to say are not none: why is said", async () => {
  gateway.on("GET /api/instance/extensions", () => { throw gateway.failure(502, "passerelle arrêtée"); });
  const { result, unmount } = await mountComposable(() => useInstanceExtensions());
  assert.equal(result.extensions.value, undefined);
  assert.match(result.unreadable.value, /passerelle arrêtée/);
  await unmount();
});
