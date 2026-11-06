// Nouvelle tâche : la modale se ferme au clic, le toast d'envoi devient la confirmation ; un refus ou une panne rend le texte saisi.
import assert from "node:assert/strict";
import test from "node:test";
import type { Receipt } from "@contract";
import { boardContext, cardModeFor, createNewTaskSubmit, ideaScreen, newTaskContext, screenContext } from "./newTask.ts";

function setup(answer: () => Promise<Receipt>) {
  const log: string[] = [];
  let release: () => void = () => {};
  const gate = new Promise<void>((r) => (release = r));
  const s = createNewTaskSubmit({
    send: async (d, t) => { log.push(`send ${t} ${d}`); await gate; return answer(); },
    close: () => log.push("close"),
    restore: (text, target, error) => log.push(`restore ${target} ${text} | ${error}`),
    pending: (t) => { log.push(`pending ${t}`); return { created: (task) => log.push(`created ${task}`), dismiss: () => log.push("dismiss") }; },
  });
  return { s, log, release };
}

test("au clic la modale se ferme et le toast d'envoi s'affiche avant le reçu, puis passe en « créée »", async () => {
  const { s, log, release } = setup(async () => ({ ok: true, task: "2026-11-03-d9", rev: 4 }));
  const p = s.submit("les revues restent muettes", "self");
  assert.deepEqual(log, ["close", "pending self", "send self les revues restent muettes"]);
  assert.equal(s.sending.value, true);
  release();
  await p;
  assert.deepEqual(log.slice(3), ["created 2026-11-03-d9"]);
  assert.equal(s.sending.value, false);
});

test("un refus du cœur retire le toast et rouvre la modale avec le texte et le message", async () => {
  const { s, log, release } = setup(async () => ({ ok: false, error: { code: "invalid", message: "description vide" } }));
  const p = s.submit("mon texte", "tempo");
  release();
  await p;
  assert.deepEqual(log.slice(3), ["dismiss", "restore tempo mon texte | description vide"]);
  assert.equal(s.sending.value, false);
});

test("une panne réseau (send qui lève) rend aussi le texte saisi", async () => {
  const { s, log, release } = setup(async () => { throw new Error("fetch failed"); });
  const p = s.submit("mon texte", "self");
  release();
  await p;
  assert.deepEqual(log.slice(3), ["dismiss", "restore self mon texte | fetch failed"]);
  assert.equal(s.sending.value, false);
});

test("un second envoi pendant le premier est ignoré, un texte vide n'envoie rien", async () => {
  const { s, log, release } = setup(async () => ({ ok: true, task: "t", rev: 1 }));
  await s.submit("   ", "self");
  assert.equal(log.length, 0);
  const p = s.submit("un", "self");
  await s.submit("deux", "self");
  release();
  await p;
  assert.equal(log.filter((l) => l.startsWith("send")).length, 1);
});

// L'onglet choisi à l'ouverture, selon l'origine (proposition 2026-11-04-d17).
const known = ["self", "data", "tempo"];

test("le FAB ouvre toujours sur Self, même si le dernier envoi était Tempo et l'écran une carte Data", () => {
  assert.equal(newTaskContext({ from: "fab" }, { known, screen: "data", last: "tempo" }), "self");
});

test("le « + » d'un board ouvre sur son contexte, quel que soit le dernier envoyé", () => {
  assert.equal(newTaskContext({ from: "board", context: "tempo" }, { known, last: "data" }), "tempo");
  assert.equal(newTaskContext({ from: "board", context: "self" }, { known, last: "tempo" }), "self");
});

test("le « + » du board de production non filtré : le dernier envoyé s'il est de production, sinon le premier contexte de production", () => {
  assert.equal(newTaskContext({ from: "board" }, { known, last: "tempo" }), "tempo");
  assert.equal(newTaskContext({ from: "board" }, { known, last: "self" }), "data");
  assert.equal(newTaskContext({ from: "board" }, { known }), "data");
  assert.equal(newTaskContext({ from: "board" }, { known: ["self"] }), "self");
});

