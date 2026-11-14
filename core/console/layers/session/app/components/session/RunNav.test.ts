import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { ChatRun } from "../../utils/chat.ts";
import RunNav from "./RunNav.vue";

const runs = (count: number) => Array.from({ length: count }, (_, i) => ({ id: i + 1, n: i + 1, start: "2026-11-09T10:00:00Z", end: "2026-11-09T10:05:00Z", cost: 0.5, live: false, asked: [{ body: `demande ${i + 1}` }] }) as unknown as ChatRun);
const NOW = Date.parse("2026-11-09T10:17:00Z");

test("a short thread is one compact bar, never the strip of segments, and draws no timeline", async () => {
  const { find } = await mount(RunNav, { runs: runs(3), current: 2, now: NOW });
  assert.ok(find(".runnav__bar"));
  assert.equal(find(".runnav__strip"), null);
  assert.equal(find(".runnav__ticks"), null);
  assert.match(find(".runnav__now")!.textContent!, /run 2\s*\/ 3/);
});

test("the list of runs opens and a pick emits jump", async () => {
  const { find, findAll, emitted } = await mount(RunNav, { runs: runs(3), current: 2, now: NOW });
  (find(".runnav__now") as HTMLButtonElement).click();
  await new Promise((r) => setTimeout(r));
  const options = findAll(".runnav__list [role=option]");
  assert.equal(options.length, 3);
  (options[0] as HTMLButtonElement).click();
  assert.deepEqual(emitted.jump, [[3]]);
});

test("a long thread adds the timeline of ticks to the same bar", async () => {
  const { find, findAll } = await mount(RunNav, { runs: runs(13), current: 13, now: NOW });
  assert.equal(findAll(".runnav__ticks li").length, 13);
  assert.ok(find(".runnav__bar"));
});
