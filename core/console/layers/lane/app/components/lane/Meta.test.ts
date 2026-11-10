import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { LaneDetail } from "../../utils/lanes.ts";
import Meta from "./Meta.vue";

const detail = (lane: Partial<LaneDetail["lane"]> = {}, label: string | null = "Release"): LaneDetail => ({
  lane: { id: "1.8.0", board: "flux", type: "release", title: "La 1.8.0", brief: "", state: "scope", state_label: "Scope", destination: "", branch: "release/1.8.0", created_at: "2026-11-10T09:30:00Z", archived_at: null, ...lane },
  type: label === null ? null : { id: "release", label, states: [], birth: "scope", sources: {}, artifacts: [], decisions: [], journal: [], orchestrator: null, branch: "release", wake: [] },
  journal: [],
  moves: [],
});

test("a lane's facts: its type as its board names it, its state, the trunk it lands in, its branch", async () => {
  const { find } = await mount(Meta, { detail: detail() });
  assert.equal(find("[data-test=lane-type]")!.textContent, "Release");
  assert.equal(find("[data-test=lane-state]")!.textContent, "scope");
  assert.match(find("[data-test=lane-lands]")!.textContent!, /atterrit dans\s*le tronc/);
  assert.equal(find("[data-test=lane-lands] a"), null);
  assert.equal(find("[data-test=lane-branch] code")!.textContent, "release/1.8.0");
});

test("a lane that lands in another leads to it", async () => {
  const { find } = await mount(Meta, { detail: detail({ id: "tableau", type: "feature", destination: "1.8.0", branch: "lane/tableau" }) });
  const link = find("[data-test=lane-lands] a")!;
  assert.equal(link.getAttribute("href"), "/boards/flux/lanes/1.8.0");
  assert.equal(link.textContent, "la lane 1.8.0");
});

test("a lane whose board no longer reads is shown by the id of its type", async () => {
  const { find } = await mount(Meta, { detail: detail({}, null) });
  assert.equal(find("[data-test=lane-type]")!.textContent, "release");
});
