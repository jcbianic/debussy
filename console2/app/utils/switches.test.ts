import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { parseReleaseCommand } from "../../contract-guildery/releases.ts";
import { PACES, PACE_ORDER, SWITCHES, pacePick, SWITCH_ORDER, budgetCommand, budgetForm, buildHalt, haltOf, isoToParis, paceCommand, paceTitle, parisToIso, poolCommand, poolGauge, poolStep, switchCommand } from "./switches.ts";

const view = (pause: boolean, hard = false) => ({ switches: [{ name: "pause" as const, enabled: pause, text: "paused by Director" }], hardstop: { on: hard, text: "quota" } });

test("la pause du Directeur, puis l'arrêt dur du quota ; sinon rien", () => {
  assert.equal(haltOf(view(true))?.label, undefined);
  assert.deepEqual(haltOf(view(false)), { label: "En pause", text: "paused by Director", since: undefined });
  assert.equal(haltOf(view(true, true))?.label, "Arrêt de quota");
  assert.equal(haltOf(view(false, true))?.label, "En pause");
});

test("seuls la pause, l'orchestre et les Répétitions se confirment (comme la page de la v1)", () => {
  assert.deepEqual(SWITCH_ORDER.filter((n) => SWITCHES[n].confirm), ["pause", "build", "verify"]);
});

test("la commande d'un interrupteur est valide pour le contrat", () => {
  for (const n of SWITCH_ORDER) for (const on of [true, false]) assert.deepEqual(parseReleaseCommand(switchCommand(n, on)), switchCommand(n, on));
});

test("heure de Paris <-> ISO, été comme hiver", () => {
  assert.equal(parisToIso("2026-07-01T12:00"), "2026-07-01T10:00:00.000Z");
  assert.equal(parisToIso("2026-12-01T12:00"), "2026-12-01T11:00:00.000Z");
  assert.equal(isoToParis("2026-12-01T11:00:00Z"), "2026-12-01T12:00");
});

const form = (over = {}) => ({ week: { mode: "normal" as const, until: "", cap: "" }, fiveHour: { mode: "normal" as const, until: "", cap: "" }, maxWorkers: "", note: "", ...over });

test("tout normal : une commande vide, qui efface la consigne", () => {
  assert.deepEqual(budgetCommand(form()), { command: { kind: "budget-set" } });
});

test("une échéance est exigée hors normal", () => {
  assert.deepEqual(budgetCommand(form({ week: { mode: "burn", until: "", cap: "" } })), { error: "Choisis une échéance pour « Semaine »." });
});

test("le plafond ne va qu'avec économe, le pool qu'avec tout consommer, le tout valide pour le contrat", () => {
  const r = budgetCommand(form({ week: { mode: "burn", until: "2026-12-01T12:00", cap: "50" }, fiveHour: { mode: "frugal", until: "2026-12-01T12:00", cap: "120" }, maxWorkers: "30", note: " go " }));
  assert.ok("command" in r);
  const c = parseReleaseCommand(r.command);
  assert.deepEqual(c, { kind: "budget-set", week: { mode: "burn", until: "2026-12-01T11:00:00.000Z" }, fiveHour: { mode: "frugal", until: "2026-12-01T11:00:00.000Z", capPct: 99 }, maxWorkers: 24, note: "go" });
  const none = budgetCommand(form({ fiveHour: { mode: "frugal", until: "2026-12-01T12:00", cap: "" }, maxWorkers: "5" }));
  assert.ok("command" in none);
  assert.equal((none.command as { maxWorkers?: number }).maxWorkers, undefined);
});

test("le formulaire part de la consigne en vigueur ; un niveau expiré revient à normal", () => {
  const f = budgetForm({ week: { mode: "burn", until: "2026-12-01T11:00:00Z", active: true }, fiveHour: { mode: "frugal", until: "2026-01-01T11:00:00Z", capPct: 40, active: false }, maxWorkers: 6, note: "n" }, { week: "d1", fiveHour: "d2" });
  assert.deepEqual(f.week, { mode: "burn", until: "2026-12-01T12:00", cap: "" });
  assert.deepEqual(f.fiveHour, { mode: "normal", until: "d2", cap: "" });
  assert.equal(f.maxWorkers, "6");
  assert.equal(budgetForm(undefined, { week: "d1", fiveHour: "d2" }).week.until, "d1");
});

// Le sélecteur du header (proposition 2026-11-02-d1).
test("pace-set : pause, play ou ff, rien d'autre", () => {
  for (const p of PACE_ORDER) assert.deepEqual(parseReleaseCommand(paceCommand(p)), { kind: "pace-set", pace: p });
  for (const bad of [{ kind: "pace-set" }, { kind: "pace-set", pace: "custom" }, { kind: "pace-set", pace: "ff", x: 1 }]) assert.throws(() => parseReleaseCommand(bad));
});

test("seules Pause et Avance rapide se confirment", () => {
  assert.deepEqual(PACE_ORDER.filter((p) => PACES[p].confirm), ["pause", "ff"]);
});

