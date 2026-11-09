// The Card brick's model in the console, without Vue or Nuxt: the gateway's shapes (generated from its OpenAPI, see
// app/utils/gateway.gen.ts) and the display rules. Tested by `pnpm test`. A card is a generic shell: its state is a word the console
// shows as it is, without giving it a meaning: its board admits or refuses a state (in the domain); the card carries the judgement
// (its moves), and the console greys out a refused state.
import type { Schemas } from "~/utils/gateway.gen";

export type CardView = Schemas["CardView"];
export type EntryView = Schemas["EntryView"];
/** A session the card owns, as the gateway gives it. */
export type OwnedSession = Schemas["SessionView"];
export type CardDetail = Schemas["CardDetail"];
export type CardListing = Schemas["CardListing"];
/** A state the card may go to on its board, and why the board refuses it now (`refused`; empty: admitted). */
export type CardMove = Schemas["MoveView"];
/** The form to create a card; the gateway receives a `Schemas["NewCard"]` of it (POST /cards). */
export interface NewCard { title: string; brief: string; board: string; state: string }

export const emptyNewCard = (): NewCard => ({ title: "", brief: "", board: "", state: "" });

/** A non-empty title is enough to create a card; the rest is optional. */
export const canCreateCard = (f: NewCard) => f.title.trim().length > 0;

/** What the gateway receives: the fields trimmed. */
export const toCardRequest = (f: NewCard): Schemas["NewCard"] => ({ title: f.title.trim(), brief: f.brief.trim(), board: f.board.trim(), state: f.state.trim() });

/** A move in the card's menu: its label, and the board's reason when it refuses it. */
export const cardMoveText = (m: CardMove): string => (m.refused ? `${m.label} — ${m.refused}` : m.label);

/** A journal line in words. */
export function cardEntryText(e: EntryView): string {
  if (e.kind === "created") return `a créé la carte « ${e.text} »`;
  if (e.kind === "archived") return e.text ? `a archivé la carte : ${e.text}` : "a archivé la carte";
  return `a passé l'état à ${e.text}`;
}
