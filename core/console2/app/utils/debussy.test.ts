import { test } from "node:test";
import assert from "node:assert/strict";
import { debussyCapacityText, debussyCreateBody, debussyEmptyForm, debussyLive, debussyProps, debussyRefusalText, debussyRequester, debussyStatusColor, debussyStatusLabel, debussyToldText } from "./debussy.ts";

test("le formulaire : rôle et prompt requis, les vides partent, items coupés, budget positif (virgule admise)", () => {
  assert.deepEqual(debussyCreateBody(debussyEmptyForm()), { error: "Le rôle est requis" });
  assert.deepEqual(debussyCreateBody({ ...debussyEmptyForm(), role: "build" }), { error: "Le prompt est requis" });
  const r = debussyCreateBody({ ...debussyEmptyForm(), role: " build ", prompt: " Fais X ", name: "build-1", items: "a, b\nc,,", budget: "2,5", cwd: "  " });
  assert.deepEqual(r, { body: { role: "build", prompt: "Fais X", name: "build-1", items: ["a", "b", "c"], budget: 2.5 } });
  assert.ok("error" in debussyCreateBody({ ...debussyEmptyForm(), role: "b", prompt: "p", budget: "-1" }));
  assert.ok("error" in debussyCreateBody({ ...debussyEmptyForm(), role: "b", prompt: "p", budget: "beaucoup" }));
});

test("le Told : l'issue en français, le run, la cause d'une mise en attente", () => {
  assert.equal(debussyToldText({ outcome: "started", session: "s", run: "r", n: 1, cause: null, reason: null }), "Session démarrée (run n° 1)");
  assert.equal(debussyToldText({ outcome: "held", session: "s", run: null, n: 0, cause: "pace", reason: "trop tôt" }), "Mis en attente : le moteur le délivrera. pace : trop tôt");
  assert.match(debussyToldText({ outcome: "nouveau", session: null, run: null, n: null, cause: null, reason: null }), /nouveau/);
});

test("un refus, quel que soit son format : {cause, reason}, {detail} texte, objet ou liste FastAPI, {message}, {error}", () => {
  assert.equal(debussyRefusalText(403, { cause: "PAUSE", reason: "agents suspendus" }), "Refusé : PAUSE : agents suspendus");
  assert.equal(debussyRefusalText(409, { detail: "name exists" }), "Conflit : name exists");
  assert.equal(debussyRefusalText(403, { detail: { cause: "role", reason: "rôle coupé" } }), "Refusé : role : rôle coupé");
  assert.equal(debussyRefusalText(422, { detail: [{ loc: ["body", "role"], msg: "Field required" }] }), "Requête invalide : role Field required");
  assert.equal(debussyRefusalText(404, { message: "Cette console n'a pas de sessions réelles (données simulées)" }), "Introuvable : Cette console n'a pas de sessions réelles (données simulées)");
  assert.equal(debussyRefusalText(undefined, { error: { message: "cross-site request refused" } }), "cross-site request refused");
  assert.equal(debussyRefusalText(undefined, null), "réponse illisible");
});

test("statut, vivacité, demandeur et capacité : un statut inconnu reste lisible, rien n'est inventé", () => {
  assert.equal(debussyStatusLabel("held"), "en attente");
  assert.equal(debussyStatusLabel("zombie"), "zombie");
  assert.equal(debussyStatusColor("failed"), "error");
  assert.equal(debussyStatusColor("zombie"), "neutral");
  assert.equal(debussyLive({ status: "done", running: false }), false);
  assert.equal(debussyLive({ status: "held", running: false }), true);
  assert.equal(debussyRequester({ kind: "director", session: null, role: null, entry: "console" }), "director (console)");
  assert.equal(debussyRequester(null), "—");
  assert.equal(debussyRequester({ kind: "engine", session: null, role: null, entry: "console" }), "Directeur (console)");
  assert.equal(debussyCapacityText({ workers: 2, cap: 4, waiting: 1, saturation: "load 7.1 sur 4 cœurs" }), "2 / 4 workers · 1 en attente · load 7.1 sur 4 cœurs");
});

test("toutes les propriétés aplaties, dans l'ordre, imbriquées en parent.enfant, sans rien perdre", () => {
  const p = debussyProps({ id: "s1", worker: true, items: ["a", "b"], cloudUrl: null, requester: { kind: "director", role: null }, latestRun: { id: "r" }, extra: 3 }, ["latestRun"]);
  assert.deepEqual(p, [["id", "s1"], ["worker", "oui"], ["items", "a, b"], ["cloudUrl", "—"], ["requester.kind", "director"], ["requester.role", "—"], ["extra", "3"]]);
});
