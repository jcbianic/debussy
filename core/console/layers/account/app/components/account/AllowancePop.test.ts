import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import AllowancePop from "./AllowancePop.vue";

const NOW = Date.now();   // one instant: a stamp read a few ms after the clock would be a minute younger
const month = { kind: "month", used: 0.42, resets_at: "2999-12-14T09:00:00Z", status: "allowed", reset: false, level: "ok", target: null, pace: "unknown", beyond: "refused" };
const quota = (o: Record<string, unknown> = {}, windows: unknown[] = [month], blank = "") => ({
  reading: { seen_at: new Date(NOW - 4 * 60_000).toISOString(), windows, source: "provider", session_name: "", blank },
  level: "ok", fresh: true, probed_at: null, problem: "", pacing: null, closed: null, ...o,
});

test("the group is titled Mistral Vibe, with the month's bar, its share, when it starts again and who read it", async () => {
  const { find } = await mount(AllowancePop, { now: NOW, quota: quota() });
  assert.equal(find("[data-test=allowance-pop-name]")!.textContent, "Mistral Vibe");
  const row = find("[data-test=allowance-pop-month]")!;
  assert.match(row.textContent!, /forfait du mois/);
  assert.match(row.textContent!, /42 %/);
  assert.match(row.textContent!, /repart le 14\/12/);
  assert.equal(row.querySelector(".quota-pop__fill")!.getAttribute("width"), "42");
  assert.equal(row.querySelector(".quota-pop__bar")!.getAttribute("data-tone"), "ok");
  assert.match(find("[data-test=allowance-pop-seen]")!.textContent!, /lu il y a 4 min chez Mistral$/);
  assert.equal(find("[data-test^=quota-pace]"), null);
  assert.equal(find("button"), null);
});

test("near the end the bar is warn", async () => {
  const { find } = await mount(AllowancePop, { now: NOW, quota: quota({}, [{ ...month, used: 0.88, level: "warn" }]) });
  assert.equal(find("[data-test=allowance-pop-month] .quota-pop__bar")!.getAttribute("data-tone"), "warn");
});

test("past 100 % with payment by use: billed beyond, still warn, nothing closed", async () => {
  const { find } = await mount(AllowancePop, { now: NOW, quota: quota({}, [{ ...month, used: 1.12, level: "warn", beyond: "billed" }]) });
  const row = find("[data-test=allowance-pop-month]")!;
  assert.match(row.textContent!, /112 %/);
  assert.match(row.textContent!, / · au-delà : facturé à l'usage/);
  assert.equal(find("[data-test=allowance-pop-closed]"), null);
});

test("a month reached without payment by use says when it starts again, and promises no hold", async () => {
  const q = quota({ closed: { kind: "month", until: "2999-12-14T09:00:00Z" }, level: "bad" }, [{ ...month, used: 1, level: "bad", status: "rejected" }]);
  const { find } = await mount(AllowancePop, { now: NOW, quota: q });
  const said = find("[data-test=allowance-pop-closed]")!.textContent!;
  assert.match(said, /Forfait Mistral du mois atteint : repart le 14\/12/);
  assert.doesNotMatch(said, /rien ne démarre|retenu/);
  assert.equal(find("[data-test=allowance-pop-month] .quota-pop__bar")!.getAttribute("data-tone"), "bad");
});

test("an API key: paid by use, said neutrally, no bar", async () => {
  const { find } = await mount(AllowancePop, { now: NOW, quota: quota({}, [], "billed") });
  assert.equal(find("[data-test=allowance-pop-billed]")!.textContent!.trim(), "Facturée à l'usage : pas de forfait.");
  assert.equal(find("[data-test=allowance-pop-month]"), null);
  assert.equal(find("[data-test=allowance-pop-account]"), null);
});

test("a key that may not read the usage says so, with the way to the account, which leaves the popover", async () => {
  const { find, emitted } = await mount(AllowancePop, { now: NOW, quota: quota({}, [], "denied") });
  assert.match(find("[data-test=allowance-pop-denied]")!.textContent!, /Usage non lisible : la clé n'a pas le droit de le voir\./);
  const link = find("[data-test=allowance-pop-account]")!;
  assert.equal(link.getAttribute("href"), "/account");
  (link as HTMLElement).click();
  assert.equal(emitted.leave?.length, 1);
});

test("a failed reading is a notice above the old reading", async () => {
  const { find } = await mount(AllowancePop, { now: NOW, quota: quota({ problem: "Mistral n'a pas répondu" }) });
  assert.match(find("[role=alert]")!.textContent!, /La lecture chez Mistral a échoué : Mistral n'a pas répondu/);
  assert.ok(find("[data-test=allowance-pop-month]"));
});
