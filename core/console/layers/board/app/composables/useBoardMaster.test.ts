import { test, beforeEach, afterEach } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, start, stop, tick } from "../../../../test/composable.ts";
import { useBoardMaster } from "./useBoardMaster.ts";

beforeEach(start);
afterEach(stop);

const session = (status: string) => ({ session: { id: "s1", name: "master-flux", status }, runs: [], messages: [], steps: [] });

test("the master's conversation is read only while its panel is open", async () => {
  gateway.on("GET /api/sessions/s1", session("done"));
  const { result, unmount } = await mountComposable(() => useBoardMaster(ref("s1")));
  assert.equal(result.open.value, false);
  assert.equal(result.chat.value, null);
  assert.equal(gateway.to("GET /api/sessions/s1").length, 0);
  result.open.value = true;
  await tick(0);
  assert.equal(gateway.to("GET /api/sessions/s1").length, 1);
  assert.notEqual(result.chat.value, null);
  await unmount();
});

test("a board with no master yet reads nothing, whatever the panel; its master, once born, is read when it is shown", async () => {
  gateway.on("GET /api/sessions/s1", session("starting"));
  const id = ref("");
  const { result, unmount } = await mountComposable(() => useBoardMaster(id));
  result.open.value = true;
  await tick(0);
  assert.equal(gateway.calls.length, 0);
  id.value = "s1";
  await tick(0);
  assert.equal(gateway.to("GET /api/sessions/s1").length, 1);
  await unmount();
});

test("its trace is read while a run goes, and the conversation is read again on demand", async () => {
  gateway.on("GET /api/sessions/s1", session("running"));
  gateway.on("GET /api/sessions/s1/trace", { runs: [] });
  const { result, unmount } = await mountComposable(() => useBoardMaster(ref("s1")));
  result.open.value = true;
  await tick(0);
  assert.equal(gateway.to("GET /api/sessions/s1/trace").length, 1);
  await result.refresh();
  assert.equal(gateway.to("GET /api/sessions/s1").length, 2);
  await unmount();
});
