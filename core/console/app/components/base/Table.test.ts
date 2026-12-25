import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { idling } from "../../../test/idle.ts";
import { mount } from "../../../test/mount.ts";
import { h, type Component } from "vue";
import { listsDrawnTo } from "../../utils/fromTop.ts";
import Table from "./Table.vue";

const COLUMNS = [{ id: "n", label: "N" }];
type Row = { n: number; says?: string };
const rows = (n: number): Row[] => Array.from({ length: n }, (_, i) => ({ n: i + 1 }));
const table = (props: Record<string, unknown>, slots?: Record<string, (p: { row: Row }) => unknown>) => mount(Table as unknown as Component, { columns: COLUMNS, rowKey: (r: Row) => r.n, ...props }, slots as never);

test("a column's hint is read on its header, and a column without one has none", async () => {
  const columns = [{ id: "a", label: "A", hint: "ce que A veut dire" }, { id: "b", label: "B" }];
  const { findAll } = await mount(Table as unknown as Component, { rows: [{ a: 1, b: 2 }], columns, rowKey: () => 1 });
  const [a, b] = findAll("th");
  assert.equal(a!.getAttribute("title"), "ce que A veut dire");
  assert.equal(b!.getAttribute("title"), null);
});

test("a cell is its column's slot, or what the row says under the column's name when it has none, or draws nothing", async () => {
  const columns = [{ id: "n", label: "N", align: "end" }, { id: "says", label: "" }];
  const { findAll } = await table({ rows: [{ n: 1, says: "un" }, { n: 2 }], columns }, { "cell-n": ({ row }) => (row.n === 1 ? h("b", `n° ${row.n}`) : null) });
  assert.deepEqual(findAll("td").map((d) => [d.textContent, d.getAttribute("data-align"), d.getAttribute("data-l")]), [["n° 1", "end", "N"], ["un", null, null], ["2", "end", "N"], ["", null, null]]);
});

test("a click on a row of a table to choose from says the row; one on another table says nothing", async () => {
  const { find, emitted, set } = await table({ rows: rows(2), rowAttrs: (r: Row) => ({ "data-test": `row-${r.n}` }) });
  const second = () => (find("[data-test=row-2]") as HTMLElement).click();
  second();
  await set({ selectable: true });
  second();
  assert.deepEqual(emitted.select, [[{ n: 2 }]]);
});

test("a long table is drawn from its first fifty rows, which alone set its columns, then whole", async (t) => {
  idling(t);
  const { findAll } = await table({ rows: rows(120) });
  const first = findAll("tbody tr").length;
  assert.equal(first, 50);
  const css = readFileSync(new URL("../../assets/css/components/base.css", import.meta.url), "utf8");
  assert.match(css, new RegExp(`^\\.table :where\\(tbody tr:nth-child\\(n \\+ ${first + 1}\\)\\) td \\{ max-width: 0; `, "m"));
  await listsDrawnTo();
  assert.equal(findAll("tbody tr").length, 120);
});

test("a table that has more rows asks for them once its last one is drawn and near the screen, at each lot that comes", async (t) => {
  idling(t);
  const before = globalThis.IntersectionObserver;
  t.after(() => { globalThis.IntersectionObserver = before; });
  const watched = new Set<Element>();
  let say: (seen: { isIntersecting: boolean; target: Element }[]) => void = () => {};
  Object.assign(globalThis, { IntersectionObserver: class { constructor(f: typeof say) { say = f; } observe(el: Element) { watched.add(el); } unobserve(el: Element) { watched.delete(el); } disconnect() { watched.clear(); } } });
  const near = () => say([...watched].map((target) => ({ isIntersecting: true, target })));
  const { set, emitted } = await table({ rows: rows(50), more: true });
  assert.deepEqual([[...watched].map((r) => r.textContent), emitted.further], [["50"], undefined]);
  near();
  assert.equal(emitted.further!.length, 1);
  await set({ rows: rows(150) });
  assert.equal(watched.size, 0, "its rows are not all drawn");
  await listsDrawnTo();
  assert.deepEqual([...watched].map((r) => r.textContent), ["150"]);
  near();
  await set({ rows: rows(170), more: false });
  await listsDrawnTo();
  assert.deepEqual([watched.size, emitted.further!.length], [0, 2]);
});

test("a read that changed one row draws that row again alone, and rows that come below those that come", async () => {
  const drawn: number[] = [];
  const cells = { "cell-n": ({ row }: { row: Row }) => { drawn.push(row.n); return String(row.n); } };
  const held = rows(5);
  const { set } = await table({ rows: held }, cells);
  drawn.length = 0;
  await set({ rows: held.map((r) => (r.n === 3 ? { ...r, says: "trois" } : r)) });
  assert.deepEqual(drawn, [3]);
  drawn.length = 0;
  await set({ rows: [...held.filter((r) => r.n !== 3), { n: 3 }, { n: 6 }] });
  assert.deepEqual(drawn, [3, 6]);
});
