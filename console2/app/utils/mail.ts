import { ASK_BRIEF_MAX, ASK_NOTE_MAX, MAIL_TEXT_MAX, type AskChoice, type ReleaseCommand } from "../../contract-guildery/releases.ts";
import type { AskView, MailThreadRow, MailThreadView, Recipient } from "../../contract-guildery/mail.ts";
import type { Message, Thread } from "../data/types.ts";

type Say = { noteRequired: string; tooLong: string; empty?: string };
export type Build<K extends ReleaseCommand["kind"]> = { ok: true; command: Extract<ReleaseCommand, { kind: K }> } | { ok: false; error: string };

// Le choix « Autre / recadrer » veut une note ; les autres l'acceptent (comme la v1).
export const askNeedsNote = (choice: AskChoice) => choice === "other";

export function answerCommand(key: string, choice: AskChoice, note: string, say: Say): Build<"ask-answer"> {
  const n = note.trim();
  if (askNeedsNote(choice) && !n) return { ok: false, error: say.noteRequired };
  if (n.length > ASK_NOTE_MAX) return { ok: false, error: say.tooLong };
  return { ok: true, command: { kind: "ask-answer", key, choice, ...n ? { note: n } : {} } };
}

export function briefCommand(key: string, note: string, say: Say): Build<"ask-brief"> {
  const n = note.trim();
  if (!n) return { ok: false, error: say.noteRequired };
  if (n.length > ASK_BRIEF_MAX) return { ok: false, error: say.tooLong };
  return { ok: true, command: { kind: "ask-brief", key, note: n } };
}

export function sendCommand(to: string, text: string, thread: string | undefined, say: Say): Build<"mail-send"> {
  const t = text.trim();
  if (!t) return { ok: false, error: say.empty ?? say.noteRequired };
  if (t.length > MAIL_TEXT_MAX) return { ok: false, error: say.tooLong };
  return { ok: true, command: { kind: "mail-send", to, text: t, ...thread ? { thread } : {} } };
}

// L'état de la relecture d'une ask (la pastille de la v1) : clé de libellé et durée de lecture estimée (arrondie à 5 s, 15 s au moins).
export type BriefState = { kind: "redo" } | { kind: "unread" } | { kind: "bounced"; missing: string } | { kind: "read"; seconds: number; note: string };
export function briefState(a: Pick<AskView, "redo" | "brief">): BriefState {
  if (a.redo) return { kind: "redo" };
  const b = a.brief;
  if (!b) return { kind: "unread" };
  if (b.verdict === "bounced") return { kind: "bounced", missing: b.missing };
  return { kind: "read", seconds: Math.max(15, Math.round(b.words / 3.3 / 5) * 5), note: b.readerNote };
}

// Une ask sans « A) … / B) … » a quand même ses boutons : les options de la carte du lecteur.
export const askOptions = (a: Pick<AskView, "options" | "brief">) => (a.options.length ? a.options : (a.brief?.options ?? []).map((o) => ({ key: o.key, label: o.label })));

// Les asks qui attendent le Directeur : ouvertes et sans réponse envoyée.
export const waitingAsks = (asks: readonly Pick<AskView, "reply">[]) => asks.filter((a) => !a.reply).length;

