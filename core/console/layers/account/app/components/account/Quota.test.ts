import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Quota from "./Quota.vue";

const quota = {
  reading: { seen_at: "2026-11-09T09:00:00Z", windows: [{ kind: "seven_day", used: 0.77, resets_at: "", status: "allowed_warning", reset: false, level: "warn", target: 0.5, pace: "above" }], source: "run", session_name: "alpha" },
  level: "warn", fresh: true, probed_at: null, problem: "",
};

test("a gauge per window, who read it, and a measure asked", async () => {
  const { find, emitted } = await mount(Quota, { quota, busy: false, failure: "" });
  assert.match(find("[data-test=quota-seven_day]")!.textContent!, /77 %.*7 jours/);
  assert.match(find("[data-test=quota-seen]")!.textContent!, /par la session alpha$/);
  (find("[data-test=quota-measure]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.measure, [[]]);
});

test("a window says where it stands against its target", async () => {
  const { find } = await mount(Quota, { quota, busy: false, failure: "" });
  assert.equal(find("[data-test=quota-pace-seven_day]")!.textContent, "au-dessus de la cible (cible 50 %)");
  assert.equal(find("[data-test=quota-seven_day] .gauge__mark")!.getAttribute("transform"), "rotate(90 50 50)");  // half-way round the ring
});

test("never read, a failed probe, and a failed measure are said", async () => {
  const { find, findAll } = await mount(Quota, { quota: { reading: null, level: "neutral", fresh: false, probed_at: "x", problem: "pas connecté" }, busy: false, failure: "erreur" });
  assert.equal(find("[data-test^=quota-seven]"), null);
  assert.match(find("[data-test=quota-seen]")!.textContent!, /^jamais lu/);
  assert.deepEqual(findAll("[role=alert]").map((n) => n.textContent!.trim()), ["La sonde a échoué : pas connecté", "erreur"]);
});

test("463:C1 a measure in flight hides the failed probe of before", async () => {
  const failed = { reading: null, level: "neutral", fresh: false, probed_at: "x", problem: "pas connecté" };
  const { findAll } = await mount(Quota, { quota: failed, busy: true, failure: "" });
  assert.deepEqual(findAll("[role=alert]"), []);
});

test("without the gateway, it says so", async () => {
  const { find } = await mount(Quota, { quota: null, busy: false, failure: "" });
  assert.match(find("[data-test=quota-seen]")!.textContent!, /passerelle/);
});

test("it shows the pace, the window followed, its target and the state, and has no control for it", async () => {
  const pacing = { mode: "target", kind: "seven_day", set_at: null, held: "rythme dépassé : 7 j à 77 % pour une cible de 50 % : en attente" };
  const { find, findAll, emitted } = await mount(Quota, { quota: { ...quota, pacing }, busy: false, failure: "" });
  const said = find("[data-test=quota-pacing]")!.textContent!;
  assert.match(said, /Suivre la cible/);
  assert.match(said, /7 jours/);
  assert.match(said, /50 %/);
  assert.match(said, /rythme dépassé : 7 j à 77 %/);
  assert.match(said, /terminal.*claude\.ai/);
  for (const b of findAll("button")) (b as HTMLElement).click();
  assert.equal(emitted.pace, undefined);
  assert.equal(find("[data-test=quota-pacing] button"), null);
});

test("463:C7 a measure in flight with nothing read yet says « Lecture du quota… » on empty gauges, and not when it was read", async () => {
  const none = { reading: null, level: "neutral", fresh: false, probed_at: null, problem: "" };
  const { find, findAll } = await mount(Quota, { quota: none, busy: true, failure: "" });
  assert.match(find("[data-test=quota-reading]")!.textContent!, /Lecture du quota…/);
  assert.equal(find("[data-test=quota-seen]"), null);
  assert.equal(findAll("[data-test=quota-placeholder]").length, 2);
  const { find: again } = await mount(Quota, { quota, busy: true, failure: "" });
  assert.equal(again("[data-test=quota-placeholder]"), null);
});
