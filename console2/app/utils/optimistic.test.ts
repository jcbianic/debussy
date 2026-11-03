import assert from "node:assert/strict";
import test from "node:test";
import type { Receipt, Snapshot } from "@contract";
import { applyPending, createOptimistic, type OptimisticDeps, type Pending } from "./optimistic.ts";

const steps = ["framing", "awaiting-verdict", "go-sent", "building", "delivered", "closed"].map((id) => ({ id, label: id }));
const card = (task: string, step: string) => ({ context: "self", task, step, since: "2026-10-30T08:00:00Z", title: task, framing: { version: 1, status: "awaiting-verdict" as const, fields: {} } });
const snap = (rev: number, cards = [card("a", "awaiting-verdict"), card("b", "awaiting-verdict")]) => ({ v: 1, rev, at: "", contexts: [], steps, cards, versions: {}, incidents: [], capabilities: ["verdict"], unavailable: [] }) as unknown as Snapshot;

// Un banc : horloge de minuteurs à la main, snapshot courant réglable, envoi commandé par le test.
function bench(over: Partial<OptimisticDeps> = {}) {
  const log = { changes: [] as Pending[][], timeouts: [] as Pending[], refreshes: 0 };
  const state = { rev: 100, timers: [] as { fn: () => void; ms: number; live: boolean }[] };
  const o = createOptimistic({
    onChange: (p) => log.changes.push(p), currentRev: () => state.rev, refresh: async () => { log.refreshes++; }, onTimeout: (p) => log.timeouts.push(p),
    now: () => "2026-10-30T09:00:00Z", setTimer: (fn, ms) => { const t = { fn, ms, live: true }; state.timers.push(t); return t; }, clearTimer: (h) => { (h as { live: boolean }).live = false; }, ...over,
  });
  const fire = async () => { for (const t of state.timers.filter((x) => x.live)) { t.live = false; await (t.fn() as unknown as Promise<void>); } };
  return { o, log, state, fire };
}
const ok = (rev: number): Receipt => ({ ok: true, rev });
const refused: Receipt = { ok: false, error: { code: "conflict", message: "carte déjà tranchée" } };
const step = (s: Snapshot | null, t: string) => s!.cards.find((c) => c.task === t)!.step;

test("application immédiate : Go -> Go transmis, Rejeter -> Fermée, Ajuster : la carte reste, son cadrage s'ajuste", () => {
  const s = snap(100);
  const go = applyPending(s, [{ task: "a", verdict: "validate", sentAt: "T" }]);
  assert.equal(step(go, "a"), "go-sent"); assert.equal(go!.cards[0]!.since, "T"); assert.equal(go!.cards[0]!.framing!.status, "validated");
  assert.equal(step(go, "b"), "awaiting-verdict"); assert.equal(go!.cards[1], s.cards[1]);   // les autres cartes gardent leur identité
  assert.equal(step(applyPending(s, [{ task: "a", verdict: "reject", sentAt: "T", note: "non" }]), "a"), "closed");
  const adj = applyPending(s, [{ task: "a", verdict: "adjust", sentAt: "T", note: "plus court" }]);
  assert.equal(step(adj, "a"), "awaiting-verdict"); assert.equal(adj!.cards[0]!.framing!.status, "adjusting"); assert.equal(adj!.cards[0]!.framing!.note, "plus court");
  assert.equal(applyPending(s, []), s); assert.equal(applyPending(null, [{ task: "a", verdict: "validate", sentAt: "T" }]), null);
});

test("une transition que la passerelle refuserait n'est pas montrée", () => {
  const s = snap(100, [card("a", "building"), card("c", "framing"), card("d", "closed")]);
  assert.equal(applyPending(s, [{ task: "a", verdict: "validate", sentAt: "T" }, { task: "c", verdict: "adjust", sentAt: "T" }, { task: "d", verdict: "reject", sentAt: "T" }]), s);
  assert.equal(step(applyPending(s, [{ task: "c", verdict: "reject", sentAt: "T" }]), "c"), "closed");   // Rejeter reste possible sur une idée
});

test("le clic pose la surcouche avant la réponse de la passerelle", async () => {
  const { o, log } = bench();
  let release!: (r: Receipt) => void;
  const run = o.run("a", "validate", undefined, () => new Promise<Receipt>((r) => (release = r)));
  assert.equal(o.isPending("a"), true); assert.equal(log.changes.length, 1);   // posée de façon synchrone
  release(ok(101)); await run;
});

test("confirmation par rev : la surcouche tient tant que le snapshot de la rev du reçu n'est pas arrivé", async () => {
  const { o, state, log } = bench();
  await o.run("a", "validate", undefined, async () => ok(101));
  assert.equal(o.isPending("a"), true);
  state.rev = 100; o.observe(); assert.equal(o.isPending("a"), true);   // un snapshot plus ancien, encore en vol : ne remet rien à l'ancienne étape
  state.rev = 101; o.observe(); assert.equal(o.isPending("a"), false);
  assert.equal(log.timeouts.length, 0);
});

test("le snapshot de la rev du reçu peut arriver avant le reçu", async () => {
  const { o, state } = bench();
  await o.run("a", "validate", undefined, async () => { state.rev = 105; return ok(103); });
  assert.equal(o.isPending("a"), false);
});

