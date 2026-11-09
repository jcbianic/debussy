// The gateway's relay for the Card brick: a function per route, no rule. The shapes are in utils/cards.ts. Only the brick's
// other composables call it; the pages go through them.
import type { Schemas } from "~/utils/gateway.gen";
import type { CardDetail, CardListing, CardTypes, CardView } from "../utils/cards";

const at = (id: string | number) => `/api/cards/${encodeURIComponent(String(id))}`;

export const useCardsApi = () => ({
  /** The cards, newest first, and how many there are. */
  list: (query: Record<string, string | number> = {}) => $fetch<CardListing>("/api/cards", { query }),
  detail: (id: string) => $fetch<CardDetail>(at(id)),
  /** Every board's card types, each with its cards not archived counted by outcome: read from the ledger alone. */
  types: () => $fetch<CardTypes>("/api/cards/types"),
  create: (body: Schemas["NewCard"]) => $fetch<CardView>("/api/cards", { method: "POST", body }),
  /** The state becomes `to`, a word; the journal says who and when. */
  setState: (id: string, to: string) => $fetch<CardView>(`${at(id)}/state`, { method: "POST", body: { to } }),
  /** The card's type becomes `to`, if its board admits it from where the card is; otherwise the gateway says why (409). */
  setType: (id: string, to: string) => $fetch<CardView>(`${at(id)}/type`, { method: "POST", body: { to } }),
  /** Out of the lists and off its board, kept with its journal, which says who archived it and why. */
  archive: (id: string, reason = "") => $fetch<CardView>(`${at(id)}/archive`, { method: "POST", body: { reason } }),
});
