// Le courrier du Directeur (lot F1, extension Guildery) : ce que la passerelle sert en lecture sur `GET /api/mail` et `GET /api/mail/thread/{id}`.
// L'écriture est dans releases.ts (`ask-answer`, `ask-brief`, `mail-send`). Tout est du texte borné par la passerelle (console2/gateway/guildery_gateway/mail.py).
import type { ReleaseCommandKind } from "./releases.ts";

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
  commands: ReleaseCommandKind[];   // les kinds du courrier que la passerelle sert
};
export type MailMessage = { id: string; at: string; me: boolean; from: string; to: string; text: string; handled: boolean; attachments: number };
export type MailThreadView = { id: string; subject: string; archived: boolean; agent: string; count: number; messages: MailMessage[] };
