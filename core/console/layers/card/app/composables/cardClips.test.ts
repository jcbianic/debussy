import { test } from "node:test";
import assert from "node:assert/strict";
import { shallowRef } from "vue";
import { mountComposable, settle, startEach } from "../../../../test/composable.ts";
import { cardClips } from "./cardClips.ts";

startEach(import.meta.url);

/** A video that keeps the few things the composable reads and calls, and says its events when told. */
function clip(duration: number) {
  const el = Object.assign(new EventTarget(), {
    duration, currentTime: 0, paused: true, plays: 0, rejects: false,
    play() { el.plays++; el.paused = false; return el.rejects ? Promise.reject(new Error("blocked")) : Promise.resolve(); },
    pause() { el.paused = true; },
    tick(to: number) { el.currentTime = to; el.dispatchEvent(new Event("timeupdate")); },
    finish() { el.currentTime = el.duration; el.paused = true; el.dispatchEvent(new Event("ended")); },
  });
  return el;
}
const mount = async (...els: ReturnType<typeof clip>[]) => {
  const list = shallowRef(els);
  const m = await mountComposable(() => cardClips(() => list.value as unknown as HTMLVideoElement[]));
  return { ...m, list };
};

test("507:C2 one toggle plays both clips and the next pauses both; a refused play() is absorbed", async () => {
  const [a, b] = [clip(20), clip(10)];
  const { result, unmount } = await mount(a, b);
  result.toggle();
  assert.deepEqual([a.paused, b.paused, result.playing.value], [false, false, true]);
  result.toggle();
  assert.deepEqual([a.paused, b.paused, result.playing.value], [true, true, false]);
  a.rejects = true;
  assert.doesNotThrow(() => result.toggle());
  await settle();
  await unmount();
});

test("507:C2 seek puts each clip at the instant, or at its own end when it is shorter; the clock is the longest clip's", async () => {
  const [a, b] = [clip(20), clip(10)];
  const { result, unmount } = await mount(a, b);
  result.seek(8);
  assert.deepEqual([a.currentTime, b.currentTime, result.at.value, result.length.value], [8, 8, 8, 20]);
  result.seek(12);
  assert.deepEqual([a.currentTime, b.currentTime, result.ended.value], [12, 10, [null, 10]]);
  result.seek(3);
  assert.deepEqual(result.ended.value, [null, null]);
  await unmount();
});

test("507:C2 the drift of the playing clip past 0.3 s is set right and one of 0.2 s is left", async () => {
  const [a, b] = [clip(20), clip(20)];
  const { result, unmount } = await mount(a, b);
  result.toggle();
  b.currentTime = 4.5;
  a.tick(5);
  assert.equal(b.currentTime, 5);
  b.currentTime = 4.8;
  a.tick(5);
  assert.equal(b.currentTime, 4.8);
  assert.equal(result.at.value, 5);
  await unmount();
});

test("507:C2 the shorter clip stops on its last frame while the other goes on; the end of the longest pauses all and the next play starts again at 0", async () => {
  const [a, b] = [clip(20), clip(10)];
  const { result, unmount } = await mount(a, b);
  result.toggle();
  b.finish();
  assert.deepEqual([result.ended.value, result.playing.value, a.paused], [[null, 10], true, false]);
  a.finish();
  assert.deepEqual([result.playing.value, a.paused, b.paused, result.at.value], [false, true, true, 20]);
  result.toggle();
  assert.deepEqual([a.currentTime, b.currentTime, result.ended.value, result.playing.value], [0, 0, [null, null], true]);
  await unmount();
});

test("507:C2 a lone clip is enough, and new panes pause everything at 0", async () => {
  const a = clip(15);
  const { result, list, unmount } = await mount(a);
  result.toggle();
  a.tick(6);
  assert.equal(result.at.value, 6);
  const next = clip(15);
  list.value = [next];
  await settle();
  assert.deepEqual([a.paused, result.playing.value, result.at.value], [true, false, 0]);
  await unmount();
});

test("507:C2 the same video elements on another src (the next capture) pause everything at 0 and bind the new clip again", async () => {
  const a = clip(5);
  const key = shallowRef("one");
  const list = shallowRef([a]);
  const { result, unmount } = await mountComposable(() => cardClips(() => list.value as unknown as HTMLVideoElement[], () => key.value));
  result.toggle();
  a.finish();
  assert.deepEqual([result.playing.value, result.at.value], [false, 5]);
  result.toggle();
  a.tick(2);
  key.value = "two";   // the pane keeps its <video>: only its src changes, and the browser pauses it
  a.paused = true;
  await settle();
  assert.deepEqual([result.playing.value, result.at.value, result.ended.value], [false, 0, [null]]);
  result.toggle();
  assert.deepEqual([a.paused, result.playing.value], [false, true]);
  await unmount();
});
