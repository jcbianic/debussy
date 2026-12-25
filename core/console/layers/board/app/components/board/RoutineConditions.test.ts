import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import RoutineConditions from "./RoutineConditions.vue";

const checks = [{ id: "live", held: false, have: 14, need: 20 }, { id: "places", held: false, have: 5, need: 1 }, { id: "quota", held: false, have: null, need: null }];
const base = { checks, held: "waiting", quota: "ok", waiting: 3, mean: 15.2, issues: { left: 7, label: "framed", failure: "" } };
const rows = (all: Element[]) => all.map((r) => [r.getAttribute("data-test")!.replace("routine-condition-", ""), r.hasAttribute("data-hold")]);
const text = (e: Element) => e.textContent!.replace(/\s+/g, " ").trim();

test("670: the four conditions together, each with its figure; none holds", async () => {
  const { find, findAll } = await mount(RoutineConditions, base);
  assert.deepEqual(rows(findAll("li")), [["live", false], ["places", false], ["quota", false], ["left", false]]);
  assert.match(text(find("[data-test=routine-condition-live]")!), /Cartes vivantes.*14 \/ 20/);
  assert.match(text(find("[data-test=routine-condition-places]")!), /Places libres.*5/);
  assert.match(text(find("[data-test=routine-condition-quota]")!), /Quota.*ok/);
  assert.match(text(find("[data-test=routine-condition-left]")!), /framed.*7 issues à prendre/);
  assert.match(text(find("[data-test=routine-reach]")!), /D'ici la borne.*6 cartes.*≈ 91.*15,20.*en moyenne/);
});

test("670: the one that holds is marked; no issue left holds nothing back, the engine opens all the same", async () => {
  const held = await mount(RoutineConditions, { ...base, held: "live", checks: [{ id: "live", held: true, have: 20, need: 20 }] });
  assert.deepEqual(rows(held.findAll("li")), [["live", true], ["left", false]]);
  const dry = await mount(RoutineConditions, { ...base, issues: { left: 0, label: "framed", failure: "" } });
  const row = dry.find("[data-test=routine-condition-left]")!;
  assert.equal(row.hasAttribute("data-hold"), false);
  assert.doesNotMatch(text(row), /la retient|bon/);
  assert.equal(row.querySelector(".routine-condition__mark"), null);
});

test("670: how many of the live cards wait for the reader is a way to them; none, no mention", async () => {
  const { find, emitted } = await mount(RoutineConditions, base);
  const link = find("[data-test=routine-waiting]") as HTMLElement;
  assert.match(text(link), /dont 3 vous attendent/);
  link.click();
  assert.equal(emitted.waiting!.length, 1);
  const none = await mount(RoutineConditions, { ...base, waiting: 0 });
  assert.equal(none.find("[data-test=routine-waiting]"), null);
});

test("670: GitHub unread, the line says so and the three others stay, without a cost", async () => {
  const { find, findAll } = await mount(RoutineConditions, { ...base, issues: { left: null, label: "", failure: "boom" } });
  assert.equal(findAll("li").length, 4);
  assert.match(text(find("[data-test=routine-condition-left]")!), /boom/);
  assert.equal(find("[data-test=routine-condition-left] .routine-condition__mark"), null, "issues unread: no tick");
  assert.ok(find("[data-test=routine-condition-places] .routine-condition__mark"));
  assert.equal(find("[data-test=routine-reach]"), null);
});

test("670: a routine that arms nothing has no issues row, and one that asks nothing draws nothing", async () => {
  const some = await mount(RoutineConditions, { ...base, checks: checks.slice(1), issues: null });
  assert.deepEqual(rows(some.findAll("li")), [["places", false], ["quota", false]]);
  assert.equal(some.find("[data-test=routine-reach]"), null);
  const none = await mount(RoutineConditions, { ...base, checks: [], issues: null });
  assert.equal(none.find("[data-test=routine-conditions]"), null);
});
