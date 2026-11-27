import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import ThreadPane from "./ThreadPane.vue";

const persona = { id: "air", name: "Air", has_face: false };
const base = { title: "Découper les PR", session: "s1", chat: null, error: false, now: 0, persona };

test("the pane names the thread, leads to its session's page, and has no composer: it is read, not written", async () => {
  const { find } = await mount(ThreadPane, base);
  assert.equal(find("[data-test=thread-title]")!.textContent, "Découper les PR");
  assert.equal(find("[data-test=thread-page]")!.getAttribute("href"), "/observability/sessions/s1");
  assert.equal(find("[data-test=talk]"), null);
  assert.equal(find("form"), null);
});

test("while the conversation is read it says so; a read that failed says so too and is never an empty chat", async () => {
  const reading = await mount(ThreadPane, base);
  assert.ok(reading.find("[data-test=thread-reading]"));
  const failed = await mount(ThreadPane, { ...base, error: true });
  assert.ok(failed.find("[data-test=thread-failed]"));
  assert.equal(failed.find("[data-test=thread-reading]"), null);
});

test("the cross asks to close it", async () => {
  const { find, emitted } = await mount(ThreadPane, base);
  (find("[data-test=thread-close]") as HTMLElement).click();
  assert.deepEqual(emitted.close, [[]]);
});
