import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Transition from "./Transition.vue";

const NOW = Date.parse("2026-11-08T12:00:00Z");
const states = (findAll: (s: string) => Element[]) => findAll(".instance-steps li").map((li) => li.getAttribute("data-state"));

test("a restart going on: its steps, and nothing to close yet", async () => {
  const { find, findAll } = await mount(Transition, { transition: { kind: "restart", phase: "down" }, phase: null, now: NOW });
  assert.equal(find("b")!.textContent, "Redémarrage de Debussy");
  assert.deepEqual(states(findAll), ["done", "now", "todo"]);
  assert.equal(find("[data-test=transition-close]"), null);
  assert.match(find(".instance-panel__hint")!.textContent!, /ne répondent pas/);
});

test("back: how it went, and it closes", async () => {
  const phase = { state: "done", kind: "update", asked_at: "2026-11-08T11:58:00Z", done_at: "2026-11-08T11:59:30Z", why: "", debussy: "0.2.0" };
  const { find, findAll, emitted } = await mount(Transition, { transition: { kind: "update", phase: "back" }, phase, now: NOW });
  assert.deepEqual(states(findAll), ["done", "done", "done"]);
  assert.equal(find("[data-test=transition-outcome]")!.textContent, "Mis à jour à l'instant, Debussy 0.2.0");
  (find("[data-test=transition-close]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.dismiss, [[]]);
});
