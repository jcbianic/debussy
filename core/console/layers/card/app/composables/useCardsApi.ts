// The gateway's relay for the Card brick: a function per route, no rule. The shapes are in utils/cards.ts. Only the brick's
// other composables call it; the pages go through them.
import type { Schemas } from "~/utils/gateway.gen";
import type { CardChoice, CardDecided, CardDetail, CardLine, CardListing, CardView } from "../utils/cards";

const at = (id: string | number) => `/api/cards/${encodeURIComponent(String(id))}`;

export const useCardsApi = (gateway = useRequestFetch()) => ({   // during SSR, the browser's cookie goes along (ADR 0023)
  /** The cards, newest first, and how many there are. */
  list: (query: Record<string, string | number> = {}) => gateway<CardListing>("/api/cards", { query }),
  detail: (id: string) => gateway<CardDetail>(at(id)),
  create: (body: Schemas["NewCard"]) => gateway<CardView>("/api/cards", { method: "POST", body }),
  /** The state becomes `to`, a word; the journal says who and when. */
  setState: (id: string, to: string) => gateway<CardView>(`${at(id)}/state`, { method: "POST", body: { to } }),
  /** Out of the lists and off its board, kept with its journal, which says who archived it and why. */
  archive: (id: string, reason = "") => gateway<CardView>(`${at(id)}/archive`, { method: "POST", body: { reason } }),
  /** Back in the lists and on its board, at its state; the journal says who brought it back and why. */
  unarchive: (id: string, reason = "") => gateway<CardView>(`${at(id)}/unarchive`, { method: "POST", body: { reason } }),
  /** A decision its board declares, told to its orchestrator. */
  decide: (id: string, body: CardChoice) => gateway<CardDecided>(`${at(id)}/decisions`, { method: "POST", body }),
  /** A line of a kind its type declares, written to its journal and told to its orchestrator. */
  write: (id: string, body: CardLine) => gateway<Schemas["Written"]>(`${at(id)}/journal`, { method: "POST", body }),
  /** A message to its orchestrator; the first one starts it when it has none. */
  tell: (id: string, text: string) => gateway<Schemas["Told"]>(`${at(id)}/orchestrator`, { method: "POST", body: { text } }),
});
