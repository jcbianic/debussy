import { test } from "node:test";
import assert from "node:assert/strict";
import { blockedKey, cardLink, featuredOf, homeSessions, inContext, lastDelivered, needsHuman, verdictKey, waitingFor, waitKeys, type HCard } from "./home.ts";
import type { SessionView } from "../../contract/contract.ts";
import type { Session } from "../data/types.ts";

const NOW = Date.parse("2026-10-28T10:30:00.000Z");
const MIN = 60_000;
const at = (minAgo: number) => new Date(NOW - minAgo * MIN).toISOString();

const card = (task: string, o: Partial<HCard> = {}): HCard => ({ task, context: "self", step: "building", sinceMin: 10, title: `Titre ${task}`, ...o });
const verdict = (task: string, sinceMin: number, o: Partial<HCard> = {}): HCard => card(task, { step: "awaiting-verdict", sinceMin, ...o });
const blockedCard = (task: string, minAgo: number, o: Partial<HCard> = {}): HCard => card(task, { blocked: { kind: "delivery", reason: "main-moved", at: at(minAgo) }, ...o });

test("needsHuman : un cadrage à trancher, une carte bloquée ou une question orchestrée à répondre, rien d'autre", () => {
  assert.equal(needsHuman(verdict("a", 5)), true);
  assert.equal(needsHuman(blockedCard("b", 5)), true);
  assert.equal(needsHuman(card("c", { step: "framing" })), false);
  assert.equal(needsHuman(card("d", { step: "delivered" })), false);
  const orch = (o: { awaiting?: true }) => ({ why: "x", who: "y", ...o });
  assert.equal(needsHuman(card("e", { step: "framing", orchestrated: orch({ awaiting: true }) })), true);
  assert.equal(needsHuman(card("f", { step: "building", orchestrated: orch({ awaiting: true }) })), true);
  assert.equal(needsHuman(card("g", { step: "framing", orchestrated: orch({}) })), false);
});

test("inContext : « all » garde tout, un contexte filtre strictement (Self compris)", () => {
  const self = card("a"), data = card("b", { context: "data" });
  assert.equal(inContext(self, "all"), true);
  assert.equal(inContext(data, "all"), true);
  assert.equal(inContext(self, "data"), false);
  assert.equal(inContext(data, "data"), true);
  assert.equal(inContext(self, "self"), true);
});

test("waitingFor : « Tous » compte toutes les cartes, Self et Data ne voient que les leurs", () => {
  const cards = [verdict("si-1", 30), verdict("da-1", 50, { context: "data" }), blockedCard("si-2", 20), blockedCard("da-2", 10, { context: "data" })];
  const all = waitingFor(cards, "all", NOW);
  assert.equal(all.featured?.task, "da-1");
  assert.deepEqual(all.verdicts.map((i) => i.task), ["si-1"]);
  assert.deepEqual(all.blocked.map((i) => i.task), ["si-2", "da-2"]);
  const self = waitingFor(cards, "self", NOW);
  assert.equal(self.featured?.task, "si-1");
  assert.deepEqual(self.verdicts, []);
  assert.deepEqual(self.blocked.map((i) => i.task), ["si-2"]);
  const data = waitingFor(cards, "data", NOW);
  assert.equal(data.featured?.task, "da-1");
  assert.deepEqual(data.blocked.map((i) => i.task), ["da-2"]);
});

test("waitingFor : tri par attente décroissante, l'égalité se départage par l'id", () => {
  const cards = [verdict("b", 40), verdict("a", 40), verdict("c", 90), verdict("d", 10)];
  const w = waitingFor(cards, "all", NOW);
  assert.equal(w.featured?.task, "c");
  assert.deepEqual(w.verdicts.map((i) => i.task), ["a", "b", "d"]);
  const blocked = waitingFor([blockedCard("y", 20), blockedCard("x", 20), blockedCard("z", 60)], "all", NOW);
  assert.deepEqual(blocked.blocked.map((i) => i.task), ["z", "x", "y"]);
});

