import { ASK_BRIEF_MAX, ASK_NOTE_MAX, MAIL_TEXT_MAX, type AskChoice, type ReleaseCommand } from "../../contract-guildery/releases.ts";
import type { AskView } from "../../contract-guildery/mail.ts";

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
