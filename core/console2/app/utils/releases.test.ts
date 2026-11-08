import { test } from "node:test";
import assert from "node:assert/strict";
import { budgetTone, buildDone, dropPlanned, estCost, firstGate, freezeScope, gatesOf, listed, movePlanned, phasesOf, readyToShip, releasePipeline, scheduleOf, scopeRows, releaseVersions, waitingOf, type CardStep, type ReleaseCard } from "./releases.ts";
import { acceptSuggestions, addIncident, answerQuestion, chooseSuggestion, closePostmortem, deliverAll, greenToMain, mergeRelease, publishTick, runCi, sayInGrill, setBullet, toggleTicket } from "./releaseOps.ts";
import { rowToRelease } from "./releaseLive.ts";
import type { ReleaseRowView } from "../../contract-guildery/releases.ts";
import { makeReleases, RELEASE_BASE_VERSION } from "../data/releases.ts";

const NOW = new Date("2026-10-30T12:00:00Z");
const ids = (rs: { id: string }[]) => rs.map((r) => r.id).join(",");

test("versions : l'ordre et le type décident, une release fusionnée garde la sienne", () => {
  const rs = makeReleases(NOW);
  assert.deepEqual(releaseVersions(rs, RELEASE_BASE_VERSION), { r1: "1.3.14", r2: "1.3.15", r3: "1.4.0", r4: "1.4.1", r5: "2.0.0" });
  // Passer la patch avant la mineure change les deux numéros.
  const swapped = movePlanned(rs, "r4", -1);
  assert.equal(ids(swapped), "r1,r2,r4,r3,r5");
  assert.deepEqual(releaseVersions(swapped, RELEASE_BASE_VERSION), { r1: "1.3.14", r2: "1.3.15", r4: "1.3.16", r3: "1.4.0", r5: "2.0.0" });
  rs[2]!.type = "major";
  assert.equal(releaseVersions(rs, RELEASE_BASE_VERSION).r3, "2.0.0");
});

test("réordonner : la release en route et les fusionnées restent épinglées", () => {
  const rs = makeReleases(NOW);
  assert.equal(movePlanned(rs, "r2", 1), rs, "la release en route ne bouge pas");
  assert.equal(movePlanned(rs, "r3", -1), rs, "la première planifiée ne monte pas au-dessus de la release en route");
  assert.equal(ids(dropPlanned(rs, "r5", "r3")), "r1,r2,r5,r3,r4");
  assert.equal(dropPlanned(rs, "r2", "r3"), rs);
});

test("cadence : les releases planifiées s'enchaînent après la fin de la release en route", () => {
  const rs = makeReleases(NOW);
  const s = scheduleOf(rs, NOW);
  assert.equal(s.r1, undefined);
  assert.equal(s.r3!.start.getTime(), s.r2!.end.getTime());
  assert.equal(s.r4!.start.getTime(), s.r3!.end.getTime());
  assert.equal((s.r2!.end.getTime() - s.r2!.start.getTime()) / 86_400_000, 21);
});

test("liste : les fusionnées repliées par défaut, montrées à la bascule, atteintes par la recherche", () => {
  const rs = makeReleases(NOW);   // r1 fusionnée en tête, r2 en route, r3 à r5 planifiées
  const versions = { r1: "1.4.4", r2: "1.5.2", r3: "1.6.0", r4: "1.6.1", r5: "2.0.0" };
  const types = { patch: "Patch", minor: "Mineure", major: "Majeure" };
  assert.equal(ids(listed(rs, versions, types, "", false)), "r2,r3,r4,r5", "sans recherche ni bascule : en cours et planifiées seulement");
  assert.equal(ids(listed(rs, versions, types, "  ", false)), "r2,r3,r4,r5", "une recherche blanche ne compte pas");
  assert.equal(ids(listed(rs, versions, types, "", true)), "r1,r2,r3,r4,r5", "la bascule rend les fusionnées, à leur place");
  assert.equal(ids(listed(rs, versions, types, "1.4", false)), "r1", "la recherche trouve la fusionnée 1.4.4 sans la bascule");
  assert.equal(ids(listed(rs, versions, types, "majeure", true)), "r5");
});

test("scope : la ligne de budget coupe au premier ticket qui dépasse", () => {
  const r3 = makeReleases(NOW)[2]!;
  assert.equal(estCost(r3.state), 27.5);
  assert.equal(scopeRows(r3.state.scope, 30).some((x) => x.cutBefore), false);
  toggleTicket(r3.state, 2494); // M, 3,5 $ : 31 > 30
  const rows = scopeRows(r3.state.scope, 30);
  const cut = rows.findIndex((x) => x.cutBefore);
  assert.ok(cut > 0);
  assert.ok(rows.slice(cut).filter((x) => x.ticket.in).every((x) => x.over));
  assert.equal(rows.find((x) => x.ticket.n === 2498)!.cum, null, "un ticket écarté n'a pas de cumul");
  assert.equal(budgetTone(101), "bad"); assert.equal(budgetTone(90), "warn"); assert.equal(budgetTone(40), "ok");
});

test("geler le scope crée les cartes et ouvre le Grill", () => {
  const s = makeReleases(NOW)[2]!.state;
  assert.equal(gatesOf(s).find((g) => g.id === "grill")!.status, "locked");
  freezeScope(s, "30 oct.");
  assert.equal(s.cards.length, 7);
  assert.ok(s.cards.every((c) => c.step === "framing"));
  assert.equal(gatesOf(s).find((g) => g.id === "grill")!.status, "you");
  toggleTicket(s, 2494); // gelé : sans effet
  assert.equal(s.scope.tickets.find((t) => t.n === 2494)!.in, false);
});

