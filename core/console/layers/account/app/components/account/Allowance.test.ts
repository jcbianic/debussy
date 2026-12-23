import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Allowance from "./Allowance.vue";

const month = { kind: "month", used: 0.42, resets_at: "2999-12-14T09:00:00Z", status: "allowed", reset: false, level: "ok", target: null, pace: "unknown", beyond: "refused" };
const quota = (o: Record<string, unknown> = {}, windows: unknown[] = [month], blank = "") => ({
  reading: { seen_at: new Date(Date.now() - 4 * 60_000).toISOString(), windows, source: "provider", session_name: "", blank },
  level: "ok", fresh: true, probed_at: null, problem: "", pacing: null, closed: null, ...o,
});
const props = (q: unknown) => ({ quota: q, now: Date.now(), busy: false, failure: "" });

test("the month is a gauge with its share, when it starts again, and who read it", async () => {
  const { find } = await mount(Allowance, props(quota()));
  const w = find("[data-test=quota-month]")!;
  assert.match(w.textContent!, /42 %.*forfait du mois/);
  assert.match(w.textContent!, /repart le 14\/12/);
  assert.match(find("[data-test=quota-seen]")!.textContent!, /lu il y a 4 min chez Mistral$/);
  assert.equal(find("[data-test=quota-beyond]"), null);
  assert.equal(find("[role=alert]"), null);
});

test("it draws no pace and no target", async () => {
  const { find } = await mount(Allowance, props(quota()));
  assert.equal(find("[data-test^=quota-pace]"), null);
  assert.equal(find("[data-test=quota-pacing]"), null);
  assert.equal(find(".gauge__mark"), null);
});

test("near the end, the gauge turns warn", async () => {
  const { find } = await mount(Allowance, props(quota({}, [{ ...month, used: 0.88, level: "warn" }])));
  assert.match(find("[data-test=quota-month]")!.textContent!, /88 %/);
  assert.equal(find("[data-test=quota-month] .gauge")!.getAttribute("data-tone"), "warn");
});

test("past 100 % with payment by use, it says it is billed, and is not closed", async () => {
  const { find } = await mount(Allowance, props(quota({}, [{ ...month, used: 1.12, level: "warn", beyond: "billed" }])));
  assert.match(find("[data-test=quota-month]")!.textContent!, /112 %/);
  assert.equal(find("[data-test=quota-beyond]")!.textContent, "au-delà : facturé à l'usage");
  assert.equal(find("[role=alert]"), null);
});

test("a month reached without payment by use says when it starts again, and promises no hold", async () => {
  const q = quota({ closed: { kind: "month", until: "2999-12-14T09:00:00Z" }, level: "bad" }, [{ ...month, used: 1, level: "bad", status: "rejected" }]);
  const { find } = await mount(Allowance, props(q));
  const said = find("[role=alert]")!.textContent!;
  assert.match(said, /^Forfait Mistral du mois atteint : repart le 14\/12/);
  assert.doesNotMatch(said, /rien ne démarre|retenu/);
  assert.equal(find("[data-test=quota-month] .gauge")!.getAttribute("data-tone"), "bad");
});

test("an API key has no allowance: paid by use, said neutrally", async () => {
  const { find } = await mount(Allowance, props(quota({}, [], "billed")));
  assert.equal(find("[data-test=quota-api]")!.textContent!.trim(), "Clé API : pas de quota. Mistral la facture à l'usage ; rien à suivre ici.");
  assert.equal(find("[data-test^=quota-month]"), null);
  assert.equal(find("[role=alert]"), null);
  assert.equal(find("[data-test=quota-measure]"), null, "nothing to read again");
  assert.equal(find("[data-test=quota-seen]"), null);
});

test("a key that may not read the usage says so, then the permission it needs", async () => {
  const { find } = await mount(Allowance, props(quota({}, [], "denied")));
  assert.match(find("[data-test=quota-denied]")!.textContent!, /Usage non lisible : la clé n'a pas le droit de le voir\./);
  assert.match(find("[data-test=quota-denied-hint]")!.textContent!, /see_org_inference_usage/);
  assert.equal(find("[data-test=quota-seen]"), null);
  assert.ok(find("[data-test=quota-measure]"));
});

test("a failed reading is a notice, the old reading stays; a failed measure too", async () => {
  const { findAll, find } = await mount(Allowance, { quota: quota({ problem: "Mistral n'a pas répondu" }), now: Date.now(), busy: false, failure: "erreur" });
  assert.deepEqual(findAll("[role=alert]").map((n) => n.textContent!.trim()), ["La lecture chez Mistral a échoué : Mistral n'a pas répondu", "erreur"]);
  assert.ok(find("[data-test=quota-month]"));
});

test("never read says so, and without the gateway it says so", async () => {
  const empty = await mount(Allowance, props(quota({ reading: null })));
  assert.match(empty.find("[data-test=quota-seen]")!.textContent!, /^pas encore lu/);
  const none = await mount(Allowance, props(null));
  assert.match(none.find("[data-test=quota-seen]")!.textContent!, /passerelle/);
});

test("« Relire » is free, and asks to measure", async () => {
  const { find, emitted } = await mount(Allowance, props(quota()));
  const b = find("[data-test=quota-measure]") as HTMLButtonElement;
  assert.match(b.textContent!, /Relire/);
  assert.match(b.getAttribute("title")!, /ne dépense rien/);
  b.click();
  assert.deepEqual(emitted.measure, [[]]);
});

test("a key with nothing to read shows no allowance at all", async () => {
  const { find } = await mount(Allowance, props(quota({}, [], "")));
  assert.equal(find("[data-test=quota-month]"), null);
  assert.equal(find("[data-test=quota-api]"), null);
  assert.equal(find("[data-test=quota-denied]"), null);
});
