import { test } from "node:test";
import assert from "node:assert/strict";
import type { DeliveryDetailView } from "@contract";
import { cardDeliveryStatus, cardStopped, deliveryStatus, stopCause } from "./deliveryStatus.ts";

const it = (n: number, startedAt: string) => ({ iteration: n, startedAt });
const stopped = (reason = "main-moved"): DeliveryDetailView => ({ iterations: [it(1, "2026-10-28T08:00:00Z")], landings: [], stopped: { at: "2026-10-28T09:00:00Z", reason } });

test("arrêtée : un arrêt sans rien après", () => {
  const s = deliveryStatus("building", stopped(), Date.parse("2026-10-28T09:30:00Z"));
  assert.equal(s.kind, "stopped");
  assert.equal(s.cause, "la branche principale a avancé pendant la construction");
  assert.equal(s.sinceMin, 30);
});
test("reprise après arrêt : une itération ou un atterrissage plus récent", () => {
  const d = stopped();
  assert.equal(deliveryStatus("building", { ...d, iterations: [...d.iterations, it(2, "2026-10-28T09:10:00Z")] }).kind, "resumed");
  assert.equal(deliveryStatus("landing", { ...d, landings: [{ at: "2026-10-28T09:05:00Z", outcome: "refused" }] }).kind, "resumed");
});
test("normale : pas de livraison, ou pas d'arrêt", () => {
  assert.equal(deliveryStatus("building", undefined).kind, "normal");
  assert.equal(deliveryStatus("building", { iterations: [], landings: [] }).kind, "normal");
});
test("carte livrée ou rejetée : un ancien arrêt ne compte pas", () => {
  assert.equal(deliveryStatus("delivered", stopped()).kind, "closed");
  assert.equal(deliveryStatus("rejected", stopped()).kind, "closed");
});
test("libellés de cause", () => {
  assert.equal(stopCause("max-iterations"), "nombre maximal d'itérations atteint");
  assert.equal(stopCause("branch-in-use"), "la branche est déjà utilisée");
  assert.equal(stopCause("branch-switched"), "la branche a changé en cours de route");
  assert.equal(stopCause("no-commit"), "le builder n'a produit aucun commit 5 fois de suite");
  assert.equal(stopCause("aborted"), "interrompue par l'arrêt du cœur");
  assert.equal(stopCause("session-error: exit 1"), "une session a échoué : exit 1");
  assert.equal(stopCause("tests rouges persistants"), "tests rouges persistants");
});

test("le snapshot du cœur porte l'arrêt : la tuile le voit sans détail chargé", () => {
  const view = { stopped: { reason: "no-commit", at: "2026-10-28T09:00:00.000Z" } };
  assert.deepEqual(cardStopped(view), view.stopped);
  assert.deepEqual(cardStopped({}), undefined);
  assert.deepEqual(cardStopped({}, { reason: "main-moved" }), { reason: "main-moved" });
  assert.deepEqual(cardStopped(view, { reason: "main-moved" }), view.stopped, "le cœur l'emporte sur la démo");
  const status = cardDeliveryStatus({ step: "building", stopped: cardStopped(view) }, undefined);
  assert.equal(status.kind, "stopped");
  assert.equal(status.cause, "le builder n'a produit aucun commit 5 fois de suite");
  assert.equal(cardDeliveryStatus({ step: "delivered", stopped: cardStopped(view) }, undefined).kind, "closed");
});
