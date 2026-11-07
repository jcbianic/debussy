import { afterEach, test } from "node:test";
import assert from "node:assert/strict";
import { createStreamLink, type LinkStatus, type SourceLike, type StreamLinkDeps } from "./streamLink.ts";

const wait = (ms: number) => new Promise((ok) => setTimeout(ok, ms));

// Une fausse source : ce que le lien lui demande, et de quoi lui faire dire quelque chose.
class FakeSource implements SourceLike {
  readyState = 1;
  closed = false;
  onerror: ((e?: unknown) => void) | null = null;
  private listeners = new Map<string, ((e: { data?: unknown }) => void)[]>();
  addEventListener(type: string, l: (e: { data?: unknown }) => void) { this.listeners.set(type, [...(this.listeners.get(type) ?? []), l]); }
  close() { this.closed = true; this.readyState = 2; }
  emit(type: string, data?: string) { for (const l of this.listeners.get(type) ?? []) l({ data }); }
}

// Un lien isolé : ses sources, son onglet (caché ou non), ce qu'il a dit, avec des délais courts.
const rigs: { link: { close(): void } }[] = [];
function rig(over: Partial<StreamLinkDeps> = {}) {
  const sources: FakeSource[] = [];
  const state = { hidden: false, visibility: undefined as undefined | (() => void), statuses: [] as LinkStatus[], snapshots: [] as string[], deltas: [] as string[], seen: 0, probes: 0, watchers: 0 };
  const link = createStreamLink({
    openSource: () => { const s = new FakeSource(); sources.push(s); return s; },
    isHidden: () => state.hidden,
    watchVisibility: (l) => { state.watchers++; state.visibility = l; },
    onStatus: (s) => state.statuses.push(s), onSnapshot: (d) => state.snapshots.push(d), onDelta: (d) => state.deltas.push(d),
    onSeen: () => { state.seen++; }, probe: () => { state.probes++; },
    hiddenCloseMs: 30, reopenMs: 20, silenceMs: 40, ...over,
  });
  const r = { link, sources, state };
  rigs.push(r);
  return r;
}
// Chaque test arrête ses liens : un chien de garde qui se réarme garderait le processus en vie.
afterEach(() => { while (rigs.length) rigs.pop()!.link.close(); });

test("connecter ouvre une source, une seule fois ; la visibilité n'est écoutée qu'une fois", () => {
  const { link, sources, state } = rig();
  link.connect(); link.connect();
  assert.equal(sources.length, 1);
  assert.equal(state.watchers, 1);
});

test("un snapshot et une différence parviennent à l'appelant, sans que le lien les lise", () => {
  const { link, sources, state } = rig();
  link.connect();
  sources[0]!.emit("snapshot", "{\"a\":1}");
  sources[0]!.emit("delta", "{\"b\":2}");
  assert.deepEqual([state.snapshots, state.deltas], [["{\"a\":1}"], ["{\"b\":2}"]]);
});

test("les messages d'une source refermée n'ont plus cours", () => {
  const { link, sources, state } = rig();
  link.connect();
  link.resync();
  assert.equal(sources.length, 2);
  assert.equal(sources[0]!.closed, true);
  sources[0]!.emit("snapshot", "vieux");
  sources[1]!.emit("snapshot", "neuf");
  assert.deepEqual(state.snapshots, ["neuf"]);
});

test("onglet caché : rien n'est parsé, on note seulement qu'on a manqué quelque chose", () => {
  const { link, sources, state } = rig();
  link.connect();
  state.hidden = true;
  sources[0]!.emit("delta", "{}");
  assert.deepEqual([state.deltas, state.seen, state.statuses], [[], 1, ["live"]]);
});

test("retour d'un onglet qui a manqué des messages : on rouvre le flux pour avoir l'état entier ; sans rien manqué, on le laisse", () => {
  const { link, sources, state } = rig();
  link.connect();
  state.hidden = true; sources[0]!.emit("delta", "{}"); state.hidden = false;
  state.visibility!();
  assert.equal(sources.length, 2);
  state.visibility!();   // plus rien de manqué
  assert.equal(sources.length, 2);
});

test("caché trop longtemps, l'onglet ferme son flux ; au retour il le rouvre", async () => {
  const { link, sources, state } = rig({ silenceMs: 10_000 });
  link.connect();
  state.hidden = true; state.visibility!();
  await wait(70);
  assert.equal(sources[0]!.closed, true);
  assert.equal(link.isOpen(), false);
  state.hidden = false; state.visibility!();
  assert.equal(sources.length, 2);
  assert.equal(link.isOpen(), true);
});

test("revenir avant le délai annule la fermeture", async () => {
  const { link, sources, state } = rig({ silenceMs: 10_000 });
  link.connect();
  state.hidden = true; state.visibility!();
  state.hidden = false; state.visibility!();
  await wait(70);
  assert.equal(sources[0]!.closed, false);
});

test("une erreur : reconnexion dite ; si la source est fermée pour de bon, un coup d'œil à la santé puis on rouvre après le délai", async () => {
  const { link, sources, state } = rig();
  link.connect();
  sources[0]!.onerror!();   // le navigateur se reconnecte seul : on ne fait que le dire
  assert.deepEqual([state.statuses, sources.length, state.probes], [["reconnecting"], 1, 0]);
  sources[0]!.readyState = 2;
  sources[0]!.onerror!();
  assert.equal(state.probes, 1);
  assert.equal(sources.length, 1);
  await wait(50);
  assert.equal(sources.length, 2);
});

test("une erreur d'une source refermée est ignorée", () => {
  const { link, sources, state } = rig();
  link.connect();
  link.resync();
  sources[0]!.readyState = 2;
  sources[0]!.onerror!();
  assert.deepEqual([state.statuses, state.probes], [[], 0]);
});

test("flux muet : le chien de garde le dit, ferme la source et la rouvre ; un ping le retient", async () => {
  const { link, sources, state } = rig();
  link.connect();
  await wait(25); sources[0]!.emit("ping");
  await wait(25); sources[0]!.emit("ping");
  assert.equal(sources.length, 1);
  await wait(70);
  assert.deepEqual([state.statuses.includes("reconnecting"), sources[0]!.closed, sources.length], [true, true, 2]);
});

test("deux liens ne partagent rien", () => {
  const a = rig(), b = rig();
  a.link.connect();
  assert.deepEqual([a.link.isOpen(), b.link.isOpen(), b.sources.length], [true, false, 0]);
});
