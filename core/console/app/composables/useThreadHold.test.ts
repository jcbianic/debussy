import { test } from "node:test";
import assert from "node:assert/strict";
import { mountComposable, startEach, tick } from "../../test/composable.ts";
import { useThreadHold } from "./useThreadHold.ts";

startEach(import.meta.url);

const row = (key: string) => ({ key, trace: "closed" }) as never;
const mouse = { type: "pointermove", pointerType: "mouse" };
const left = { type: "pointerleave", pointerType: "mouse" };
const open = () => mountComposable(() => useThreadHold());

test("631:C6 the order is the one of the first act, and every row touched is held", async () => {
  const { result, unmount } = await open();
  result.take(["a", "b"], row("a"));
  result.take(["b", "a"], row("b"));
  assert.deepEqual(result.hold.value!.order, ["a", "b"]);
  assert.deepEqual(Object.keys(result.hold.value!.gone), ["a", "b"]);
  await unmount();
});

test("631:C6 with the pointer out of the list the row leaves 700 ms after it left", async () => {
  const { result, unmount } = await open();
  result.pointer(mouse);
  result.take(["a"], row("a"));
  await tick(1000);
  assert.ok(result.hold.value, "the pointer is in the list");
  result.pointer(left);
  await tick(699);
  assert.ok(result.hold.value);
  await tick(1);
  assert.equal(result.hold.value, null);
  result.take(["a"], row("a"));   // by the keyboard: 700 ms after the act
  await tick(700);
  assert.equal(result.hold.value, null);
  await unmount();
});

test("631:C6 in the list nothing leaves while the pointer moves; 3 s at rest and it does", async () => {
  const { result, unmount } = await open();
  result.pointer(mouse);
  result.take(["a"], row("a"));
  for (let i = 0; i < 4; i++) { await tick(2000); result.pointer(mouse); }
  assert.ok(result.hold.value);
  await tick(2999);
  assert.ok(result.hold.value);
  await tick(1);
  assert.equal(result.hold.value, null);
  await unmount();
});

test("631:C6 by a finger it leaves 3 s after the last touch, though the finger left the list", async () => {
  const { result, unmount } = await open();
  result.pointer({ type: "pointerdown", pointerType: "touch" });
  result.take(["a"], row("a"));
  result.pointer({ type: "pointerleave", pointerType: "touch" });
  await tick(2999);
  assert.ok(result.hold.value);
  await tick(1);
  assert.equal(result.hold.value, null);
  await unmount();
});

test("631:C6 releasing lets everything go at once", async () => {
  const { result, unmount } = await open();
  result.take(["a"], row("a"));
  result.release();
  assert.equal(result.hold.value, null);
  await unmount();
});

test("631:C6 nothing leaves while the lists are being read again: the delay starts once they are", async () => {
  const { result, unmount } = await open();
  result.take(["a"], row("a"));
  let read!: () => void;
  const reading = result.during(new Promise<void>((done) => { read = done; }));
  await tick(5000);
  assert.ok(result.hold.value);
  read();
  await reading;
  await tick(699);
  assert.ok(result.hold.value);
  await tick(1);
  assert.equal(result.hold.value, null);
  await unmount();
});

test("631:C7 while a conversation is read the order does not move, though the rows touched still leave; thawed, it moves again", async () => {
  const { result, unmount } = await open();
  result.freeze(["a", "b"]);
  assert.deepEqual(result.hold.value, { order: ["a", "b"], gone: {} });
  result.take(["b", "a"], row("a"));
  assert.deepEqual(result.hold.value!.order, ["a", "b"]);
  await tick(3000);
  assert.deepEqual(result.hold.value, { order: ["a", "b"], gone: {} });
  result.thaw();
  assert.equal(result.hold.value, null);
  await unmount();
});
