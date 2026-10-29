import { test } from "node:test";
import assert from "node:assert/strict";
import { goGuard, goOffer, secondsLeft } from "./homeGo.ts";
import type { HCard } from "./home.ts";

test("goOffer : des questions ouvertes d'abord, sinon un Go", () => {
  assert.deepEqual(goOffer(0, true), { kind: "go" });
  assert.deepEqual(goOffer(2, true), { kind: "answer-first", open: 2 });
});

test("goOffer : pendant le chargement du détail, pas de Go", () => {
  assert.deepEqual(goOffer("loading", true), { kind: "wait" });
});

test("goOffer : un détail en erreur ou sans droit de verdict ne laisse que d'ouvrir la fiche", () => {
  assert.deepEqual(goOffer("error", true), { kind: "open", reason: "error" });
  assert.deepEqual(goOffer(0, false), { kind: "open", reason: "no-right" });
  assert.deepEqual(goOffer("loading", false), { kind: "open", reason: "no-right" });
});

test("goOffer : un Go déjà armé passe avant tout, avec le temps restant", () => {
  assert.deepEqual(goOffer(0, true, 3), { kind: "pending", left: 3 });
  assert.deepEqual(goOffer(2, false, 0), { kind: "pending", left: 0 });
});

const T0 = Date.parse("2026-10-28T10:30:00.000Z");

test("secondsLeft : arrondi au-dessus, jamais sous 0", () => {
  assert.equal(secondsLeft(T0, T0), 5);
  assert.equal(secondsLeft(T0, T0 + 1), 5);
  assert.equal(secondsLeft(T0, T0 + 1000), 4);
  assert.equal(secondsLeft(T0, T0 + 4001), 1);
  assert.equal(secondsLeft(T0, T0 + 5000), 0);
  assert.equal(secondsLeft(T0, T0 + 9000), 0);
  assert.equal(secondsLeft(T0, T0 - 500), 5);
});

test("secondsLeft : le délai est un paramètre", () => {
  assert.equal(secondsLeft(T0, T0 + 500, 2000), 2);
});

const now = (o: Partial<HCard> = {}): HCard => ({ task: "te-0007", context: "tempo", step: "awaiting-verdict", sinceMin: 30, title: "Titre", framing: { version: 2 } as HCard["framing"], ...o });

test("goGuard : le même cadrage, toujours à trancher, part", () => {
  assert.equal(goGuard({ task: "te-0007", version: 2 }, now()), "send");
});

test("goGuard : une carte disparue, déjà tranchée ou bloquée ne reçoit plus de Go", () => {
  assert.equal(goGuard({ task: "te-0007", version: 2 }, undefined), "gone");
  assert.equal(goGuard({ task: "te-0007", version: 2 }, now({ step: "building" })), "gone");
  assert.equal(goGuard({ task: "te-0007", version: 2 }, now({ blocked: { kind: "framing", reason: "x", at: "2026-10-28T10:00:00.000Z" } })), "gone");
});

test("goGuard : un autre cadrage (version changée) n'est pas celui qui a reçu le Go", () => {
  assert.equal(goGuard({ task: "te-0007", version: 2 }, now({ framing: { version: 3 } as HCard["framing"] })), "changed");
  assert.equal(goGuard({ task: "te-0007", version: 2 }, now({ framing: undefined })), "changed");
});

test("goGuard : sans version connue de part et d'autre, rien n'a changé", () => {
  assert.equal(goGuard({ task: "te-0007" }, now({ framing: undefined })), "send");
});