test("le titre du segment en vigueur : l'arrêt de quota se nomme, l'avance rapide donne ses échéances", () => {
  const when = (iso: string) => iso.slice(11, 16);
  const ff = { switches: [{ name: "pause" as const, enabled: true }], hardstop: { on: false }, pace: "ff" as const,
    budget: { week: { mode: "burn" as const, until: "2026-11-05T18:00:00Z", active: true }, fiveHour: { mode: "burn" as const, until: "2026-11-03T15:00:00Z", active: true } } };
  assert.equal(paceTitle("ff", ff, when), "Avance rapide : semaine jusqu'à 18:00, fenêtre de 5 h jusqu'à 15:00");
  assert.equal(paceTitle("play", ff, when), PACES.play.hint);
  const stop = { switches: [{ name: "pause" as const, enabled: true }], hardstop: { on: true, text: "quota 95 %" }, pace: "pause" as const };
  assert.equal(paceTitle("pause", stop, when), "Arrêt de quota (quota 95 %)");
});

test("l'orchestre à l'arrêt se dit sur les boards, son motif avec ; en marche ou inconnu, rien", () => {
  const v = (enabled: boolean) => ({ switches: [{ name: "build" as const, enabled, text: "chantiers à l'arrêt", since: "2026-11-02T14:20:00Z" }] });
  assert.deepEqual(buildHalt(v(false)), { text: "chantiers à l'arrêt", since: "2026-11-02T14:20:00Z" });
  assert.equal(buildHalt(v(true)), null);
  assert.equal(buildHalt(null), null);
  assert.equal(buildHalt({ switches: [] }), null);
});

// La panne de la proposition 2026-11-04-d25 : les segments étaient le déclencheur du UPopover. Un clic sur Avance rapide (ou Pause) posait la
// question, Vue rendait la bulle ouverte entre les deux écouteurs du même clic, puis le clic du déclencheur la refermait (open = !open) : la
// confirmation était démontée 6 ms après son ouverture, Confirmer n'était jamais cliquable, aucun pace-set ne partait.
test("un segment demande la confirmation ou envoie ; le segment en vigueur et un envoi en cours ne font rien", () => {
  assert.equal(pacePick("ff", "play", false), "ask");
  assert.equal(pacePick("pause", "play", false), "ask");
  assert.equal(pacePick("play", "ff", false), "send");
  assert.equal(pacePick("ff", "custom", false), "ask");
  assert.equal(pacePick("ff", "ff", false), null);
  assert.equal(pacePick("pause", "play", true), null);
});

test("les segments ne sont pas le déclencheur de la confirmation : elle est ancrée au sélecteur, ouverte par la seule question posée", () => {
  const src = readFileSync(new URL("../components/PaceSelector.vue", import.meta.url), "utf8");
  const inner = src.match(/<UPopover[^\n]*\n([\s\S]*?)<\/UPopover>/)?.[1];   // la balise ouvrante tient sur sa ligne (son @update:open contient « => »)
  assert.ok(inner, "un UPopover");
  const body = inner.replace(/<template #content>[\s\S]*?<\/template>/, "");
  assert.match(body, /^\s*<template #anchor>[\s\S]*role="radiogroup"[\s\S]*<\/template>\s*$/, "le sélecteur dans #anchor, rien dans le slot par défaut (le déclencheur)");
  assert.match(src, /<UPopover[^\n]*:open="asking !== null"/);
});

test("les places d'auto-amélioration : un pas borné de 0 à pool - 1, sinon rien à envoyer", () => {
  const pool = (improve: number, max = 13) => ({ max, improve, running: 0, queued: 0, workers: 0, full: false });
  assert.equal(poolStep(pool(3), +1), 4);
  assert.equal(poolStep(pool(3), -1), 2);
  assert.equal(poolStep(pool(0), -1), null);          // pas sous 0
  assert.equal(poolStep(pool(12), +1), null);         // pas au pool entier : au moins une place reste aux chantiers
  assert.equal(poolStep(pool(1, 2), +1), null);
  assert.equal(poolStep(pool(0, 2), +1), 1);
});

test("la jauge des places : improve segments, running pris, la file à part", () => {
  const pool = (improve: number, running: number, queued: number, full = false) => ({ max: 13, improve, running, queued, workers: 0, full });
  assert.deepEqual(poolGauge(pool(6, 5, 3)), { segments: ["taken", "taken", "taken", "taken", "taken", "free"], queued: 3, full: false });   // la file reste hors des segments
  assert.deepEqual(poolGauge(pool(6, 7, 0)).segments, ["taken", "taken", "taken", "taken", "taken", "taken"]);   // running au-delà de improve : pas de segment de trop
  assert.deepEqual(poolGauge(pool(0, 0, 0)).segments, []);
  assert.equal(poolGauge(pool(6, 6, 2, true)).full, true);
  assert.equal(poolGauge(pool(6, 1, 0, false)).full, false);
});

test("la commande des places est valide pour le contrat", () => {
  assert.deepEqual(poolCommand(6), { kind: "pool-set", improve: 6 });
  assert.deepEqual(parseReleaseCommand(poolCommand(6)), poolCommand(6));
});
