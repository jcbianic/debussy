import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import type { JournalDigest } from "../../utils/journal.ts";
import JournalRhythm from "./JournalRhythm.vue";

const hours = (at: Record<number, number>) => Array.from({ length: 24 }, (_, h) => at[h] ?? 0);
const DIGEST: JournalDigest = {
  days: [
    { day: "2026-11-09", hours: hours({ 9: 8, 10: 4, 14: 1 }), facts: 8, traces: 3, roles: {}, moved: ["card:1", "card:2"], green: ["card:1"], not_green: [], ended: [{ owner: "card:1", owner_name: "Un", end: "success" }], waits: 1, longest: 600 },
    { day: "2026-11-08", hours: hours({}), facts: 0, traces: 0, roles: {}, moved: [], green: [], not_green: [], ended: [], waits: 0, longest: 0 },
  ],
  owners: [], waiting_now: [],
};
const NOW = Date.parse("2026-11-09T15:00:00Z");

test("a row per day, the newest first, each with its 24 cells, its volume and its facts", async () => {
  const { findAll } = await mount(JournalRhythm, { digest: DIGEST, clock: () => NOW });
  const rows = findAll("[data-test=journal-rhythm-day]");
  assert.deepEqual(rows.map((r) => r.getAttribute("data-day")), ["2026-11-09", "2026-11-08"]);
  assert.match(rows[0]!.textContent!, /Aujourd'hui/);
  assert.equal(rows[0]!.querySelectorAll(".journal-heat i").length, 24);
  assert.match(rows[0]!.querySelector(".journal-rhythm__volume")!.textContent!, /11/);   // facts and traces
  assert.match(rows[0]!.querySelector(".journal-facts")!.textContent!, /2 ont bougé.*1.*1 livrée/);
});

test("a cell is darker with more lines, against the busiest hour of the window; an empty hour is plain", async () => {
  const { findAll } = await mount(JournalRhythm, { digest: DIGEST, clock: () => NOW });
  const cells = findAll("[data-test=journal-rhythm-day]")[0]!.querySelectorAll(".journal-heat i");
  const level = (h: number) => Number(cells[h]!.getAttribute("data-level") ?? 0);
  assert.equal(level(9), 4);
  assert.ok(level(10) > level(14) && level(14) > 0);
  assert.equal(level(3), 0);
});

test("a click on a day says which, and a day without a line cannot be asked for", async () => {
  const { findAll, emitted } = await mount(JournalRhythm, { digest: DIGEST, clock: () => NOW });
  const rows = findAll("[data-test=journal-rhythm-day]") as HTMLButtonElement[];
  rows[0]!.click();
  assert.deepEqual(emitted.day, [["2026-11-09"]]);
  assert.equal(rows[1]!.disabled, true);
  rows[1]!.click();
  assert.equal(emitted.day!.length, 1);
});

test("it folds under its title, open unless the page says otherwise (`open`)", async () => {
  const { find, set } = await mount(JournalRhythm, { digest: DIGEST, clock: () => NOW, open: false });
  assert.equal(find(".fold__head")!.getAttribute("aria-expanded"), "false");
  await set({ open: true });
  assert.equal(find(".fold__head")!.getAttribute("aria-expanded"), "true");
});
