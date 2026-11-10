import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, startEach, tick } from "../../../../test/composable.ts";
import { useLaneList } from "./useLaneList.ts";

startEach(import.meta.url);

const lane = (id: string, archived_at: string | null) => ({ id, board: "flux", type: "release", title: `La ${id}`, brief: "", state: "scope", state_label: "Scope", destination: "", branch: `release/${id}`, created_at: "2026-11-10T09:30:00Z", archived_at });

test("a board's lanes not archived are read, and the archived ones too once they are asked for", async () => {
  gateway.on("GET /api/lanes", (call: { query?: Record<string, unknown> }) => ({
    lanes: call.query?.all ? [lane("1.9.0", null), lane("1.8.0", "2026-11-10T10:00:00Z")] : [lane("1.9.0", null)], types: [], destinations: ["1.9.0"],
  }));
  const all = ref(false);
  const { result, unmount } = await mountComposable(() => useLaneList(ref("flux"), all));
  await tick(0);
  assert.deepEqual(gateway.calls[0]?.query, { board: "flux" });
  assert.deepEqual(result.lanes.value.map((l) => l.id), ["1.9.0"]);
  all.value = true;
  await tick(0);
  assert.deepEqual(gateway.calls[1]?.query, { board: "flux", all: "true" });
  assert.deepEqual(result.lanes.value.map((l) => l.id), ["1.9.0", "1.8.0"]);
  assert.deepEqual(result.destinations.value, ["1.9.0"]);
  await unmount();
});
