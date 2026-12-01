import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { CardTimelineView } from "../../utils/cardTimeline.ts";
import RailMetrics from "./RailMetrics.vue";

const lead = { work_s: 7200, job_run_s: 300, job_queued_s: 120, wait_s: 600, system_s: 0, total_s: 8220 };

test("the delay in a bar, then the figures of the timeline in words; before it is read, a wait", async () => {
  const { find, findAll, set } = await mount(RailMetrics, { timeline: null });
  assert.ok(find("[data-test=rail-metrics-wait]"));
  await set({ timeline: { lead, runs: 9, sessions: 3, interventions: 4 } as unknown as CardTimelineView });
  assert.deepEqual(findAll("[data-test=time-part]").map((p) => p.getAttribute("data-part")), ["work", "jobs", "wait"]);
  const text = find("[data-test=rail-metrics]")!.textContent!;
  assert.match(text, /Runs\s*9/);
  assert.match(text, /Sessions\s*3/);
  assert.match(text, /Interventions du Directeur\s*4/);
  assert.doesNotMatch(text, /Temps de travail/);
  assert.equal(find("[data-test=rail-metrics-wait]"), null);
});

test("a card that failed has no delay: no bar, the figures stay", async () => {
  const { find } = await mount(RailMetrics, { timeline: { lead: null, runs: 1, sessions: 1, interventions: 0 } as unknown as CardTimelineView });
  assert.equal(find("[data-test=time-bar]"), null);
  assert.ok(find("[data-test=rail-metrics]"));
});
