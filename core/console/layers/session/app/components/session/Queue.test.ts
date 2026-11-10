import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Queue from "./Queue.vue";

const waiting = (body: string) => ({ id: null, at: "2026-11-08T14:36:00Z", sender: "director", sender_name: "director", body, state: "pending" as const, run: "", files: [] });

test("the messages no run has read yet wait outlined, under the run to come", async () => {
  const { find, findAll } = await mount(Queue, { session: "s", queue: [waiting("Et le CHANGELOG."), waiting("Et les docs.")] });
  assert.match(find(".chat__label")?.textContent ?? "", /prochain run.*2 messages en attente/);
  assert.deepEqual(findAll("[data-test=bubble]").map((b) => [b.textContent, b.getAttribute("data-wait")]), [["Et le CHANGELOG.", "true"], ["Et les docs.", "true"]]);
  assert.match(find(".chat__seen")?.textContent ?? "", /pas encore lu, le prochain run le lira/);
});

test("nothing is drawn when no message waits", async () => {
  const { find } = await mount(Queue, { session: "s", queue: [] });
  assert.equal(find(".chat__run"), null);
});
