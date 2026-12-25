import { test } from "node:test";
import assert from "node:assert/strict";
import { dayNetwork } from "./boardDay.ts";
import { dayActing, dayFire, dayLinks } from "./boardDaySparks.ts";
import { dayLine as line, BOARDS, DAY } from "../test/day.ts";

const net = (...lines: Parameters<typeof dayNetwork>[1]) => dayNetwork(DAY, lines, BOARDS);
const PR = { name: "PR", label: "PR", url: "https://github.com/acme/forge/pull/4", form: "link" } as never;
const deposit = line(1, { role: "attaches", file: PR });
const still = { flying: 0, narrow: false, calm: false };

test("a deposit flies in two legs, the second leaving as the first lands", () => {
  const { sparks } = dayFire(net(deposit), 0, null, still);
  assert.deepEqual(sparks.map((s) => [s.a, s.b, s.hue]), [["a:ada", "c:1", "teal"], ["c:1", "r:acme/forge", "ink"]]);
  assert.equal(sparks[0]!.delay, 0);
  assert.ok(Math.abs(sparks[1]!.delay - 0.92 * sparks[0]!.dur) < 1e-9);
  assert.ok(sparks[0]!.r > 4, "a PR is a larger ball");
});

test("an exchange of many lines is a short file of balls, five at most, and never more than 90 in flight", () => {
  const many = (n: number) => net(...Array.from({ length: n }, (_, k) => line(k + 1)));
  const { sparks } = dayFire(many(100), 0, null, still);
  assert.equal(sparks.length, 5);
  assert.deepEqual(sparks.map((s) => s.delay), [0, 75, 150, 225, 300]);
  assert.equal(sparks.filter((s) => s.lands).length, 1);
  assert.equal(dayFire(many(100), 0, null, { ...still, flying: 88 }).sparks.length, 2);
});

test("only what is new flies: the lines of a minute already seen do not fly again", () => {
  const first = dayFire(net(line(1)), 0, null, still);
  assert.equal(dayFire(net(line(1)), 0, first.sky, still).sparks.length, 0);
  assert.equal(dayFire(net(line(1), line(2)), 0, first.sky, still).sparks.length, 1);
});

test("a wake fades at each new active minute, then goes", () => {
  const day = net(line(1), ...Array.from({ length: 4 }, (_, k) => line(k + 2, { at: `${DAY}T1${k}:00:00Z`, owner: "card:2" })));
  let got = dayFire(day, 0, null, still);
  const first = () => got.sky.wakes.find((w) => w.b === "c:1")?.al;
  assert.equal(first(), 0.6);
  got = dayFire(day, 1, got.sky, still);
  assert.ok(Math.abs(first()! - 0.27) < 1e-9);
  for (const i of [2, 3, 4]) got = dayFire(day, i, got.sky, still);
  assert.equal(first(), undefined);
});

test("under reduced motion no ball flies and the wakes are there at once", () => {
  const got = dayFire(net(deposit), 0, null, { ...still, calm: true });
  assert.deepEqual(got.sparks, []);
  assert.deepEqual(got.sky.wakes.map((w) => [w.a, w.b, w.wait]), [["a:ada", "c:1", false], ["c:1", "r:acme/forge", false]]);
});

test("the Director's one verb of a minute is the heaviest of what they did", () => {
  const by = (id: number, role: string) => line(id, { actor: "director", player: "", role: role as never });
  assert.equal(dayActing(net(line(1)), 0), null);
  assert.deepEqual(dayActing(net(by(1, "says"), by(2, "judges")), 0), { id: "a:director", act: "judges" });
  assert.deepEqual(dayActing(net(by(1, "keeps")), 0), { id: "a:director", act: "acts" });
  assert.equal(dayFire(net(by(1, "says")), 0, null, still).sparks[0]!.hue, "human");
});

test("a node's links are the legs of every exchange it took part in up to the minute, an agent's own legs alone", () => {
  const day = net(deposit, line(2, { actor: "s2", player: "bo", at: `${DAY}T10:00:00Z` }));
  assert.deepEqual(dayLinks(day, 1, "c:1").map((l) => l.join(" ")), ["a:ada c:1 teal", "c:1 r:acme/forge ink", "a:bo c:1 teal"]);
  assert.deepEqual(dayLinks(day, 0, "c:1").length, 2);
  assert.deepEqual(dayLinks(day, 1, "a:ada").map((l) => l.join(" ")), ["a:ada c:1 teal"]);
});
