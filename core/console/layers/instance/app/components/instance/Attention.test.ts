import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { Attention as Item } from "../../utils/instance.ts";
import Attention from "./Attention.vue";

const facts = { act: "", session: "", session_name: "", session_title: "", status: "", why: "", cycle: "", count: 0, by: "", latest: "", running: "", source: "", updatable: false, changes: [], unfilled: [], template: "", name: "", ledger: 0, reads: 0 };
const item = (over: object): Item => ({ ...facts, ...over }) as unknown as Item;
const behind = item({ kind: "behind", tone: "warn", by: "tag", count: 1, latest: "0.2.0", running: "0.1.0", updatable: true, act: "update" });
const changed = item({ kind: "changed", tone: "info", act: "restart", changes: [{ field: "name", running: "A", defined: "B", running_off: [], defined_off: [], reconfigured: false }] });
const paused = item({ kind: "paused", tone: "warn" });
const none = item({ kind: "no_session", tone: "info", act: "start" });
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
  const held = item({ kind: "queue_held", tone: "warn", why: "machine saturée : cpu 91 % : en attente" });
  const { find } = await mount(Attention, { items: [held], busy: "" });
  assert.equal(find("[data-test=attention-queue_held]")!.getAttribute("data-tone"), "warn");
  assert.match(find("[data-test=attention-queue_held]")!.textContent ?? "", /retenue par la machine.*cpu 91 %/);
  assert.equal(find("[data-test=attention-queue_held] button"), null);
});

test("a reached budget is a warning line with nothing to press: the Director lifts it in the Sessions' rail", async () => {
  const budget = item({ kind: "budget", tone: "warn" });
  const { find } = await mount(Attention, { items: [budget], busy: "" });
  assert.equal(find("[data-test=attention-budget]")!.getAttribute("data-tone"), "warn");
  assert.match(find("[data-test=attention-budget]")!.textContent ?? "", /Budget atteint/);
  assert.equal(find("[data-test=attention-budget] button"), null);
});

const portrait = (name: string) => item({ kind: "template_changed", tone: "info", template: "avatar", name, latest: "bbbbbbb" });

test("an avatar changed in its library is one line each, keyed by its name, with the two images side by side", async () => {
  const { find, findAll, emitted } = await mount(Attention, { items: [portrait("bach.png"), portrait("liszt.jpg")], busy: "" });
  assert.deepEqual(findAll("li").map((li) => li.getAttribute("data-test")), ["attention-template_changed-bach.png", "attention-template_changed-liszt.jpg"]);
  const row = find("[data-test='attention-template_changed-bach.png']")!;
  assert.deepEqual([...row.querySelectorAll("img")].map((i) => i.getAttribute("src")?.replace(/\?v=\d+/, "")), ["/api/avatars/bach.png", "/api/avatars/bach.png/upstream"]);
  (row.querySelector("[data-test=avatar-replace]") as HTMLButtonElement).click();
  (row.querySelector("[data-test=avatar-keep]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.choose, [["bach.png", "replace"], ["bach.png", "keep"]]);
});
