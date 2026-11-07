// Le journal de la liaison : une ligne par transition, la cause dite, jamais une ligne par tentative.
import assert from "node:assert/strict";
import { test } from "node:test";
import { createHttpGateway } from "./http-gateway.ts";
import { createHub, type HubSource } from "./hub.ts";
import { createLinkLog } from "./linklog.ts";

const clock = () => { let t = Date.parse("2026-10-30T16:00:00.000Z"); return { now: () => t, tick: (ms: number) => (t += ms) }; };

test("liaison : établie, coupée avec sa cause, tentatives dites rarement, rétablie avec la durée de la coupure", () => {
  const c = clock();
  const lines: string[] = [];
  const log = createLinkLog((l) => lines.push(l), c.now);
  log.connected();
  log.connected();   // pas de transition : rien
  c.tick(5000);
  log.broken("flux muet", "flux muet depuis 45 s");
  log.retrying();
  for (let i = 0; i < 29; i++) { log.broken("erreur", "fetch failed"); log.retrying(); }   // une cause nouvelle une fois, puis rien
  c.tick(30_000);
  log.connected();
  assert.match(lines[0]!, /^2026-10-30T16:00:00\.000Z Console : liaison avec le cœur établie : connecté$/);
  assert.match(lines[1]!, /^2026-10-30T16:00:05\.000Z .* coupée : flux muet \(flux muet depuis 45 s\)$/);
  assert.match(lines[2]!, /reconnexion, tentative 1$/);
  assert.match(lines[3]!, /toujours coupée : erreur \(fetch failed\)$/);
  assert.match(lines.at(-2)!, /tentative 30/);   // toutes les 30
  assert.match(lines.at(-1)!, /rétablie : connecté \(coupée depuis 30 s, 30 tentatives\)$/);
  assert.equal(lines.length, 6);
});

test("liaison : un flux fermé volontairement repart de zéro (la prochaine ouverture est « établie »)", () => {
  const lines: string[] = [];
  const log = createLinkLog((l) => lines.push(l));
  log.connected();
  log.closed();
  assert.equal(log.state(), "idle");
  log.connected();
  assert.equal(lines.length, 2);
  assert.match(lines[1]!, /établie : connecté$/);
});

test("liaison : un premier échec est « impossible à établir », le cœur qui ferme le flux est dit", () => {
  const lines: string[] = [];
  const log = createLinkLog((l) => lines.push(l));
  log.broken("erreur", "le cœur répond 503 sur /api/stream");
  assert.match(lines[0]!, /impossible à établir : erreur \(le cœur répond 503 sur \/api\/stream\)$/);
  log.connected();
  log.broken("flux fermé", "le cœur a terminé le flux");
  assert.match(lines.at(-1)!, /coupée : flux fermé/);
});

test("http : un flux muet, puis le retour, donnent leurs lignes (et pas le contenu du flux)", async () => {
  const lines: string[] = [];
  const log = createLinkLog((l) => lines.push(l));
  let calls = 0;
  const fetch = (async (_url: string, init: RequestInit) => {
    calls += 1;
    if (calls === 1) {
      // Un flux qui ne dit rien : le silence (30 ms) le coupe.
      return new Response(new ReadableStream({ start(controller) { init.signal?.addEventListener("abort", () => controller.error(init.signal?.reason)); } }), { status: 200 });
    }
    if (calls === 2) return new Response("panne", { status: 503 });
    return new Response(new ReadableStream({ start(controller) { init.signal?.addEventListener("abort", () => controller.error(init.signal?.reason)); } }), { status: 200 });
  }) as unknown as typeof globalThis.fetch;
  const stop = createHttpGateway("http://127.0.0.1:8911", { fetch, silenceMs: 30, reconnectMs: 5, log }).subscribe(() => {});
  await new Promise((r) => setTimeout(r, 200));
  stop();
  assert.match(lines[0]!, /établie : connecté$/);
  assert.match(lines[1]!, /coupée : flux muet \(flux muet depuis 0\.03 s\)$/);
  assert.ok(lines.some((l) => /erreur \(le cœur répond 503 sur \/api\/stream\)/.test(l)), lines.join("\n"));
  assert.ok(lines.some((l) => /rétablie : connecté/.test(l)));
});

test("hub : ouverture, rupture (nombre d'onglets), fermeture au repos et échec de lecture directe sont dits", async () => {
  const lines: string[] = [];
  let status: (up: boolean) => void = () => {};
  let fail = false;
  const source: HubSource = {
    async snapshot() { if (fail) throw new Error("le cœur répond 503 sur /api/state"); return { v: 1, rev: 1, cards: [] } as never; },
    subscribe(_on, { onStatus } = {}) { status = onStatus ?? (() => {}); return () => {}; },
  };
  const hub = createHub(source, { graceMs: 10, log: (l) => lines.push(l) });
  await hub.ready();
  hub.join({ send() {}, down() {} });
  hub.join({ send() {}, down() {} });
  status(false);
  assert.match(lines[0]!, /^\S+ Console : flux partagé ouvert vers le cœur$/);
  assert.match(lines[1]!, /rompu : 2 onglets fermés, ils se reconnectent$/);
  await new Promise((r) => setTimeout(r, 40));
  assert.match(lines.at(-1)!, /fermé vers le cœur : aucun onglet depuis 0\.01 s$/);
  fail = true;
  await assert.rejects(hub.ready());
  assert.match(lines.at(-1)!, /lecture directe du cœur en échec \(le cœur répond 503 sur \/api\/state\)/);
  hub.close();
});
