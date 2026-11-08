// Le flux partagé : un seul flux amont pour tous les onglets, un snapshot sérialisé une fois par révision, et une rupture dite à tous.
import { test } from "node:test";
import assert from "node:assert/strict";
import type { Snapshot } from "../../contract/contract.ts";
import { createHub, type HubListener, type HubSource } from "./hub.ts";

const snap = (rev: number) => ({ v: 1, rev, cards: [] }) as unknown as Snapshot;
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

// Un cœur factice : on y pousse des snapshots, on y rompt le flux, on compte les abonnements et les lectures directes.
function core(initial = snap(1)) {
  let emit: (s: Snapshot) => void = () => {};
  let status: (up: boolean) => void = () => {};
  const calls = { subscribe: 0, snapshot: 0, aborted: 0 };
  let failing: Error | undefined;
  const source: HubSource = {
    async snapshot() {
      calls.snapshot += 1;
      if (failing) throw failing;
      return initial;
    },
    subscribe(onSnapshot, { signal, onStatus } = {}) {
      calls.subscribe += 1;
      emit = onSnapshot;
      status = onStatus ?? (() => {});
      signal?.addEventListener("abort", () => (calls.aborted += 1), { once: true });
      return () => {};
    },
  };
  return { source, calls, push: (s: Snapshot) => emit(s), status: (up: boolean) => status(up), fail: (e?: Error) => (failing = e) };
}
const tab = () => {
  const got: string[] = [];
  let down = 0;
  const events: string[] = [];
  const listener: HubListener = { send: (event, json) => (events.push(event), got.push(json)), down: () => void down++ };
  return { listener, got, events, downs: () => down };
};

test("hub : plusieurs onglets, un seul flux amont, et la même chaîne JSON (sérialisée une fois)", async () => {
  const c = core();
  const hub = createHub(c.source);
  const a = tab(), b = tab();
  await hub.ready();
  hub.join(a.listener);
  await hub.ready();
  hub.join(b.listener);
  assert.equal(c.calls.subscribe, 1);
  assert.equal(c.calls.snapshot, 1, "une seule lecture directe, pour le premier onglet");
  c.push(snap(2));
  assert.equal(a.got.length, 2);
  assert.equal(a.got.at(-1), b.got.at(-1));
  assert.equal(JSON.parse(a.got.at(-1)!).rev, 2);
  hub.close();
});

test("hub : un onglet qui arrive tard reçoit tout de suite le dernier snapshot", async () => {
  const c = core();
  const hub = createHub(c.source);
  await hub.ready();
  const first = tab();
  hub.join(first.listener);
  c.push(snap(5));
  const late = tab();
  await hub.ready();
  hub.join(late.listener);
  assert.deepEqual(late.got.map((j) => JSON.parse(j).rev), [5]);
  hub.close();
});

test("hub : une révision déjà vue ou plus ancienne n'est pas rediffusée", async () => {
  const c = core(snap(3));
  const hub = createHub(c.source);
  const a = tab();
  await hub.ready();
  hub.join(a.listener);
  c.push(snap(3));
  c.push(snap(2));
  c.push(snap(4));
  assert.deepEqual(a.got.map((j) => JSON.parse(j).rev), [3, 4]);
  hub.close();
});

test("hub : la rupture du flux amont ferme tous les onglets, et le suivant relit le cœur", async () => {
  const c = core();
  const hub = createHub(c.source, { graceMs: 1000 });
  const a = tab(), b = tab();
  await hub.ready();
  hub.join(a.listener);
  hub.join(b.listener);
  c.status(false);
  assert.equal(a.downs(), 1);
  assert.equal(b.downs(), 1);
  // Le cœur est toujours en panne : l'onglet qui revient a sa raison, pas un faux snapshot.
  c.fail(new Error("fetch failed"));
  await assert.rejects(hub.ready(), /fetch failed/);
  // Il revient : le flux amont se rétablit et rend un snapshot sain ; les onglets fermés ne reçoivent plus rien.
  c.fail(undefined);
  c.push(snap(9));
  assert.equal(a.got.length, 1);
  await hub.ready();
  assert.equal(c.calls.snapshot, 2, "pas de lecture directe de plus : le flux amont a suffi");
  const again = tab();
  hub.join(again.listener);
  assert.deepEqual(again.got.map((j) => JSON.parse(j).rev), [9]);
  hub.close();
});

