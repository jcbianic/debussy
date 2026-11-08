import test from "node:test";
import assert from "node:assert/strict";
import type { ReleaseDetailView } from "../../contract-guildery/releases.ts";
import { sendShipMerge, shipMergeCommand, shipMergeState } from "./shipMerge.ts";

const detail = (ship?: ReleaseDetailView["ship"]) => ({ rev: "r", at: "x", row: {}, unavailable: [], ship }) as unknown as ReleaseDetailView;
const HEAD = "a".repeat(40);

test("le bouton n'est actif que si la passerelle sert la commande, que tout est vert et que la tête est connue", () => {
  assert.equal(shipMergeState(detail({ ready: true, head: HEAD, pr: 42, checks: [] }), false, true), "ready");
  assert.equal(shipMergeState(detail({ ready: true, head: HEAD, checks: [] }), false, false), "unsupported");
  assert.equal(shipMergeState(detail({ ready: false, head: HEAD, checks: [] }), false, true), "waiting");
  assert.equal(shipMergeState(detail({ ready: true, checks: [] }), false, true), "waiting");   // pas de tête : la v1 refuserait
  assert.equal(shipMergeState(undefined, false, true), "waiting");
  assert.equal(shipMergeState(detail({ ready: true, head: HEAD, checks: [] }), true, true), "merged");
});

test("la commande porte la tête vue par le Directeur", () => {
  assert.deepEqual(shipMergeCommand("1.6.0", HEAD), { kind: "ship-merge", id: "1.6.0", head: HEAD });
});

test("sendShipMerge rend le reçu, un refus tel quel, et un reçu d'indisponibilité sur une panne ou une réponse illisible", async () => {
  const sent: unknown[] = [];
  const ok = await sendShipMerge(async (c) => { sent.push(c); return { ok: true, task: "1.6.0", rev: 3 }; }, "1.6.0", HEAD);
  assert.deepEqual(ok, { ok: true, task: "1.6.0", rev: 3 });
  assert.deepEqual(sent, [{ kind: "ship-merge", id: "1.6.0", head: HEAD }]);
  const refused = { ok: false, error: { code: "conflict", message: "la branche a bougé (bbbbbbbb) depuis ton écran : relis la Livraison" } };
  assert.deepEqual(await sendShipMerge(async () => refused, "1.6.0", HEAD), refused);
  const down = await sendShipMerge(async () => { throw new Error("réseau coupé"); }, "1.6.0", HEAD);
  assert.deepEqual(down, { ok: false, error: { code: "unavailable", message: "réseau coupé" } });
  const junk = await sendShipMerge(async () => "<html>", "1.6.0", HEAD);
  assert.equal(junk.ok, false);
});
