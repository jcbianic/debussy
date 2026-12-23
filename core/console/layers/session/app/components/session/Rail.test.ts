import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { inLanguage } from "../../../../../test/i18n.ts";
import type { ContextView, Detail, SessionView, Trace } from "../../utils/sessions.ts";
import Rail from "./Rail.vue";

const kept: ContextView = { used: 150_000, window: 200_000, model: "", share: 0.75, level: "warn" };
const detail = (context: ContextView | null): Detail => ({
  session: { name: "alpha", status: "done", started_at: "", ended_at: null, cwd: "/w", model: "sonnet", owner: "director", owner_name: "director", agent_name: "", place: "", place_name: "", thread: "", cost_usd: 0, archived: false, context } as SessionView,
  runs: [], messages: [], steps: [], instructions: { kept: true, agent: "", run: 1, persona: "", text: "", brief: "" },
});
const props = (more = {}) => ({ detail: detail(kept), trace: null, chat: { runs: [], queue: [], last: null }, now: 0, busy: false, failure: "", ...more });

test("the context is the one the session kept until its trace is read, then the trace's", async () => {
  const { find, set } = await mount(Rail, props());
  assert.equal(find(".gauge__center b")!.textContent, "75 %");
  await set({ trace: { context: { ...kept, used: 180_000, share: 0.9, level: "bad" } } as Trace });
  assert.equal(find(".gauge__center b")!.textContent, "90 %");
  await set({ detail: detail(null), trace: null });
  assert.equal(find("[data-test=context]"), null);
});

test("how long the session has been open and how long it ran are two figures, in both languages", async () => {
  const runs = [{ start: "2026-12-12T08:00:00Z", end: "2026-12-12T08:02:46Z" }, { start: "2026-12-12T09:00:00Z", end: "2026-12-12T09:07:14Z" }].map((r) => ({ ...r, turns: 1, result: "" }));
  const d = detail(null);
  const opened = { ...d, session: { ...d.session, started_at: "2026-12-12T08:00:00Z", ended_at: "2026-12-14T06:50:00Z" } };
  const said = async () => Object.fromEntries((await mount(Rail, props({ detail: opened, chat: { runs, queue: [], last: null } }))).findAll("[data-test=metrics] div").map((t) => [t.querySelector("dt")!.textContent, t.querySelector("dd")!.textContent]));
  const fr = await said();
  assert.deepEqual([fr["Ouverte depuis"], fr["Temps de run"], fr["Durée"]], ["1 j 22 h", "10 min 00 s", undefined]);
  const en = await inLanguage("en", said);
  assert.ok(en["Open for"] && en["Run time"]);
});
