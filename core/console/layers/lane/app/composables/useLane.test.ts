import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, startEach, tick } from "../../../../test/composable.ts";
import { useLane } from "./useLane.ts";

startEach(import.meta.url);

const detail = (state: string, archived_at: string | null = null) => ({
  lane: { id: "1.8.0", board: "flux", type: "release", title: "La 1.8.0", brief: "", state, state_label: state, destination: "", branch: "release/1.8.0", created_at: "2026-11-10T09:30:00Z", archived_at },
  activity: { word: "manual", since: "", late: false, orchestrator: "", orchestrator_name: "", active: 0, cost_usd: 0, progress: "", progress_at: "" }, sessions: [], orchestrator: null, type: null, journal: [], cards: [], moves: [],
});

test("a lane moved to a state is read again, so that the page shows where it can go from there", async () => {
  let state = "scope";
  gateway.on("GET /api/lanes/1.8.0", () => detail(state));
  gateway.on("POST /api/lanes/1.8.0/state", () => { state = "building"; return detail(state).lane; });
  const { result, unmount } = await mountComposable(() => useLane(ref("1.8.0")));
  await tick(0);
  assert.equal(result.data.value?.lane.state, "scope");
  assert.equal(await result.setState("building"), true);
  assert.deepEqual(gateway.to("POST /api/lanes/1.8.0/state")[0]?.body, { to: "building" });
  assert.equal(result.data.value?.lane.state, "building");
  await unmount();
});

test("a move the brick refuses stays where it is, and its reason is shown", async () => {
  gateway.on("GET /api/lanes/1.8.0", () => detail("scope"));
  gateway.on("POST /api/lanes/1.8.0/state", () => { throw gateway.failure(409, "on n'entre dans ready que depuis building, pas depuis scope"); });
  const { result, unmount } = await mountComposable(() => useLane(ref("1.8.0")));
  await tick(0);
  assert.equal(await result.setState("ready"), false);
  assert.match(result.failure.value, /que depuis building/);
  assert.equal(result.data.value?.lane.state, "scope");
  await unmount();
});

test("an archived lane stays on its page, read again, with the reason the Director gave", async () => {
  let archived: string | null = null;
  gateway.on("GET /api/lanes/1.8.0", () => detail("scope", archived));
  gateway.on("POST /api/lanes/1.8.0/archive", () => { archived = "2026-11-10T10:00:00Z"; return detail("scope", archived).lane; });
  const { result, unmount } = await mountComposable(() => useLane(ref("1.8.0")));
  await tick(0);
  assert.equal(await result.archive("abandonnée"), true);
  assert.deepEqual(gateway.to("POST /api/lanes/1.8.0/archive")[0]?.body, { reason: "abandonnée" });
  assert.equal(result.data.value?.lane.archived_at, "2026-11-10T10:00:00Z");
  assert.equal(result.failure.value, "");
  await unmount();
});
