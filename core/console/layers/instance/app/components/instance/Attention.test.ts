import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { Attention as Item } from "../../utils/instance.ts";
import Attention from "./Attention.vue";

const behind: Item = { kind: "behind", tone: "warn", text: "Debussy 0.2.0 est publié", detail: "1 version au-dessus de 0.1.0", act: "update", session: "", session_name: "" };
const changed: Item = { kind: "changed", tone: "info", text: "La définition a changé", detail: "name : A → B", act: "restart", session: "", session_name: "" };
const paused: Item = { kind: "paused", tone: "warn", text: "Debussy est en pause", detail: "", act: "", session: "", session_name: "" };
const none: Item = { kind: "no_session", tone: "info", text: "L'instance n'a pas encore de session", detail: "", act: "start", session: "", session_name: "" };
const button = (find: (s: string) => Element | null, act: string) => find(`[data-test=attention-act-${act}]`) as HTMLButtonElement;

test("each thing that waits is a tinted line, in the order given, with its act when it has one", async () => {
  const { find, findAll } = await mount(Attention, { items: [behind, paused, changed], busy: "" });
  assert.deepEqual(findAll("li").map((li) => [li.getAttribute("data-test"), li.getAttribute("data-tone")]),
    [["attention-behind", "warn"], ["attention-paused", "warn"], ["attention-changed", "info"]]);
  assert.match(find("[data-test=attention-changed]")!.textContent!, /name : A → B/);
  assert.equal(find("[data-test=attention-paused] button"), null);   // nothing to do about it here
  assert.equal(find(".pill")!.textContent, "3");
});

test("an act that restarts everything asks a second click, which can be cancelled", async () => {
  const { find, emitted } = await mount(Attention, { items: [changed], busy: "" });
  button(find, "restart").click();
  await Promise.resolve();
  assert.equal(emitted.act, undefined);
  assert.equal(button(find, "restart").textContent, "Confirmer le redémarrage");
  (find("[data-test=attention-cancel]") as HTMLButtonElement).click();
  await Promise.resolve();
  assert.equal(button(find, "restart").textContent, "Redémarrer pour l'appliquer");
  button(find, "restart").click();
  await Promise.resolve();
  button(find, "restart").click();
  assert.deepEqual(emitted.act, [["restart"]]);
});

test("another act goes at once; the act under way is busy", async () => {
  const { find, emitted, set } = await mount(Attention, { items: [none], busy: "" });
  button(find, "start").click();
  assert.deepEqual(emitted.act, [["start"]]);
  await set({ busy: "start" });
  assert.equal(button(find, "start").disabled, true);
});

test("nothing waits: it says so", async () => {
  const { find } = await mount(Attention, { items: [], busy: "" });
  assert.equal(find("[data-test=attention-none]")!.textContent, "Rien ne vous attend.");
  assert.equal(find(".pill"), null);
});

test("a line held by the machine is a warning line, with the reason the queue gave and nothing to press", async () => {
  const held: Item = { kind: "queue_held", tone: "warn", text: "La file des commandes longues est retenue par la machine", detail: "machine saturée : cpu 91 % : en attente", act: "", session: "", session_name: "" };
  const { find } = await mount(Attention, { items: [held], busy: "" });
  assert.equal(find("[data-test=attention-queue_held]")!.getAttribute("data-tone"), "warn");
  assert.match(find("[data-test=attention-queue_held]")!.textContent ?? "", /retenue par la machine.*cpu 91 %/);
  assert.equal(find("[data-test=attention-queue_held] button"), null);
});

test("a reached budget is a warning line with nothing to press: the Director lifts it in the Sessions' rail", async () => {
  const budget: Item = { kind: "budget", tone: "warn", text: "Budget atteint : rien de nouveau ne démarre", detail: "dépensé = runs terminés", act: "", session: "", session_name: "" };
  const { find } = await mount(Attention, { items: [budget], busy: "" });
  assert.equal(find("[data-test=attention-budget]")!.getAttribute("data-tone"), "warn");
  assert.match(find("[data-test=attention-budget]")!.textContent ?? "", /Budget atteint/);
  assert.equal(find("[data-test=attention-budget] button"), null);
});