test("grill : « Plus tard » ne tranche pas une question à haut enjeu", () => {
  const s = makeReleases(NOW)[2]!.state;
  freezeScope(s, "x");
  acceptSuggestions(s);
  assert.ok(s.grill.every((q) => q.answer));
  assert.equal(gatesOf(s).find((g) => g.id === "grill")!.status, "done");
  answerQuestion(s.grill[0]!, "Plus tard");
  assert.equal(gatesOf(s).find((g) => g.id === "grill")!.status, "you");
  answerQuestion(s.grill[0]!, "Plus tard");
  assert.equal(s.grill[0]!.answer, null, "un second clic retire la réponse");
  assert.equal(sayInGrill(s.grill[1]!, "Quel coût ?").option?.label, "Un type + champ libre");
});

test("les portes s'ouvrent en cascade jusqu'à main", () => {
  const s = makeReleases(NOW)[1]!.state;
  const st = (id: string) => gatesOf(s).find((g) => g.id === id)!.status;
  assert.equal(st("build"), "you");
  assert.equal(st("review"), "locked");
  assert.equal(st("notes"), "locked");
  deliverAll(s);
  assert.ok(buildDone(s));
  assert.equal(st("review"), "you");
  assert.equal(st("notes"), "active");
  assert.equal(st("ship"), "locked");
  chooseSuggestion(s.findings[0]!, "a"); assert.equal(s.findings[0]!.verdict, "fix");
  chooseSuggestion(s.findings[1]!, "b"); assert.equal(s.findings[1]!.verdict, "issue");
  greenToMain(s);
  assert.ok(readyToShip(s));
  assert.equal(st("ship"), "you");
  assert.equal(firstGate(s), "ship");
  mergeRelease(s);
  assert.equal(st("publish"), "you");
  while (publishTick(s, s.publish.steps.filter((x) => x.state === "done").length + (s.publish.running ? 1 : 0))) { /* pas à pas */ }
  assert.ok(s.publish.done);
  assert.equal(st("postmortem"), "you");
  closePostmortem(s);
  assert.equal(st("postmortem"), "done");
});

test("la CI : un tour rouge ouvre un incident, trois tours au plus", () => {
  const s = makeReleases(NOW)[1]!.state;
  greenToMain(s); s.ci.rounds = [];
  const before = s.incidents.length;
  assert.ok(runCi(s, "30 oct."));
  assert.equal(s.incidents.length, before + 1);
  assert.equal(gatesOf(s).find((g) => g.id === "ci")!.status, "active");
  assert.equal(runCi(s, "30 oct."), null);
  assert.equal(gatesOf(s).find((g) => g.id === "ci")!.status, "done");
});

test("à toi : tout ce qui attend le Directeur, porte par porte", () => {
  const live = makeReleases(NOW)[1]!.state;
  assert.deepEqual(waitingOf(live).map((w) => w.kind), ["card", "card"]);
  const planned = makeReleases(NOW)[2]!.state;
  assert.deepEqual(waitingOf(planned).map((w) => w.kind), ["scope"]);
  freezeScope(planned, "x");
  assert.deepEqual(waitingOf(planned).map((w) => w.kind), ["grill", "grill"]);
});

test("notes : la porte se termine quand toutes les puces sont validées ; un incident vide n.est pas consigné", () => {
  const s = makeReleases(NOW)[1]!.state;
  deliverAll(s);
  s.bullets.forEach((b) => setBullet(s, b.id, "ok"));
  assert.equal(gatesOf(s).find((g) => g.id === "notes")!.status, "done");
  addIncident(s, "  ", "x", "i9"); assert.equal(s.incidents.length, 3, "un incident vide n'est pas consigné");
});

test("post-mortem : une porte terminée sans mesure reprend la médiane, le build en cours se mesure", () => {
  const s = makeReleases(NOW)[1]!.state;
  const p = phasesOf(s, 19);
  assert.equal(p.find((x) => x.gate === "scope")!.days, 1.5);
  const b = p.find((x) => x.gate === "build")!;
  assert.ok(b.ongoing); assert.equal(b.days, 16.5);
  assert.equal(p.find((x) => x.gate === "review")!.days, null);
});

test("la mini-ligne de la barre : les cartes des releases en cours par étape, livrées exclues ; sans détail chargé, une release ne compte pas", () => {
  const row = (id: string, kind: "release" | "auto"): ReleaseRowView => ({ id, kind, status: "running", version: id, title: id, openedAt: "2026-10-20T00:00:00Z", order: 0, pinned: true,
    counts: { issues: 0, issuesClosed: 0, prs: 0, prsMerged: 0 }, gates: [], waiting: 0 });
  const card = (id: string, step: CardStep): ReleaseCard => ({ id, title: id, dept: "Data", step, pr: null, sinceMin: 0 });
  const release = rowToRelease(row("1.6.0", "release"), NOW);
  release.state.cards = [card("a", "building"), card("b", "building"), card("c", "awaiting-verdict"), card("d", "landing"), card("e", "delivered")];
  const lot = rowToRelease(row("auto-2026-10-26", "auto"), NOW);   // détail pas encore chargé
  const line = () => releasePipeline([release, lot]).map((s) => [s.id, s.label, s.n]);
  assert.deepEqual(line(), [["framing", "Cadrage", 0], ["awaiting-verdict", "À valider", 1], ["building", "Build", 2], ["review", "Revue PR", 0], ["landing", "Intégration", 1]]);
  lot.state.cards = [card("f", "building")];   // son détail chargé, le lot s'ajoute
  assert.deepEqual(line()[2], ["building", "Build", 3]);
});
