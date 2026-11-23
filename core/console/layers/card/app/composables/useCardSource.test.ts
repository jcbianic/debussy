import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, tick, startEach } from "../../../../test/composable.ts";
import { useCardSource } from "./useCardSource.ts";

startEach(import.meta.url);

const use = (active = true) => useCardSource(() => "42", () => 5, () => active);

test("the file is read once, line by line, when it has a margin; not when it has none", async () => {
  gateway.on("GET /api/cards/42/artifacts/5/source", { lines: ["un", "deux", "trois"] });
  const open = await mountComposable(() => use());
  await tick(0);
  assert.deepEqual(open.result.lines.value, ["un", "deux", "trois"]);
  await open.unmount();
  const shut = await mountComposable(() => use(false));
  await tick(0);
  assert.equal(shut.result.lines.value, null);
  assert.equal(gateway.to("GET /api/cards/42/artifacts/5/source").length, 1);
  await shut.unmount();
});

test("a file that cannot be read says why", async () => {
  gateway.on("GET /api/cards/42/artifacts/5/source", () => { throw gateway.failure(404, "introuvable"); });
  const { result, unmount } = await mountComposable(() => use());
  await tick(0);
  assert.equal(result.lines.value, null);
  assert.match(result.failure.value, /introuvable/);
  await unmount();
});
