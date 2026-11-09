// The Board brick's model in the console, without Vue or Nuxt: the gateway's shapes (generated from its OpenAPI, see
// app/utils/gateway.gen.ts) and the display rules. Tested by `pnpm test`. The console decides nothing: the cards reach it sorted into the
// board's columns, each with its moves (the board's other states, and why the board refuses some), which the brick computes by the very
// rule that judges the move; the console greys out a refused move and says why.
import type { Schemas } from "~/utils/gateway.gen";
import type { Destination } from "~/utils/keys";
import type { NavItem, PipelineSegment } from "~/utils/nav";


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

/** A board's icon as the console draws it: the board names one of Lucide's (among those its brick knows, `model.ICONS`). With its
 * colour (`color`, a tint of the skins; empty: none), its look, which tells it apart at a glance. */
export const boardIcon = (b: Pick<BoardView, "icon">) => `i-lucide-${b.icon}`;

/** A board's page, its cards: each has its own, which its entry in the sidebar opens. */
export const boardPath = (id: string) => `/boards/${encodeURIComponent(id)}`;

/** A board's configuration (its definition, the sessions that configure it): a page of the instance, under the list of its boards. */
export const boardConfigPath = (id: string) => `/instance/boards/${encodeURIComponent(id)}`;

/** A card's page on its board: a card is created and seen there. */
export const boardCardPath = (board: string, card: number) => `${boardPath(board)}/cards/${card}`;

/** A board's cards by state, in the order of its columns: a segment per state it declares, empty ones included (the board decides which
 * states exist; the console only counts). `progress` is the state's place along the flow, 0 for the first, 100 for the last. */
export function boardPipeline(cards: BoardCards): PipelineSegment[] {
  const lanes = cards.columns.flatMap((c) => c.lanes);
  return lanes.map((l, i) => ({ id: l.state, label: l.label, n: l.cards.length, progress: lanes.length > 1 ? Math.round((i / (lanes.length - 1)) * 100) : 0 }));
}

/** The boards' entries in the sidebar: one per board defined (most instances have one), in the list's order (by id), each with its
 * look (its icon, on a tile of its colour when it has one). A board whose cards are read (`cards`, by board id) shows how many, and
 * how they are spread; one whose definition no longer reads says so. The first is reached by « g b » (most instances have one). */
export const boardNavItems = (boards: readonly BoardView[], cards: Readonly<Record<string, BoardCards>> = {}): NavItem[] =>
  boards.map((b, n) => {
    const read = cards[b.id];
    const hint = read ? `${read.total} carte(s)` : b.problem ? "définition illisible" : `board ${b.id}`;
    return { id: `board-${b.id}`, to: boardPath(b.id), match: boardPath(b.id), label: b.name, icon: boardIcon(b), ...(b.color && { tint: b.color }), hint,
      ...(read && { pipeline: boardPipeline(read) }), ...(n === 0 && { keys: ["g b"] }) };
  });

/** The page of the instance's boards (asking for one, configuring each): a place to go, from its page and the palette. */
export const BOARDS_PAGE: Destination = { to: "/instance/boards", label: "Boards de l'instance", icon: "i-lucide-kanban" };

/** Why a board's definition no longer reads (Debussy's grammar changed since it was adopted), as the brick says it, and what to do:
 * its cards wait for its file to be repaired, which its master helps with. Empty: it reads. */
export const boardUnreadableText = (b: Pick<BoardView, "problem">): string =>
  b.problem ? `Sa définition ne se lit plus (${b.problem}). Ses cartes attendent qu'elle soit réparée : corrigez son fichier, ou demandez à son master (panneau Board) de vous y aider.` : "";

/** The form of a card put on the board: a title (the only one required) and what is asked; it is born in the board's first state. */
export interface NewBoardCard { title: string; brief: string; type: string }
export const emptyNewBoardCard = (): NewBoardCard => ({ title: "", brief: "", type: "" });
/** A card type of the board, as a new card's form offers it. */
export type BoardCardType = Schemas["CardTypeView"];

/** Why the board refuses the card entering `to`; empty when it admits it, or when it is already its state. */
export const boardRefusal = (p: BoardPlaced, to: string): string => p.moves.find((m) => m.state === to)?.refused ?? "";

/** Does the card have at least one move its board admits? */
export const boardCanMove = (p: BoardPlaced): boolean => p.moves.some((m) => !m.refused);

/** A move in the « déplacer vers » menu: its label, marked when the board refuses it. */
export const boardMoveText = (m: BoardMove): string => (m.refused ? `${m.label} (refusé)` : m.label);

/** What a card on the board awaits, in words (empty: nothing): the decisions its board names, as the brick computed them. */
export const boardAwaitedText = (p: Pick<BoardPlaced, "awaited">): string =>
  p.awaited.length ? `attend : ${p.awaited.map((x) => x.label).join(", ")}` : "";

/** Whence a state is entered, in words. */
export function boardSources(s: BoardState): string {
  if (s.sources === null) return "depuis tout état";
  return s.sources.length ? `depuis ${s.sources.join(", ")}` : "depuis aucun état";
}

/** The board's file beside its active definition, in words. */
export function boardFileText(f: BoardFile): string {
  switch (f.status) {
    case "same": return f.problem ? "la définition active, qui ne se lit plus : à réparer" : "à jour : la définition active est celle du fichier";
    case "changed": return "modifié à la main : la prochaine passe du moteur l'adopte";
    case "invalid": return "invalide : le board reste sur sa dernière définition valide";
    case "missing": return "absent : le board garde sa dernière définition";
  }
}

/** The text to edit: the file's when it exists (the Director's draft), otherwise the active definition. */
export const boardDraft = (definition: string, f: BoardFile): string => (f.status === "missing" ? definition : f.text);

/** The draft once the text to edit is read again (`before`: the text read until then, null at the first read): a draft left as it was
 * read follows the new text, a draft being edited is kept. */
export const boardNextDraft = (draft: string, before: string | null, now: string): string => (before === null || draft === before ? now : draft);
