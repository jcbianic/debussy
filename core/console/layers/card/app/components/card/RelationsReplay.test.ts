import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { relationsFixture } from "../../../../../test/relations.ts";
import RelationsReplay from "./RelationsReplay.vue";

const { staircase, message, T, deposit } = relationsFixture;
const start = Date.parse(T(0)), end = Date.parse(T(59));
const at = (min: number) => Date.parse(T(min));

/** The frames of the clock, by hand: `frame(ms)` runs the next one at that time. */
function clock() {
  const queue = new Map<number, (t: number) => void>();
  let id = 0;
  globalThis.requestAnimationFrame = ((f: (t: number) => void) => { queue.set(++id, f); return id; }) as never;
  globalThis.cancelAnimationFrame = ((n: number) => { queue.delete(n); }) as never;
  return { frame: (t: number) => { const f = [...queue.values()]; queue.clear(); f.forEach((g) => g(t)); }, waiting: () => queue.size };
}
const last = (emitted: Record<string, unknown[][]>) => emitted["update:at"]!.at(-1)![0] as number | null;

test("live, the frieze says the card as it is; at a time, the time and how many agents are in", async () => {
  const { find, set } = await mount(RelationsReplay, { relations: staircase(), at: null, end });
  assert.equal(find("[data-test=replay-time]")!.textContent!.replace(/\s+/g, " ").trim(), "11:59 · instantané · 3/3 agents");
  assert.equal(find("[data-test=replay-play]")!.textContent!.trim(), "▶ Rejouer");
  await set({ at: at(16) });
  assert.equal(find("[data-test=replay-time]")!.textContent!.replace(/\s+/g, " ").trim(), "11:16 · lecture · 2/3 agents");
  assert.equal(find("[data-test=replay-play]")!.textContent!.trim(), "▶ Lire");
});

test("one numbered ring per entry, at the colour of its role, the ones to come drawn apart; a trait per message", async () => {
  const r = staircase();
  const { findAll } = await mount(RelationsReplay, { relations: r, at: at(16), end });
  const ticks = findAll("[data-test=replay-tick]");
  assert.deepEqual(ticks.map((t) => t.textContent!.trim()), ["1", "2", "3"]);
  assert.deepEqual(ticks.map((t) => t.hasAttribute("data-future")), [false, false, true]);
  assert.equal(findAll("[data-test=replay-msg]").length, r.messages.length);
});

test("Replay runs the card in 22 s from the start, then comes back to live; Pause keeps the time", async () => {
  const tick = clock();
  const { find, emitted, set } = await mount(RelationsReplay, { relations: staircase(), at: null, end });
  (find("[data-test=replay-play]") as HTMLElement).click();
  tick.frame(1000);                 // the first frame sets the origin
  assert.equal(last(emitted), start);
  tick.frame(1000 + 11000);         // half of 22 s
  assert.equal(last(emitted), start + (end - start) / 2);
  await set({ at: last(emitted) });
  assert.equal(find("[data-test=replay-play]")!.textContent!.trim(), "❚❚ Pause");
  (find("[data-test=replay-play]") as HTMLElement).click();
  await set({});
  const n = emitted["update:at"]!.length;
  assert.equal(tick.waiting(), 0, "paused: no frame waits");
  assert.equal(emitted["update:at"]!.length, n);
  assert.equal(find("[data-test=replay-play]")!.textContent!.trim(), "▶ Lire");
  (find("[data-test=replay-play]") as HTMLElement).click();   // Lire: from where it stood
  tick.frame(50000);
  tick.frame(50000 + 11000);
  assert.equal(last(emitted), null, "the end is live again");
  assert.equal(tick.waiting(), 0, "nothing runs when it is over");
});

test("the cursor is a range the keyboard reaches; its end is live", async () => {
  const { find, emitted } = await mount(RelationsReplay, { relations: staircase(), at: null, end });
  const range = find("[data-test=replay-cursor]") as HTMLInputElement;
  assert.equal(range.getAttribute("type"), "range");
  assert.ok(range.getAttribute("aria-label"));
  range.value = "500"; range.dispatchEvent(new Event("input", { bubbles: true }));
  assert.equal(last(emitted), start + (end - start) / 2);
  range.value = "1000"; range.dispatchEvent(new Event("input", { bubbles: true }));
  assert.equal(last(emitted), null);
});


test("a deposit is a small square on the frieze, apart from the traits of the messages and the rings of the entries", async () => {
  const r = staircase();
  r.messages.push(deposit("j1", "assignment:2", "spec", 1, 8), deposit("j2", "assignment:1", "spec", 2, 30));
  const { findAll, set } = await mount(RelationsReplay, { relations: r, at: null, end });
  assert.equal(findAll("[data-test=replay-msg]").length, staircase().messages.length, "a deposit is no trait");
  assert.equal(findAll("[data-test=replay-deposit]").length, 2);
  assert.equal(findAll("[data-test=replay-tick]").length, 3, "and no ring");
  assert.match(findAll("[data-test=replay-deposit]")[0]!.getAttribute("title")!, /Spec v1/);
  await set({ at: at(20) });
  assert.deepEqual(findAll("[data-test=replay-deposit]").map((d) => d.getAttribute("data-future")), [null, "true"], "the one the cursor has not reached is faded");
});

test("a message beyond the handler is a warn trait of the frieze, the others plain", async () => {
  const r = staircase();
  r.messages.push(message("m9", "assignment:2", "assignment:3", { lateral: true, at: T(21) }) as never);
  const { findAll } = await mount(RelationsReplay, { relations: r, at: null, end });
  assert.deepEqual(findAll("[data-test=replay-msg]").map((m) => m.getAttribute("data-tone")).filter(Boolean), ["warn"]);
  assert.equal(findAll("[data-test=replay-msg]").length, r.messages.length);
});
