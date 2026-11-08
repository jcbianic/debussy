// Le relais de la passerelle pour la brique Board : une fonction par route, aucune règle. Les formes sont dans utils/boards.ts.
// Les cartes d'un board passent par les routes de la carte (/cards) : la couche n'importe rien de la couche Carte.
// Seuls les autres composables de la brique l'appellent ; les pages passent par eux.
import type { Schemas } from "~/utils/gateway.gen";
import type { BoardCards, BoardClone, BoardDetail, BoardListing, BoardTold, BoardView, NewBoardCard } from "../utils/boards";

const at = (id: string) => `/api/boards/${encodeURIComponent(id)}`;

export const useBoardsApi = () => ({
  /** Les boards, par id, et les fichiers du dossier qui ne sont pas (encore) des boards. */
  list: (q = "") => $fetch<BoardListing>("/api/boards", { query: { q, limit: 200 } }),
  detail: (id: string) => $fetch<BoardDetail>(at(id)),
  /** Un board demandé : sa session d'auteur démarre dans le dépôt de l'instance et écrit son fichier. */
  create: (body: Schemas["NewBoard"]) => $fetch<BoardTold>("/api/boards", { method: "POST", body }),
  /** La définition entière remplacée : vérifiée, écrite dans son fichier et adoptée ; une erreur ne change rien. */
  edit: (id: string, text: string) => $fetch<BoardView>(`${at(id)}/definition`, { method: "PUT", body: { text } }),
  /** Un message au master du board, démarré au premier. */
  tell: (id: string, text: string) => $fetch<BoardTold>(`${at(id)}/master`, { method: "POST", body: { text } }),
  /** Le chemin du clone du board sur cette machine, absolu ; vide : celui de Debussy, dans le runtime de l'instance. */
  designate: (id: string, path: string) => $fetch<BoardClone>(`${at(id)}/clone`, { method: "PUT", body: { path } }),
  /** Le clone du board fait là où il doit être, s'il n'y est pas (`git clone` de son dépôt). */
  clone: (id: string) => $fetch<BoardClone>(`${at(id)}/clone`, { method: "POST" }),
  /** Les cartes du board dans ses colonnes, chacune avec les états où elle peut aller. */
  cards: (id: string) => $fetch<BoardCards>(`/api/cards/board/${encodeURIComponent(id)}`),
  /** Une carte posée sur le board : elle naît dans son premier état. */
  addCard: (id: string, card: NewBoardCard) => $fetch<Schemas["CardView"]>("/api/cards", { method: "POST", body: { title: card.title.trim(), brief: card.brief.trim(), board: id } }),
  /** Une carte va dans l'état `to`, si son board l'admet ; sinon la passerelle dit pourquoi (422). */
  move: (card: number, to: string) => $fetch<Schemas["CardView"]>(`/api/cards/${card}/state`, { method: "POST", body: { to } }),
});
