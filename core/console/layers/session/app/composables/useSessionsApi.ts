// Le relais de la passerelle pour la brique Session : une fonction par route, aucune règle. Les formes sont dans utils/sessions.ts.
// Seuls les autres composables de la brique l'appellent ; les pages passent par eux.
import type { Detail, SessionView, Listing, NewSession, Told } from "../utils/sessions";
import type { Tree } from "../utils/sessionTree";

const at = (key: string) => `/api/sessions/${encodeURIComponent(key)}`;

export const useSessionsApi = () => ({
  /** Toutes les sessions, fermées comprises : la liste filtre côté console. */
  list: () => $fetch<Listing>("/api/sessions", { query: { all: true } }),
  detail: (key: string) => $fetch<Detail>(at(key), { query: { steps: 30 } }),
  /** La famille d'une session : sa racine, ses sous-sessions, ce qui s'est dit. */
  tree: (key: string) => $fetch<Tree>(`${at(key)}/tree`),
  /** Le titre seulement ; vide, il s'efface. */
  annotate: (key: string, title: string) => $fetch<SessionView>(`${at(key)}/annotate`, { method: "POST", body: { title } }),
  create: (body: NewSession) => $fetch<Told>("/api/sessions", { method: "POST", body }),
  tell: (key: string, text: string) => $fetch<Told>(`${at(key)}/messages`, { method: "POST", body: { text } }),
  /** Sans raison : tue le run en cours, la session reste ; avec une raison : la ferme aussi. */
  stop: (key: string, reason = "") => $fetch(`${at(key)}/stop`, { method: "POST", body: { reason } }),
});
