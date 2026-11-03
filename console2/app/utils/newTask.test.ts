// Nouvelle tâche : la modale se ferme au clic, le toast d'envoi devient la confirmation ; un refus ou une panne rend le texte saisi.
import assert from "node:assert/strict";
import test from "node:test";
import type { Receipt } from "@contract";
import { createNewTaskSubmit } from "./newTask.ts";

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
