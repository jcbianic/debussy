// The steps of a session's latest run, unfolded, as a region (card 453 T3): given a session id, it reads the conversation (the keys `session-<id>`, `session-trace-<id>`) and draws
// the work of the last run with the run's own presenter. Nothing is read for a session not given; the trace is read again while the run goes, and no more once it is over.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach, tick } from "../../../../../test/composable.ts";
import WorkRegion from "./WorkRegion.vue";

startEach(import.meta.url);

const say = (text: string) => ({ say: text, say_size: text.length, say_cut: false, tool: null });
const tool = (name: string, arg: string) => ({ say: "", say_size: 0, say_cut: false, tool: { name, arg, output: "", ok: true, input_size: 0, input_cut: false, output_size: 0, output_cut: false } });
const run = (n: number, status: string) => ({ n, id: `r${n}`, status, started_at: "2026-12-11T10:00:00Z", ended_at: status === "running" ? null : "2026-12-11T10:01:00Z", cost_usd: 0, models: [], debussy: "", applied: null, turns: null, result: "" });
const serve = (status: string) => {
  gateway.on("GET /api/sessions/s1", { session: { id: "s1", name: "d", status, owner: "assignment:2" }, runs: [run(1, "done"), run(2, status)], messages: [] });
  gateway.on("GET /api/sessions/s1/trace", { runs: [{ id: "r1", steps: [say("ancien run")] }, { id: "r2", steps: [say("je lis"), tool("Read", "docs/GLOSSARY.md")] }] });
};

test("it draws the steps of the latest run, unfolded, and only those", async () => {
  serve("done");
  const { find, findAll, unmount } = await mount(WorkRegion, { session: "s1" });
  await settle();
  assert.equal(findAll("[data-test=work]").length, 1);
  assert.equal(find(".work__line")!.getAttribute("aria-expanded"), "true");
  const text = find(".work__steps")!.textContent!;
  assert.match(text, /je lis/);
  assert.match(text, /GLOSSARY\.md/);
  assert.doesNotMatch(text, /ancien run/);
  unmount();
});

test("a session not given reads nothing", async () => {
  serve("done");
  const { find, unmount } = await mount(WorkRegion, { session: "" });
  await settle();
  assert.equal(gateway.to("GET /api/sessions/s1").length, 0);
  assert.equal(find("[data-test=work]"), null);
  unmount();
});

test("while the run goes the trace is read again; once it is over, no more", async () => {
  serve("running");
  const { unmount } = await mount(WorkRegion, { session: "s1" });
  await settle();
  const first = gateway.to("GET /api/sessions/s1/trace").length;
  await tick(6_000);
  assert.ok(gateway.to("GET /api/sessions/s1/trace").length > first, "read again while it goes");
  serve("done");
  await tick(6_000);
  const over = gateway.to("GET /api/sessions/s1/trace").length;
  await tick(30_000);
  assert.equal(gateway.to("GET /api/sessions/s1/trace").length, over);
  unmount();
});
