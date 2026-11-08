import { test } from "node:test";
import assert from "node:assert/strict";
import type { CardView } from "@contract";
import { contextColor, contextsOf, readBanner, reframing, shortTitle, stepLabel, stepsOf, stepTint, TITLE_MAX, tileActions, tileMessage, toCard } from "./cards.ts";

const NOW = Date.parse("2026-10-28T10:00:00Z");
const view: CardView = { context: "self", task: "si-0001", step: "building", since: "2026-10-28T09:30:00Z" };

test("une carte minimale : le titre est la tâche, la durée se compte depuis l'entrée dans l'étape, rien d'autre n'est inventé", () => {
  const c = toCard(view, NOW);
  assert.equal(c.title, "si-0001");
  assert.equal(c.sinceMin, 30);
  assert.equal(c.trigger, "");
  assert.equal(c.deliveryMin, undefined);
  assert.equal("stopped" in c, false);
});
test("une horloge en retard sur le cœur ne remonte pas dans le futur", () => {
  assert.equal(toCard({ ...view, since: "2026-10-28T10:05:00Z" }, NOW).sinceMin, 0);
});
test("le total d'une carte : minutes depuis le premier travail jusqu'à maintenant, ou jusqu'à `until` quand elle est finie, et le coût tel quel", () => {
  const open = toCard({ ...view, total: { since: "2026-10-28T08:30:00Z" } }, NOW);
  assert.equal(open.totalMin, 90);
  assert.equal(open.costUsd, undefined);
  const done = { ...view, total: { since: "2026-10-28T08:00:00Z", until: "2026-10-28T09:00:00Z", costUsd: 1.75 } };
  assert.equal(toCard(done, NOW).totalMin, 60);
  assert.equal(toCard(done, NOW + 5 * 3_600_000).totalMin, 60);
  assert.equal(toCard(done, NOW).costUsd, 1.75);
});
test("sans total, ni durée ni coût ; une horloge en retard ne donne pas un total négatif", () => {
  const c = toCard(view, NOW);
  assert.equal(c.totalMin, undefined);
  assert.equal(c.costUsd, undefined);
  assert.equal(toCard({ ...view, total: { since: "2026-10-28T10:05:00Z" } }, NOW).totalMin, 0);
});
test("le cadrage, le titre, le délai de livraison (en minutes arrondies) et l'arrêt du cœur sont repris", () => {
  const c = toCard({
    ...view, title: "Réduire l'attente", deliveryMs: 15 * 60_000 + 20_000, stopped: { reason: "no-commit", at: "2026-10-28T09:45:00Z" },
    framing: { version: 2, status: "validated", fields: { trigger: "CI lente", title: "x" } },
  }, NOW);
  assert.equal(c.title, "Réduire l'attente");
  assert.equal(c.trigger, "CI lente");
  assert.equal(c.deliveryMin, 15);
  assert.deepEqual(c.stopped, { reason: "no-commit", at: "2026-10-28T09:45:00Z" });
  assert.deepEqual(c.framing && { version: c.framing.version, status: c.framing.status }, { version: 2, status: "validated" });
});

test("les étapes gardent l'ordre du cœur et reçoivent leur aide ; une étape inconnue a une aide vide", () => {
  assert.deepEqual(stepsOf([{ id: "framing", label: "Cadrage" }, { id: "autre", label: "Autre" }]), [
    { id: "framing", label: "Cadrage", hint: "L'agent rédige le cadrage" },
    { id: "autre", label: "Autre", hint: "" },
  ]);
});
test("self a l'accent, un autre contexte une couleur de palette fixée par son id", () => {
  assert.deepEqual(contextsOf([{ id: "self", label: "Self" }, { id: "x", label: "X" }]), [
    { id: "self", label: "Self", hint: "", color: "var(--sk-accent)" },
    { id: "x", label: "X", hint: "", color: contextColor("x") },
  ]);
  assert.equal(contextColor("tempo"), contextColor("tempo"));
  assert.ok(contextColor("x").startsWith("var(--sk-"));
});

