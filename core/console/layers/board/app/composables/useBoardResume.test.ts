import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, startEach } from "../../../../test/composable.ts";
import { useBoardResume } from "./useBoardResume.ts";

startEach(import.meta.url);

test("a board resumed from its sidebar entry has its own pause lifted, and the list is read again", async () => {
  gateway.on("GET /api/boards", { boards: [{ id: "flux", paused: true }], total: 1, unloaded: [], pending: [] });
  const { result, unmount } = await mountComposable(() => useBoardResume());
  gateway.on("PUT /api/boards/flux/pause", { board: "flux", state: "", paused: false });
  const reads = gateway.to("GET /api/boards").length;
  await result("board-flux");
  assert.deepEqual(gateway.to("PUT /api/boards/flux/pause")[0]?.body, { state: "", paused: false });
  assert.ok(gateway.to("GET /api/boards").length > reads);
  await unmount();
});