test("rollback sur erreur de la commande (409, 403, 501, réseau) : le reçu d'erreur est rendu tel quel", async () => {
  const { o, log } = bench();
  assert.deepEqual(await o.run("a", "validate", undefined, async () => refused), refused);
  assert.equal(o.isPending("a"), false); assert.equal(log.timeouts.length, 0);
  const net = await o.run("a", "reject", "n", async () => { throw new Error("fetch failed"); });
  assert.equal(net.ok, false); assert.equal(o.isPending("a"), false);
  assert.equal(o.pending().length, 0);
});

test("pas de double verdict pour une même carte pendant l'envoi ; une autre carte reste libre", async () => {
  const { o } = bench();
  let release!: (r: Receipt) => void;
  const first = o.run("a", "validate", undefined, () => new Promise<Receipt>((r) => (release = r)));
  const second = await o.run("a", "validate", undefined, async () => { throw new Error("ne doit pas partir"); });
  assert.equal(second.ok, false); assert.match((second as { error: { message: string } }).error.message, /déjà en cours/);
  assert.equal((await o.run("b", "reject", "x", async () => ok(101))).ok, true);
  release(ok(101)); await first;
});

test("délai de sécurité : sans snapshot confirmant, la surcouche est retirée et signalée", async () => {
  const { o, log, fire, state } = bench();
  await o.run("a", "validate", undefined, async () => ok(101));
  assert.equal(state.timers.at(-1)!.ms, 15_000);
  await fire();
  assert.equal(o.isPending("a"), false); assert.equal(log.refreshes, 1); assert.deepEqual(log.timeouts.map((p) => p.task), ["a"]);
});

test("délai de sécurité : une relecture directe qui confirme (flux coupé) garde le changement, sans alerte", async () => {
  const holder = { rev: (() => 0) as () => number };
  const { o, log, fire, state } = bench({ refresh: async () => { holder.rev(); } });
  holder.rev = () => (state.rev = 101);   // la relecture directe adopte le snapshot de la rev du reçu
  await o.run("a", "validate", undefined, async () => ok(101));
  await fire();
  assert.equal(o.isPending("a"), false); assert.equal(log.timeouts.length, 0);
});

test("Pas maintenant : la carte ne change ni d'étape ni de cadrage (le contrat n'a pas de champ « reportée »), la surcouche n'est que le verrou des boutons", () => {
  const base = snap(100);
  const out = applyPending(base, [{ task: "a", verdict: "later", sentAt: "T" }]);
  assert.equal(out, base);
});

// ─── Fermeture (close) et surcouche tenue (hold) ───
import { applyPending as apply2, createOptimistic as create2, type Pending as P2 } from "./optimistic.ts";
const stepsC = [{ id: "awaiting-verdict" }, { id: "closed" }, { id: "go-sent" }] as never;
const snapC = (step: string) => ({ rev: 1, steps: stepsC, cards: [{ task: "T", step, since: "2026-01-01T00:00:00Z" }] }) as never;

test("close : la carte passe à « closed » sans toucher à son cadrage ; sans objet sur une carte fermée ou livrée", () => {
  const p: P2 = { task: "T", verdict: "close", sentAt: "2026-11-03T10:00:00Z" };
  const out = apply2(snapC("building"), [p]) as { cards: { step: string; since: string }[] };
  assert.equal(out.cards[0]!.step, "closed");
  assert.equal(out.cards[0]!.since, "2026-11-03T10:00:00Z");
  for (const done of ["closed", "delivered", "rejected"]) { const s = snapC(done); assert.equal(apply2(s, [p]), s); }
});

test("hold : tenue au geste, levée à l'annulation ; l'envoi la remplace et la levée tardive ne défait pas l'envoi", async () => {
  const seen: P2[][] = [];
  const o = create2({ onChange: (n) => seen.push(n), currentRev: () => 0, refresh: async () => {}, onTimeout: () => {}, now: () => "t", setTimer: () => 0, clearTimer: () => {} });
  const release = o.hold("T", "close");
  assert.equal(o.isPending("T"), true);
  release();
  assert.equal(o.isPending("T"), false);

  const release2 = o.hold("T", "close");
  const receipt = await o.run("T", "close", undefined, async () => ({ ok: true, rev: 5 }) as never);
  assert.equal(receipt.ok, true);
  release2();
  assert.equal(o.isPending("T"), true, "la surcouche de l'envoi tient jusqu'au snapshot de rev 5");
});

test("hold : une carte déjà en vol n'est pas tenue une seconde fois ; un second envoi reste refusé", async () => {
  const o = create2({ onChange: () => {}, currentRev: () => 0, refresh: async () => {}, onTimeout: () => {}, now: () => "t", setTimer: () => 0, clearTimer: () => {} });
  let resolve: (r: never) => void = () => {};
  const first = o.run("T", "close", undefined, () => new Promise((r) => { resolve = r as never; }));
  o.hold("T", "close");
  const second = await o.run("T", "close", undefined, async () => ({ ok: true, rev: 1 }) as never);
  assert.equal(second.ok, false);
  resolve({ ok: false, error: { code: "conflict", message: "x" } } as never);
  await first;
  assert.equal(o.isPending("T"), false);
});