test("un contexte de production garde les étapes de son workflow (avec leur aide) et l'état de sa lecture GitHub", () => {
  const [tempo] = contextsOf([{ id: "tempo", label: "Tempo", steps: [{ id: "delivering", label: "PR vers staging" }], read: { state: "stale", at: "2026-11-03T12:30:00Z" } }] as never);
  assert.deepEqual(tempo, {
    id: "tempo", label: "Tempo", hint: "", color: "var(--sk-human)",
    steps: [{ id: "delivering", label: "PR vers staging", hint: "Branche prête ou PR ouverte : rebase, tests, fusion" }], read: { state: "stale", at: "2026-11-03T12:30:00Z" },
  });
});

const hhmm = (iso: string) => iso.slice(11, 16);
test("le bandeau du board de production : rien quand la lecture est ok ou sans dépôt", () => {
  assert.equal(readBanner("Tempo", undefined, hhmm), null);
  assert.equal(readBanner("Tempo", { state: "ok", at: "2026-11-03T12:30:00Z" }, hhmm), null);
});
test("le bandeau : échec après un succès, les dernières cartes et leur heure, la raison et l'heure de l'échec", () => {
  assert.deepEqual(readBanner("Tempo", { state: "stale", at: "2026-11-03T12:30:00Z", failedAt: "2026-11-03T12:41:00Z", reason: "GitHub répond 504" }, hhmm),
    { tone: "warn", text: "Tempo : GitHub ne répond pas — dernières cartes de 12:30 (GitHub répond 504, 12:41)" });
});
test("le bandeau : échec à froid, aucune carte lue et pourquoi ; en cours, un simple mot", () => {
  assert.deepEqual(readBanner("Tempo", { state: "failed", failedAt: "2026-11-03T11:02:00Z", reason: "GitHub n'a pas répondu en 30 s" }, hhmm),
    { tone: "warn", text: "Tempo : GitHub ne répond pas — aucune carte lue (GitHub n'a pas répondu en 30 s, 11:02)" });
  assert.deepEqual(readBanner("Tempo", { state: "pending" }, hhmm), { tone: "info", text: "Tempo : lecture de GitHub en cours" });
});

test("un titre court est gardé tel quel, la première phrase seule compte", () => {
  assert.equal(shortTitle("  Réduire   l'attente. Le reste est du détail "), "Réduire l'attente");
});
test("un titre long est coupé à un mot, avec une ellipse, sous la limite", () => {
  const t = shortTitle("Une très longue étiquette qui dépasse largement la limite de quarante-huit caractères");
  assert.ok(t.endsWith("…"));
  assert.ok(t.length <= TITLE_MAX + 1);
  assert.equal(t, "Une très longue étiquette qui dépasse largement…");
});
test("libellé et teinte d'une étape : un identifiant inconnu est rendu tel quel", () => {
  assert.equal(stepLabel("awaiting-verdict"), "À trancher");
  assert.equal(stepLabel("inconnue"), "inconnue");
  assert.equal(stepTint("review"), "var(--st-review)");
});

test("une carte orchestrée garde sa phase, sa raison et ce qu'elle attend ; une carte classique n'a rien de tel", () => {
  const o = { phase: "relecture", why: "construction : relecture", who: "guildery", awaiting: true as const };
  assert.deepEqual(toCard({ ...view, orchestrated: o }, NOW).orchestrated, o);
  assert.equal(toCard(view, NOW).orchestrated, undefined);
});

test("reframing : vrai seulement à l'étape Cadrage dont le cadrage est en ajustement (l'orchestrateur recadre), faux ailleurs", () => {
  const fr = (step: string, status?: string) => toCard({ ...view, step, ...(status ? { framing: { version: 1, status, fields: { title: "x" } } } : {}) } as CardView, NOW);
  assert.equal(reframing(fr("framing", "adjusting")), true);
  assert.equal(reframing(fr("awaiting-verdict", "adjusting")), false);
  assert.equal(reframing(fr("framing")), false);
  assert.equal(reframing(fr("go-sent", "adjusting")), false);
  assert.equal(reframing(fr("framing", "awaiting-verdict")), false);
});

