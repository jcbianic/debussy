import { test } from "node:test";
import { h } from "vue";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import ChangeQueue from "./ChangeQueue.vue";

const QUEUE = [{ path: "a.py", line: 3, side: "new" as const, text: "un" }, { path: "gone.py", line: 4, end_line: 6, side: "new" as const, text: "deux" }];
const present = (path: string) => path === "a.py";

test("each entry is a button that asks to go to its comment, by its index", async () => {
  const { findAll, emitted } = await mount(ChangeQueue, { queue: QUEUE, present });
  const goto = findAll("[data-test=card-queued-goto]") as HTMLButtonElement[];
  assert.equal(goto.length, 2);
  assert.match(goto[0]!.textContent!, /a\.py:3/);
  assert.equal(goto[0]!.disabled, false);
  goto[0]!.click();
  assert.deepEqual(emitted.goto, [[0]]);
});

test("the entry of a file that is not in the diff cannot be clicked, and its title says why", async () => {
  const { findAll, emitted } = await mount(ChangeQueue, { queue: QUEUE, present });
  const gone = findAll("[data-test=card-queued-goto]")[1] as HTMLButtonElement;
  assert.equal(gone.disabled, true);
  assert.match(gone.title, /plus dans le diff/);
  gone.click();
  assert.equal(emitted.goto, undefined);
});

test("with no way to tell, every entry can be clicked", async () => {
  const { findAll } = await mount(ChangeQueue, { queue: QUEUE });
  assert.deepEqual((findAll("[data-test=card-queued-goto]") as HTMLButtonElement[]).map((b) => b.disabled), [false, false]);
});

test("modifying and removing still work beside the button", async () => {
  const { findAll, find, emitted, set } = await mount(ChangeQueue, { queue: QUEUE, present });
  (findAll("[data-test=card-queued-discard]")[1] as HTMLButtonElement).click();
  assert.deepEqual(emitted.discard, [[1]]);
  (findAll("[data-test=card-queued-edit]")[0] as HTMLButtonElement).click();
  await set({});
  const ta = find("[data-test=card-queued] textarea") as HTMLTextAreaElement;
  ta.value = "uno";
  ta.dispatchEvent(new Event("input"));
  await set({});
  (find("[data-test=card-queued-save]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.amend?.[0]?.slice(0, 2), [0, "uno"]);
});

test("332:C1 the entry of a comment on a whole file shows its path alone, with no line", async () => {
  const { findAll } = await mount(ChangeQueue, { queue: [{ path: "a.py", line: 0, side: "new" as const, text: "le fichier" }, QUEUE[0]!] });
  const goto = findAll("[data-test=card-queued-goto]").map((b) => b.textContent!.trim());
  assert.deepEqual(goto, ["a.py", "a.py:3"]);
});

test("545:C11 the slot `publish` is drawn after the button that sends the queue", async () => {
  const { find } = await mount(ChangeQueue, { queue: [QUEUE[0]!] }, { publish: () => h("i", { "data-test": "slotted" }) });
  assert.equal(find("[data-test=card-queue-send]")!.nextElementSibling?.getAttribute("data-test"), "slotted");
});

test("560:C5 the slot `finish` stands in for the button that sends the queue, which is its default", async () => {
  const none = await mount(ChangeQueue, { queue: [QUEUE[0]!] });
  assert.ok(none.find("[data-test=card-queue-send]"));
  const { find } = await mount(ChangeQueue, { queue: [QUEUE[0]!] }, { finish: () => h("i", { "data-test": "slotted" }) });
  assert.equal(find("[data-test=card-queue-send]"), null);
  assert.ok(find("[data-test=slotted]"));
});
