import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { inLanguage } from "../../../../../test/i18n.ts";
import { ADVICE, WAITING } from "../../../test/fixtures.ts";
import Waiting from "./Waiting.vue";

test("the foot says in one line that a question waits for the Director, and « Répondre » opens it", async () => {
  const { find, emitted } = await mount(Waiting, { lines: [WAITING] });
  assert.match(find("[data-test=card-waiting]")!.textContent!, /Une question vous attend/);
  (find("[data-test=card-waiting-open]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.open, [[]]);
});

test("several questions are counted", async () => {
  const { find } = await mount(Waiting, { lines: [WAITING, { ...WAITING, id: 20 }] });
  assert.match(find("[data-test=card-waiting]")!.textContent!, /2 questions vous attendent/);
});

test("a line a session answers is not the Director's: it is not counted, and alone it draws nothing", async () => {
  const { find, set } = await mount(Waiting, { lines: [WAITING, ADVICE] });
  assert.match(find("[data-test=card-waiting]")!.textContent!, /Une question vous attend/);
  await set({ lines: [ADVICE] });
  assert.equal(find("[data-test=card-waiting]"), null);
});

test("on another Director's card the question waits for them, by name, in both languages, never « vous » (UX 98)", async () => {
  const said = async (lines = [WAITING]) => (await mount(Waiting, { lines, other: "Théo Marchand" })).find("[data-test=card-waiting] b")!.textContent;
  assert.equal(await said(), "Une question attend Théo Marchand");
  assert.equal(await said([WAITING, { ...WAITING, id: 20 }]), "2 questions attendent Théo Marchand");
  await inLanguage("en", async () => assert.equal(await said(), "A question is waiting for Théo Marchand"));
});
