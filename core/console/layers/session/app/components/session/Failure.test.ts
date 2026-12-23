import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { inLanguage } from "../../../../../test/i18n.ts";
import type { Chat, ChatRun } from "../../utils/chat.ts";
import Failure from "./Failure.vue";

const chat = (result: string): Chat => ({ runs: [], queue: [], waiting: false, last: { result, start: "2026-12-14T08:10:00Z", end: "2026-12-14T08:14:00Z" } as ChatRun });
const props = (more = {}) => ({ status: "failed", chat: chat("API Error: 529 overloaded_error.\nretry later"), clock: () => Date.parse("2026-12-14T17:00:00Z"), ...more });

test("a failed session says what its last run said, at the reader's hour, and what to do, in both languages", async () => {
  const said = async () => { const n = (await mount(Failure, props())).find("[data-test=session-failure]")!; return [n.getAttribute("data-tone"), n.textContent!.trim()]; };
  assert.deepEqual(await said(), ["bad", "Le dernier run a échoué à 09:14 : API Error: 529 overloaded_error. Un message relance un run."]);
  assert.deepEqual(await inLanguage("en", said), ["bad", "The last run failed at 09:14: API Error: 529 overloaded_error. A message starts another run."]);
});

test("another day says the day; a run that said nothing says so; a session that did not fail has no notice", async () => {
  assert.match((await mount(Failure, props({ clock: () => Date.parse("2026-12-16T17:00:00Z") }))).find("p")!.textContent!, /à 14\/12 09:14/);
  assert.match((await mount(Failure, props({ chat: chat("") }))).find("p")!.textContent!, /sans dire pourquoi/);
  assert.equal((await mount(Failure, props({ status: "done" }))).find("p"), null);
});