test("hub : sans onglet, le flux amont se ferme après le délai de grâce, et se rouvre au suivant", async () => {
  const c = core();
  const hub = createHub(c.source, { graceMs: 30 });
  await hub.ready();
  const leave = hub.join(tab().listener);
  leave();
  await sleep(10);
  assert.equal(c.calls.aborted, 0, "un rechargement de page n'a pas à tout relire");
  await hub.ready();
  const back = tab();
  hub.join(back.listener);
  assert.equal(c.calls.subscribe, 1, "revenu dans le délai : même flux");
  assert.equal(back.got.length, 1);
  hub.close();
  assert.equal(c.calls.aborted, 1);

  const c2 = core();
  const hub2 = createHub(c2.source, { graceMs: 20 });
  await hub2.ready();
  hub2.join(tab().listener)();
  await sleep(60);
  assert.equal(c2.calls.aborted, 1, "le délai passé, le flux amont est fermé");
  await hub2.ready();
  assert.equal(c2.calls.subscribe, 2, "et rouvert au retour d'un onglet");
  hub2.close();
});

test("hub : un cœur qui ne répond pas à l'ouverture ne laisse aucun flux amont ouvert", async () => {
  const c = core();
  c.fail(new Error("ECONNREFUSED"));
  const hub = createHub(c.source, { graceMs: 20 });
  await assert.rejects(hub.ready(), /ECONNREFUSED/);
  await sleep(60);
  assert.equal(c.calls.aborted, 1);
});

// ─── Différences ──────────────────────────────────────────────────────────────────────────────

const withCards = (rev: number, steps: string[]) => ({ v: 1, rev, at: `t${rev}`, cards: steps.map((step, i) => ({ task: `p-${i}`, step })) }) as unknown as Snapshot;

test("hub : l'onglet reçoit le snapshot entier à son arrivée, puis une différence par révision, la même chaîne pour tous", async () => {
  const c = core(withCards(1, ["a", "a", "a", "a"]));
  const hub = createHub(c.source);
  const a = tab(), b = tab();
  await hub.ready();
  hub.join(a.listener);
  hub.join(b.listener);
  c.push(withCards(2, ["a", "b", "a", "a"]));
  assert.deepEqual(a.events, ["snapshot", "delta"]);
  assert.equal(a.got[1], b.got[1]);
  const delta = JSON.parse(a.got[1]!);
  assert.equal(delta.base, 1);
  assert.equal(delta.rev, 2);
  assert.deepEqual(delta.cards.put, [{ task: "p-1", step: "b" }]);
  assert.ok(a.got[1]!.length < a.got[0]!.length, "plus léger que l'état entier");
  hub.close();
});

test("hub : un onglet qui arrive après une différence reçoit l'état entier de la dernière révision, puis les différences suivantes", async () => {
  const c = core(withCards(1, ["a", "a", "a", "a"]));
  const hub = createHub(c.source);
  const first = tab();
  await hub.ready();
  hub.join(first.listener);
  c.push(withCards(2, ["a", "b", "a", "a"]));
  const late = tab();
  hub.join(late.listener);
  assert.deepEqual(late.events, ["snapshot"]);
  assert.equal(JSON.parse(late.got[0]!).rev, 2);
  c.push(withCards(3, ["a", "b", "c", "a"]));
  assert.equal(JSON.parse(late.got[1]!).base, 2, "la différence part de ce que l'onglet tardif a reçu");
  hub.close();
});

test("hub : quand la différence ne vaut pas le coup (la plupart des cartes changent), l'état entier est envoyé", async () => {
  const c = core(withCards(1, ["a", "a", "a", "a"]));
  const hub = createHub(c.source);
  const a = tab();
  await hub.ready();
  hub.join(a.listener);
  c.push(withCards(2, ["b", "b", "b", "a"]));
  assert.deepEqual(a.events, ["snapshot", "snapshot"]);
  assert.equal(JSON.parse(a.got[1]!).rev, 2);
  hub.close();
});
