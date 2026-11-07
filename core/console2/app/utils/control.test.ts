// Tests de l'onglet « Maintenant » : plafond → file, plafonds de groupe, parts de quota, éléments à traiter.
import assert from "node:assert/strict";
import test from "node:test";
import { allCards, allSessions, allThreads, contexts } from "../data/mock.ts";
import { applyCeiling, attentionItems, capGroup, ceilingPreview, describeCeiling, isLive, moveSession, nudgeSession, pauseGroup, pauseSession, projectWindow, quotaShare, raiseLimit, resumeSession, slotsUsed, stopSession } from "./control.ts";

test("la démo ne connaît que Self et Tempo", () => {
  assert.deepEqual(contexts.map((c) => c.id), ["self", "tempo"]);
  const known = new Set(["self", "tempo"]);
  for (const l of [allCards, allSessions, allThreads]) assert.ok(l.every((x) => known.has(x.context)));
});

const fresh = () => structuredClone(allSessions);
const count = (l: ReturnType<typeof fresh>, f: (s: (typeof allSessions)[number]) => boolean) => l.filter(f).length;

test("le jeu simulé tient exactement dans le plafond de 6, avec deux sessions en file", () => {
  const s = fresh();
  assert.equal(slotsUsed(s), 6);
  assert.equal(count(s, (x) => x.state === "queued"), 2);
});

test("plafond abaissé : l'aperçu annonce les sessions qui passent en file, et l'effet correspond à l'aperçu", () => {
  const s = fresh();
  const p = ceilingPreview(s, 6, 4);
  assert.equal(p.toQueue, 2);
  assert.equal(describeCeiling(p), "6 → 4 : 2 sessions passeront en file.");
  const after = applyCeiling(s, 4);
  assert.equal(slotsUsed(after), 4);
  assert.equal(count(after, (x) => x.state === "queued" && x.queueReason === "ceiling"), 1 + p.toQueue);
  assert.equal(count(s, (x) => x.state === "queued"), 2, "l'entrée n'est pas modifiée");
});

test("plafond : on met en file les sessions les plus récentes, jamais une session en attente de l'humain", () => {
  const after = applyCeiling(fresh(), 4);
  const demoted = after.filter((x) => x.state === "queued" && x.queueReason === "ceiling" && fresh().find((o) => o.id === x.id)!.state === "running");
  assert.equal(demoted.length, 2);
  assert.ok(after.filter((x) => x.state === "waiting-human").length === 2);
  const keptRunningLocal = after.filter((x) => x.where === "local" && x.state === "running");
  assert.ok(demoted.every((d) => keptRunningLocal.every((k) => k.startedMin >= d.startedMin)), "les plus anciennes restent");
});

test("plafond relevé : les sessions en file à cause du plafond démarrent, pas celles en file pour la pression", () => {
  const s = fresh();
  const p = ceilingPreview(s, 6, 8);
  assert.equal(p.toStart, 1);
  assert.equal(describeCeiling(p), "6 → 8 : 1 session en file démarrera.");
  const after = applyCeiling(s, 8);
  assert.equal(slotsUsed(after), 7);
  assert.equal(after.find((x) => x.id === "s-8854")!.state, "running");
  assert.equal(after.find((x) => x.id === "s-8855")!.state, "queued");
  assert.equal(after.find((x) => x.id === "s-8855")!.queueReason, "pressure");
});

test("invariant : après tout changement de plafond, la machine n'est jamais au-dessus du plafond tant qu'une session peut passer en file", () => {
  for (let max = 1; max <= 10; max++) {
    const after = applyCeiling(fresh(), max);
    assert.ok(slotsUsed(after) <= Math.max(max, count(after, (x) => x.where === "local" && x.state === "waiting-human")), `plafond ${max}`);
    assert.equal(applyCeiling(after, max).map((x) => x.state).join(), after.map((x) => x.state).join(), "idempotent");
  }
});

