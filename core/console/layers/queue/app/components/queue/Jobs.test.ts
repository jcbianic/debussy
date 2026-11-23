import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import type { QueueJob } from "../../utils/queue.ts";
import Jobs from "./Jobs.vue";

const job = (over: Partial<QueueJob> = {}): QueueJob => ({
  id: 1, owner: "ab12", owner_name: "handler", owner_where: [], command: "pnpm e2e", cwd: "/w", state: "running", requested_at: "2026-11-11T10:00:00Z", started_at: "2026-11-11T10:00:00Z", ended_at: null,
  pid: 4000, returncode: null, timeout_s: 1800, group_key: "", group_share: 0, place: null, held_by: "", lost: false, mem_limit_mib: 0, peak_mib: null, stopped_by: "", ending: "", detached: false, ...over,
});
const waiting = (id: number, place: number) => job({ id, state: "queued", started_at: null, place, held_by: "1 job en cours sur 1 : en attente d'une place", command: `make ${id}` });
const now = Date.parse("2026-11-11T10:05:00Z");
const base = { working: [job()], waiting: [waiting(2, 1), waiting(3, 2)], now, chosen: null, busy: false };

test("a job that runs says for whom, its two durations and what time it has left", async () => {
  const { find } = await mount(Jobs, base);
  const row = find("[data-test=queue-working] [data-test=queue-job-1]")!;
  assert.match(row.textContent!, /pnpm e2e.*handler/);
  assert.equal(find("[data-test=queue-waited]")!.textContent, "0 s");
  assert.equal(find("[data-test=queue-ran]")!.textContent, "5 min 00 s");
  assert.equal(find("[data-test=queue-left]")!.textContent, "reste 25 min");
  assert.equal(find("[data-test=queue-working-count]")!.textContent, "1");
});

test("a job that waits says its place in line and why", async () => {
  const { findAll } = await mount(Jobs, base);
  assert.deepEqual(findAll("[data-test=queue-place]").map((n) => n.textContent), ["1", "2"]);
  assert.match(findAll("[data-test=queue-why]")[0]!.textContent!, /1 job en cours sur 1 : en attente d'une place/);
});

test("nothing running or waiting is said, not left blank", async () => {
  const { find } = await mount(Jobs, { ...base, working: [], waiting: [] });
  assert.equal(find("[data-test=queue-idle]")!.textContent, "Rien ne tourne.");
  assert.equal(find("[data-test=queue-empty]")!.textContent, "Rien n'attend.");
});

test("a row is chosen on a click, and the chosen one is marked", async () => {
  const { find, emitted, set } = await mount(Jobs, base);
  (find("[data-test=queue-job-2]") as HTMLElement).click();
  assert.deepEqual(emitted.choose, [[2]]);
  await set({ chosen: 2 });
  assert.equal(find("[data-test=queue-job-2]")!.getAttribute("data-chosen"), "true");
  assert.equal(find("[data-test=queue-job-1]")!.getAttribute("data-chosen"), null);
});

test("cancelling a job, running or waiting, is confirmed and emits its id without choosing it", async () => {
  const { find, findAll, emitted } = await mount(Jobs, base);
  (findAll("[data-test=queue-cancel]")[1] as HTMLElement).click();  // the first waiting job
  await nextTick();
  (find("[data-test=queue-cancel-confirm]") as HTMLElement).click();
  assert.deepEqual(emitted.cancel, [[2]]);
  assert.equal(emitted.choose, undefined);
});

test("the three tables say Attente and Exécution, Délai only for what runs, and Depuis is gone", async () => {
  const { find, findAll } = await mount(Jobs, base);
  const heads = findAll("thead").map((h) => h.textContent!);
  assert.equal(heads.length, 2);
  for (const h of heads) {
    assert.match(h, /Attente/);
    assert.match(h, /Exécution/);
    assert.doesNotMatch(h, /Depuis/);
  }
  assert.match(heads[0]!, /Délai/);
  assert.doesNotMatch(heads[1]!, /Délai/);
  const row = find("[data-test=queue-waiting] [data-test=queue-job-2]")!;
  assert.equal(row.querySelector("[data-test=queue-waited]")!.textContent, "5 min 00 s");
  assert.equal(row.querySelector("[data-test=queue-ran]")!.textContent, "");
});

test("the owner of a job is drawn by its name and its places, links that do not choose the row", async () => {
  const j = job({ owner_name: "Ravel", owner_where: [{ key: "agent:ravel", name: "Ravel" }, { key: "card:3", name: "carte #3" }] });
  const { find, emitted } = await mount(Jobs, { ...base, working: [j] });
  const a = find("[data-test=queue-job-1] a[href='/cards/3']") as HTMLElement;
  assert.equal(a.textContent, "carte #3");
  a.click();
  assert.equal(emitted.choose, undefined);
});