test("waitingFor : la carte à la une n'est pas répétée dans la file des verdicts", () => {
  const w = waitingFor([verdict("a", 80), verdict("b", 20)], "all", NOW);
  assert.equal(w.featured?.task, "a");
  assert.deepEqual(w.verdicts.map((i) => i.task), ["b"]);
  assert.deepEqual(w.verdicts[0], { kind: "verdict", task: "b", context: "self", title: "Titre b", waitedMin: 20, key: "b:v0" });
});

test("waitingFor : une carte bloquée n'est que dans « blocked », son âge vient de blocked.at, à défaut de sinceMin", () => {
  const stuck = blockedCard("si-0140", 75, { step: "awaiting-verdict", sinceMin: 5 });
  const w = waitingFor([stuck, verdict("a", 10)], "all", NOW);
  assert.equal(w.featured?.task, "a");
  assert.deepEqual(w.verdicts, []);
  assert.equal(w.blocked.length, 1);
  assert.equal(w.blocked[0]!.kind, "blocked");
  assert.equal(w.blocked[0]!.waitedMin, 75);
  assert.deepEqual(w.blocked[0]!.blocked, { kind: "delivery", reason: "main-moved", at: at(75) });
  const noDate = card("si-0147", { sinceMin: 20, blocked: { kind: "framing", reason: "réponse illisible", at: "pas une date" } });
  assert.equal(waitingFor([noDate], "all", NOW).blocked[0]!.waitedMin, 20);
});

test("waitingFor : « ailleurs » compte ce qui attend hors du contexte, jamais en « Tous »", () => {
  const cards = [verdict("si-1", 30), verdict("da-1", 50, { context: "data" }), blockedCard("te-1", 10, { context: "tempo" }), verdict("te-2", 5, { context: "tempo" })];
  assert.deepEqual(waitingFor(cards, "all", NOW).elsewhere, { n: 0, contexts: [] });
  assert.deepEqual(waitingFor(cards, "self", NOW).elsewhere, { n: 3, contexts: ["data", "tempo"] });
  assert.deepEqual(waitingFor(cards, "data", NOW).elsewhere, { n: 3, contexts: ["self", "tempo"] });
});

test("waitingFor : calme quand rien n'attend dans le contexte, même si ça attend ailleurs", () => {
  const cards = [card("a"), card("b", { step: "delivered" }), verdict("da-1", 50, { context: "data" })];
  assert.equal(waitingFor(cards, "self", NOW).calm, true);
  assert.equal(waitingFor(cards, "self", NOW).featured, undefined);
  assert.equal(waitingFor(cards, "data", NOW).calm, false);
  assert.equal(waitingFor([], "all", NOW).calm, true);
});

test("waitingFor : les clés suivent la version du cadrage et la date du blocage", () => {
  const framing = { version: 3, status: "awaiting-verdict" as const, fields: {} as NonNullable<HCard["framing"]>["fields"] };
  const w = waitingFor([verdict("a", 10, { framing }), verdict("b", 50, { framing }), blockedCard("c", 20)], "all", NOW);
  assert.equal(w.featured?.task, "b");
  assert.equal(w.verdicts[0]!.key, "a:v3");
  assert.equal(w.verdicts[0]!.version, 3);
  assert.equal(w.blocked[0]!.key, `c:b:${at(20)}`);
});

test("waitingFor : une carte rejetée, fermée ou livrée est ignorée", () => {
  const cards = [card("r", { step: "rejected", framing: { version: 1, status: "rejected", fields: {} as NonNullable<HCard["framing"]>["fields"] } }), card("c", { step: "closed" }), card("d", { step: "delivered" })];
  const w = waitingFor(cards, "all", NOW);
  assert.equal(w.featured, undefined);
  assert.deepEqual(w.verdicts, []);
  assert.deepEqual(w.blocked, []);
  assert.equal(w.calm, true);
});

test("featuredOf : le plus ancien à trancher du contexte, une carte exclue passe son tour", () => {
  const cards = [verdict("a", 30), verdict("b", 90), verdict("c", 60, { context: "data" }), blockedCard("d", 200, { step: "awaiting-verdict" })];
  assert.equal(featuredOf(cards, "all")?.task, "b");
  assert.equal(featuredOf(cards, "all", "b")?.task, "c");
  assert.equal(featuredOf(cards, "self", "b")?.task, "a");
  assert.equal(featuredOf(cards, "data")?.task, "c");
  assert.equal(featuredOf(cards, "data", "c"), undefined);
  assert.equal(featuredOf([], "all"), undefined);
});

