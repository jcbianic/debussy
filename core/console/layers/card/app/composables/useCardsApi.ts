// The gateway's relay for the Card brick: a function per route, no rule. The shapes are in utils/cards.ts. Only the brick's
// other composables call it; the pages go through them.
import type { Schemas } from "~/utils/gateway.gen";
import type { CardAnswer, CardChoice, CardDecided, CardDetail, CardJournalPage, CardListing, CardView, CardWrite } from "../utils/cards";

const at = (id: string | number) => `/api/cards/${encodeURIComponent(String(id))}`;

export const useCardsApi = () => ({
  /** The cards, newest first, and how many there are. */
  list: (query: Record<string, string | number> = {}) => $fetch<CardListing>("/api/cards", { query }),
  detail: (id: string) => $fetch<CardDetail>(at(id)),
  /** A journal at a scope (a card, a board, one of its states, every card): its last lines, oldest first (cardJournalQuery). */
  journal: (query: Record<string, string | number>) => $fetch<CardJournalPage>("/api/cards/journal", { query }),
  create: (body: Schemas["NewCard"]) => $fetch<CardView>("/api/cards", { method: "POST", body }),
  /** The state becomes `to`, a word; the journal says who and when. */
  setState: (id: string, to: string) => $fetch<CardView>(`${at(id)}/state`, { method: "POST", body: { to } }),
  /** Out of the lists and off its board, kept with its journal, which says who archived it and why. */
  archive: (id: string, reason = "") => $fetch<CardView>(`${at(id)}/archive`, { method: "POST", body: { reason } }),
  /** Back in the lists and on its board, at its state; the journal says who brought it back and why. */
  unarchive: (id: string, reason = "") => $fetch<CardView>(`${at(id)}/unarchive`, { method: "POST", body: { reason } }),
  /** A decision its board declares, told to its orchestrator. */
  decide: (id: string, body: CardChoice) => $fetch<CardDecided>(`${at(id)}/decisions`, { method: "POST", body }),
  /** A line of a kind its type declares, written to its journal and told to its orchestrator. */
  write: (id: string, body: CardWrite) => $fetch<Schemas["Written"]>(`${at(id)}/journal`, { method: "POST", body }),
  /** An answer to a question of a questionnaire deposited on it, told to its orchestrator; it moves nothing. */
  answer: (id: string, body: CardAnswer) => $fetch<Schemas["Answered"]>(`${at(id)}/answers`, { method: "POST", body }),
  /** A deposit's file, as text (a framing, a patch). */
  text: (id: string | number, artifact: number) => $fetch<string>(cardArtifactUrl(Number(id), artifact), { responseType: "text" }),
  /** A message to its orchestrator; the first one starts it when it has none. */
  tell: (id: string, text: string) => $fetch<Schemas["Told"]>(`${at(id)}/orchestrator`, { method: "POST", body: { text } }),
});