// L'identifiant d'une nouvelle conversation d'un sujet : `<sujet>-YYYYmmdd-HHMMSS`, heure de Paris (comme newConv de la console v1).
export function newThreadId(subject: string, now: Date): string {
  const p = new Intl.DateTimeFormat("sv-SE", { timeZone: "Europe/Paris", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", second: "2-digit" }).format(now).replace(/\D/g, "");
  return `${subject}-${p.slice(0, 8)}-${p.slice(8)}`;
}

// Le sujet d'une conversation de département : le fil `dept-<id>` (une conversation par sujet, la plus récente non archivée reçoit les messages).
export const deptSubject = (to: string) => `dept-${to}`;

// Une conversation du courrier à la forme du prototype (page Conversations). Les noms viennent de `recipients` (l'identifiant sinon) ;
// `me` est l'auteur affiché des messages du Directeur. Minutes depuis `at` : 0 pour une date illisible ou à venir.
export type People = { recipients: readonly Recipient[]; me: string };
const minutesSince = (iso: string, now: number) => { const t = Date.parse(iso); return Number.isFinite(t) ? Math.max(0, Math.floor((now - t) / 60_000)) : 0; };

export const toMessages = (view: Pick<MailThreadView, "messages">, now: number, p: People): Message[] =>
  view.messages.map((m) => ({ id: m.id, from: m.me ? "human" : "agent", author: m.me ? p.me : p.recipients.find((r) => r.id === m.from)?.name ?? m.from, atMin: minutesSince(m.at, now), kind: "text", text: m.text }));

// `answered` (v1 : le dernier message est celui de l'agent, aucun tour ne tourne) = « attend ta réponse » ; `running` = l'agent travaille.
// Pas de non-lus : la v1 ne les tient pas. Pas de `ref` : un fil direct n'est ni celui d'une carte ni celui d'une session.
export function toThread(row: MailThreadRow, view: MailThreadView | undefined, now: number, p: People): Thread {
  const to = row.agent || "governor";
  return {
    context: "self", id: row.id, title: row.title || row.id, kind: "direct", agent: p.recipients.find((r) => r.id === to)?.name ?? to,
    state: row.answered ? "waiting-you" : row.running ? "active" : "idle", unread: 0, lastMin: minutesSince(row.last, now),
    messages: view ? toMessages(view, now, p) : [],
  };
}

// ─── Mise à jour optimiste du courrier ───────────────────────────────────────────────────────────────────────────────────────────
// Ce que l'écran montre au geste, avant la réponse du cœur. Fonctions pures (rien n'est muté) ; chacune a son inverse, qui ne retire que ce qui
// porte la marque « en attente » : une relecture qui a déjà apporté la vraie donnée n'est jamais défaite.
export const PENDING_PREFIX = "pending:";
export const isPending = (id: string) => id.startsWith(PENDING_PREFIX);

type Threads = Record<string, MailThreadView>;

// Le message du Directeur, ajouté tout de suite à son fil (le fil est créé s'il n'existe pas encore : une nouvelle conversation).
export function withPendingMessage(threads: Threads, thread: string, to: string, text: string, marker: string, nowIso: string): Threads {
  const known = threads[thread];
  const message = { id: marker, at: nowIso, me: true, from: "me", to, text, handled: false, attachments: 0 };
  const next: MailThreadView = known
    ? { ...known, count: known.count + 1, messages: [...known.messages, message] }
    : { id: thread, subject: thread, archived: false, agent: to, count: 1, messages: [message] };
  return { ...threads, [thread]: next };
}
export function withoutPendingMessage(threads: Threads, thread: string, marker: string): Threads {
  const known = threads[thread];
  if (!known?.messages.some((m) => m.id === marker)) return threads;
  const messages = known.messages.filter((m) => m.id !== marker);
  // Un fil né de ce seul message disparaît avec lui.
  if (messages.length === 0) { const { [thread]: _gone, ...rest } = threads; return rest; }
  return { ...threads, [thread]: { ...known, count: Math.max(0, known.count - 1), messages } };
}

// Une nouvelle conversation entre tout de suite dans la liste (en tête) : une ligne sans message encore compté par le cœur (`count` 0).
export function withPendingRow<V extends { threads: MailThreadRow[] }>(view: V, row: Pick<MailThreadRow, "id" | "agent" | "title">, nowIso: string): V {
  if (view.threads.some((r) => r.id === row.id)) return view;
  return { ...view, threads: [{ ...row, subject: row.id, count: 0, last: nowIso, running: false, answered: false, archived: false }, ...view.threads] };
}
export function withoutPendingRow<V extends { threads: MailThreadRow[] }>(view: V, id: string): V {
  return view.threads.some((r) => r.id === id && r.count === 0) ? { ...view, threads: view.threads.filter((r) => r.id !== id) } : view;
}

// La réponse à une décision : l'ask quitte « à trancher » pour « envoyée » (`reply`), comme la lira le cœur.
export function withPendingReply<V extends { asks: { open: AskView[] } }>(view: V, key: string, text: string, marker: string): V {
  if (!view.asks.open.some((a) => a.key === key && !a.reply)) return view;
  return { ...view, asks: { ...view.asks, open: view.asks.open.map((a) => (a.key === key ? { ...a, reply: { at: marker, handled: false, text } } : a)) } };
}
export function withoutPendingReply<V extends { asks: { open: AskView[] } }>(view: V, key: string, marker: string): V {
  if (!view.asks.open.some((a) => a.key === key && a.reply?.at === marker)) return view;
  return { ...view, asks: { ...view.asks, open: view.asks.open.map((a) => (a.key === key ? { ...a, reply: null } : a)) } };
}

// « Pas assez clair » : la relecture est demandée tout de suite (`redo`). Seul un refus la défait : sur un succès, la relecture du cœur fait foi.
export function withRedo<V extends { asks: { open: AskView[] } }>(view: V, key: string, redo: boolean): V {
  if (!view.asks.open.some((a) => a.key === key && a.redo !== redo)) return view;
  return { ...view, asks: { ...view.asks, open: view.asks.open.map((a) => (a.key === key ? { ...a, redo } : a)) } };
}
