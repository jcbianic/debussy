import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { AgentVersion } from "../../utils/assignments.ts";
import Versions from "./Versions.vue";

const version = (o: Partial<AgentVersion>): AgentVersion =>
  ({ number: 1, fingerprint: "639cbd5514c0", since: "2026-11-09T10:00:00Z", declared: false, assignments: 2, cost_usd: 0.25, ...o }) as AgentVersion;

test("each version shows its number, when it was first born, its assignments always with their cost, and the one declared now", async () => {
  const { findAll } = await mount(Versions, { versions: [version({ number: 2, declared: true, assignments: 1, cost_usd: 0, fingerprint: "a599e7d3c121" }), version({})] });
  const [now, then] = findAll("[data-test=agent-version]");
  assert.match(now!.textContent!, /v2[\s\S]*déclarée[\s\S]*a599e7d3c121[\s\S]*1[\s\S]*\$0\.00/);
  assert.match(then!.textContent!, /v1[\s\S]*639cbd5514c0[\s\S]*2[\s\S]*\$0\.25/);
  assert.doesNotMatch(then!.textContent!, /déclarée/);
});
