// A server's tools: sorted by calls, the tool without its prefix, a failure share, the agents' faces, the last call, and a dim last row for the runs before the detail.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { AgentListing } from "../../utils/assignments.ts";
import Tools from "./ConnectorTools.vue";

const tool = (name: string, ok: number, ko: number, more: Record<string, unknown> = {}) => ({ tool: name, ok, ko, agents: [{ id: "r", name: "Ravel" }], last: "2026-11-26T09:00:00Z", ...more });
const listing = { agents: [{ id: "r", name: "Ravel", department: "", face: "" }] } as unknown as AgentListing;
const props = { tools: [tool("create_pull_request", 1, 3), tool("list_pull_requests", 200, 5)], since: "2026-11-18T09:00:00Z", beforeOk: 59, beforeKo: 1, listing, now: Date.parse("2026-11-26T10:14:00Z") };

test("the tools come by calls, the busiest first, named without the server's prefix", async () => {
  const { findAll } = await mount(Tools, props);
  const rows = findAll("[data-test=connector-tool]");
  assert.deepEqual(rows.map((r) => r.querySelector("code")!.textContent), ["list_pull_requests", "create_pull_request"]);
  assert.match(rows[0]!.textContent!, /205/);
  assert.match(rows[1]!.textContent!, /3/);
});

test("it says since when the detail runs, and the last row, dim, counts the runs before it", async () => {
  const { find, findAll } = await mount(Tools, props);
  assert.match(find("[data-test=tools-since]")!.textContent!, /Détail par outil depuis le 18 nov/);
  const before = findAll("[data-test=tools-before]");
  assert.equal(before.length, 1);
  assert.match(before[0]!.textContent!, /avant le 18 nov.*sans détail.*59 ✓ · 1 ✕/);
});

test("no row « before » when no run came before the detail", async () => {
  const { find } = await mount(Tools, { ...props, beforeOk: 0, beforeKo: 0 });
  assert.equal(find("[data-test=tools-before]"), null);
});
