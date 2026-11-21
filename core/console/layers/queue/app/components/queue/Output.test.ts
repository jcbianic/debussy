import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { QueueJob } from "../../utils/queue.ts";
import Output from "./Output.vue";

const job = (state: QueueJob["state"]): QueueJob => ({
  id: 4, owner: "director", owner_name: "director", owner_where: [], command: "make test", cwd: "/w", state, requested_at: "2026-11-11T10:00:00Z", started_at: null, ended_at: null,
  pid: null, returncode: null, timeout_s: 1800, group_key: "", group_share: 0, place: null, held_by: "", lost: false, mem_limit_mib: 0, peak_mib: null, stopped_by: "",
});

test("with no job chosen it says how to read one", async () => {
  const { find } = await mount(Output, { job: undefined, text: "", failed: false });
  assert.match(find("[data-test=queue-output-none]")!.textContent!, /Choisissez un job/);
});

test("the output of the chosen job is shown as it is, under the job's number and command", async () => {
  const { find } = await mount(Output, { job: job("running"), text: "ok\n  1 passed\n", failed: false });
  assert.match(find("h2")!.textContent!, /job 4.*make test/);
  assert.equal(find("[data-test=queue-output-text]")!.textContent, "ok\n  1 passed\n");
});

test("a job that has written nothing yet, one that has not started, and a file that cannot be read are each said", async () => {
  const { find, set } = await mount(Output, { job: job("running"), text: "", failed: false });
  assert.equal(find("[data-test=queue-output-empty]")!.textContent, "Rien d'écrit pour l'instant.");
  await set({ job: job("queued") });
  assert.equal(find("[data-test=queue-output-empty]")!.textContent, "Il n'a pas commencé.");
  await set({ failed: true });
  assert.match(find("[data-test=queue-output-failed]")!.textContent!, /ne se lit pas/);
});
