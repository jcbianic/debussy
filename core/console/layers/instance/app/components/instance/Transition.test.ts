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
  const phase = { state: "done", kind: "update", asked_at: "2026-11-08T11:58:00Z", done_at: "2026-11-08T11:59:30Z", why: "", debussy: "0.2.0", target: "", stage: "", pin: "" };
  const { find, findAll, emitted } = await mount(Transition, { transition: { kind: "update", phase: "back" }, phase, now: NOW });
  assert.deepEqual(states(findAll), ["done", "done", "done", "done"]);
  assert.equal(find("[data-test=transition-outcome]")!.textContent, "Mis à jour à l'instant, Debussy 0.2.0");
  (find("[data-test=transition-close]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.dismiss, [[]]);
});

const going = { state: "going", kind: "update", asked_at: "2026-11-08T11:58:00Z", done_at: null, why: "", debussy: "", target: "0.4.0", stage: "preparing", pin: "" };

test("an installed Debussy's update follows the stages its cycle says, while the gateway answers", async () => {
  const { find, findAll, set } = await mount(Transition, { transition: { kind: "update", phase: "going" }, phase: going, now: NOW });
  assert.equal(find("b")!.textContent, "Mise à jour de Debussy vers 0.4.0");
  assert.deepEqual(findAll(".instance-steps li").map((li) => [li.textContent!.trim(), li.getAttribute("data-state")]), [
    ["Préparation : épingle, paquets, console à côté", "now"], ["Prête", "todo"], ["Bascule sur le nouveau code", "todo"], ["Épingle poussée", "todo"], ["Réussie", "todo"],
  ]);
  await set({ phase: { ...going, stage: "ready" } });
  assert.deepEqual(states(findAll), ["done", "now", "todo", "todo", "todo"]);
  await set({ transition: { kind: "update", phase: "down" } });
  assert.deepEqual(states(findAll), ["done", "done", "now", "todo", "todo"]);
  assert.match(find(".instance-panel__hint")!.textContent!, /ne répondent pas/);
});

test("back after a failed update: why, and Debussy runs as before", async () => {
  const phase = { ...going, state: "failed", done_at: "2026-11-08T11:59:30Z", why: "sync failed (exit 1)", stage: "", debussy: "0.3.0" };
  const { find, findAll } = await mount(Transition, { transition: { kind: "update", phase: "back" }, phase, now: NOW });
  assert.equal(find("b")!.textContent, "La mise à jour a échoué : Debussy tourne comme avant");
  assert.deepEqual(states(findAll), ["bad", "todo", "todo", "todo", "todo"]);
  assert.equal(find("[data-test=transition-outcome]")!.getAttribute("data-tone"), "bad");
  assert.equal(find("[data-test=transition]")!.getAttribute("data-tone"), "bad");   // the card wears it
  assert.match(find("[data-test=transition-outcome]")!.textContent!, /sync failed \(exit 1\)/);
});

test("back after an update whose pin could not be pushed: done, and said", async () => {
  const phase = { ...going, state: "done", done_at: "2026-11-08T11:59:30Z", stage: "", debussy: "0.4.0", pin: "le distant a avancé" };
  const { find, findAll } = await mount(Transition, { transition: { kind: "update", phase: "back" }, phase, now: NOW });
  assert.deepEqual(states(findAll), ["done", "done", "done", "done", "done"]);
  assert.equal(find("[data-test=transition-outcome]")!.getAttribute("data-tone"), "warn");
  assert.match(find("[data-test=transition-outcome]")!.textContent!, /l'épingle n'est pas poussée : le distant a avancé/);
});
