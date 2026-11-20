import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, settle, startEach } from "../../../../test/composable.ts";
import { useAgentPlaces } from "./useAgentPlaces.ts";

startEach(import.meta.url);

test("the boards' names, by id, say where a conversation is held", async () => {
  gateway.on("GET /api/boards", { boards: [{ id: "b", name: "Deux" }, { id: "c", name: "Trois" }], total: 2 });
  const { result, unmount } = await mountComposable(() => useAgentPlaces());
  await settle();
  assert.deepEqual(result.value, { b: "Deux", c: "Trois" });
  await unmount();
});

test("boards that cannot be read leave the ids to say the places", async () => {
  gateway.on("GET /api/boards", () => { throw new Error("down"); });
  const { result, unmount } = await mountComposable(() => useAgentPlaces());
  await settle();
  assert.deepEqual(result.value, {});
  await unmount();
});
