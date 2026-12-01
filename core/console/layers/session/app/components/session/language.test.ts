// The session layer's presenters, drawn in English: the words are the catalogue's, the plurals agree at 0, 1 and 2, and the figures stay.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { inLanguage } from "../../../../../test/i18n.ts";
import type { Capacity as CapacityView } from "../../utils/sessions.ts";
import Capacity from "./Capacity.vue";
import Connectors from "./Connectors.vue";
import Filters from "./Filters.vue";
import Queue from "./Queue.vue";
import Run from "./Run.vue";
import Status from "./Status.vue";

const connector = (calls: number) => ({ name: "github", status: "ok", calls });
const waiting = (body: string) => ({ id: null, at: "2026-11-08T14:36:00Z", sender: "director", sender_name: "director", body, state: "pending" as const, run: "", files: [] });
const run = (turns: number) => ({
  n: 2, id: "r2", status: "done", live: false, failed: false, start: "2026-11-08T14:29:00Z", end: "2026-11-08T14:31:00Z", cost: 0.64, models: [], turns,
  asked: [], steps: [], result: "Done.",
});

test("the calls of a connector agree with their number, at 0, 1 and 2, in both languages", async () => {
  const said = async () => Promise.all([0, 1, 2].map(async (n) => (await mount(Connectors, { connectors: [connector(n)] })).find("li .num")!.textContent));
  assert.deepEqual(await said(), ["ok · non utilisé", "ok · 1 appel", "ok · 2 appels"]);
  assert.deepEqual(await inLanguage("en", said), ["ok · unused", "ok · 1 call", "ok · 2 calls"]);
});

test("the messages waiting for the next run agree with their number, in both languages", async () => {
  const said = async () => Promise.all([1, 2].map(async (n) => (await mount(Queue, { session: "s", queue: Array.from({ length: n }, () => waiting("Hi.")) })).find(".chat__label")!.textContent));
  assert.deepEqual(await said(), ["prochain run1 message en attente", "prochain run2 messages en attente"]);
  assert.deepEqual(await inLanguage("en", said), ["next run1 message waiting", "next run2 messages waiting"]);
});

test("a run's turns agree with their number, and its readers are named in English", async () => {
  const label = async (turns: number) => (await mount(Run, { session: "s", run: run(turns), now: Date.parse("2026-11-08T15:00:00Z") })).find(".chat__label")!.textContent;
  await inLanguage("en", async () => {
    assert.match((await label(1))!, /run 2.*2 min.*1 turn(?!s).*\$0\.64/);
    assert.match((await label(2))!, /run 2.*2 min.*2 turns.*\$0\.64/);
  });
});

test("the capacity, its budget and the filters are drawn in English", async () => {
  const capacity: CapacityView = { running: 1, cap: 4, waiting: 2, paused: true, budget_usd: 5, period: "week", spent: 1.5, budget_held: true, budget_recomputed: false, pace_held: "", runner: "" };
  await inLanguage("en", async () => {
    const text = (await mount(Capacity, { capacity })).find("[data-test=capacity]")!.textContent ?? "";
    assert.match(text, /1\/4 running.*2 messages waiting.*PAUSED.*budget \$1\.50 \/ \$5\.00 \(7 d\).*spent = runs ended.*BUDGET REACHED/s);
    const filters = await mount(Filters, { query: "", status: "all", archived: false });
    assert.deepEqual(filters.findAll("[role=radio], [data-segment], button").map((b) => b.textContent?.trim()).filter(Boolean).slice(0, 3), ["All", "Running", "Ended"]);
  });
});

test("a status keeps the ledger's word, drawn through its key", async () => {
  assert.equal((await mount(Status, { status: "running" })).find("[data-test=status]")!.textContent, "running");
  await inLanguage("en", async () => assert.equal((await mount(Status, { status: "held", pending: 2 })).find(".sess-pending")!.getAttribute("title"), "2 message(s) waiting"));
});
