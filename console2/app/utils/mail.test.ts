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

// ─── Mise à jour optimiste ───
import { PENDING_PREFIX, isPending, withPendingMessage, withoutPendingMessage, withPendingRow, withoutPendingRow, withPendingReply, withoutPendingReply, withRedo } from "./mail.ts";

const NOW = "2026-11-03T10:00:00.000Z";
const msg = (id: string) => ({ id, at: NOW, me: false, from: "governor", to: "me", text: "x", handled: false, attachments: 0 });
const tv = (messages = [msg("m1")]) => ({ id: "t", subject: "s", archived: false, agent: "governor", count: messages.length, messages });
const mark = `${PENDING_PREFIX}1`;

test("optimiste : le message part dans le fil tout de suite, et ne s'en va qu'avec sa marque", () => {
  const before = { t: tv() };
  const during = withPendingMessage(before, "t", "governor", "Bonjour", mark, NOW);
  assert.equal(during.t!.messages.at(-1)!.text, "Bonjour");
  assert.equal(during.t!.messages.at(-1)!.me, true);
  assert.equal(during.t!.count, 2);
  assert.equal(before.t.messages.length, 1, "rien n'est muté");
  assert.ok(isPending(during.t!.messages.at(-1)!.id));
  assert.deepEqual(withoutPendingMessage(during, "t", mark), before);
  // La relecture a remplacé le fil par le vrai : le retrait ne touche à rien.
  const real = { t: tv([msg("m1"), { ...msg("m2"), me: true }]) };
  assert.equal(withoutPendingMessage(real, "t", mark), real);
});

test("optimiste : une nouvelle conversation naît avec son message, et disparaît avec lui s'il est refusé", () => {
  const during = withPendingMessage({}, "dept-ops-1", "ops", "Salut", mark, NOW);
  assert.equal(during["dept-ops-1"]!.messages.length, 1);
  assert.deepEqual(withoutPendingMessage(during, "dept-ops-1", mark), {});
});

test("optimiste : la ligne de la nouvelle conversation entre en tête ; le retrait ne défait pas la vraie ligne", () => {
  const view = { threads: [{ id: "a", subject: "a", title: "a", agent: "governor", count: 3, last: NOW, running: false, answered: false, archived: false }] };
  const during = withPendingRow(view, { id: "b", agent: "ops", title: "b" }, NOW);
  assert.deepEqual(during.threads.map((r) => r.id), ["b", "a"]);
  assert.equal(withPendingRow(during, { id: "b", agent: "ops", title: "b" }, NOW), during, "idempotent");
  assert.deepEqual(withoutPendingRow(during, "b"), view);
  const real = { threads: [{ ...during.threads[0]!, count: 1 }, ...view.threads] };
  assert.equal(withoutPendingRow(real, "b"), real);
});

import type { AskView } from "../../contract-guildery/mail.ts";
const ask = (over: Partial<AskView> = {}): AskView => ({ key: "k1", date: "", question: "?", context: "", raw: "", options: [], reply: null, redo: false, brief: null, ...over });

test("optimiste : la décision passe à « envoyée » tout de suite ; le retrait défait seulement la sienne", () => {
  const view = { asks: { open: [ask(), ask({ key: "k2" })] } };
  const during = withPendingReply(view, "k1", "A", mark);
  assert.equal(during.asks.open[0]!.reply?.text, "A");
  assert.equal(during.asks.open[1]!.reply, null);
  assert.equal(withPendingReply(during, "k1", "B", mark), during, "une ask déjà répondue n'est pas écrasée");
  assert.deepEqual(withoutPendingReply(during, "k1", mark), view);
  const real = { asks: { open: [ask({ reply: { at: "2026-11-03 10:00", handled: false, text: "A" } })] } };
  assert.equal(withoutPendingReply(real, "k1", mark), real);
});

test("optimiste : « Pas assez clair » demande la relecture tout de suite, et un refus la remet", () => {
  const view = { asks: { open: [ask()] } };
  const during = withRedo(view, "k1", true);
  assert.equal(during.asks.open[0]!.redo, true);
  assert.deepEqual(withRedo(during, "k1", false), view);
  assert.equal(withRedo(view, "inconnue", true), view);
});
