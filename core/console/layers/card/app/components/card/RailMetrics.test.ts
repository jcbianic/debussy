import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { CardTimelineView } from "../../utils/cardTimeline.ts";
import RailMetrics from "./RailMetrics.vue";

test("the figures of the timeline, in words; before it is read, a wait", async () => {
  const { find, set } = await mount(RailMetrics, { timeline: null });
  assert.ok(find("[data-test=rail-metrics-wait]"));
  await set({ timeline: { split: { work_s: 7200, job_run_s: 300, job_queued_s: 120, wait_s: 600, system_s: 0 }, runs: 9, sessions: 3, interventions: 4 } as unknown as CardTimelineView });
  const text = find("[data-test=rail-metrics]")!.textContent!;
  assert.match(text, /Temps de travail\s*2 h/);
  assert.match(text, /Exécution des jobs\s*5 min/);
  assert.match(text, /File des jobs\s*2 min/);
  assert.match(text, /Attente du Directeur\s*10 min/);
  assert.match(text, /Runs\s*9/);
  assert.match(text, /Sessions\s*3/);
  assert.match(text, /Interventions du Directeur\s*4/);
  assert.equal(find("[data-test=rail-metrics-wait]"), null);
});
