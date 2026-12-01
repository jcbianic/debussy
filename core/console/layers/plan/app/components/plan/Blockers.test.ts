import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Blockers from "./Blockers.vue";

const waiting = { key: "intake:2", title: "Le tri", phase: "working", holds: true };
const done = { key: "intake:3", title: "La liste", phase: "finished", holds: false };
const failed = { key: "intake:4", title: "Le cadre", phase: "failed", holds: true };

test("an intake says what it waits for, and what is finished no longer holds it", async () => {
  const { find, findAll } = await mount(Blockers, { blockers: [waiting, done] });
  const items = findAll("[data-test=plan-blocker]");
  assert.match(items[0]!.textContent ?? "", /bloquée par Le tri/);
  assert.equal(items[0]!.getAttribute("data-holds"), "true");
  assert.equal(items[1]!.getAttribute("data-holds"), "false");
  assert.equal(find("[data-test=plan-blocker-failed]"), null);
  assert.doesNotMatch(items[0]!.textContent ?? "", /intake:/);   // no emitted key is shown
});

test("a blocker whose card failed holds still, and says so", async () => {
  const { find } = await mount(Blockers, { blockers: [failed] });
  assert.match(find("[data-test=plan-blocker-failed]")!.textContent ?? "", /son bloqueur a échoué/);
});

test("with candidates, adding or removing a blocker emits the whole set that results", async () => {
  const candidates = [{ key: "intake:2", title: "Le tri" }, { key: "intake:5", title: "Autre" }];
  const { find, findAll, emitted } = await mount(Blockers, { blockers: [waiting], candidates });
  const pick = find("[data-test=plan-blocker-add]") as HTMLSelectElement;
  assert.deepEqual([...pick.options].map((o) => o.value), ["", "intake:5"]);   // the ones that already block are not offered again
  pick.value = "intake:5";
  pick.dispatchEvent(new Event("change"));
  assert.deepEqual(emitted.change?.[0], [["intake:2", "intake:5"]]);
  (findAll("[data-test=plan-blocker-remove]")[0] as HTMLElement).click();
  assert.deepEqual(emitted.change?.[1], [[]]);
});

test("without candidates nothing can be changed", async () => {
  const { find } = await mount(Blockers, { blockers: [waiting] });
  assert.equal(find("[data-test=plan-blocker-add]"), null);
  assert.equal(find("[data-test=plan-blocker-remove]"), null);
});
