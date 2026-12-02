import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { FigureReading } from "../../utils/cardFigures.ts";
import Reading from "./Reading.vue";

const reading = (r: Partial<FigureReading> = {}): FigureReading => ({ key: "lines", label: "Lignes nettes", figure: "+100", state: "in", stateWord: "dans la plage", out: false, outWord: "", bounds: "plage habituelle 40 – 2600", aria: "Lignes nettes : +100 ; plage habituelle 40 – 2600, dans la plage", value: 100, low: 40, high: 2600, ...r });
const mark = (find: (s: string) => Element | null) => find("[data-test=reading-mark]");

test("in its range: a track with a band and a round mark, and the state in words", async () => {
  const { find } = await mount(Reading, { reading: reading() });
  assert.ok(find("[data-test=reading-track]") && find("[data-test=reading-band]"));
  assert.equal(mark(find)!.hasAttribute("data-diamond"), false);
  assert.match(find("[data-test=measure-state]")!.textContent!, /dans la plage/);
});

test("out of its range: the mark is a diamond, with its word and its gap", async () => {
  const { find } = await mount(Reading, { reading: reading({ state: "out", out: true, outWord: "hors plage, +192", stateWord: "", value: 2792 }) });
  assert.equal(mark(find)!.hasAttribute("data-diamond"), true);
  assert.match(find("[data-test=measure-out]")!.textContent!, /hors plage, \+192/);
});

test("too little history: a dashed track, no band, no mark; absent: no track at all", async () => {
  const short = await mount(Reading, { reading: reading({ state: "short", stateWord: "histoire insuffisante (5/8)", low: null, high: null, bounds: "" }) });
  assert.equal(short.find("[data-test=reading-track]")!.hasAttribute("data-dashed"), true);
  assert.equal(short.find("[data-test=reading-band]"), null);
  assert.equal(mark(short.find), null);
  const absent = await mount(Reading, { reading: reading({ state: "absent", value: null, stateWord: "" }) });
  assert.equal(absent.find("[data-test=reading-track]"), null);
});

test("the track is for the eye alone: the group's label says the state to a screen reader", async () => {
  const { find } = await mount(Reading, { reading: reading() });
  assert.equal(find("[data-test=reading-track]")!.getAttribute("aria-hidden"), "true");
  assert.match(find("[data-test=measure-module]")!.getAttribute("aria-label")!, /dans la plage/);
});
