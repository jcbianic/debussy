import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { LaneView } from "../../utils/lanes.ts";
import Table from "./Table.vue";

const lane = (id: string, more: Partial<LaneView> = {}): LaneView => ({
  id, board: "flux", type: "release", title: `La ${id}`, brief: "", state: "scope", state_label: "Scope", destination: "", branch: `release/${id}`, created_at: "2026-11-10T09:30:00Z", archived_at: null, ...more,
});

test("a lane's row shows its title, type and state, where it lands and when it was opened; its id leads to its page", async () => {
  const { findAll } = await mount(Table, { lanes: [lane("1.8.0"), lane("tableau", { type: "feature", destination: "1.8.0" })] });
  const [first, second] = findAll("[data-test=lane-row]");
  assert.equal(first!.querySelector("a")!.getAttribute("href"), "/boards/flux/lanes/1.8.0");
  assert.match(first!.textContent!, /1\.8\.0\s*La 1\.8\.0\s*release\s*scope\s*le tronc\s*10\/11 09:30/);
  assert.equal(second!.querySelector("a")!.getAttribute("href"), "/boards/flux/lanes/tableau");
  assert.match(second!.textContent!, /feature\s*scope\s*la lane 1\.8\.0/);
});
