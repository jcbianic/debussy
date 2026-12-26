import { test, type TestContext } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { dayNetwork } from "../../utils/boardDay.ts";
import { dayLine as line, BOARDS, DAY } from "../../test/day.ts";
import DaySky from "./DaySky.vue";

/** A canvas that keeps the curves of its last frame (ends, width, strongest alpha) and a clock held by the test, for its own time only.
 *  Once a test: two mocks of one method are not restored to the first. */
function held(t: TestContext) {
  let curves: string[] = [], path = "", alpha = 0, now = 0;
  const pen: Record<string, unknown> = new Proxy({
    clearRect: () => { curves = []; },
    beginPath: () => { path = ""; },
    moveTo: (x: number, y: number) => { path = `${x},${y}`; },
    quadraticCurveTo: (_cx: number, _cy: number, x: number, y: number) => { path += `>${x},${y}`; },
    createLinearGradient: () => { alpha = 0; return { addColorStop: (_at: number, ink: string) => { alpha = Math.max(alpha, Number(ink.match(/\/ ([\d.]+)/)![1])); } }; },
    stroke() { if (path.includes(">")) curves.push(`${path} ${Number((this as { lineWidth: number }).lineWidth).toFixed(2)} ${alpha}`); },
    getImageData: () => ({ data: [1, 2, 3, 255] }),
  } as Record<string, unknown>, { get: (o, k) => o[k as string] ?? (() => {}), set: (o, k, v) => { o[k as string] = v; return true; } });
  t.mock.method(document.createElement("canvas").constructor.prototype, "getContext", () => pen);
  t.mock.method(performance, "now", () => now);
  return { curves: () => [...curves].sort(), later: () => { now += 10_000; } };
}

const day = dayNetwork(DAY, Array.from({ length: 8 }, (_, k) => line(k + 1, { at: `${DAY}T1${k}:00:00Z`, owner: `card:${k + 1}`, actor: `s${k % 3}`, player: `p${k % 3}`, parent: `board:${k % 2 ? "quai" : "forge"}` })), BOARDS);
const ids = [...day.nodes.map((n) => n.id), ...day.groups.map((g) => g.id)];
const spot = (id: string) => ({ x: ids.indexOf(id) * 10, y: (ids.indexOf(id) % 4) * 10 });

/** What is left on the sky once the cursor went through `path` and everything landed. */
async function seen(sky: ReturnType<typeof held>, path: number[], calm: boolean) {
  const s = await mount(DaySky, { net: day, i: path[0]!, width: 900, height: 600, narrow: false, calm, focus: null, spot });
  for (const i of path.slice(1)) await s.set({ i });
  for (const width of [901, 902]) { sky.later(); await s.set({ width }); }
  const curves = sky.curves();
  s.unmount();
  return curves;
}

for (const calm of [true, false]) {
  test(`the links at a minute are the same by the reading and by the cursor, forward or back (calm: ${calm})`, async (t) => {
    const sky = held(t);
    const read = await seen(sky, [0, 1, 2, 3, 4, 5], calm);
    assert.ok(read.length > 0);
    assert.deepEqual(await seen(sky, [5], calm), read);
    assert.deepEqual(await seen(sky, [0, 5], calm), read);
    assert.deepEqual(await seen(sky, [7, 6, 5], calm), read);
  });
}
