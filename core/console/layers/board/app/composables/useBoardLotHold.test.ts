// The lot's page holds what the Director reads (card 635): a part above, out of sight, that changes height moves the page by as much. On a stand-in of ResizeObserver.
import { test } from "node:test";
import assert from "node:assert/strict";
import { shallowRef } from "vue";
import { mountComposable, startEach } from "../../../../test/composable.ts";
import { useBoardLotHold } from "./useBoardLotHold.ts";

startEach(import.meta.url);

/** A part of the page, and what follows it, `gap` under its end (negative: it starts higher, so beside it). */
const part = (height: number, bottom: number, gap = 0) => {
  const box = { height, bottom };
  return { box, getBoundingClientRect: () => ({ ...box }), nextElementSibling: { getBoundingClientRect: () => ({ top: box.bottom + gap }) } } as unknown as HTMLElement & { box: typeof box };
};
const resize = (el: HTMLElement & { box: { height: number; bottom: number } }, height: number) => { el.box.bottom += height - el.box.height; el.box.height = height; };

/** What the page moved by when `el` goes from 100 to `to` high under the hold. */
async function movedBy(el: ReturnType<typeof part>, to: number) {
  let seen: (entries: { target: Element }[]) => void = () => {};
  const g = globalThis as Record<string, unknown>;
  const before = { ResizeObserver: g.ResizeObserver, window: g.window, document: g.document };
  const moved: number[] = [];
  g.ResizeObserver = class { constructor(f: typeof seen) { seen = f; } observe(target: Element) { seen([{ target }]); } disconnect() {} };
  try {
    const held = await mountComposable(() => useBoardLotHold(shallowRef<HTMLElement>(el)));
    g.window = { scrollBy: (_x: number, y: number) => { moved.push(y); } };
    g.document = { querySelector: () => null };
    resize(el, to);
    seen([{ target: el }]);
    Object.assign(g, { window: before.window, document: before.document });
    await held.unmount();
  } finally { Object.assign(g, before); }
  return moved;
}

test("635:C8 a part above the view that changes height moves the page by as much", async () => {
  assert.deepEqual(await movedBy(part(100, -20), 130), [30]);
  assert.deepEqual(await movedBy(part(100, -20), 80), [-20]);
});

test("635:C8 a part in sight moves nothing, nor one beside what follows it", async () => {
  assert.deepEqual(await movedBy(part(100, 400), 130), []);
  assert.deepEqual(await movedBy(part(100, -20, -280), 130), []);   // what follows starts higher than it ends: side by side
});