test("cardLink : l'id est encodé, la vue part en query", () => {
  assert.deepEqual(cardLink("si-0143"), { path: "/board/tasks/si-0143" });
  assert.deepEqual(cardLink("si-0143", "questions"), { path: "/board/tasks/si-0143", query: { vue: "questions" } });
  assert.deepEqual(cardLink("a/b c"), { path: "/board/tasks/a%2Fb%20c" });
});

test("lastDelivered : la livraison la plus récente du contexte, avec son délai", () => {
  const cards = [
    card("old", { step: "delivered", sinceMin: 640, deliveryMin: 21 }),
    card("new", { step: "delivered", sinceMin: 190, deliveryMin: 12 }),
    card("data", { step: "delivered", sinceMin: 30, context: "data" }),
    card("wip", { sinceMin: 1 }),
  ];
  assert.deepEqual(lastDelivered(cards, "all"), { task: "data", title: "Titre data", agoMin: 30 });
  assert.deepEqual(lastDelivered(cards, "self"), { task: "new", title: "Titre new", deliveryMin: 12, agoMin: 190 });
  assert.equal(lastDelivered(cards, "tempo"), undefined);
});

test("un seul compte : « à toi » = à la une + verdicts + bloquées = les cartes qui ont besoin de l'humain du contexte", () => {
  const cards = [verdict("a", 30), verdict("b", 50, { context: "data" }), blockedCard("c", 20), blockedCard("d", 10, { context: "data", step: "framing" }), card("e"), verdict("f", 5, { context: "tempo" })];
  for (const ctx of ["all", "self", "data", "tempo"]) {
    const w = waitingFor(cards, ctx, NOW);
    const n = (w.featured ? 1 : 0) + w.verdicts.length + w.blocked.length;
    assert.equal(n, cards.filter((c) => inContext(c, ctx) && needsHuman(c)).length, ctx);
    assert.equal(n + w.elsewhere.n, cards.filter(needsHuman).length, ctx);
  }
});

const live = (id: string, task: string, o: Partial<SessionView> = {}): SessionView => ({ id, task, role: "build", profile: "build", state: "running", where: "local", startedAt: at(30), ...o });
const demo = (id: string, task: string, o: Partial<Session> = {}): Session => ({
  context: "self", id, task, agent: "dev", profile: "build", state: "running", startedMin: 12, cost: 0, budget: 1, turns: 1, maxTurns: 10,
  where: "local", activity: "production", model: "sonnet", tokens: 1, ...o,
});

test("homeSessions : seules les sessions en cours, la plus longue d'abord, avec le libellé de leur rôle", () => {
  const cards = [card("a"), card("b")];
  const rows = homeSessions(
    [live("s1", "a", { startedAt: at(5), role: "cadrage" }), live("s2", "b", { startedAt: at(40), role: "review" }), live("s3", "a", { state: "done", durationMs: 9 * MIN }), live("s4", "a", { state: "failed" })],
    [], cards, "all", NOW,
  );
  assert.deepEqual(rows.map((r) => [r.id, r.label, r.min]), [["s2", "Review", 40], ["s1", "Cadrage", 5]]);
});

test("homeSessions : le titre et le contexte viennent de la carte", () => {
  const [r] = homeSessions([live("s1", "da-1")], [], [card("da-1", { context: "data", title: "Rétention à 30 jours" })], "all", NOW);
  assert.equal(r!.title, "Rétention à 30 jours");
  assert.equal(r!.context, "data");
  assert.equal(r!.task, "da-1");
});

test("homeSessions : une session sans carte n'apparaît qu'en « Tous »", () => {
  const cards = [card("a")];
  const sessions = [live("s1", "a"), live("s2", "inconnue")];
  assert.deepEqual(homeSessions(sessions, [], cards, "all", NOW).map((r) => r.id), ["s1", "s2"]);
  assert.deepEqual(homeSessions(sessions, [], cards, "self", NOW).map((r) => r.id), ["s1"]);
  assert.equal(homeSessions(sessions, [], cards, "all", NOW).find((r) => r.id === "s2")!.title, undefined);
});

