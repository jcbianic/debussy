import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import Learn from "./Learn.vue";

const props = (over = {}) => ({ open: true, last: 10, message: "", ended: 64 as number | undefined, from: "board:flux", fromName: "Flux", target: "Medicis", busy: false, failure: "", ...over });
const input = (find: (s: string) => Element | null) => find("[data-test=board-learn-last]") as HTMLInputElement;
const typed = async (find: (s: string) => Element | null, v: string) => {
  input(find).value = v;
  input(find).dispatchEvent(new Event("change"));
  await nextTick();
};

test("a number out of bounds comes back to 1 or to 100", async () => {
  const { find, emitted } = await mount(Learn, props());
  await typed(find, "0");
  assert.equal(input(find).value, "1");
  await typed(find, "500");
  assert.equal(input(find).value, "100");
  assert.deepEqual(emitted["update:last"], [[1], [100]]);
});

test("the count says out of how many ended, or that all of them are read, and nothing while unread", async () => {
  const tally = async (over: object) => (await mount(Learn, props(over))).find("[data-test=board-learn-tally]")?.textContent?.trim();
  assert.equal(await tally({}), "sur 64 terminées");
  assert.equal(await tally({ ended: 3 }), "toutes : 3 terminées");
  assert.equal(await tally({ ended: 1 }), "toutes : 1 terminée");
  assert.equal(await tally({ ended: undefined }), undefined);
});

test("minus is off at 1 and plus at 100; each steps by one", async () => {
  const off = async (last: number) => {
    const { find } = await mount(Learn, props({ last }));
    return ["less", "more"].map((b) => (find(`[data-test=board-learn-${b}]`) as HTMLButtonElement).disabled);
  };
  assert.deepEqual(await off(1), [true, false]);
  assert.deepEqual(await off(100), [false, true]);
  const { find, emitted } = await mount(Learn, props());
  (find("[data-test=board-learn-more]") as HTMLElement).click();
  await nextTick();
  assert.deepEqual(emitted["update:last"], [[11]]);
});

test("it is sent with no remark, and says why it was refused", async () => {
  const { find, emitted } = await mount(Learn, props({ failure: "Aucune carte terminée." }));
  find("[data-test=board-learn]")!.closest("form")!.dispatchEvent(new Event("submit"));
  assert.equal(emitted.submit?.length, 1);
  assert.match(document.body.textContent!, /Aucune carte terminée\./);
});

test("while it is sent, Ctrl+Enter in the remark asks no second card", async () => {
  const { find, emitted } = await mount(Learn, props({ busy: true }));
  find("[data-test=board-learn-remark]")!.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", ctrlKey: true, bubbles: true }));
  assert.equal(emitted.submit, undefined);
});
