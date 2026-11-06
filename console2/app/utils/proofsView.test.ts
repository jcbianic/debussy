import { test } from "node:test";
import assert from "node:assert/strict";
import { proofAge, proofAlt, proofAxes, proofCfgLabel, proofGallery, proofRatio, proofReviewText, proofRows, proofsFailedNote, proofsSentNote } from "./proofsView.ts";
import type { ProofKeyDisplay } from "../data/types.ts";

const variant = (device: "mobile" | "desktop", before = true) => ({ device, lang: "fr", theme: "light", afterUrl: `a-${device}`, ...(before ? { beforeUrl: `b-${device}` } : {}) });
const key = (over: Record<string, unknown> = {}): ProofKeyDisplay => ({
  id: "k", name: "Accueil", expected: "", commit: "c", shortCommit: "c", freshness: "fresh", comments: [], devices: ["mobile", "desktop"], langs: ["fr"], themes: ["light"],
  variants: [variant("mobile"), variant("desktop", false)], ...over,
}) as unknown as ProofKeyDisplay;
const sel = { device: "mobile", lang: "fr", theme: "light" } as const;
const draft = (id: string, over = {}) => ({ id, key: "k", text: id, device: "mobile", lang: "fr", theme: "light", ...over }) as never;

test("libellés : configuration, rapport, alternative", () => {
  assert.equal(proofCfgLabel({ device: "mobile", lang: "fr", theme: "dark" }), "Mobile · FR · Sombre");
  assert.equal(proofRatio("mobile") < 1, true);
  assert.equal(proofRatio("desktop") > 1, true);
  assert.equal(proofAlt(key(), "Avant", { device: "desktop", lang: "en", theme: "light" }), "Avant : Accueil, Bureau · EN · Clair");
  assert.equal(proofAlt(undefined, "Après", undefined), "Après");
});

test("galerie : avant (s'il existe) puis après, pour chaque configuration", () => {
  assert.deepEqual(proofGallery(key()).map((g) => g.src), ["b-mobile", "a-mobile", "a-desktop"]);
  assert.deepEqual(proofGallery(undefined), []);
});

test("axes : appareil, langue, thème de l'écran clé", () => {
  assert.deepEqual(proofAxes(key()).map(([a]) => a), ["device", "lang", "theme"]);
  assert.deepEqual(proofAxes(undefined), []);
});

test("retours : ceux du cœur d'abord, puis les brouillons de cet écran ; repères numérotés dans la configuration choisie", () => {
  const k = key({ comments: [
    { id: "c1", text: "un", device: "mobile", lang: "fr", theme: "light", x: 10, y: 20, status: "sent" },
    { id: "c2", text: "deux", device: "desktop", lang: "fr", theme: "light", x: 1, y: 2, status: "considered", consumedIteration: 3 },
    { id: "c3", text: "trois", device: "mobile", lang: "fr", theme: "light", status: "considered" },
  ] });
  const rows = proofRows(k, sel, [draft("d1", { x: 5, y: 6 }), draft("d2", { key: "autre" })]);
  assert.deepEqual(rows.map((r) => r.id), ["c1", "c2", "c3", "d1"]);
  assert.deepEqual(rows.map((r) => r.n), [1, 0, 0, 2]);
  assert.deepEqual(rows.map((r) => r.here), [true, false, true, true]);
  assert.deepEqual(rows.map((r) => r.status), ["envoyé", "pris en compte à l'itération 3", "pris en compte", "brouillon, pas encore envoyé"]);
  assert.deepEqual(rows.map((r) => r.draft), [false, false, false, true]);
  assert.deepEqual(proofRows(undefined, sel, []), []);
});

test("revue et âge", () => {
  assert.equal(proofReviewText(key()), "");
  assert.equal(proofReviewText(key({ review: { state: "ok", atMin: 0.2 } })), "Validé à l'instant");
  assert.equal(proofReviewText(key({ review: { state: "retry" } })), "À revoir");
  assert.match(proofReviewText(key({ review: { state: "ok", atMin: 30 } })), /^Validé il y a /);
  assert.deepEqual([proofAge(undefined), proofAge(0)], ["", " · à l'instant"]);
});

test("notes de toast", () => {
  assert.deepEqual([proofsSentNote(1), proofsSentNote(2)], ["1 retour renvoyé à la session", "2 retours renvoyés à la session"]);
  assert.deepEqual([proofsFailedNote(1), proofsFailedNote(3)], ["1 retour non envoyé", "3 retours non envoyés"]);
});
