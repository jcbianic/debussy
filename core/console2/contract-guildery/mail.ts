// Le courrier du Directeur (lot F1, extension Guildery) : ce que la passerelle sert en lecture sur `GET /api/mail` et `GET /api/mail/thread/{id}`.
// Les commandes d'écriture (`ask-answer`, `ask-brief`, `mail-send`) sont définies ici, mais la passerelle ne les sert plus (`MailView.commands` est vide) :
// la console les cache. Tout est du texte borné par la passerelle (console2/gateway/guildery_gateway/mail.py).
import { ContractError } from "../contract/contract.ts";

export const ASK_CHOICES = ["A", "B", "C", "D", "later", "other"] as const;
export type AskChoice = (typeof ASK_CHOICES)[number];
export type MailCommand =
  | { kind: "ask-answer"; key: string; choice: AskChoice; note?: string }   // key = la clé de l'ask (asks.md), choice A à D, later ou other (note requise)
  | { kind: "ask-brief"; key: string; note: string }                        // « Pas assez clair » : la remarque faite au lecteur
  | { kind: "mail-send"; to: string; text: string; thread?: string };       // au maestro (governor) ou à un département, dans un fil
export type MailCommandKind = MailCommand["kind"];
export const MAIL_KINDS: readonly MailCommandKind[] = ["ask-answer", "ask-brief", "mail-send"];
export const isMailCommandKind = (kind: unknown): kind is MailCommandKind => typeof kind === "string" && (MAIL_KINDS as readonly string[]).includes(kind);
export const MAIL_TEXT_MAX = 4000;   // clean() de la v1 : un message
export const ASK_NOTE_MAX = 3000;    // la note d'une réponse à une ask
export const ASK_BRIEF_MAX = 2000;   // la remarque faite au lecteur
const ASK_KEY = /^[0-9a-f]{10}$/;
const DEPT = /^[a-z][a-z0-9_-]{0,19}$/;
const MAIL_THREAD = /^[a-z][a-z0-9]*-[\w.-]{1,70}$/;

// Valide une commande du courrier reçue de l'extérieur. Refuse, ne corrige pas : une clé inconnue est une erreur.
export function parseMailCommand(raw: unknown): MailCommand {
  if (typeof raw !== "object" || raw === null || Array.isArray(raw)) throw new ContractError("commande attendue : un objet");
  const c = raw as Record<string, unknown>;
  if (!isMailCommandKind(c.kind)) throw new ContractError("commande de courrier inconnue", "kind");
  const kind = c.kind;
  const only = (keys: string[]) => { for (const key of Object.keys(c)) if (!["kind", ...keys].includes(key)) throw new ContractError(`champ inconnu : ${key}`, key); };
  const text = (field: string, max: number, required = false): string | undefined => {
    const v = c[field];
    if (v === undefined) { if (required) throw new ContractError(`${field} manquant`, field); return undefined; }
    if (typeof v !== "string" || (required && v.trim() === "")) throw new ContractError(`${field} : texte${required ? " non vide" : ""} attendu`, field);
    if (v.length > max) throw new ContractError(`${field} : ${max} caractères au plus`, field);
    return v;
  };
  const id = (field: string, re: RegExp): string => {
    const v = c[field];
    if (typeof v !== "string" || !re.test(v)) throw new ContractError(`${field} invalide`, field);
    return v;
  };
  switch (kind) {
    case "ask-answer": {
      only(["key", "choice", "note"]);
      if (!(ASK_CHOICES as readonly unknown[]).includes(c.choice)) throw new ContractError("choice : A à D, later ou other", "choice");
      const note = text("note", ASK_NOTE_MAX)?.trim();
      if (c.choice === "other" && !note) throw new ContractError("note : une autre réponse veut une note", "note");
      return { kind, key: id("key", ASK_KEY), choice: c.choice as AskChoice, ...note ? { note } : {} };
    }
    case "ask-brief": {
      only(["key", "note"]);
      return { kind, key: id("key", ASK_KEY), note: text("note", ASK_BRIEF_MAX, true)!.trim() };
    }
    case "mail-send": {
      only(["to", "text", "thread"]);
      const thread = c.thread === undefined ? undefined : id("thread", MAIL_THREAD);
      return { kind, to: id("to", DEPT), text: text("text", MAIL_TEXT_MAX, true)!.trim(), ...thread ? { thread } : {} };
    }
  }
}

export type AskOption = { key: string; label: string };
export type ReaderOption = AskOption & { effect: string };
// La carte du lecteur (bin/brief) : une ask relue avant d'arriver au Directeur.
export type ReaderCard = {
  title: string; question: string; context: string; whyNow: string; situation: string[]; options: ReaderOption[];
  verdict: string; missing: string; readerNote: string; recommendation: { key: string; why: string; by: string } | null;
  links: { url: string; label: string }[]; words: number;
};
export type AskView = {
  key: string; date: string; question: string; context: string; raw: string; options: AskOption[];
  reply: { at: string; handled: boolean; text: string } | null;   // la réponse déjà envoyée, pas encore cochée par le maestro
  redo: boolean;                                                    // une relecture est demandée
  brief: ReaderCard | null;
};
export type AskClosedView = { key: string; date: string; raw: string };
export type MailThreadRow = { id: string; subject: string; title: string; agent: string; count: number; last: string; running: boolean; answered: boolean; archived: boolean };
export type Recipient = { id: string; name: string };
export type MailView = {
  asks: { open: AskView[]; closed: AskClosedView[] };
  threads: MailThreadRow[];
  recipients: Recipient[];
  commands: MailCommandKind[];   // les kinds du courrier que la passerelle sert
};
export type MailMessage = { id: string; at: string; me: boolean; from: string; to: string; text: string; handled: boolean; attachments: number };
export type MailThreadView = { id: string; subject: string; archived: boolean; agent: string; count: number; messages: MailMessage[] };
