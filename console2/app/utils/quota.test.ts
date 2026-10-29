import { test } from "node:test";
import assert from "node:assert/strict";
import type { QuotaView } from "@contract";
import { accountOf, fmtReset, quotaOf } from "./quota.ts";

const MIN = 60_000;
const NOW = Date.parse("2026-10-28T10:00:00Z");
const iso = (min: number) => new Date(NOW + min * MIN).toISOString();

test("sans date de remise à zéro : zéro minute et pas d'heure", () => {
  assert.deepEqual(fmtReset(undefined, NOW), { resetsInMin: 0, resetAt: "" });
});
test("la remise à zéro passée vaut zéro minute, jamais un nombre négatif", () => {
  assert.equal(fmtReset(iso(-5), NOW).resetsInMin, 0);
});
test("le même jour : l'heure seule ; un autre jour : le jour de la semaine, sans virgule", () => {
  assert.match(fmtReset(iso(1), NOW).resetAt, /^\d{2}:\d{2}$/);
  const later = fmtReset(iso(3 * 24 * 60), NOW);
  assert.equal(later.resetsInMin, 3 * 24 * 60);
  assert.ok(!later.resetAt.includes(","));
  assert.ok(later.resetAt.length > 5);
});

test("sans quota : ni compte ni quota, jamais inventés", () => {
  assert.equal(accountOf(undefined), null);
  assert.equal(quotaOf(undefined, NOW, 100), null);
  assert.equal(accountOf({ account: { known: false } }), null);
});
test("le compte reprend le courriel, l'organisation et l'abonnement ; un écart de compte est dit", () => {
  const q: QuotaView = { account: { known: true, email: "a@b.fr", organization: "Libon", subscription: "max" }, mismatch: "autre compte" };
  assert.deepEqual(accountOf(q), { email: "a@b.fr", org: "Libon", plan: "max", expected: false, mismatch: "autre compte" });
  assert.equal(accountOf({ account: { known: true } })?.email, "compte inconnu");
  // Guildery dit seulement si le compte est connecté ; sans cette information le champ reste absent.
  assert.equal(accountOf({ account: { known: true, loggedIn: false } })?.loggedIn, false);
  assert.equal("loggedIn" in (accountOf({ account: { known: true } }) ?? {}), false);
});
test("la cible de la fenêtre de 7 jours suit un rythme linéaire jusqu'à l'objectif de fin", () => {
  const half = quotaOf({ account: { known: true }, sevenDay: { percent: 40, resetsAt: iso(3.5 * 24 * 60) } }, NOW, 80);
  assert.equal(half?.sevenDay?.target, 40);
  assert.equal(half?.sevenDay?.endTarget, 80);
  assert.equal(half?.sevenDay?.percent, 40);
  assert.equal(half?.fiveHour, undefined);
});
test("l'âge de la sonde se compte depuis `probedAt` ; sans sonde, null", () => {
  assert.equal(quotaOf({ account: { known: true }, probedAt: iso(-12) }, NOW, 100)?.probedMin, 12);
  assert.equal(quotaOf({ account: { known: true } }, NOW, 100)?.probedMin, null);
});
