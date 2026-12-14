import { test } from "node:test";
import assert from "node:assert/strict";
import { SIGNS, hubOf, type Landmark } from "./hub.ts";
import type { NavItem, NavSection } from "./nav.ts";

const item = (id: string): NavItem => ({ id, to: `/${id}`, match: `/${id}`, label: id, icon: "i-lucide-box" });
const SECTIONS: NavSection[] = [
  { id: "home", items: [item("home"), item("extension-probe"), item("plan")] },
  { id: "boards", items: [item("board-a"), item("board-b")] },
  { id: "operation", items: [item("organisation"), item("library"), item("observability"), item("instance-steward")] },
];
const HUNG: Record<string, Landmark> = { home: "house", plan: "moon", library: "peaks", observability: "boat", organisation: "heron" };
const hang = (i: NavItem, s: NavSection) => (s.id === "boards" ? "bank" : HUNG[i.id]);

test("each entry hangs where it is told, the boards together on the bank, the signs in the landmarks' order", () => {
  const { signs } = hubOf(SECTIONS, [], hang);
  assert.deepEqual(signs.map((s) => [s.landmark, s.items.map((i) => i.id)]), [
    ["house", ["home"]], ["moon", ["plan"]], ["peaks", ["library"]], ["bank", ["board-a", "board-b"]], ["boat", ["observability"]], ["heron", ["organisation"]],
  ]);
  assert.deepEqual(signs[0]!.mark, { x: 212, y: 277, side: "up" }, "above the house's roof");
});

test("what hangs nowhere waits on the shore, in the sidebar's order, before the foot's links", () => {
  const { shore } = hubOf(SECTIONS, [item("instance"), item("extensions")], hang);
  assert.deepEqual(shore.map((i) => i.id), ["extension-probe", "instance-steward", "instance", "extensions"]);
});

test("a landmark nothing hangs on shows no sign: no board, no bank", () => {
  const { signs } = hubOf([SECTIONS[0]!, { id: "boards", items: [] }], [], hang);
  assert.deepEqual(signs.map((s) => s.landmark), ["house", "moon"]);
});

// The window as the CSS draws it (curtain.css): the scale, the world's corner, each tag at its landmark, the legend at the bottom. A tag is
// estimated large: 300 px wide (an icon, a label, a count, a key), a row of 18 px and the link's padding, the bank's five boards, every frame
// and ring around it; the legend 820 px wide (the name, Resume, three links of the shore, the hint), two rings.
const shows = (w: number, h: number) => SIGNS.split(", ").some((c) => [...c.matchAll(/(min|max)-(width|height): (\d+)px/g)].every(([, mm, dim, v]) => {
  const at = dim === "width" ? w : h;
  return mm === "min" ? at >= Number(v) : at <= Number(v);
}));
type Box = { left: number; right: number; top: number; bottom: number; what: string };
const overlap = (a: Box, b: Box) => a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;
function boxes(w: number, h: number): Box[] {
  const px = Math.max(2, Math.ceil(Math.max(w / 480, h / 432))), sw = 480 * px;
  const left = Math.round(Math.min(0, Math.max(w - sw, w / 2 - 240 * px))), top = Math.round(Math.min(0, Math.max(h - sw * 432 / 480, 0.45 * h - 255 * px)));
  const frame = 4 * px;   // the tag's border and its two rings
  const out: Box[] = hubOf(SECTIONS, [], hang).signs.map(({ landmark: what, mark: m }) => {
    const rows = what === "bank" ? 5 : 1, tagW = 300, tagH = rows * (18 + 2 * px) + 2 * px;
    const x = left + m.x * px, y = top + m.y * px, from = x - (m.end ? 0.88 : 0.2) * tagW;
    const post = ((m.reach ?? 10) + 1) * px;
    const [t, b] = m.side === "up" ? [y - post - tagH, y - post] : [y + post, y + post + tagH];
    return { what, left: from - frame, right: from + tagW + frame, top: t - frame, bottom: b + frame };
  });
  const legendW = Math.min(w - 32, 820), legendB = h - Math.max(0.04 * h, 6 * px);
  out.push({ what: "legend", left: (w - legendW) / 2 - 2 * px, right: (w + legendW) / 2 + 2 * px, top: legendB - (18 + 2 * px) - 6 * px, bottom: legendB + 2 * px });
  return out;
}

function assertFits(w: number, h: number) {
  const all = boxes(w, h);
  for (const b of all) assert.ok(b.left >= 0 && b.right <= w && b.top >= 0 && b.bottom <= h, `${w}x${h}: the ${b.what} leaves the window (${JSON.stringify(b)})`);
  for (const [i, a] of all.entries()) for (const b of all.slice(i + 1)) assert.ok(!overlap(a, b), `${w}x${h}: the ${a.what} covers the ${b.what}`);
}

test("in every window SIGNS matches, each sign shows whole, clear of the others and of the legend", () => {
  let checked = 0;
  for (let w = 1100; w <= 3900; w += 9) for (let h = 600; h <= 3500; h += 13) {
    if (!shows(w, h)) continue;
    assertFits(w, h);
    checked++;
  }
  assert.ok(checked > 5000, `the grid covers the windows of the signs (${checked})`);
  for (const [w, h] of [[1280, 720], [1366, 768], [1440, 900], [1536, 864], [1600, 900], [1680, 1050], [1920, 1080], [2560, 1440], [3840, 2160]] as const) assert.ok(shows(w, h), `${w}x${h} hangs the signs`);
  for (const [w, h] of [[1280, 720], [1366, 768], [1440, 900], [1536, 864], [1600, 900], [1680, 1050], [1920, 1080], [2560, 1440], [3840, 2160]] as const) assertFits(w, h);   // the common windows, whatever the grid's step
  for (const k of [3, 4, 5, 6, 7, 8]) for (const [w, h] of [[Math.max(384 * k, 480 * (k - 1) + 1), 200 * k], [480 * k, 432 * k]] as const) { assert.ok(shows(w, h), `${w}x${h} hangs the signs`); assertFits(w, h); }   // the corners of each scale
  for (const [w, h] of [[390, 844], [1024, 768], [3440, 1440], [1280, 1600]] as const) assert.ok(!shows(w, h), `${w}x${h} stands them in a column`);
});
