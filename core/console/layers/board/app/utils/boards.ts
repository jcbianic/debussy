// Le modèle de la brique Board côté console, sans Vue ni Nuxt : les formes de la passerelle (générées depuis son OpenAPI, voir
// app/utils/gateway.gen.ts) et les règles d'affichage. Testé par `pnpm test`. La console ne décide rien : les cartes lui arrivent rangées
// dans les colonnes du board, chacune avec les états où elle peut aller ; ce qu'il faut pour y entrer, la passerelle le juge au
// déplacement, et la console montre son refus.
import type { Schemas } from "~/utils/gateway.gen";
import type { NavItem } from "~/utils/nav";


export type BoardState = Schemas["StateView"];
export type BoardView = Schemas["BoardView"];
export type BoardFile = Schemas["FileView"];
export type BoardDetail = Schemas["BoardDetail"];
export type BoardListing = Schemas["BoardListing"];
export type BoardPending = Schemas["Pending"];
/** Les cartes d'un board dans ses colonnes, chacune avec les états où elle peut aller (calculé par la brique, GET /cards/board/{id}). */
export type BoardCards = Schemas["CardsOnBoard"];
export type BoardColumn = Schemas["CardColumn"];
export type BoardPlaced = Schemas["PlacedCard"];
/** Ce que la passerelle répond quand on demande un board (sa session d'auteur) ou qu'on parle à son master. */
export type BoardTold = Schemas["Told"];
/** Le formulaire d'un nouveau board ; la passerelle en reçoit un `Schemas["NewBoard"]` (POST /boards) : une session écrit son fichier. */
export interface NewBoard { id: string; name: string; brief: string }

const BOARD_ID = /^[a-z0-9][a-z0-9._-]{0,39}$/;

export const emptyNewBoard = (): NewBoard => ({ id: "", name: "", brief: "" });

/** Un id de board bien formé suffit : il nomme son fichier. */
export const canCreateBoard = (f: NewBoard) => BOARD_ID.test(f.id.trim());

/** Ce que la passerelle reçoit : les champs taillés. */
export const toBoardRequest = (f: NewBoard): Schemas["NewBoard"] => ({ id: f.id.trim(), name: f.name.trim(), brief: f.brief.trim() });

/** La page d'un board, ses cartes : chacun a la sienne, que son entrée dans la barre latérale ouvre. */
export const boardPath = (id: string) => `/boards/${encodeURIComponent(id)}`;

/** La page d'une carte du board : elle s'y voit. */
export const boardCardPath = (board: string, card: number) => `${boardPath(board)}/cards/${card}`;

/** Le formulaire d'une carte posée sur le board : un titre (seul requis) et ce qui est demandé ; elle naît dans son premier état. */
export interface NewBoardCard { title: string; brief: string }
export const emptyNewBoardCard = (): NewBoardCard => ({ title: "", brief: "" });

/** La configuration d'un board (sa définition, les sessions qui le configurent) : une page de l'instance, sous la liste de ses boards. */
export const boardConfigPath = (id: string) => `/instance/boards/${encodeURIComponent(id)}`;

/** Les entrées des boards dans la barre latérale : une par board défini, dans l'ordre de la liste (par id). */
export const boardNavItems = (boards: readonly BoardView[]): NavItem[] =>
  boards.map((b) => ({ id: `board-${b.id}`, to: boardPath(b.id), match: boardPath(b.id), label: b.name, icon: "i-lucide-kanban", hint: `board ${b.id}` }));

/** Le libellé d'un état du board (son id quand il n'en déclare pas). */
export const boardStateLabel = (board: BoardView, id: string) => board.states.find((s) => s.id === id)?.label ?? id;

/** D'où l'on entre dans un état, en mots. */
export function boardSources(s: BoardState): string {
  if (s.sources === null) return "depuis tout état";
  return s.sources.length ? `depuis ${s.sources.join(", ")}` : "depuis aucun état";
}

/** Le fichier du board à côté de sa définition active, en mots. */
export function boardFileText(f: BoardFile): string {
  switch (f.status) {
    case "same": return "à jour : la définition active est celle du fichier";
    case "changed": return "modifié à la main : la prochaine passe du moteur l'adopte";
    case "invalid": return "invalide : le board reste sur sa dernière définition valide";
    case "missing": return "absent : le board garde sa dernière définition";
  }
}

/** Le texte à éditer : celui du fichier quand il existe (le brouillon du Directeur), sinon la définition active. */
export const boardDraft = (d: BoardDetail): string => (d.file.status === "missing" ? d.definition : d.file.text);
