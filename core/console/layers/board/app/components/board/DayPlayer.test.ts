import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { dayNetwork } from "../../utils/boardDay.ts";
import { dayLine as line, dayCall, BOARDS, DAY } from "../../test/day.ts";
import DayPlayer from "./DayPlayer.vue";

const net = dayNetwork(DAY, [line(1), line(2, { at: `${DAY}T10:00:00Z`, actor: "director", actor_name: "director", player: "", player_name: "", role: "judges" })], BOARDS);
const player = (more: Record<string, unknown> = {}) => mount(DayPlayer, { net, i: 0, today: false, playing: false, speed: 1, selected: null, ...more });
const button = (s: Awaited<ReturnType<typeof player>>, test: string) => s.find(`[data-test=${test}]`) as HTMLButtonElement;

test("the controls say what they do; the cursor says its hour and lines", async () => {
  const s = await player();
  const seek = s.find("input[type=range]") as HTMLInputElement;
  assert.equal(seek.getAttribute("aria-label"), "Heure du rejeu");
  assert.match(seek.getAttribute("aria-valuetext")!, /^\d\d:00, 1 ligne$/);
  assert.equal(seek.getAttribute("max"), "1");
  assert.equal(button(s, "day-play").getAttribute("aria-label"), "Lecture");
  await s.set({ playing: true });
  assert.equal(button(s, "day-play").getAttribute("aria-label"), "Pause");
});

test("play, the cursor, the speed and the end are asked of the page", async () => {
  const s = await player();
  button(s, "day-play").click();
  button(s, "day-end").click();
  const seek = s.find("input[type=range]") as HTMLInputElement;
  seek.value = "1";
  seek.dispatchEvent(new Event("input", { bubbles: true }));
  (s.findAll("[aria-label=Vitesse] button")[2] as HTMLButtonElement).click();
  assert.deepEqual(s.emitted, { toggle: [[]], end: [[]], seek: [[1]], speed: [[4]] });
});

test("the end button says the day is live, gone back from, or over", async () => {
  const s = await player({ today: true, i: 1 });
  const word = () => button(s, "day-end").textContent!.trim();
  assert.equal(word(), "En direct");
  await s.set({ i: 0 });
  assert.equal(word(), "Direct");
  await s.set({ today: false, i: 1 });
  assert.equal(word(), "Fin du jour");
});

test("the line over the timeline says the node chosen, else what the Director does", async () => {
  const s = await player({ i: 1 });
  assert.match(s.find("[data-test=day-now]")!.textContent!, /Directeur décide/);
  await s.set({ selected: "c:1" });
  assert.match(s.find("[data-test=day-now]")!.textContent!, /1 Une carte/);
});

test("a chosen node is counted by its own lines up to the minute, not by those of the minute", async () => {
  const s = await player({ i: 1, selected: "a:ada" });
  assert.match(s.find("[data-test=day-now]")!.textContent!, /Ada 1 ligne/);
});

test("calls are no lines: the minute and a node count its lines, a server or a skill its calls", async () => {
  const s = await player({ net: dayNetwork(DAY, [line(1)], BOARDS, [dayCall({ servers: { github: 3 } })]) });
  const now = () => s.find("[data-test=day-now]")!.textContent!;
  assert.match((s.find("input[type=range]") as HTMLInputElement).getAttribute("aria-valuetext")!, /, 1 ligne$/);
  assert.match(now(), /1 ligne/);
  await s.set({ selected: "a:ada" });
  assert.match(now(), /Ada 1 ligne/);
  await s.set({ selected: "m:github" });
  assert.match(now(), /github 3 appels/);
});
