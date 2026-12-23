import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import TimeBar from "./TimeBar.vue";

const split = { work_s: 3600, job_run_s: 300, job_queued_s: 120, jobs_s: 420, wait_s: 0, system_s: 0, total_s: 4020 };

test("the delay in a bar of the shape of the cost's: a part a width, the delay of the brick, and none for a part at zero", async () => {
  const { find, findAll, set } = await mount(TimeBar, { split });
  assert.deepEqual(findAll("[data-test=time-part]").map((p) => [p.getAttribute("data-part"), (p as HTMLElement).style.flexGrow]), [["work", "3600"], ["jobs", "420"]]);
  assert.equal(find("[data-test=time-total]")!.textContent, "1 h 07 min");
  assert.equal(find(".rail-bar")!.getAttribute("aria-label"), "Travail 1 h, Jobs 7 min");
  assert.match(find(".rail-legend")!.textContent!, /Jobs\s*7 min/);
  assert.equal(find("[data-part=wait]"), null);
  await set({ split: null, why: "failed" });
  assert.equal(find("[data-test=time-bar]"), null);
  assert.equal(find("[data-test=time-absent]")!.textContent, "absent · la carte a échoué");
});
