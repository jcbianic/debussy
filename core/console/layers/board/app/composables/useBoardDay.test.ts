import { mock, test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, startEach, tick } from "../../../../test/composable.ts";
import { dayCall, dayLine } from "../test/day.ts";
import { useBoardDay } from "./useBoardDay.ts";

startEach(import.meta.url);

const TODAY = new Date(0).toISOString().slice(0, 10);   // the mocked clock starts at the epoch
const line = (id: number, day = TODAY) => dayLine(id, { at: `${day}T00:00:00Z` });
const many = (from: number, to: number, day = TODAY) => Array.from({ length: to - from + 1 }, (_, k) => line(from + k, day));

/** A journal as the gateway reads it: a day's last 500 lines, those before a place, those after one. */
const noCalls = () => gateway.on("GET /api/assignments/calls", []);
const journal = (lines: () => ReturnType<typeof line>[]) => (noCalls(), gateway.on("GET /api/journal", (call: { query?: Record<string, unknown> }) => {
  const q = call.query!;
  if (q.after) return { lines: lines().filter((l) => l.id > Number(q.after)), more: false, day: "" };
  const before = lines().filter((l) => (q.day ? l.at.startsWith(String(q.day)) : l.id < Number(q.before)));
  return { lines: before.slice(-500), more: before.length > 500, day: String(q.day ?? "") };
}));

test("a day of 1200 lines is read in three pages, and nothing of the day before", async () => {
  const held = [...many(1, 10, "1969-12-31"), ...many(11, 1210)];
  journal(() => held);
  const { result, unmount } = await mountComposable(() => useBoardDay(() => TODAY));
  await tick(0);
  assert.equal(result.lines.value!.length, 1200);
  assert.deepEqual(gateway.to("GET /api/journal").map((c) => c.query?.before ?? c.query?.day), [TODAY, 711, 211]);
  await unmount();
});

test("today is followed by the lines after the last one; a past day is never read again", async () => {
  const held = many(1, 3);
  journal(() => held);
  const today = await mountComposable(() => useBoardDay(() => TODAY));
  held.push(line(4));
  await tick(31_000);
  assert.equal(today.result.lines.value!.length, 4);
  assert.equal(gateway.to("GET /api/journal").at(-1)!.query?.after, 4);
  await today.unmount();

  gateway.calls.length = 0;
  const past = await mountComposable(() => useBoardDay(() => "1969-12-31"));
  await tick(61_000);
  assert.equal(gateway.to("GET /api/journal").filter((c) => c.query?.day || c.query?.after).length, 1, "but for the day it points to, having none");
  await past.unmount();
});

test("an empty day that is today is read again until a line comes", async () => {
  const held: ReturnType<typeof line>[] = [];
  journal(() => held);
  const { result, unmount } = await mountComposable(() => useBoardDay(() => TODAY));
  assert.deepEqual(result.lines.value, []);
  held.push(line(1));
  await tick(31_000);
  assert.equal(result.lines.value!.length, 1);
  await unmount();
});

test("a failed read keeps the lines it had and says so", async () => {
  journal(() => many(1, 3));
  const { result, unmount } = await mountComposable(() => useBoardDay(() => TODAY));
  gateway.on("GET /api/journal", () => Promise.reject(gateway.failure(500, "le journal ne répond pas")));
  await tick(31_000);
  assert.equal(result.lines.value!.length, 3);
  assert.match(result.failure.value, /ne répond pas/);
  await unmount();
});

test("the lines written before midnight are read once more after it, then the day is left alone", async () => {
  const held = many(1, 3);
  journal(() => held);
  const { result, unmount } = await mountComposable(() => useBoardDay(() => TODAY));
  held.push(line(4));
  mock.timers.setTime(86_400_000);
  await tick(31_000);
  assert.equal(result.lines.value!.length, 4);
  const reads = gateway.to("GET /api/journal").length;
  await tick(61_000);
  assert.equal(gateway.to("GET /api/journal").length, reads);
  await unmount();
});

test("the calls of the day are read with its lines, and those of a run that ends while it is followed", async () => {
  const held = [dayCall({ skills: { tdd: 1 } })];
  journal(() => many(1, 3));
  gateway.on("GET /api/assignments/calls", () => [...held]);
  const { result, unmount } = await mountComposable(() => useBoardDay(() => TODAY));
  await tick(0);
  assert.equal(result.calls.value.length, 1);
  assert.equal(gateway.to("GET /api/assignments/calls")[0]!.query?.day, TODAY);
  const first = result.calls.value;
  await tick(31_000);
  assert.equal(result.calls.value, first, "the same answer draws nothing again");
  held.push(dayCall({ servers: { github: 1 } }));
  await tick(31_000);
  assert.equal(result.calls.value.length, 2);
  await unmount();
});

test("calls that do not read leave the lines drawn, and say so", async () => {
  journal(() => many(1, 3));
  gateway.on("GET /api/assignments/calls", () => Promise.reject(gateway.failure(500, "les appels ne répondent pas")));
  const { result, unmount } = await mountComposable(() => useBoardDay(() => TODAY));
  await tick(0);
  assert.equal(result.lines.value!.length, 3);
  assert.match(result.failure.value, /ne répondent pas/);
  await unmount();
});

test("an empty day names the last day that has lines, asked then alone", async () => {
  noCalls();
  gateway.on("GET /api/journal", (call: { query?: Record<string, unknown> }) => ({ lines: call.query!.day ? [] : [line(1, "1969-12-20")], more: false, day: call.query!.day ? String(call.query!.day) : "1969-12-20" }));
  const { result, unmount } = await mountComposable(() => useBoardDay(() => "1969-12-31"));
  await tick(0);
  assert.equal(result.latest.value, "1969-12-20");
  await unmount();
});
