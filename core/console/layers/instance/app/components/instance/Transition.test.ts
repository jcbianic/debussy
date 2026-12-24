import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Transition from "./Transition.vue";

const NOW = Date.parse("2026-11-08T12:00:00Z");
const states = (findAll: (s: string) => Element[]) => findAll(".instance-steps li").map((li) => li.getAttribute("data-state"));

test("a restart going on: its steps, and nothing to close yet", async () => {
  const { find, findAll } = await mount(Transition, { transition: { kind: "restart", phase: "down" }, phase: null, clock: () => NOW });
  assert.equal(find("b")!.textContent, "Redémarrage de Debussy");
  assert.deepEqual(states(findAll), ["done", "now", "todo"]);
  assert.equal(find("[data-test=transition-close]"), null);
  assert.match(find(".instance-panel__hint")!.textContent!, /ne répondent pas/);
});

test("back: how it went, and it closes", async () => {
  const phase = { state: "done", kind: "update", asked_at: "2026-11-08T11:58:00Z", done_at: "2026-11-08T11:59:30Z", why: "", debussy: "0.2.0", target: "", stage: "", pin: "" };
  const { find, findAll, emitted } = await mount(Transition, { transition: { kind: "update", phase: "back" }, phase, update: updating({ step: "done", target: "" }), clock: () => NOW });
  assert.deepEqual(states(findAll), ["done", "done", "done", "done"]);
  assert.equal(find("[data-test=transition-outcome]")!.textContent, "Mis à jour à l'instant, Debussy 0.2.0");
  (find("[data-test=transition-close]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.dismiss, [[]]);
});

const updating = (o: object = {}) => ({ step: "preparing", target: "0.4.0", running: "0.3.0", asked_at: "2026-11-08T11:58:00Z", pr: "", url: "", others: 0, reason: "", why: "", held: false, ...o });
const going = { state: "going", kind: "update", asked_at: "2026-11-08T11:58:00Z", done_at: null, why: "", debussy: "", target: "0.4.0", stage: "preparing", pin: "" };
const labels = (findAll: (s: string) => Element[]) => findAll(".instance-steps li").map((li) => [li.textContent!.trim(), li.getAttribute("data-state")]);

test("an installed Debussy's update follows the six steps its field says, with its route", async () => {
  const { find, findAll, set } = await mount(Transition, { transition: { kind: "update", phase: "going" }, phase: going, update: updating(), clock: () => NOW });
  assert.equal(find("b")!.textContent, "Mise à jour de Debussy vers 0.4.0");
  assert.equal(find("[data-test=transition-route]")!.textContent, "0.3.0 → 0.4.0 · demandée il y a 2 min");
  assert.deepEqual(labels(findAll), [
    ["Publication", "done"], ["Alignement", "done"], ["Préparation : paquets, console à côté", "now"], ["Prête", "todo"], ["Bascule sur le nouveau code", "todo"], ["Réussie", "todo"],
  ]);
  assert.match(find("[data-test=transition-line]")!.textContent!, /Paquets et console préparés/);
  await set({ update: updating({ step: "publishing", others: 2 }) });
  assert.equal(find("[data-test=transition-line]")!.textContent, "Publication de l'épingle, puis fusion. Elle emporte aussi 2 autres gestes du brouillon.");
  await set({ update: updating({ step: "aligning", pr: "42" }) });
  assert.equal(find("[data-test=transition-line]")!.textContent, "PR #42 fusionnée : l'instance avance sur le dépôt.");
  await set({ update: updating({ step: "ready" }), transition: { kind: "update", phase: "down" } });
  assert.deepEqual(states(findAll), ["done", "done", "done", "done", "now", "todo"]);
  assert.match(find("[data-test=transition-line]")!.textContent!, /ne répondent pas/);
});

test("an update held: warn, its step marked, said why, and nothing turns", async () => {
  const { find, findAll } = await mount(Transition, { transition: { kind: "update", phase: "going" }, phase: null, update: updating({ step: "aligning", held: true }), clock: () => NOW });
  assert.equal(find("b")!.textContent, "Mise à jour vers 0.4.0 suspendue");
  assert.equal(find("[data-test=transition]")!.getAttribute("data-tone"), "warn");
  assert.deepEqual(states(findAll), ["done", "held", "todo", "todo", "todo", "todo"]);
  assert.match(find("[data-test=transition-outcome]")!.textContent!, /Rien ne prend plus la demande/);
  assert.equal(find("[data-spin]"), null, "nothing turns");
  assert.equal(find("[data-test=transition-close]"), null);
});

test("an update going turns its loader", async () => {
  const { find } = await mount(Transition, { transition: { kind: "update", phase: "going" }, phase: going, update: updating(), clock: () => NOW });
  assert.ok(find("[data-spin]"));
});

test("567:C4 a conflict: the step is marked, the reason said, and the act opens the draft", async () => {
  const update = updating({ step: "publishing", reason: "conflict", others: 1, pr: "42", url: "https://github.com/acme/demo/pull/42" });
  const { find, findAll, emitted } = await mount(Transition, { transition: { kind: "update", phase: "back" }, phase: null, update, clock: () => NOW });
  assert.equal(find("b")!.textContent, "La mise à jour vers 0.4.0 n'a pas abouti : Debussy tourne toujours sur 0.3.0");
  assert.equal(find("[data-test=transition]")!.getAttribute("data-tone"), "bad");
  assert.deepEqual(states(findAll), ["bad", "todo", "todo", "todo", "todo", "todo"]);
  assert.match(find("[data-test=transition-outcome]")!.textContent!, /Conflit à la publication.*l'épingle reste dans le brouillon, avec 1 autre geste\./);
  assert.equal(find("[data-test=transition-retry]"), null);
  (find("[data-test=transition-draft]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.draft, [[]]);
  assert.ok(find("[data-test=transition-close]"));
});

test("662:C5 a conflict: the steward is at it, or why it could not be called", async () => {
  const update = updating({ step: "publishing", reason: "conflict" });
  const { find, set } = await mount(Transition, { transition: { kind: "update", phase: "back" }, phase: null, update, clock: () => NOW });
  const said = () => find("[data-test=transition-outcome]")!.textContent!;
  assert.match(said(), /l'épingle reste dans le brouillon\. L'Instance Steward résout le conflit et vous dit quand republier\.$/);
  await set({ update: { ...update, why: "L'Instance Steward n'a pas pu être appelé : Debussy est en pause." } });
  assert.match(said(), /l'épingle reste dans le brouillon\. L'Instance Steward n'a pas pu être appelé : Debussy est en pause\. Republier l'appelle à nouveau\.$/);
});

test("a publication that failed: its why, and the act asks it again", async () => {
  const update = updating({ step: "publishing", reason: "failed", why: "gh: rate limited" });
  const { find, emitted } = await mount(Transition, { transition: { kind: "update", phase: "back" }, phase: null, update, clock: () => NOW });
  assert.equal(find("[data-test=transition-outcome]")!.textContent, "La publication a échoué : gh: rate limited. L'épingle reste dans le brouillon.");
  assert.equal(find("[data-test=transition-draft]"), null);
  (find("[data-test=transition-retry]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.publish, [[]]);
});

test("a merged pin the instance did not align on: the alignment is marked, no act", async () => {
  const update = updating({ step: "aligning", reason: "align_refused", pr: "42", why: "la racine a des changements" });
  const { find, findAll } = await mount(Transition, { transition: { kind: "update", phase: "back" }, phase: null, update, clock: () => NOW });
  assert.deepEqual(states(findAll), ["done", "bad", "todo", "todo", "todo", "todo"]);
  assert.match(find("[data-test=transition-outcome]")!.textContent!, /^PR #42 fusionnée, mais l'instance ne s'est pas alignée : la racine a des changements\./);
  assert.equal(find(".instance-acts"), null);
});

test("an update overwritten by a newer cycle: failed at its preparation, said without a why", async () => {
  const update = updating({ step: "preparing", reason: "cycle" });
  const { find, findAll } = await mount(Transition, { transition: { kind: "update", phase: "back" }, phase: null, update, clock: () => NOW });
  assert.deepEqual(states(findAll), ["done", "done", "bad", "todo", "todo", "todo"]);
  assert.equal(find("[data-test=transition-outcome]")!.textContent, "La mise à jour a échoué avant la fin.");
});

test("done: every step done, how it went, and the cross to close it", async () => {
  const phase = { ...going, state: "done", done_at: "2026-11-08T11:59:30Z", stage: "", debussy: "0.4.0" };
  const { find, findAll, emitted } = await mount(Transition, { transition: { kind: "update", phase: "back" }, phase, update: updating({ step: "done", running: "0.4.0" }), clock: () => NOW });
  assert.deepEqual(states(findAll), ["done", "done", "done", "done", "done", "done"]);
  assert.equal(find("[data-test=transition-outcome]")!.textContent, "Mis à jour à l'instant, Debussy 0.4.0");
  assert.equal(find("[data-test=transition-route]"), null);
  (find("[data-test=transition-close]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.dismiss, [[]]);
});

test("back after an update whose pin the former code could not push: done, and said", async () => {
  const phase = { ...going, state: "done", done_at: "2026-11-08T11:59:30Z", stage: "", debussy: "0.4.0", pin: "le distant a avancé" };
  const { find, findAll } = await mount(Transition, { transition: { kind: "update", phase: "back" }, phase, update: updating({ step: "done" }), clock: () => NOW });
  assert.deepEqual(states(findAll), ["done", "done", "done", "done", "done", "done"]);
  assert.equal(find("[data-test=transition-outcome]")!.getAttribute("data-tone"), "warn");
  assert.match(find("[data-test=transition-outcome]")!.textContent!, /l'épingle n'est pas poussée : le distant a avancé/);
});
