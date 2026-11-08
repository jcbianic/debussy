// Le modèle de la brique Board côté console, sans Vue ni Nuxt : les formes de la passerelle (générées depuis son OpenAPI, voir
// app/utils/gateway.gen.ts) et les règles d'affichage. Testé par `pnpm test`. La console ne décide rien : les cartes lui arrivent rangées
// dans les colonnes du board, chacune avec ses déplacements (les autres états du board, et pourquoi le board en refuse), que la brique
// calcule par la règle même qui juge le déplacement ; la console grise un déplacement refusé et dit pourquoi.
import type { Schemas } from "~/utils/gateway.gen";


export type BoardState = Schemas["StateView"];
export type BoardView = Schemas["BoardView"];
export type BoardFile = Schemas["FileView"];
export type BoardDetail = Schemas["BoardDetail"];
export type BoardListing = Schemas["BoardListing"];
export type BoardPending = Schemas["Pending"];
/** Les cartes d'un board dans ses colonnes, chacune avec ses déplacements (calculés par la brique, GET /cards/board/{id}). */
export type BoardCards = Schemas["CardsOnBoard"];
export type BoardColumn = Schemas["CardColumn"];
export type BoardPlaced = Schemas["PlacedCard"];
/** Un déplacement offert à une carte : un autre état du board, et pourquoi le board le refuse maintenant (`refused` ; vide : admis). */
export type BoardMove = Schemas["MoveView"];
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

/** Pourquoi le board refuse que la carte entre dans `to` ; vide quand il l'admet, ou que c'est déjà son état. */
export const boardRefusal = (p: BoardPlaced, to: string): string => p.moves.find((m) => m.state === to)?.refused ?? "";

/** La carte a-t-elle au moins un déplacement que son board admet ? */
export const boardCanMove = (p: BoardPlaced): boolean => p.moves.some((m) => !m.refused);

/** Un déplacement dans le menu « déplacer vers » : son libellé, marqué quand le board le refuse. */
export const boardMoveText = (m: BoardMove): string => (m.refused ? `${m.label} (refusé)` : m.label);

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
