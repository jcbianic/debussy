// The Board brick's model in the console, without Vue or Nuxt: the gateway's shapes (generated from its OpenAPI, see
// app/utils/gateway.gen.ts) and the display rules. Tested by `pnpm test`. The console decides nothing: the cards reach it sorted into the
// board's columns, each with its moves (the board's other states, and why the board refuses some), which the brick computes by the very
// rule that judges the move; the console greys out a refused move and says why.
import type { Schemas } from "~/utils/gateway.gen";


export type BoardState = Schemas["StateView"];
export type BoardView = Schemas["BoardView"];
export type BoardFile = Schemas["FileView"];
export type BoardDetail = Schemas["BoardDetail"];
export type BoardListing = Schemas["BoardListing"];
export type BoardPending = Schemas["Pending"];
/** A board's cards in its columns, each with its moves (computed by the brick, GET /cards/board/{id}). */
export type BoardCards = Schemas["CardsOnBoard"];
export type BoardColumn = Schemas["CardColumn"];
export type BoardPlaced = Schemas["PlacedCard"];
/** A move offered to a card: another state of the board, and why the board refuses it now (`refused`; empty: admitted). */
export type BoardMove = Schemas["MoveView"];
/** What the gateway answers when a board is asked for (its author session) or its master is spoken to. */
export type BoardTold = Schemas["Told"];
/** The form of a new board; the gateway receives a `Schemas["NewBoard"]` of it (POST /boards): a session writes its file. */
export interface NewBoard { id: string; name: string; brief: string }

export const emptyNewBoard = (): NewBoard => ({ id: "", name: "", brief: "" });

/** An id is enough; its shape is a rule of the board, which the gateway judges (the console shows its refusal). */
export const canCreateBoard = (f: NewBoard) => f.id.trim().length > 0;

/** What the gateway receives: the fields trimmed. */
export const toBoardRequest = (f: NewBoard): Schemas["NewBoard"] => ({ id: f.id.trim(), name: f.name.trim(), brief: f.brief.trim() });

/** Why the board refuses the card entering `to`; empty when it admits it, or when it is already its state. */
export const boardRefusal = (p: BoardPlaced, to: string): string => p.moves.find((m) => m.state === to)?.refused ?? "";

/** Does the card have at least one move its board admits? */
export const boardCanMove = (p: BoardPlaced): boolean => p.moves.some((m) => !m.refused);

/** A move in the « déplacer vers » menu: its label, marked when the board refuses it. */
export const boardMoveText = (m: BoardMove): string => (m.refused ? `${m.label} (refusé)` : m.label);

/** Whence a state is entered, in words. */
export function boardSources(s: BoardState): string {
  if (s.sources === null) return "depuis tout état";
  return s.sources.length ? `depuis ${s.sources.join(", ")}` : "depuis aucun état";
}

/** The board's file beside its active definition, in words. */
export function boardFileText(f: BoardFile): string {
  switch (f.status) {
    case "same": return "à jour : la définition active est celle du fichier";
    case "changed": return "modifié à la main : la prochaine passe du moteur l'adopte";
    case "invalid": return "invalide : le board reste sur sa dernière définition valide";
    case "missing": return "absent : le board garde sa dernière définition";
  }
}

/** The text to edit: the file's when it exists (the Director's draft), otherwise the active definition. */
export const boardDraft = (d: BoardDetail): string => (d.file.status === "missing" ? d.definition : d.file.text);
