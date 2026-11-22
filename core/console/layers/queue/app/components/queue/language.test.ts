// The Queue brick's presenters in English: the words are the catalogue's, the data (commands, owners, why a job waits) stays as the brick wrote it.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { inLanguage } from "../../../../../test/i18n.ts";
import type { QueueCeilings, QueueJob } from "../../utils/queue.ts";
import Cancel from "./Cancel.vue";
import History from "./History.vue";
import Jobs from "./Jobs.vue";
import Result from "./Result.vue";
import Rail from "./Rail.vue";

const job = (over: Partial<QueueJob> = {}): QueueJob => ({
  id: 1, owner: "ab12", owner_name: "handler", command: "pnpm e2e", cwd: "/w", state: "running", requested_at: "2026-11-11T10:00:00Z", started_at: "2026-11-11T10:00:00Z", ended_at: null,
  pid: 4000, returncode: null, timeout_s: 1800, group_key: "", group_share: 0, place: null, held_by: "", lost: false, mem_limit_mib: 0, peak_mib: null, stopped_by: "", ending: "", detached: false, owner_where: [], ...over,
});
const text = (el: Element | null) => el!.textContent!.replace(/\s+/g, " ").trim();
const now = Date.parse("2026-11-11T10:05:00Z");

test("the jobs, the history and the output say their words in English", async () => {
  await inLanguage("en", async () => {
    const jobs = await mount(Jobs, { working: [job()], waiting: [], now, chosen: null, busy: false });
    assert.equal(text(jobs.find("[data-test=queue-left]")), "25 min left");
    assert.match(text(jobs.find("[data-test=queue-jobs]")), /^Running 1CommandForWaitRunTime left.*Waiting 0Nothing is waiting\.$/);
    assert.equal(text((await mount(Jobs, { working: [], waiting: [], now, chosen: null, busy: false })).find("[data-test=queue-idle]")), "Nothing is running.");
    const done = job({ state: "done", ended_at: "2026-11-11T10:01:00Z", returncode: 0, ending: "ok" });
    const history = await mount(History, { jobs: [done], chosen: null, now });
    assert.equal(text(history.find("[data-test=queue-ended]")), "done, code 0");
    assert.match(text(history.find("[data-test=queue-history]")), /^Recently finished 1OutcomeCommandForWaitRunPeak/);
    assert.equal(text((await mount(History, { jobs: [], chosen: null, now })).find("[data-test=queue-history-empty]")), "No job has finished yet.");
    assert.equal(text((await mount(Result, { job: job({ state: "queued" }), text: "", failed: false, truncated: false, now })).find("[data-test=queue-output-empty]")), "It has not started.");
    assert.match(text((await mount(Result, { job: job(), text: "ok", failed: false, truncated: false, now })).find("[data-test=queue-result]")), /^Job 1 .*Command.*Directory.*For.*Peak.*Wait.*Run.*Time left.*Output.*Follow the end.*Copy.*Raw file/);
    const cancel = await mount(Cancel, { busy: false });
    assert.equal(text(cancel.find("[data-test=queue-cancel]")), "Cancel");
  });
});

test("the rail says its settings, their bounds and where each comes from in English", async () => {
  const ceilings: QueueCeilings = {
    cap: 2, cap_source: "ledger", cap_min: 1, cap_max: 8, timeout_s: 1800, timeout_source: "default", timeout_min: 60, timeout_max: 86400, hold_at: "bad", hold_at_source: "env",
    mem_mib: 4096, mem_source: "default", mem_min_mib: 64, mem_max_mib: 32768,
  } as QueueCeilings;
  await inLanguage("en", async () => {
    const { find } = await mount(Rail, { ceilings, busy: false, failure: "" });
    assert.equal(text(find("[data-test=queue-cap-source]")), "set here");
    assert.equal(text(find("[data-test=queue-cap-reset]")), "Put the environment's value back");
    assert.equal(text(find("[data-test=queue-timeout-source]")), "from 1 min to 1440 min · default value");
    assert.equal(text(find("[data-test=queue-mem-source]")), "0: no limit · from 0.1 GiB to 32 GiB · default value");
    assert.equal(text(find("[data-test=queue-hold-source]")), "the environment's value");
    assert.equal(text((await mount(Rail, { ceilings: null, busy: false, failure: "" })).find("[data-test=queue-ceilings-none]")), "The settings cannot be read: the gateway is not answering.");
  });
});
