// The Board brick's model in the console, without Vue or Nuxt: the gateway's shapes (generated from its OpenAPI, see
// app/utils/gateway.gen.ts) and the display rules. Tested by `pnpm test`. The console decides nothing: the cards reach it sorted into the
// board's columns, each with its moves (the board's other states, and why the board refuses some), which the brick computes by the very
// rule that judges the move; the console greys out a refused move and says why.
import type { Schemas } from "~/utils/gateway.gen";
import type { NavItem } from "~/utils/nav";


export type BoardState = Schemas["StateView"];
/** A card type of the board: its path among the states (a card is born in its first), and the states where its cards finish. */
export type BoardType = Schemas["TypeView"];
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
/** The board's clone on this machine: its path (designated, or Debussy's in the instance's runtime), and whether it is there. */
export type BoardClone = Schemas["CloneView"];
/** The form of a new board; the gateway receives a `Schemas["NewBoard"]` of it (POST /boards): a session writes its file. Its
 * repository is the instance's Product by default, its clone Debussy's. */
export interface NewBoard { id: string; name: string; brief: string; repository: string; clone: string }

export const emptyNewBoard = (): NewBoard => ({ id: "", name: "", brief: "", repository: "", clone: "" });

/** An id is enough; its shape is a rule of the board, which the gateway judges (the console shows its refusal). */
export const canCreateBoard = (f: NewBoard) => f.id.trim().length > 0;

/** What the gateway receives: the fields trimmed. */
export const toBoardRequest = (f: NewBoard): Schemas["NewBoard"] => ({
  id: f.id.trim(), name: f.name.trim(), brief: f.brief.trim(), repository: f.repository.trim(), clone: f.clone.trim(),
});

/** The board's repository in words: its own, or the instance's Product. */
export function boardRepositoryText(b: BoardView): string {
  if (!b.repository) return "aucun : ni son fichier ni l'instance n'en nomme";
  return b.product ? `${b.repository} (le Product de l'instance)` : b.repository;
}

/** The board's clone in words: who put it where it is, and whether it is made. */
export function boardCloneText(c: BoardClone): string {
  if (!c.path) return "nulle part : désignez un chemin";
  return `${c.designated ? "chemin désigné" : "celui de Debussy, dans le runtime de l'instance"} — ${c.present ? "cloné" : "pas encore cloné"}`;
}

/** A board's page, its cards: each has its own, which its entry in the sidebar opens. */
export const boardPath = (id: string) => `/boards/${encodeURIComponent(id)}`;

/** A board's configuration (its definition, the sessions that configure it): a page of the instance, under the list of its boards. */
export const boardConfigPath = (id: string) => `/instance/boards/${encodeURIComponent(id)}`;

/** A card's page on its board: a card is created and seen there. */
export const boardCardPath = (board: string, card: number) => `${boardPath(board)}/cards/${card}`;

/** The boards' entries in the sidebar: one per board defined (most instances have one), in the list's order (by id). */
export const boardNavItems = (boards: readonly BoardView[]): NavItem[] =>
  boards.map((b) => ({ id: `board-${b.id}`, to: boardPath(b.id), match: boardPath(b.id), label: b.name, icon: "i-lucide-kanban", hint: `board ${b.id}` }));

/** The form of a card put on the board: a title (the only one required) and what is asked; it is born in the board's first state. */
export interface NewBoardCard { title: string; brief: string; type: string }
export const emptyNewBoardCard = (): NewBoardCard => ({ title: "", brief: "", type: "" });

/** The form of a card type asked of a board (POST /boards/{id}/types): its author session writes it in the board's file. */
export interface NewBoardType { id: string; label: string; brief: string }
export const emptyNewBoardType = (): NewBoardType => ({ id: "", label: "", brief: "" });
/** An id is enough; its shape is a rule of the board, which the gateway judges. */
export const canAskBoardType = (f: NewBoardType) => f.id.trim().length > 0;
export const toBoardTypeRequest = (f: NewBoardType): Schemas["NewType"] => ({ id: f.id.trim(), label: f.label.trim(), brief: f.brief.trim() });

/** A card type's label among the board's types; its id when the board no longer declares it, "" for none. */
export const boardTypeLabel = (types: BoardType[], id: string): string => types.find((t) => t.id === id)?.label ?? id;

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

/** Where a card at a state stands, in words, after the state's rules: finished, a success or a failure, or nothing. */
export function boardOutcomeText(outcome: BoardState["outcome"]): string {
  return outcome === "success" ? " · une carte y finit, réussie" : outcome === "failure" ? " · une carte y finit, échouée" : "";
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
