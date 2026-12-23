import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { QueueJob } from "../../utils/queue.ts";
import History from "./History.vue";

const now = Date.parse("2026-11-11T12:00:00Z");
const ended = (over: Partial<QueueJob>): QueueJob => ({
  id: 1, owner: "director", owner_name: "director", owner_where: [], command: "pnpm e2e", cwd: "/w", state: "done", requested_at: "2026-11-11T10:00:00Z", started_at: "2026-11-11T10:00:10Z", ended_at: "2026-11-11T10:03:10Z",
  pid: 4000, returncode: 0, timeout_s: 1800, group_key: "", group_share: 0, place: null, held_by: "", lost: false, mem_limit_mib: 0, peak_mib: null, stopped_by: "", ending: "", detached: false, ...over,
});

test("each ended job says how it ended, with the tone that goes with it, and how long it ran", async () => {
  const jobs = [ended({ id: 3, returncode: 2, ending: "failed" }), ended({ id: 2, state: "expired", returncode: null, ending: "expired" }), ended({ id: 1, ending: "ok" })];
  const { findAll, find } = await mount(History, { jobs, chosen: null, now });
  assert.deepEqual(findAll("[data-test=queue-ended]").map((n) => n.textContent!.trim()), ["échoué (code 2)", "délai dépassé, arrêté", "réussi"]);
  assert.deepEqual(findAll("[data-test=queue-ended]").map((n) => n.getAttribute("data-tone")), ["bad", "warn", "ok"]);
  assert.equal(find("[data-test=queue-job-1] [data-test=queue-waited]")!.textContent, "10 s");
  assert.equal(find("[data-test=queue-job-1] [data-test=queue-ran]")!.textContent, "3 min 00 s");
  const head = find("thead")!.textContent!;
  assert.match(head, /Attente.*Exécution/);
  assert.doesNotMatch(head, /Durée/);
  assert.match(head, /Pic/);
  assert.doesNotMatch(head, /Demandé/);
  assert.equal(find("[data-test=queue-history-count]")!.textContent, "3");
});

test("a job cancelled before it started has no duration, and a lost one says so", async () => {
  const { find } = await mount(History, { jobs: [ended({ id: 2, state: "cancelled", started_at: null, ended_at: "2026-11-11T10:00:20Z", returncode: null, ending: "cancelled" }), ended({ id: 1, returncode: null, lost: true, ending: "lost" })], chosen: null, now });
  assert.equal(find("[data-test=queue-job-2] [data-test=queue-waited]")!.textContent, "20 s");
  assert.equal(find("[data-test=queue-job-2] [data-test=queue-ran]")!.textContent, "");
  assert.match(find("[data-test=queue-job-1]")!.textContent!, /perdu/);
});

test("each job says when it finished, in the reader's zone: the hour today, the day before it otherwise", async () => {
  const { findAll, find } = await mount(History, { jobs: [ended({ id: 2 }), ended({ id: 1, ended_at: "2026-11-10T14:32:00Z" })], chosen: null, now });
  assert.match(find("thead")!.textContent!, /Terminé/);
  assert.deepEqual(findAll("[data-test=queue-at]").map((n) => n.textContent), ["11:03", "10/11 15:32"]);
});

test("a row is chosen on a click; with nothing ended it says so", async () => {
  const { find, emitted, set } = await mount(History, { jobs: [ended({ id: 1, ending: "ok" })], chosen: null, now });
  (find("[data-test=queue-job-1]") as HTMLElement).click();
  assert.deepEqual(emitted.choose, [[1]]);
  await set({ jobs: [] });
  assert.ok(find("[data-test=queue-history-empty]"));
});

test("a job the queue killed for its memory wears the bad pill with the cause, and each row shows its peak", async () => {
  const jobs = [
    ended({ id: 3, returncode: 137, stopped_by: "memory", ending: "memory", peak_mib: 12595, mem_limit_mib: 12288 }),
    ended({ id: 2, peak_mib: 1434, ending: "ok" }),
    ended({ id: 1, peak_mib: null, ending: "ok" }),
  ];
  const { findAll, find } = await mount(History, { jobs, chosen: null, now });
  const [killed] = findAll("[data-test=queue-ended]");
  assert.equal(killed!.textContent!.trim(), "tué par la file : mémoire 12,3 Gio au-delà de 12 Gio");
  assert.equal(killed!.getAttribute("data-tone"), "bad");
  assert.deepEqual(findAll("[data-test=queue-peak]").map((n) => n.textContent!.trim()), ["12,3 Gio", "1,4 Gio", "—"]);
  assert.match(find("thead")!.textContent!, /Pic/);
});
