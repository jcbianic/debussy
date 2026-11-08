// Le relais de la passerelle pour la brique Board : une fonction par route, aucune règle. Les formes sont dans utils/boards.ts.
// Les cartes d'un board passent par les routes de la carte (/cards) : la couche n'importe rien de la couche Carte.
// Seuls les autres composables de la brique l'appellent ; les pages passent par eux.
import type { BoardCard, BoardCards, BoardDetail, BoardListing, BoardTold, BoardView, NewBoard } from "../utils/boards";

const at = (id: string) => `/api/boards/${encodeURIComponent(id)}`;

export const useBoardsApi = () => ({
  /** Les boards, par id, et les fichiers du dossier qui ne sont pas (encore) des boards. */
  list: (q = "") => $fetch<BoardListing>("/api/boards", { query: { q, limit: 200 } }),
  detail: (id: string) => $fetch<BoardDetail>(at(id)),
  /** Un board demandé : sa session d'auteur démarre dans le dépôt de l'instance et écrit son fichier. */
  create: (body: NewBoard) => $fetch<BoardTold>("/api/boards", { method: "POST", body }),
  /** La définition entière remplacée : vérifiée, écrite dans son fichier et adoptée ; une erreur ne change rien. */
  edit: (id: string, text: string) => $fetch<BoardView>(`${at(id)}/definition`, { method: "PUT", body: { text } }),
  /** Un message au master du board, démarré au premier. */
  tell: (id: string, text: string) => $fetch<BoardTold>(`${at(id)}/master`, { method: "POST", body: { text } }),
  /** Les cartes posées sur le board (les 200 plus récentes). */
  cards: (id: string) => $fetch<BoardCards>("/api/cards", { query: { board: id, limit: 200 } }),
  /** Une carte posée sur le board : elle naît dans son premier état. */
  addCard: (id: string, title: string) => $fetch<BoardCard>("/api/cards", { method: "POST", body: { title, board: id } }),
  /** Une carte va dans l'état `to`, si son board l'admet ; sinon la passerelle dit pourquoi (422). */
  move: (card: number, to: string) => $fetch<BoardCard>(`/api/cards/${card}/state`, { method: "POST", body: { to } }),
});
