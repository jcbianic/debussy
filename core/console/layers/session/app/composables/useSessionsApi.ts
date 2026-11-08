// Le relais de la passerelle pour la brique Session : une fonction par route, aucune règle. Les formes sont dans utils/sessions.ts.
// Seuls les autres composables de la brique l'appellent ; les pages passent par eux.
import type { Detail, Listing, NewSessionRequest, SessionView, Told, Trace } from "../utils/sessions";
import type { Tree } from "../utils/sessionTree";

const at = (key: string) => `/api/sessions/${encodeURIComponent(key)}`;

export const useSessionsApi = () => ({
  /** Une page de sessions (voir utils/sessions.ts, toListQuery), son total et la capacité de la passerelle. */
  list: (query: Record<string, string | number | boolean> = {}) => $fetch<Listing>("/api/sessions", { query }),
  /** Une session : ses runs, ses messages (léger : le registre seulement, relu en continu). */
  detail: (key: string) => $fetch<Detail>(at(key), { query: { steps: 0 } }),
  /** Ce que ses runs ont fait : leurs paroles et leurs outils, les fichiers modifiés, le contexte, le dossier (plus cher : lu à la demande). */
  trace: (key: string) => $fetch<Trace>(`${at(key)}/trace`),
  /** La famille d'une session : sa racine, ses sous-sessions, ce qui s'est dit. */
  tree: (key: string) => $fetch<Tree>(`${at(key)}/tree`),
  /** Le titre seulement ; vide, il s'efface. */
  annotate: (key: string, title: string) => $fetch<SessionView>(`${at(key)}/annotate`, { method: "POST", body: { title } }),
  create: (body: NewSessionRequest) => $fetch<Told>("/api/sessions", { method: "POST", body }),
  tell: (key: string, text: string) => $fetch<Told>(`${at(key)}/messages`, { method: "POST", body: { text } }),
  /** Interrompt le run en cours ; la session reste et un message la réveille. */
  stop: (key: string, reason = "") => $fetch(`${at(key)}/stop`, { method: "POST", body: { reason } }),
  /** La sort des listes par défaut et libère son nom ; elle reste réveillable. */
  archive: (key: string, reason = "") => $fetch(`${at(key)}/archive`, { method: "POST", body: { reason } }),
});
