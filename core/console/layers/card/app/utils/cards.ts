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
/** A file deposited on the card. */
export type CardArtifact = Schemas["ArtifactView"];
/** A decision its board declares, which the card awaits: its options, each green or not, with a note or not. */
export type CardDecision = Schemas["DecisionView"];
export type CardOption = Schemas["OptionView"];
/** A decision taken on the card, and what telling its orchestrator came to. */
export type CardDecided = Schemas["Decided"];
/** What the Director chose on an awaited decision. */
export type CardChoice = { decision: string; option: string; note: string };
/** Where a card is seen: its board's page (it is created and seen there); a card with no board, among the cards. */
export const cardHome = (c: Pick<CardView, "board">) => (c.board ? `/boards/${encodeURIComponent(c.board)}` : "/cards");

/** A card's page: in its board, or among the cards when it has none. */
export const cardPath = (c: Pick<CardView, "id" | "board">) => (c.board ? `${cardHome(c)}/cards/${c.id}` : `/cards/${c.id}`);

/** A move in the card's menu: its label, and the board's reason when it refuses it. */
export const cardMoveText = (m: CardMove): string => (m.refused ? `${m.label} — ${m.refused}` : m.label);

/** A journal line in words. */
export function cardEntryText(e: EntryView): string {
  if (e.kind === "created") return `a créé la carte « ${e.text} »`;
  if (e.kind === "archived") return e.text ? `a archivé la carte : ${e.text}` : "a archivé la carte";
  if (e.kind === "artifact") return `a déposé « ${e.text} »`;
  if (e.kind === "decision") return `a décidé : ${e.text}`;
  return `a passé l'état à ${e.text}`;
}

/** Where an artifact's file is served (inline). */
export const cardArtifactUrl = (card: number, artifact: number) => `/api/cards/${card}/artifacts/${artifact}`;

/** Whether an artifact is shown as an image, by its name. */
export const cardArtifactIsImage = (a: Pick<CardArtifact, "name">) => /\.(png|jpe?g|gif|webp|svg)$/i.test(a.name);

/** An option may be chosen once the note it asks for is written. */
export const cardCanChoose = (o: CardOption, note: string) => !o.note || !!note.trim();
