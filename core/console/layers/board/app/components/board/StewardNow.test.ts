import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardStewardState } from "../../utils/boardStewards.ts";
import StewardNow from "./StewardNow.vue";

const NOW = Date.parse("2026-11-19T10:00:00Z");
const session = (more = {}) => ({ id: "s1", name: "task-flux-1", status: "idle", archived: false, started_at: "2026-11-19T09:30:00Z", ended_at: null, ...more });
const keeper = (status: string, more = {}) => ({ name: "task-flux-1", session: "s1", status, cost_usd: 1, last_said: "J'ai relu la n° 52 : rien ne bloque.", last_card: 57, cards: [{ id: 57, title: "Export", state: "build", told_at: "2026-11-19T09:57:00Z", n: 1, tries: 3, asks: false }], ...more });
const entry = (status: string, more = {}) => ({ id: "watch", kind: "task", status, agents: [{ name: "task-flux-1", current: session() }], keepers: [keeper(status)], held: 0, cards: [], next_card: 0, next_at: "", off_since: "", ...more }) as unknown as BoardStewardState;
const row = { card: 57, title: "Export CSV", sub: "", tone: "active", label: "en cours", outline: true };
const run = { duration: "2 min 40 s", step: { kind: "Read", text: "src/export.py" }, error: "API Error 529" };
const props = (status: string, more: Record<string, unknown> = {}) => ({ entry: entry(status), keeper: entry(status).keepers[0], card: row, run: null, board: "flux", now: NOW, relief: null, ...more });
const text = (el: Element | null): string => { const out: string[] = []; const walk = (n: Node) => { if (n.nodeType === 3) out.push(n.textContent!.trim()); else n.childNodes.forEach(walk); }; walk(el!); return out.filter(Boolean).join(" ").replace(/ ([,.])/g, "$1"); };

test("at work: the card it treats leads to its page, with its title, when it was told, its run and the last step of its trace", async () => {
  const { find } = await mount(StewardNow, props("running", { run }));
  assert.equal(find("[data-test=steward-now]")!.getAttribute("data-status"), "running");
  assert.equal(find("[data-test=steward-now-card]")!.getAttribute("href"), "/cards/57");
  assert.match(text(find("[data-test=steward-now-card]")), /n° 57 Export CSV/);
  assert.match(text(find("[data-test=steward-now]")), /Dernière carte dite, à 09:57/);
  assert.equal(text(find("[data-test=steward-now-run]")), "run 2 min 40 s");
  assert.equal(text(find("[data-test=steward-now-step]")), "Read src/export.py");
  assert.equal(find("[data-test=steward-now-said]"), null);   // what it said last is for when it rests
  assert.equal(find("a[href='/observability/sessions/s1']")!.textContent, "task-flux-1");
});

test("at work, before its run is read: the card alone, no run and no step", async () => {
  const { find } = await mount(StewardNow, props("running"));
  assert.ok(find("[data-test=steward-now-card]"));
  assert.equal(find("[data-test=steward-now-run]"), null);
  assert.equal(find("[data-test=steward-now-step]"), null);
});

test("at rest: since when, and its last words, or that it has said nothing since its relief", async () => {
  const { find, set } = await mount(StewardNow, props("idle"));
  assert.match(text(find("[data-test=steward-now]")), /Au repos depuis 09:30/);
  assert.equal(text(find("[data-test=steward-now-said]")), "J'ai relu la n° 52 : rien ne bloque.");
  await set({ keeper: keeper("idle", { last_said: "" }) });
  assert.equal(text(find("[data-test=steward-now-said]")), "Rien dit encore depuis sa relève.");
});

test("failed: the error, and the card that waits", async () => {
  const { find } = await mount(StewardNow, props("failed", { run, card: { ...row, label: "run en échec" } }));
  assert.match(text(find("[data-test=steward-now]")), /Son run de 09:30 s'est arrêté en erreur/);
  assert.equal(text(find("[data-test=steward-now-error]")), "API Error 529");
  assert.match(text(find("[data-test=steward-now]")), /La carte qu'il traitait, n° 57, attend\./);
});

test("suspended: the notices held, said to leave at once on resuming, with its last words", async () => {
  const { find, set } = await mount(StewardNow, props("running", { entry: entry("off", { held: 3, off_since: "2026-11-19T05:00:00Z" }) }));
  assert.equal(find("[data-test=steward-now]")!.getAttribute("data-status"), "off");
  assert.match(text(find("[data-test=steward-now]")), /Suspendu depuis 05:00, sur cette machine/);
  assert.equal(text(find("[data-test=steward-now-held]")), "Rien ne lui est dit. 3 avis retenus ; ils partiront d'un coup à la reprise.");
  assert.ok(find("[data-test=steward-now-said]"));
  await set({ entry: entry("off", { held: 1, off_since: "2026-11-19T05:00:00Z" }) });
  assert.match(text(find("[data-test=steward-now-held]")), /1 avis retenu ; il partira d'un coup/);
});

test("not yet born: the card that will make it born and when; nobody to talk to", async () => {
  const cards = [{ card: 61, title: "Filtre", since: "2026-11-19T09:20:00Z", at: "2026-11-19T10:07:00Z", told: false }];
  const { find, set } = await mount(StewardNow, props("unborn", { entry: entry("unborn", { keepers: [], agents: [], cards, next_card: 61, next_at: "2026-11-19T10:07:00Z" }), keeper: undefined, card: undefined }));
  assert.match(text(find("[data-test=steward-now-unborn]")), /^Il naîtra quand une première carte lui sera dite : n° 61 « Filtre », dans 7 min\.$/);
  assert.equal(find("[data-test=steward-now-unborn] a")!.getAttribute("href"), "/cards/61");
  assert.match(text(find("[data-test=steward-now]")), /personne à qui parler/);
  assert.equal(find("a[href^='/observability/sessions/']"), null);
  await set({ entry: entry("unborn", { keepers: [], agents: [], cards: [] }) });
  assert.match(text(find("[data-test=steward-now-unborn]")), /à la prochaine entrée/);
});

test("a failed keeper offers to be relieved, a suspended post to be resumed; both ask the page", async () => {
  const failed = await mount(StewardNow, props("failed", { run }));
  (failed.find("[data-test=steward-now-relieve]") as HTMLElement).click();
  assert.equal(failed.emitted.relieve!.length, 1);
  const off = await mount(StewardNow, props("off"));
  (off.find("[data-test=steward-now-resume]") as HTMLElement).click();
  assert.equal(off.emitted.resume!.length, 1);
  assert.equal(off.find("[data-test=steward-now-relieve]"), null);
  const running = await mount(StewardNow, props("running"));
  assert.equal(running.find("[data-test=steward-now-relieve]"), null);
});

test("after a relief the new session is shown with the former one archived and the reason it was told; only for the keeper relieved", async () => {
  const relief = { keeper: "task-flux-1", at: "2026-11-19T09:58:00Z", from: "task-flux-1", reason: "son contexte est plein" };
  const { find, set } = await mount(StewardNow, props("idle", { relief }));
  assert.match(text(find("[data-test=steward-now-relieved]")), /^Relevé à 09:58\. Session neuve task-flux-1, née de votre relève ; la précédente, task-flux-1, est archivée\. Motif dit à la relève : « son contexte est plein »\.$/);
  await set({ relief: { ...relief, keeper: "task-flux-2" } });
  assert.equal(find("[data-test=steward-now-relieved]"), null);
});