test("homeSessions : la démo suit le même filtre ; actif ou en attente de l'humain = en cours, le libellé vient de l'activité", () => {
  const sessions = [demo("d1", "a", { activity: "review", startedMin: 20 }), demo("d2", "", { activity: "moteur", startedMin: 3, context: "data" }), demo("d3", "a", { state: "waiting-human", activity: "production", startedMin: 8 }), demo("d4", "a", { state: "done" }), demo("d5", "a", { state: "queued" })];
  const rows = homeSessions(null, sessions, [card("a")], "all", NOW);
  assert.deepEqual(rows.map((r) => [r.id, r.label, r.min]), [["d1", "Review", 20], ["d3", "Production", 8], ["d2", "Moteur", 3]]);
  assert.deepEqual(homeSessions(null, sessions, [card("a")], "data", NOW).map((r) => r.id), ["d2"]);
});

test("verdictKey, blockedKey, waitKeys : une clé par attente, la même que celle des lignes, tous contextes confondus", () => {
  const a = verdict("a", 5, { framing: { version: 3 } as HCard["framing"] }), b = blockedCard("b", 20, { context: "data" }), c = card("c", { step: "framing" }), d = verdict("d", 9);
  assert.equal(verdictKey(a), "a:v3");
  assert.equal(verdictKey(d), "d:v0");
  assert.equal(blockedKey("b", at(20)), `b:b:${at(20)}`);
  assert.deepEqual(waitKeys([a, b, c, d]), ["a:v3", `b:b:${at(20)}`, "d:v0"]);
  const w = waitingFor([a, b, c, d], "all", NOW);
  assert.deepEqual(waitKeys([a, b, c, d]).sort(), [w.featured && verdictKey(w.featured), ...w.verdicts.map((i) => i.key), ...w.blocked.map((i) => i.key)].sort());
});

const asking = (task: string, minAgo: number, o: Partial<HCard> = {}): HCard =>
  card(task, { waitingDirector: { since: at(minAgo), item: "q2", gesture: "answer", cta: "Quelle forme ?" }, ...o });

test("une carte en construction qui attend le Director est à toi, et listée à part : la liste dit ce que compte le compteur (SUP-5)", () => {
  assert.equal(needsHuman(asking("o", 12)), true);
  const cards = [asking("o", 12), asking("p", 40), card("q"), verdict("v", 5, { waitingDirector: { since: at(5), item: "verdict", gesture: "go", cta: "Go ?" } })];
  const w = waitingFor(cards, "all", NOW);
  assert.deepEqual(w.director.map((i) => [i.kind, i.task, Math.round(i.waitedMin)]), [["director", "p", 40], ["director", "o", 12]]);
  assert.equal(w.featured?.task, "v");   // un cadrage à trancher reste un verdict : compté une fois
  assert.equal(w.calm, false);
  assert.deepEqual(w.director[0]!.waiting, cards[1]!.waitingDirector);
  assert.deepEqual(waitKeys(cards).sort(), ["o:d:q2", "p:d:q2", "v:v0"]);
});

test("un seul compte, attentes du Director comprises : à la une + verdicts + bloquées + à toi = les cartes qui ont besoin de l'humain", () => {
  const cards = [verdict("a", 30), asking("b", 50, { context: "data" }), asking("c", 20), blockedCard("d", 10, { waitingDirector: { since: at(10), item: "q1", gesture: "answer", cta: "?" } }), card("e")];
  for (const ctx of ["all", "self", "data"]) {
    const w = waitingFor(cards, ctx, NOW);
    const n = (w.featured ? 1 : 0) + w.verdicts.length + w.blocked.length + w.director.length;
    assert.equal(n, cards.filter((c) => inContext(c, ctx) && needsHuman(c)).length, ctx);
    assert.equal(n + w.elsewhere.n, cards.filter(needsHuman).length, ctx);
  }
});