test("une carte qui attend le Director garde son attente telle que le cœur la sert (SUP-5) ; sans elle, rien", () => {
  const w = { since: "2026-11-05T13:00:00Z", item: "q2", gesture: "answer" as const, cta: "Quelle forme ? · recommandé : Onglet", overdue: true as const };
  assert.deepEqual(toCard({ ...view, waitingDirector: w }, NOW).waitingDirector, w);
  assert.equal(toCard(view, NOW).waitingDirector, undefined);
});

// La tuile : le message d'état sous le titre et les cellules du pied, décidés sur des entrées déjà calculées.
const idle = { blocked: false, retryable: false, held: false, needsYou: false, running: false, reframing: false, self: true, step: "building", closable: false };
test("tileActions : « Ouvrir la carte » est toujours là, « Fermer » seulement sur une carte bloquée et fermable", () => {
  assert.deepEqual(tileActions({ ...idle, step: "review" }), ["open"]);
  assert.deepEqual(tileActions({ ...idle, running: true, closable: true }), ["open"]);
  assert.deepEqual(tileActions({ ...idle, needsYou: true, step: "awaiting-verdict", closable: true }), ["open"]);
  assert.deepEqual(tileActions({ ...idle, blocked: true, closable: true }), ["retry", "open", "close"]);
  assert.deepEqual(tileActions({ ...idle, blocked: true, closable: false }), ["retry", "open"]);
});
test("tileActions : « Relancer » vient d'un blocage ou d'une suite de tests coincée, sans « Fermer » pour cette dernière", () => {
  assert.deepEqual(tileActions({ ...idle, retryable: true, closable: true }), ["retry", "open"]);
});
test("tileActions : « Faire avancer » seulement pour une carte du Guildery sans session au cadrage ou après son Go, jamais avec « Relancer »", () => {
  assert.deepEqual(tileActions({ ...idle, step: "framing" }), ["play", "open"]);
  assert.deepEqual(tileActions({ ...idle, step: "go-sent" }), ["play", "open"]);
  assert.deepEqual(tileActions({ ...idle, step: "framing", blocked: true }), ["retry", "open"]);
  for (const off of [{ held: true }, { needsYou: true }, { running: true }, { reframing: true }, { self: false }, { step: "building" }]) {
    assert.deepEqual(tileActions({ ...idle, step: "framing", ...off }), ["open"], JSON.stringify(off));
  }
});
test("tileMessage : une carte bloquée dit sa cause, même quand une session tourne ou qu'elle attend le Director", () => {
  const m = tileMessage({ stopCause: "tests rouges", liveText: "Construction 4 min", waitCta: "Trancher", held: "en réserve" });
  assert.deepEqual(m, { kind: "blocked", text: "tests rouges" });
  assert.deepEqual(tileMessage({ queueLine: "file de tests : 2e", retryable: true, liveText: "x" }), { kind: "blocked", text: "file de tests : 2e" });
});
test("tileMessage : ce qui attend le Director — la phrase du bouton, sinon le blocage, sinon la raison de l'orchestrateur qui demande", () => {
  assert.deepEqual(tileMessage({ waitCta: "Répondre à la question", blocker: "b", liveText: "x" }), { kind: "waiting", text: "Répondre à la question" });
  assert.deepEqual(tileMessage({ blocker: "Quel périmètre ?", held: "h" }), { kind: "waiting", text: "Quel périmètre ?" });
  assert.deepEqual(tileMessage({ orchestratorAsks: true, orchestratedWhy: "Go à confirmer" }), { kind: "waiting", text: "Go à confirmer" });
  assert.equal(tileMessage({ orchestratedWhy: "Go à confirmer" }), null);
});
test("tileMessage : une carte en réserve dit pourquoi, avant la ligne vivante ; sinon la ligne vivante ; sinon rien", () => {
  assert.deepEqual(tileMessage({ held: "Mode présence", liveText: "x" }), { kind: "held", text: "Mode présence" });
  assert.deepEqual(tileMessage({ liveText: "Construction · 4 min" }), { kind: "live", text: "Construction · 4 min" });
  assert.equal(tileMessage({}), null);
  assert.equal(tileMessage({ liveText: "" , held: "" }), null);
});