test("sidebar et ⌘J : le contexte de l'écran l'emporte, sinon le dernier envoyé, sinon Self", () => {
  assert.equal(newTaskContext({ from: "screen" }, { known, screen: "data", last: "tempo" }), "data");
  assert.equal(newTaskContext({ from: "screen" }, { known, last: "tempo" }), "tempo");
  assert.equal(newTaskContext({ from: "screen" }, { known }), "self");
});

test("un contexte que l'instance ne déclare plus n'est jamais choisi", () => {
  assert.equal(newTaskContext({ from: "screen" }, { known, screen: "gone", last: "old" }), "self");
  assert.equal(newTaskContext({ from: "board", context: "gone" }, { known, last: "old" }), "data");
});

test("le contexte d'un board : Self, le filtre de la production, aucun sans filtre", () => {
  assert.equal(boardContext("self", "tempo"), "self");
  assert.equal(boardContext("production", "tempo"), "tempo");
  assert.equal(boardContext("production", "all"), undefined);
  assert.equal(boardContext("production", "self"), undefined);
});

test("le contexte de l'écran : la carte affichée, sinon le board filtré, sinon aucun", () => {
  assert.equal(screenContext({ path: "/board/tasks/2026-11-04-d4", card: "data", filter: "tempo" }), "data");
  assert.equal(screenContext({ path: "/board/production", filter: "tempo" }), "tempo");
  assert.equal(screenContext({ path: "/board/production", filter: "all" }), undefined);
  assert.equal(screenContext({ path: "/board/self", filter: "tempo" }), "self");
  assert.equal(screenContext({ path: "/", filter: "tempo" }), undefined);
  assert.equal(screenContext({ path: "/board/selfish", filter: "all" }), undefined);
});

test("le mode choisi part avec l'envoi, tel quel", async () => {
  const seen: unknown[] = [];
  const s = createNewTaskSubmit({
    send: async (d, t, m) => { seen.push([d, t, m]); return { ok: true, task: "x", rev: 1 }; },
    close: () => {}, restore: () => {}, pending: () => ({ created: () => {}, dismiss: () => {} }),
  });
  await s.submit("une idée", "self", "orchestrated");
  await s.submit("une autre", "self");
  assert.deepEqual(seen, [["une idée", "self", "orchestrated"], ["une autre", "self", undefined]]);
});

test("cardModeFor : le choix vaut pour tout board qui a un mode des cartes (Self comme Inklyne), pas pour les autres", () => {
  assert.equal(cardModeFor("self", "orchestrated", "classic"), "orchestrated");
  assert.equal(cardModeFor("self", "classic", "orchestrated"), "classic");
  assert.equal(cardModeFor("inklyne", "orchestrated", "classic"), "orchestrated");
  assert.equal(cardModeFor("inklyne", "orchestrated", undefined), undefined);
  assert.equal(cardModeFor("tempo", "orchestrated", undefined), undefined);
  assert.equal(cardModeFor("self", undefined, "classic"), undefined);
});

test("la page jointe : le chemin, plus l'onglet d'une carte, rien d'autre de la query", () => {
  assert.equal(ideaScreen("/board/tasks/2026-11-05-d27", "tests"), "/board/tasks/2026-11-05-d27?vue=tests");
  assert.equal(ideaScreen("/board/self", undefined), "/board/self");
  assert.equal(ideaScreen("/board/self", ["a"]), "/board/self");
  // Ce que la passerelle refuserait (un espace, plus de 200 caractères ; un accent passe) ne part pas : la modale n'échoue pas pour ça.
  assert.equal(ideaScreen("/board/mes tâches", undefined), "");
  assert.equal(ideaScreen("/board/tâches", undefined), "/board/tâches");
  assert.equal(ideaScreen("/a/" + "x".repeat(200), undefined), "");
});
