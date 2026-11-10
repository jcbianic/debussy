import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { ChatRun } from "../../utils/chat.ts";
import Run from "./Run.vue";

const asked = { id: 1, at: "2026-11-08T14:29:00Z", sender: "director", sender_name: "director", body: "Vas-y.", state: "delivered" as const, run: "r2", files: [] };
const run = (more: Partial<ChatRun> = {}): ChatRun => ({
  n: 2, id: "r2", status: "done", live: false, failed: false, start: "2026-11-08T14:29:00Z", end: "2026-11-08T14:31:00Z", cost: 0.64, turns: 14,
  asked: [asked], steps: [{ say: "je lis", tool: null }], result: "C'est **fait**.", ...more,
});
const now = Date.parse("2026-11-08T15:00:00Z");

test("a run says its number, how long, its turns and its cost, and marks what it was asked read by it", async () => {
  const { find } = await mount(Run, { session: "s", run: run(), now });
  assert.match(find(".chat__label")?.textContent ?? "", /run 2.*2 min.*14 tours.*\$0\.64/);
  assert.equal(find("[data-run]")?.getAttribute("data-run"), "2");
  assert.equal(find(".chat__said [data-test=bubble]")?.textContent, "Vas-y.");
  assert.match(find(".chat__seen")?.textContent ?? "", /director · 08\/11 14:29 · lu par ce run/);
});

test("the agent's answer is drawn as markdown in its bubble, what it did folded beside its name", async () => {
  const { find } = await mount(Run, { session: "s", run: run(), now });
  assert.equal(find("[data-side=in] .md strong")?.textContent, "fait");
  assert.match(find(".chat__who [data-test=work]")?.textContent ?? "", /Travail.*1 remarque/);
});

test("a failed run tints its line and its bubble; a live one types until it answers", async () => {
  const failed = await mount(Run, { session: "s", run: run({ status: "failed", failed: true }), now });
  assert.equal(failed.find(".chat__run")?.getAttribute("data-state"), "bad");
  assert.equal(failed.find("[data-side=in]")?.getAttribute("data-tone"), "bad");
  const live = await mount(Run, { session: "s", run: run({ status: "running", live: true, end: null, cost: null, result: "" }), now });
  assert.equal(live.find(".chat__run")?.getAttribute("data-state"), "live");
  assert.ok(live.find(".bubble__typing"));
});

test("a run ended without an answer says its status", async () => {
  const { find } = await mount(Run, { session: "s", run: run({ status: "lost", failed: true, result: "" }), now });
  assert.equal(find(".chat__none")?.textContent, "lost");
});
