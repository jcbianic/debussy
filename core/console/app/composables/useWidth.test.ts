import { test } from "node:test";
import assert from "node:assert/strict";
import { createApp, defineComponent, nextTick, shallowRef, type Ref } from "vue";
import { useWidth } from "./useWidth.ts";

test("the width of an element, rounded, followed until the unmount", async () => {
  let resized!: (entries: { contentRect: { width: number } }[]) => void;
  const calls: unknown[] = [];
  const was = globalThis.ResizeObserver;
  (globalThis as Record<string, unknown>).ResizeObserver = class { constructor(seen: typeof resized) { resized = seen; } observe(e: unknown) { calls.push(e); } disconnect() { calls.push("disconnect"); } };
  try {
    const el = shallowRef<HTMLElement | null>(null), seen = {} as HTMLElement;
    let width!: Ref<number>;
    const app = createApp(defineComponent({ setup() { width = useWidth(el); return () => null; } }));
    app.mount(document.createElement("div"));
    assert.equal(width.value, 0);
    el.value = seen;
    await nextTick();
    assert.deepEqual(calls, [seen]);
    resized([{ contentRect: { width: 412.6 } }]);
    assert.equal(width.value, 413);
    app.unmount();
    assert.deepEqual(calls, [seen, "disconnect"]);
  } finally { globalThis.ResizeObserver = was; }
});