test("pause et arrêt libèrent un slot, qui profite à la file ; reprendre sur une machine pleine met en file", () => {
  const s = fresh();
  const paused = pauseSession(s, "s-8838", 6);
  assert.equal(paused.find((x) => x.id === "s-8838")!.state, "paused");
  assert.equal(paused.find((x) => x.id === "s-8854")!.state, "running", "la file avance");
  assert.equal(slotsUsed(paused), 6);
  const resumed = resumeSession(paused, "s-8838", 6);
  assert.equal(resumed.find((x) => x.id === "s-8838")!.state, "queued");
  const stopped = stopSession(s, "s-8849", 6);
  assert.equal(stopped.find((x) => x.id === "s-8849")!.state, "stopped");
});

test("déplacer : une session en file part tout de suite sur le cloud ; vers la machine pleine, elle attend", () => {
  const s = fresh();
  const cloud = moveSession(s, "s-8854", "cloud", 6);
  const moved = cloud.find((x) => x.id === "s-8854")!;
  assert.equal(moved.where, "cloud");
  assert.equal(moved.state, "running");
  assert.equal(moved.queueReason, undefined);
  const back = moveSession(cloud, "s-8854", "local", 6);
  assert.equal(back.find((x) => x.id === "s-8854")!.state, "queued");
  assert.equal(slotsUsed(back), 6);
  const freed = moveSession(s, "s-8838", "cloud", 6);
  assert.equal(slotsUsed(applyCeiling(freed, 6)), 6, "le slot libéré est repris par la file");
});

test("groupe : mettre en pause ne touche que ce groupe ; plafonner à N met le surplus en file", () => {
  const s = fresh();
  const paused = pauseGroup(s, "activity", "production", 6);
  assert.ok(paused.filter((x) => x.activity === "production").every((x) => !(x.state === "running")));
  assert.ok(paused.filter((x) => x.activity === "review" && x.state === "running").length >= 1);
  const capped = capGroup(s, "activity", "production", 1);
  // Il reste la session en attente de l'humain (qu'on ne met pas en file) : un seul slot actif pour le groupe.
  assert.equal(count(capped, (x) => x.activity === "production" && isLive(x)), 1);
  assert.ok(capped.some((x) => x.queueReason === "group"));
});

test("quota 5 h : les parts des groupes recomposent exactement le pourcentage de la fenêtre, quelle que soit la dimension", () => {
  for (const by of ["context", "activity", "task"] as const) {
    const rows = quotaShare(fresh(), by, 62);
    assert.ok(Math.abs(rows.reduce((a, r) => a + r.percent, 0) - 62) < 1e-9, by);
    assert.deepEqual(rows.map((r) => r.percent), [...rows.map((r) => r.percent)].sort((a, b) => b - a));
  }
  assert.equal(quotaShare(fresh(), "activity", 62).reduce((a, r) => a + r.sessions, 0), count(fresh(), (x) => x.state !== "queued" && x.startedMin <= 300));
});

test("projection de fin de fenêtre : 62 % avec 125 min restantes dépasse 100 %", () => {
  assert.equal(projectWindow(62, 125), 106);
  assert.equal(projectWindow(10, 300 - 1), 3000, "borné par un minimum d'une minute écoulée");
});

test("à traiter : l'humain, la session bloquée, le budget et les incidents ressortent, chacun avec son action", () => {
  const items = attentionItems(fresh(), [{ key: "slow-delivery:si-0139", type: "slow-delivery", task: "si-0139", threshold: 900000 }]);
  const kinds = new Set(items.map((i) => i.kind));
  for (const k of ["incident", "human", "stalled", "budget"] as const) assert.ok(kinds.has(k), k);
  assert.ok(items.every((i) => i.action.label && (i.action.to || i.action.run)));
  assert.equal(items.filter((i) => i.kind === "human").length, 2);
  assert.equal(items[0]!.sev, "haut", "le plus urgent d'abord");
  // Relancer une session bloquée la retire de la liste ; relever le budget aussi.
  const s1 = nudgeSession(fresh(), "s-8856");
  assert.ok(!attentionItems(s1, []).some((i) => i.kind === "stalled"));
  const s2 = raiseLimit(fresh(), "s-8853", "budget");
  assert.ok(!attentionItems(s2, []).some((i) => i.kind === "budget"));
});
