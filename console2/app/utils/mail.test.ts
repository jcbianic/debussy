import assert from "node:assert/strict";
import test from "node:test";
import { newThreadId, deptSubject, answerCommand, askOptions, briefCommand, briefState, sendCommand, toMessages, toThread, waitingAsks } from "./mail.ts";
import { parseReleaseCommand } from "../../contract-guildery/releases.ts";

const say = { noteRequired: "note requise", tooLong: "trop long", empty: "vide" };
const key = "13bd15dea3";

test("une réponse à une ask est un ask-answer que le contrat accepte ; « Autre » veut une note", () => {
  const b = answerCommand(key, "B", " plutôt non ", say);
  assert.ok(b.ok);
  assert.deepEqual(b.command, { kind: "ask-answer", key, choice: "B", note: "plutôt non" });
  assert.deepEqual(parseReleaseCommand(b.command), b.command);
  assert.deepEqual(answerCommand(key, "later", "", say), { ok: true, command: { kind: "ask-answer", key, choice: "later" } });
  assert.deepEqual(answerCommand(key, "other", "  ", say), { ok: false, error: "note requise" });
  assert.deepEqual(answerCommand(key, "A", "x".repeat(3001), say), { ok: false, error: "trop long" });
});

test("« Pas assez clair » veut une remarque bornée", () => {
  const b = briefCommand(key, " il manque le coût ", say);
  assert.ok(b.ok);
  assert.deepEqual(parseReleaseCommand(b.command), b.command);
  assert.deepEqual(briefCommand(key, " ", say), { ok: false, error: "note requise" });
  assert.deepEqual(briefCommand(key, "x".repeat(2001), say), { ok: false, error: "trop long" });
});

test("un message est un mail-send rogné, avec son fil s'il est choisi ; vide ou trop long est refusé", () => {
  const b = sendCommand("product", "  Salut ", "dept-product-20261001-101500", say);
  assert.ok(b.ok);
  assert.deepEqual(b.command, { kind: "mail-send", to: "product", text: "Salut", thread: "dept-product-20261001-101500" });
  assert.deepEqual(parseReleaseCommand(b.command), b.command);
  const nothread = sendCommand("governor", "t", undefined, say);
  assert.ok(nothread.ok && !("thread" in nothread.command));
  assert.deepEqual(sendCommand("product", " ", undefined, say), { ok: false, error: "vide" });
  assert.deepEqual(sendCommand("product", "x".repeat(4001), undefined, say), { ok: false, error: "trop long" });
});

test("l'état de la relecture suit la v1 : demandée, pas encore relue, renvoyée, relue (15 s au moins)", () => {
  const card = { words: 330, verdict: "ok", missing: "", readerNote: "n" } as never;
  assert.deepEqual(briefState({ redo: true, brief: null }), { kind: "redo" });
  assert.deepEqual(briefState({ redo: false, brief: null }), { kind: "unread" });
  assert.deepEqual(briefState({ redo: false, brief: { ...(card as object), verdict: "bounced", missing: "le coût" } as never }), { kind: "bounced", missing: "le coût" });
  assert.deepEqual(briefState({ redo: false, brief: card }), { kind: "read", seconds: 100, note: "n" });
  assert.equal((briefState({ redo: false, brief: { ...(card as object), words: 10 } as never }) as { seconds: number }).seconds, 15);
});

test("les options de la carte du lecteur remplacent celles d'une ask sans « A) … » ; on compte les asks sans réponse", () => {
  assert.deepEqual(askOptions({ options: [{ key: "A", label: "oui" }], brief: null }), [{ key: "A", label: "oui" }]);
  assert.deepEqual(askOptions({ options: [], brief: { options: [{ key: "B", label: "non", effect: "e" }] } as never }), [{ key: "B", label: "non" }]);
  assert.equal(waitingAsks([{ reply: null }, { reply: { at: "", handled: false, text: "" } }, { reply: null }]), 2);
});

test("une nouvelle conversation est horodatée à Paris et acceptée par le contrat", () => {
  const id = newThreadId(deptSubject("product"), new Date("2026-10-31T11:20:27Z"));
  assert.equal(id, "dept-product-20261031-122027");
  const b = sendCommand("product", "t", id, { noteRequired: "", tooLong: "" });
  assert.ok(b.ok);
  assert.deepEqual(parseReleaseCommand(b.command), b.command);
});

const people = { recipients: [{ id: "governor", name: "Maestro" }, { id: "product", name: "Produit" }], me: "Toi" };
const now = Date.parse("2026-11-01T10:00:00Z");
const row = { id: "dept-product-20261101-100000", subject: "dept-product", title: "Le coût", agent: "product", count: 2, last: "2026-11-01T09:45:30Z", running: false, answered: false, archived: false };

test("un fil du courrier devient un fil direct : « attend ta réponse » quand l'agent a répondu, actif quand il travaille, sinon au repos", () => {
  const t = toThread(row, undefined, now, people);
  assert.deepEqual(t, { context: "self", id: row.id, title: "Le coût", kind: "direct", agent: "Produit", state: "idle", unread: 0, lastMin: 14, messages: [] });
  assert.equal(toThread({ ...row, answered: true }, undefined, now, people).state, "waiting-you");
  assert.equal(toThread({ ...row, running: true }, undefined, now, people).state, "active");
  // Sans titre, l'identifiant ; sans destinataire, le maestro ; un destinataire hors roster garde son identifiant.
  assert.equal(toThread({ ...row, title: "" }, undefined, now, people).title, row.id);
  assert.equal(toThread({ ...row, agent: "" }, undefined, now, people).agent, "Maestro");
  assert.equal(toThread({ ...row, agent: "ops" }, undefined, now, people).agent, "ops");
});

test("les messages d'un fil : les miens à droite (« human »), ceux de l'agent avec son nom, âgés depuis `at`", () => {
  const view = { id: row.id, subject: row.subject, archived: false, agent: "product", count: 2, messages: [
    { id: "m1", at: "2026-11-01T09:00:00Z", me: true, from: "director", to: "product", text: "Combien ?", handled: true, attachments: 0 },
    { id: "m2", at: "2026-11-01T09:59:59Z", me: false, from: "product", to: "director", text: "Peu.", handled: false, attachments: 0 },
    { id: "m3", at: "pas une date", me: false, from: "ops", to: "director", text: "?", handled: false, attachments: 0 },
  ] };
  assert.deepEqual(toMessages(view, now, people), [
    { id: "m1", from: "human", author: "Toi", atMin: 60, kind: "text", text: "Combien ?" },
    { id: "m2", from: "agent", author: "Produit", atMin: 0, kind: "text", text: "Peu." },
    { id: "m3", from: "agent", author: "ops", atMin: 0, kind: "text", text: "?" },
  ]);
});
