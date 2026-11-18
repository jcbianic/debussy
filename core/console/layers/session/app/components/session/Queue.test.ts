import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { stubClipboard } from "../../../../../test/clipboard.ts";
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

test("a waiting message is drawn by its sender too, outlined all the same", async () => {
  const from = { ...waiting("Du nouveau."), sender: "s9", sender_name: "alpha" };
  const who = { director: { name: "jc", has_avatar: false }, agents: { s9: { id: "lead", name: "Ravel", has_face: false, function: "" } } };
  const { findAll } = await mount(Queue, { session: "s", queue: [waiting("Moi."), from], who });
  assert.deepEqual(findAll(".chat__said").map((m) => [m.getAttribute("data-side"), m.querySelector(".persona__head b")?.textContent]), [["right", "jc"], ["left", "Ravel"]]);
  assert.deepEqual(findAll("[data-test=bubble]").map((b) => [b.getAttribute("data-side"), b.getAttribute("data-wait")]), [["out", "true"], ["other", "true"]]);
});

test("each waiting message has a button that copies its text", async () => {
  const { findAll } = await mount(Queue, { session: "s", queue: [waiting("Et le CHANGELOG."), waiting("Et les docs.")] });
  assert.equal(findAll("[data-test=bubble-copy]").length, 2);
  const written = await stubClipboard(() => (findAll("[data-test=bubble-copy]")[1] as HTMLElement).click());
  assert.deepEqual(written, ["Et les docs."]);
});
