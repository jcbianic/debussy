import { test } from "node:test";
import assert from "node:assert/strict";
import { mountComposable, shallowRef, startEach, tick } from "../../../../test/composable.ts";
import { dayNetwork } from "../utils/boardDay.ts";
import { dayLine, dayCall, BOARDS, DAY } from "../test/day.ts";
import { useBoardReplay } from "./useBoardReplay.ts";

startEach(import.meta.url);

/** A day of `n` active minutes, one line each. */
const net = (n: number, day = DAY) => dayNetwork(day, Array.from({ length: n }, (_, k) => dayLine(k + 1, { at: `${day}T09:0${k}:00Z` })), BOARDS);
const replay = async (n = 4) => {
  const of = shallowRef(net(n));
  return { of, ...(await mountComposable(() => useBoardReplay(() => of.value))) };
};

test("the day opens at its end; play starts over, walks minute by minute and stops at the last", async () => {
  const { result: r, unmount } = await replay();
  assert.equal(r.i.value, 3);
  r.toggle();
  const seen = [r.i.value];
  for (let k = 0; k < 4; k++) { await tick(780); seen.push(r.i.value); }   // a minute of one exchange holds 780 ms
  assert.deepEqual(seen, [0, 1, 2, 3, 3]);
  assert.equal(r.playing.value, false);
  await unmount();
});

test("a new speed takes at once; moving the cursor pauses", async () => {
  const { result: r, unmount } = await replay();
  r.toggle();
  r.speed.value = 4;
  await tick(195);
  assert.equal(r.i.value, 1);
  r.seek(2);
  assert.equal(r.playing.value, false);
  await tick(2000);
  assert.equal(r.i.value, 2);
  await unmount();
});

test("a hidden tab pauses the replay, and nothing starts it again", async (t) => {
  const { result: r, unmount } = await replay();
  r.toggle();
  let hidden = true;
  t.mock.getter(document, "hidden", () => hidden);   // mocked once: two mocks of one property are not restored to the first
  document.dispatchEvent(new Event("visibilitychange"));
  assert.equal(r.playing.value, false);
  hidden = false;
  document.dispatchEvent(new Event("visibilitychange"));
  await tick(2000);
  assert.equal(r.i.value, 0);
  await unmount();
});

test("at the end the cursor follows the new lines; gone back, it is never brought again", async () => {
  const { of, result: r, unmount } = await replay();
  of.value = net(5);
  assert.equal(r.i.value, 4);
  r.seek(1);
  of.value = net(6);
  assert.equal(r.i.value, 1);
  r.seek(99);
  of.value = net(7);
  assert.equal(r.i.value, 6);
  r.seek(0);
  of.value = net(3, "2026-11-30");
  await tick(0);
  assert.equal(r.i.value, 2, "another day opens at its end");
  await unmount();
});

test("a jump by the hand is said as such, until the day plays or a line comes", async () => {
  const { of, result: r, unmount } = await replay();
  assert.equal(r.sought.value, false);
  r.seek(1);
  assert.equal(r.sought.value, true);
  r.toggle();
  assert.equal(r.sought.value, false);
  r.seek(3);
  of.value = net(5);
  assert.equal(r.sought.value, false);
  await unmount();
});

test("a minute that turns up in the past, the calls of a run that ended, leaves the cursor on the one shown", async () => {
  const { of, result: r, unmount } = await replay();
  r.seek(2);
  of.value = dayNetwork(DAY, of.value.exchanges.flatMap((e) => e.lines), BOARDS, [dayCall({ at: `${DAY}T08:00:00Z`, skills: { tdd: 1 } })]);
  assert.deepEqual([r.i.value, of.value.minutes[r.i.value]], [3, "09:02"]);
  await unmount();
});
