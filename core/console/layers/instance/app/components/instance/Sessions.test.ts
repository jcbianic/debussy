import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { InstanceSession } from "../../utils/instance.ts";
import Sessions from "./Sessions.vue";

const NOW = Date.parse("2026-11-08T12:00:00Z");
const session = (o: Partial<InstanceSession>): InstanceSession =>
  ({ id: "i1", name: "instance", status: "done", started_at: "2026-11-08T11:00:00Z", ended_at: "2026-11-08T11:55:00Z", title: "L'instance Démo", role: "instance", pending: 0, ...o } as InstanceSession);

test("each session of the instance leads to its page, the newest first, with its status", async () => {
  const sessions = [session({ id: "i2", name: "instance-2", title: "Le README", status: "running", pending: 1 }), session({})];
  const { findAll } = await mount(Sessions, { sessions, busy: false, failure: "", clock: () => NOW, modelValue: "", files: [] });
  const rows = findAll("[data-test=instance-session-row]");
  assert.deepEqual(rows.map((r) => r.querySelector("a")!.getAttribute("href")), ["/observability/sessions/i2", "/observability/sessions/i1"]);
  assert.match(rows[0]!.textContent!, /Le README[\s\S]*instance-2[\s\S]*\+1 en attente[\s\S]*en cours/);
  assert.match(rows[1]!.textContent!, /il y a 5 min/);
  assert.equal(rows[0]!.querySelector(".pill")!.getAttribute("data-tone"), "active");
});

test("without any, it says what one is for; a new one may start without a subject", async () => {
  const { find, emitted } = await mount(Sessions, { sessions: [], busy: false, failure: "", clock: () => NOW, modelValue: "", files: [] });
  assert.match(find(".instance-panel__hint")!.textContent!, /Une session par sujet/);
  const start = find("button[type=submit]") as HTMLButtonElement;
  assert.equal(start.getAttribute("aria-label"), "Nouvelle session");
  assert.equal(start.disabled, false);
  (find("form") as HTMLFormElement).dispatchEvent(new Event("submit"));
  assert.deepEqual(emitted.start, [[]]);
});

test("a file dropped on the composer of a new session is the page's", async () => {
  const photo = new File(["x"], "photo.png", { type: "image/png" });
  const { find, emitted } = await mount(Sessions, { sessions: [], busy: false, failure: "", clock: () => NOW, modelValue: "", files: [] });
  const e = new Event("drop", { bubbles: true, cancelable: true });
  Object.defineProperty(e, "dataTransfer", { value: { files: [photo] } });
  find("[data-test=composer]")!.dispatchEvent(e);
  await new Promise((r) => setTimeout(r, 0));
  assert.deepEqual(emitted["update:files"]?.at(-1), [[photo]]);
});

test("the request for an evolution is offered beside the new subject when the instance can receive it, and asks the page to open it", async () => {
  const base = { sessions: [], busy: false, failure: "", clock: () => NOW, modelValue: "", files: [] };
  const without = await mount(Sessions, base);
  assert.equal(without.find("[data-test=instance-evolve]"), null);
  const { find, emitted } = await mount(Sessions, { ...base, evolve: true });
  assert.match(find("[data-test=instance-evolve]")!.textContent!, /Demander une évolution/);
  (find("[data-test=instance-evolve]") as HTMLButtonElement).click();
  assert.equal(emitted.evolve?.length, 1);
});

test("UX 89: the section is the steward's, by its persona and its role, never its id; without a subject it says so before its help", async () => {
  const base = { sessions: [], busy: false, failure: "", clock: () => NOW, modelValue: "", files: [] };
  const satie = { id: "a7k2qx", name: "Satie", title: "Instance Steward", has_face: true };
  const { find, findAll, set } = await mount(Sessions, { ...base, steward: satie });
  assert.equal(find("h2")!.textContent, "Satie · Instance Steward");
  assert.doesNotMatch(find("[data-test=instance-sessions]")!.textContent!, /a7k2qx/);
  assert.deepEqual(findAll("section > p").map((p) => p.textContent!.slice(0, 20)), ["Aucun sujet ouvert", "Une session par suje"]);
  await set({ steward: { ...satie, title: "" } });
  assert.equal(find("h2")!.textContent, "Satie · Instance Steward");
  await set({ steward: { id: "instance-steward", name: "instance-steward", title: "", has_face: false } });
  assert.equal(find("h2")!.textContent, "Instance Steward");
  await set({ steward: null, sessions: [session({})] });
  assert.equal(find("h2")!.textContent, "Instance Steward");
  assert.equal(find("[data-test=instance-sessions-none]"), null);
});

test("its sessions are not read yet: not said to be none", async () => {
  const { find, set } = await mount(Sessions, { sessions: undefined, busy: false, failure: "", clock: () => NOW, modelValue: "", files: [] });
  assert.equal(find("[data-test=instance-sessions-none]")!.textContent, "…");
  await set({ sessions: [] });
  assert.equal(find("[data-test=instance-sessions-none]")!.textContent, "Aucun sujet ouvert");
});
