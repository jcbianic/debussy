// Le relais de la passerelle pour la brique Carte : une fonction par route, aucune règle. Les formes sont dans utils/cards.ts.
// Seuls les autres composables de la brique l'appellent ; les pages passent par eux.
import type { Schemas } from "~/utils/gateway.gen";
import type { CardDetail, CardListing, CardView } from "../utils/cards";

const at = (id: string | number) => `/api/cards/${encodeURIComponent(String(id))}`;

export const useCardsApi = () => ({
  /** Les cartes, les plus récentes d'abord, et combien il y en a. */
  list: (query: Record<string, string | number> = {}) => $fetch<CardListing>("/api/cards", { query }),
  detail: (id: string) => $fetch<CardDetail>(at(id)),
  create: (body: Schemas["NewCard"]) => $fetch<CardView>("/api/cards", { method: "POST", body }),
  /** L'état devient `to`, un mot ; le journal dit qui et quand. */
  setState: (id: string, to: string) => $fetch<CardView>(`${at(id)}/state`, { method: "POST", body: { to } }),
  /** Hors des listes et de son board, gardée avec son journal, qui dit qui l'a archivée et pourquoi. */
  archive: (id: string, reason = "") => $fetch<CardView>(`${at(id)}/archive`, { method: "POST", body: { reason } }),
});
