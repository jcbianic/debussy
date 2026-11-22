// What the Queue brick's utils write, in the reader's language: French is the reference (queue.test.ts), English is here.
import { test } from "node:test";
import assert from "node:assert/strict";
import { tongueOf } from "../../../../test/i18n.ts";
import { queueEnded, queueGio, queueRemaining, queueSourceWords, queueStateWords, type QueueJob } from "./queue.ts";

const fr = tongueOf("fr");
const en = tongueOf("en");
const job = (over: Partial<QueueJob> = {}): QueueJob => ({
  id: 1, owner: "ab12", owner_name: "handler", command: "pnpm e2e", cwd: "/w", state: "done", requested_at: "2026-11-11T10:00:00Z", started_at: "2026-11-11T10:00:00Z", ended_at: "2026-11-11T10:01:00Z",
  pid: 4000, returncode: 0, timeout_s: 1800, group_key: "", group_share: 0, place: null, held_by: "", lost: false, mem_limit_mib: 0, peak_mib: null, stopped_by: "", ending: "ok", detached: false, owner_where: [], ...over,
});

test("a job's state, how it ended and where a ceiling comes from are said in English, and in French", () => {
  assert.deepEqual((["queued", "running", "done", "cancelled", "expired"] as const).map((s) => queueStateWords(s, en)), ["waiting", "running", "done", "cancelled", "timed out"]);
  assert.equal(queueStateWords("queued", fr), "en attente");
  assert.equal(queueEnded(job(), en), "done, code 0");
  assert.equal(queueEnded(job({ returncode: 2, ending: "failed" }), en), "failed, code 2");
  assert.equal(queueEnded(job({ state: "expired", returncode: null, ending: "expired" }), en), "timed out, stopped");
  assert.equal(queueEnded(job({ lost: true, ending: "lost" }), en), "lost: its process has gone");
  assert.equal(queueEnded(job({ stopped_by: "memory", ending: "memory", peak_mib: 6144, mem_limit_mib: 4096 }), en), "killed by the queue: memory 6 GiB over 4 GiB");
  assert.equal(queueEnded(job({ stopped_by: "memory", ending: "memory", peak_mib: null, mem_limit_mib: 4096 }), fr), "tué par la file : mémoire au-delà de 4 Gio");
  assert.deepEqual((["ledger", "env", "default"] as const).map((s) => queueSourceWords(s, en)), ["set here", "the environment's value", "default value"]);
  assert.equal(queueGio(512, en), "0.5 GiB");
  assert.equal(queueGio(512, fr), "0,5 Gio");
  const running = job({ state: "running", ended_at: null, returncode: null });
  assert.equal(queueRemaining(running, Date.parse("2026-11-11T10:05:00Z"), en), "25 min left");
  assert.equal(queueRemaining(running, Date.parse("2026-11-11T11:00:00Z"), en), "timed out");
});
