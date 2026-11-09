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
/** Every board's card types, each with its cards not archived counted by outcome (GET /cards/types): the exploration of `/cards`. */
export type CardTypes = Schemas["CardTypes"];
export type CardTypeCount = Schemas["TypeCount"];
/** Which cards the list shows: those of a board's type, or (empty) all of them. */
export interface CardFilter { board: string; type: string }

/** The cards of a board's type, among the cards; with no type, all of them. */
export const cardTypePath = (f: CardFilter) =>
  f.board && f.type ? `/cards?board=${encodeURIComponent(f.board)}&type=${encodeURIComponent(f.type)}` : "/cards";

/** The list's query for a filter: the board and the type when there are both, nothing otherwise. */
export const cardFilterQuery = (f: CardFilter): Record<string, string> => (f.board && f.type ? { board: f.board, type: f.type } : {});
/** A state the card may go to on its board, and why the board refuses it now (`refused`; empty: admitted). */
export type CardMove = Schemas["MoveView"];
/** Where a card is seen: its board's page (it is created and seen there); a card with no board, among the cards. */
export const cardHome = (c: Pick<CardView, "board">) => (c.board ? `/boards/${encodeURIComponent(c.board)}` : "/cards");

/** A card's page: in its board, or among the cards when it has none. */
export const cardPath = (c: Pick<CardView, "id" | "board">) => (c.board ? `${cardHome(c)}/cards/${c.id}` : `/cards/${c.id}`);

/** A move in the card's menu: its label, and the board's reason when it refuses it. */
export const cardMoveText = (m: CardMove): string => (m.refused ? `${m.label} — ${m.refused}` : m.label);

/** A type in the card's menu: its label, and the board's reason when it refuses it. */
export const cardRetypeText = (t: CardDetail["retypes"][number]): string => (t.refused ? `${t.label} — ${t.refused}` : t.label);

/** Where a card stands, in words: finished and how, or in progress. */
export const cardOutcomeText = (o: CardDetail["outcome"]): string => (o === "success" ? "finie, réussie" : o === "failure" ? "finie, échouée" : "en cours");

/** A journal line in words. */
export function cardEntryText(e: EntryView): string {
  if (e.kind === "created") return `a créé la carte « ${e.text} »`;
  if (e.kind === "archived") return e.text ? `a archivé la carte : ${e.text}` : "a archivé la carte";
  if (e.kind === "type") return `a donné à la carte le type ${e.text}`;
  return `a passé l'état à ${e.text}`;
}
